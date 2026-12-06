import math
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from ..common.config import CAR, COVERAGE_MINUTES, DEMAND_LEVELS, DRONE, LOCKER_RADIUS_M
from .model import DayResult, LockerSpec, Network, leg_seconds
from .world import History, World

WIND_LIMIT_CANDIDATES = np.arange(6.0, 20.01, 0.5)
K4_TARGET_PCT = 10.0


@dataclass
class Coverage:
    cell_minutes: np.ndarray
    cell_locker: np.ndarray
    locker_minutes: dict[str, float | None]
    covered: np.ndarray

    def covered_pop(self, world: World) -> float:
        return float(world.cells_pop[self.covered].sum())


class PickupIndex:
    def __init__(self, world: World):
        xy = np.vstack([world.pickups["pharmacy"].xy, world.pickups["restaurant"].xy])
        self.xy = xy
        self.tree = cKDTree(xy)

    def nearest_allowed(self, world: World, point) -> tuple[float, float] | None:
        _, idx = self.tree.query(point, k=min(8, len(self.xy)))
        for i in np.atleast_1d(idx):
            candidate = (float(self.xy[i, 0]), float(self.xy[i, 1]))
            if not world.router.in_no_fly(candidate):
                return candidate
        return None


def locker_minutes(world: World, network: Network, locker: LockerSpec, hub_wait_min: dict[str, float],
                   pickups: PickupIndex) -> float | None:
    """Typical order→locker time: wait for a drone, fly hub→nearest pickup, load, fly to the locker, drop."""
    pickup = pickups.nearest_allowed(world, locker.xy)
    if pickup is None:
        return None
    plan, _ = network.plan(pickup, locker)
    if plan is None:
        return None
    to_pickup, to_locker, _ = plan.legs
    seconds = leg_seconds(to_pickup) + DRONE.pickup_handling_s + leg_seconds(to_locker) + DRONE.drop_s
    return hub_wait_min.get(plan.hub.code, 0.0) + seconds / 60


def coverage(world: World, network: Network, hub_wait_min: dict[str, float], pickups: PickupIndex | None = None) -> Coverage:
    pickups = pickups or PickupIndex(world)
    minutes = {l.code: locker_minutes(world, network, l, hub_wait_min, pickups) for l in network.lockers}
    n = len(world.cells_xy)
    cell_minutes = np.full(n, np.nan)
    cell_locker = np.full(n, None, dtype=object)
    if network.lockers:
        tree = cKDTree(np.array([l.xy for l in network.lockers]))
        # distance_upper_bound is exclusive; nextafter makes the radius inclusive like Network.locker_for.
        dist, idx = tree.query(world.cells_xy, distance_upper_bound=np.nextafter(LOCKER_RADIUS_M, np.inf))
        near = np.isfinite(dist)
        for k in np.flatnonzero(near):
            locker = network.lockers[idx[k]]
            cell_locker[k] = locker.code
            value = minutes[locker.code]
            cell_minutes[k] = np.nan if value is None else value
    covered = np.nan_to_num(cell_minutes, nan=math.inf) <= COVERAGE_MINUTES
    return Coverage(cell_minutes, cell_locker, minutes, covered)


def weather_share(history: History, wind_limit: float, rain_limit: float, level: str) -> float:
    profile = np.array(DEMAND_LEVELS[level].hourly_profile)
    weights = profile[history.local_hours()]
    over = (history.gusts > wind_limit) | (history.precipitation > rain_limit)
    return float(100 * (weights * over).sum() / weights.sum())


def recommended_wind_limit(history: History, rain_limit: float, level: str) -> float | None:
    """Lowest (most cautious) wind limit that still keeps cancelled flights under the К4 target."""
    for limit in WIND_LIMIT_CANDIDATES:
        if weather_share(history, float(limit), rain_limit, level) < K4_TARGET_PCT:
            return float(limit)
    return None


def compute_kpis(world: World, result: DayResult, car_s: np.ndarray, car_m: np.ndarray, car_min: np.ndarray,
                 cover: Coverage, history: History | None, params: dict) -> dict:
    outcomes = result.outcomes
    in_area = [k for k, o in enumerate(outcomes) if o.reason != "outside_area"]
    delivered = [k for k in in_area if outcomes[k].status == "delivered"]
    rejected = {r: sum(1 for k in in_area if outcomes[k].reason == r) for r in ("range", "weather", "geozone")}

    drone_avg = float(np.mean([outcomes[k].drone_min for k in delivered])) if delivered else None
    car_avg = float(np.nanmean(car_min[delivered])) if delivered else None
    k1 = {
        "drone_min": _round(drone_avg),
        "car_min": _round(car_avg),
        "improvement_pct": _round((car_avg - drone_avg) / car_avg * 100) if drone_avg and car_avg else None,
    }

    total_pop = float(world.cells_pop.sum())
    covered_pop = cover.covered_pop(world)
    k2 = {
        "covered_pct": _round(100 * covered_pop / total_pop if total_pop else 0.0),
        "covered_pop": int(round(covered_pop)),
        "total_pop": int(round(total_pop)),
    }

    k3 = {
        "delivered_pct": _round(100 * len(delivered) / len(in_area)) if in_area else None,
        "delivered": len(delivered),
        "orders_in_area": len(in_area),
        "rejected": rejected,
        "outside_area": len(outcomes) - len(in_area),
    }

    k4 = {
        "cancelled_pct_2025": None,
        "cancelled_flights_day": rejected["weather"],
        "recommended_wind_limit_ms": None,
    }
    if history is not None:
        k4["cancelled_pct_2025"] = _round(weather_share(history, params["wind_limit_ms"], params["rain_limit_mmh"], params["demand_level"]))
        k4["recommended_wind_limit_ms"] = recommended_wind_limit(history, params["rain_limit_mmh"], params["demand_level"])

    residential_min = result.residential_s / 60
    k5 = {
        "residential_min_per_delivery": _round(residential_min / len(delivered), 2) if delivered else None,
        "residential_min_total": _round(residential_min),
    }

    km_in_area = float(np.nansum(car_m[in_area])) / 1000 if in_area else 0.0
    km_saved = float(np.nansum(car_m[delivered])) / 1000 if delivered else 0.0
    k6 = {
        "car_km_saved": _round(km_saved),
        "car_km_saved_pct": _round(100 * km_saved / km_in_area) if km_in_area else None,
        "co2_kg_saved": _round(km_saved * CAR.co2_g_per_km / 1000),
    }
    return {"k1": k1, "k2": k2, "k3": k3, "k4": k4, "k5": k5, "k6": k6}


def _round(value: float | None, digits: int = 1) -> float | None:
    return None if value is None or not math.isfinite(value) else round(float(value), digits)
