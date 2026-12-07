import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import simpy
from scipy.spatial import cKDTree

from ..common.config import DRONE, LOCKER_RADIUS_M, OVERFLIGHT_CELL_M, RESIDENTIAL_CELL_M, WEATHER_MAX_WAIT_S
from .demand import Order
from .routing import Route, sample_path
from .world import World

Coord = tuple[float, float]
USABLE_RANGE_M = DRONE.range_m * (1 - DRONE.reserve)
SAMPLE_S = RESIDENTIAL_CELL_M / DRONE.speed_ms
MAX_HUB_CANDIDATES = 3
# Rough drone time per delivery (three legs, handling and a share of recharging), used only to rank hubs.
DISPATCH_CYCLE_S = 25 * 60.0


@dataclass
class HubSpec:
    id: int
    code: str
    name: str
    xy: Coord
    drones: int


@dataclass
class LockerSpec:
    id: int
    code: str
    name: str
    xy: Coord


@dataclass
class Plan:
    hub: HubSpec
    legs: tuple[Route, Route, Route]

    @property
    def distance_m(self) -> float:
        return sum(leg.length_m for leg in self.legs)


@dataclass
class Outcome:
    order: Order
    status: str = "waiting"
    reason: str | None = None
    locker: LockerSpec | None = None
    hub: HubSpec | None = None
    drone: str | None = None
    wait_s: float = 0.0
    weather_wait_s: float = 0.0
    drone_min: float | None = None
    picked_up_t: float | None = None
    delivered_t: float | None = None


def leg_seconds(route: Route) -> float:
    return DRONE.takeoff_s + route.length_m / DRONE.speed_ms + DRONE.landing_s


class Weather:
    """Hourly conditions for the simulated day; flights stop if gusts or precipitation exceed the limits."""

    def __init__(self, gusts: list[float], precipitation: list[float], wind_limit: float, rain_limit: float):
        self.gusts = gusts
        self.precipitation = precipitation
        self.flyable_hours = [g <= wind_limit and p <= rain_limit for g, p in zip(gusts, precipitation)]
        self.suspended: Callable[[float], bool] = lambda t: False

    def _hour(self, t: float) -> int:
        return min(int(t // 3600), len(self.flyable_hours) - 1)

    def flyable(self, t: float) -> bool:
        return self.flyable_hours[self._hour(t)] and not self.suspended(t)

    def next_flyable(self, t: float, horizon: float) -> float | None:
        probe = t
        while probe <= t + horizon:
            if self.flyable(probe):
                return probe
            probe = (self._hour(probe) + 1) * 3600 if self._hour(probe) < len(self.flyable_hours) - 1 else probe + 300
        return None


@dataclass
class Drone:
    code: str
    hub: HubSpec
    charge_m: float = DRONE.range_m
    state: str = "at_hub"
    busy_s: float = 0.0


@dataclass
class FlightRecord:
    order_id: int
    hub_code: str
    drone: str
    leg: str
    route: Route
    start: float
    end: float


@dataclass
class Listener:
    """Hooks used by the real-time twin; the accelerated run leaves them empty."""
    order_changed: Callable[[Outcome], None] = lambda outcome: None
    drone_changed: Callable[[Drone], None] = lambda drone: None
    flight_started: Callable[[Drone, FlightRecord], None] = lambda drone, flight: None


@dataclass
class DayResult:
    outcomes: list[Outcome]
    flights: list[FlightRecord]
    hub_stats: dict[str, dict]
    residential_s: float
    residential_by_district: dict[int, float]
    overflight: dict[tuple[int, int], float]
    drones: list[Drone] = field(default_factory=list)


class Network:
    """A scenario's hubs and lockers plus the cached flight plans between them."""

    def __init__(self, world: World, hubs: list[HubSpec], lockers: list[LockerSpec]):
        self.world = world
        self.hubs = [h for h in hubs]
        self.lockers = lockers
        self.locker_tree = cKDTree(np.array([l.xy for l in lockers])) if lockers else None
        active = [h for h in hubs if h.drones > 0]
        self.active_hubs = active
        self.hub_tree = cKDTree(np.array([h.xy for h in active])) if active else None

    def locker_for(self, xy: Coord) -> LockerSpec | None:
        if self.locker_tree is None:
            return None
        d, i = self.locker_tree.query(xy)
        return self.lockers[i] if d <= LOCKER_RADIUS_M else None

    def plans(self, pickup: Coord, locker: LockerSpec) -> tuple[list[Plan], str | None]:
        """Feasible flight plans from the nearest hubs, or the reason why there is none."""
        router = self.world.router
        if router.in_no_fly(pickup) or router.in_no_fly(locker.xy):
            return [], "geozone"
        if self.hub_tree is None:
            return [], "range"
        k = min(MAX_HUB_CANDIDATES, len(self.active_hubs))
        _, idx = self.hub_tree.query(pickup, k=k)
        plans, reasons = [], []
        for i in np.atleast_1d(idx):
            hub = self.active_hubs[int(i)]
            if math.dist(hub.xy, pickup) + math.dist(pickup, locker.xy) + math.dist(locker.xy, hub.xy) > USABLE_RANGE_M:
                reasons.append("range")
                continue
            to_pickup = router.route(hub.xy, pickup, anchor=hub.xy)
            to_locker = router.route(pickup, locker.xy, anchor=locker.xy)
            back = router.route(locker.xy, hub.xy, anchor=hub.xy)
            if to_pickup is None or to_locker is None or back is None:
                reasons.append("geozone")
                continue
            plan = Plan(hub, (to_pickup, to_locker, back))
            if plan.distance_m > USABLE_RANGE_M:
                reasons.append("range")
                continue
            plans.append(plan)
        if plans:
            return plans, None
        return [], "range" if "range" in reasons else "geozone"

    def plan(self, pickup: Coord, locker: LockerSpec) -> tuple[Plan | None, str | None]:
        plans, reason = self.plans(pickup, locker)
        return (plans[0] if plans else None), reason


class DayModel:
    def __init__(self, network: Network, weather: Weather, env: simpy.Environment | None = None,
                 listener: Listener | None = None):
        self.network = network
        self.world = network.world
        self.weather = weather
        self.env = env or simpy.Environment()
        self.listener = listener or Listener()
        self.outcomes: list[Outcome] = []
        self.flights: list[FlightRecord] = []
        self.stores: dict[str, simpy.Store] = {}
        self.drones: list[Drone] = []
        self.hub_waits: dict[str, list[float]] = defaultdict(list)
        self.hub_orders: dict[str, int] = defaultdict(int)
        self.residential_s = 0.0
        self.residential_by_district: dict[int, float] = defaultdict(float)
        self.overflight: dict[tuple[int, int], float] = defaultdict(float)
        self.cell_tree = cKDTree(self.world.cells_xy) if len(self.world.cells_xy) else None
        for hub in network.hubs:
            store = simpy.Store(self.env)
            for n in range(hub.drones):
                drone = Drone(f"{hub.code}-D{n + 1}", hub)
                self.drones.append(drone)
                store.put(drone)
            self.stores[hub.code] = store

    def submit(self, order: Order) -> Outcome:
        outcome = Outcome(order)
        self.outcomes.append(outcome)
        self.env.process(self._handle(outcome))
        return outcome

    def schedule(self, orders: list[Order]) -> None:
        def feeder():
            for order in orders:
                if order.t > self.env.now:
                    yield self.env.timeout(order.t - self.env.now)
                self.submit(order)

        self.env.process(feeder())

    def _expected_start_s(self, plan: Plan) -> float:
        """Dispatch rule: the hub whose drone can be at the pickup soonest, given its current backlog."""
        store = self.stores[plan.hub.code]
        backlog = max(0, len(store.get_queue) - len(store.items) + 1)
        return backlog / plan.hub.drones * DISPATCH_CYCLE_S + leg_seconds(plan.legs[0])

    def _finish(self, outcome: Outcome, status: str, reason: str | None = None) -> None:
        outcome.status = status
        outcome.reason = reason
        self.listener.order_changed(outcome)

    def _set_state(self, drone: Drone, state: str) -> None:
        drone.state = state
        self.listener.drone_changed(drone)

    def _handle(self, outcome: Outcome):
        env, order = self.env, outcome.order
        locker = self.network.locker_for(order.customer)
        outcome.locker = locker
        if locker is None:
            self._finish(outcome, "rejected", "outside_area")
            return
        plans, reason = self.network.plans(order.pickup, locker)
        if not plans:
            self._finish(outcome, "rejected", reason)
            return
        plan = min(plans, key=self._expected_start_s)
        hub = plan.hub
        outcome.hub = hub
        self.hub_orders[hub.code] += 1
        deadline = order.t + WEATHER_MAX_WAIT_S
        self.listener.order_changed(outcome)

        if not self.weather.flyable(env.now):
            resume = self.weather.next_flyable(env.now, deadline - env.now)
            if resume is None:
                self._finish(outcome, "rejected", "weather")
                return
            outcome.weather_wait_s += resume - env.now
            yield env.timeout(resume - env.now)

        queued = env.now
        drone = yield self.stores[hub.code].get()
        self.hub_waits[hub.code].append(env.now - queued)
        while not self.weather.flyable(env.now):
            resume = self.weather.next_flyable(env.now, deadline - env.now)
            if resume is None:
                self.stores[hub.code].put(drone)
                self._finish(outcome, "rejected", "weather")
                return
            outcome.weather_wait_s += resume - env.now
            yield env.timeout(resume - env.now)

        needed = plan.distance_m + DRONE.range_m * DRONE.reserve
        if drone.charge_m < needed:
            self._set_state(drone, "charging")
            yield env.timeout((DRONE.range_m - drone.charge_m) / DRONE.range_m * DRONE.full_charge_s)
            drone.charge_m = DRONE.range_m

        outcome.drone = drone.code
        outcome.status = "in_delivery"
        outcome.wait_s = env.now - order.t
        self.listener.order_changed(outcome)
        self._set_state(drone, "flying")
        to_pickup, to_locker, back = plan.legs

        yield from self._fly(drone, order, "to_pickup", to_pickup)
        yield env.timeout(DRONE.pickup_handling_s)
        outcome.picked_up_t = env.now
        yield from self._fly(drone, order, "to_locker", to_locker)
        yield env.timeout(DRONE.drop_s)
        outcome.delivered_t = env.now
        outcome.drone_min = (env.now - order.t) / 60
        self._finish(outcome, "delivered")
        yield from self._fly(drone, order, "return", back)

        drone.charge_m -= plan.distance_m
        drone.busy_s += env.now - (order.t + outcome.wait_s)
        if drone.charge_m < DRONE.range_m * DRONE.recharge_below:
            self._set_state(drone, "charging")
            yield env.timeout((DRONE.range_m - drone.charge_m) / DRONE.range_m * DRONE.full_charge_s)
            drone.charge_m = DRONE.range_m
        self._set_state(drone, "at_hub")
        self.stores[hub.code].put(drone)

    def _fly(self, drone: Drone, order: Order, leg: str, route: Route):
        duration = leg_seconds(route)
        record = FlightRecord(order.id, drone.hub.code, drone.code, leg, route, self.env.now, self.env.now + duration)
        self.flights.append(record)
        self.listener.flight_started(drone, record)
        self._account_overflight(route)
        yield self.env.timeout(duration)

    def _account_overflight(self, route: Route) -> None:
        samples = sample_path(route.points, RESIDENTIAL_CELL_M)
        if not len(samples):
            return
        seconds = route.length_m / DRONE.speed_ms / len(samples)
        hits = self.world.residential.hits(samples)
        self.residential_s += seconds * hits.sum()
        if hits.any() and self.cell_tree is not None:
            _, nearest = self.cell_tree.query(samples[hits])
            for district in self.world.cells_district[nearest]:
                self.residential_by_district[int(district)] += seconds
        x0, y0 = self.world.bounds[0], self.world.bounds[1]
        residential = samples[hits]
        cells_i = ((residential[:, 0] - x0) // OVERFLIGHT_CELL_M).astype(int)
        cells_j = ((residential[:, 1] - y0) // OVERFLIGHT_CELL_M).astype(int)
        for i, j in zip(cells_i, cells_j):
            self.overflight[(int(i), int(j))] += seconds

    def run(self, until: float | None = None) -> DayResult:
        self.env.run(until=until)
        stats = {}
        for hub in self.network.hubs:
            waits = self.hub_waits.get(hub.code, [])
            busy = sum(d.busy_s for d in self.drones if d.hub.code == hub.code)
            horizon = max(self.env.now, 24 * 3600)
            stats[hub.code] = {
                "orders": self.hub_orders.get(hub.code, 0),
                "avg_wait_min": float(np.mean(waits) / 60) if waits else 0.0,
                "utilization_pct": 100 * busy / (hub.drones * horizon) if hub.drones else 0.0,
            }
        return DayResult(
            outcomes=self.outcomes,
            flights=self.flights,
            hub_stats=stats,
            residential_s=self.residential_s,
            residential_by_district=dict(self.residential_by_district),
            overflight=dict(self.overflight),
            drones=self.drones,
        )
