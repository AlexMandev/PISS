"""Real-time twin: the baseline network flies continuously on the wall clock and reports to SensorThings."""
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import psycopg
import simpy
from psycopg.rows import dict_row

from ..common import db
from ..common.config import DEMAND_LEVELS, DRONE, TIMEZONE, settings
from ..common.frost import CATEGORY, MEASUREMENT, OBSERVATION, Frost, iso
from ..common.geo import to_wgs84
from ..ingest.weather import ensure_weather_thing
from .demand import sample_orders
from .model import DayModel, Drone, FlightRecord, Listener, Network, Outcome
from .routing import position_along
from .runner import network_from_rows, scenario_network_rows
from .world import get_world, missing_data

log = logging.getLogger(__name__)

TZ = ZoneInfo(TIMEZONE)
LIVE_SCENARIO_ID = 1
TICK_S = 1.0
POSITION_EVERY_S = 5.0
CHARGING_EVERY_S = 30.0
CONDITIONS_EVERY_S = 30.0
NEAR_NOW_S = 15 * 60
PROBE_STEP_S = 300.0
TRIM_EVERY_S = 3600.0
SENSOR_NAME = "DroneDash симулатор"
DRONE_STREAMS = {
    "position": ("Местоположение", "Местоположение на дрона (GeoJSON Point)", OBSERVATION,
                 {"name": "GeoJSON", "symbol": "", "definition": "https://geojson.org/"}),
    "battery": ("Заряд на батерията", "Оставащ заряд на батерията", MEASUREMENT,
                {"name": "percent", "symbol": "%", "definition": "http://qudt.org/vocab/unit/PERCENT"}),
    "state": ("Състояние на дрона", "at_hub | flying | charging", CATEGORY,
              {"name": "none", "symbol": "", "definition": "http://www.qudt.org/qudt/owl/1.0.0/unit/Instances.html#Unitless"}),
}


class DataNotReady(RuntimeError):
    pass


@dataclass
class Conditions:
    """Latest weather from SensorThings plus the operator's live limits and suspension."""
    gusts: float | None = None
    precipitation: float | None = None
    observed_at: datetime | None = None
    forecast: list[tuple[datetime, float, float]] = field(default_factory=list)
    wind_limit: float = 10.0
    rain_limit: float = 2.0
    suspended_until: datetime | None = None
    suspension_reason: str | None = None

    def suspended(self, at: datetime) -> bool:
        return self.suspended_until is not None and at < self.suspended_until

    def _values(self, at: datetime, now: datetime) -> tuple[float | None, float | None]:
        if at - now < timedelta(seconds=NEAR_NOW_S) or not self.forecast:
            return self.gusts, self.precipitation
        for start, gusts, rain in self.forecast:
            if start <= at < start + timedelta(hours=1):
                return gusts, rain
        return self.gusts, self.precipitation

    def flyable_at(self, at: datetime, now: datetime) -> bool:
        if self.suspended(at):
            return False
        gusts, rain = self._values(at, now)
        return (gusts is None or gusts <= self.wind_limit) and (rain is None or rain <= self.rain_limit)


class LiveWeather:
    """The Weather interface DayModel expects, backed by the live conditions."""

    def __init__(self, twin: "LiveTwin"):
        self.twin = twin

    def flyable(self, t: float) -> bool:
        return self.twin.conditions.flyable_at(self.twin.wall(t), self.twin.wall(self.twin.env.now))

    def next_flyable(self, t: float, horizon: float) -> float | None:
        now = self.twin.wall(self.twin.env.now)
        probe = t
        while probe <= t + horizon:
            if self.twin.conditions.flyable_at(self.twin.wall(probe), now):
                return probe
            probe += PROBE_STEP_S
        return None


@dataclass
class DroneTelemetry:
    thing_id: int
    streams: dict[str, int]
    flight: FlightRecord | None = None
    trip_flown_m: float = 0.0
    charging_since: float | None = None
    charging_from_m: float = DRONE.range_m
    last_charging_post: float = 0.0


class LiveTwin:
    def __init__(self):
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.frost = Frost()
        self.conditions = Conditions()
        self.started_at: datetime | None = None
        self.env: simpy.Environment | None = None
        self.model: DayModel | None = None
        self.network: Network | None = None
        self.telemetry: dict[str, DroneTelemetry] = {}
        self.order_rows: dict[int, int] = {}
        self.pending: dict[int, list] = {}
        self.weather_streams: dict[str, int] = {}
        self.rng = np.random.default_rng()
        self.error: str | None = None
        self._refresh = threading.Event()
        self._conn: psycopg.Connection | None = None

    # ----- lifecycle -----
    def start(self) -> None:
        self.thread = threading.Thread(target=self._run, name="live-twin", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)

    def refresh_now(self) -> None:
        self._refresh.set()

    def wall(self, t: float) -> datetime:
        return self.started_at + timedelta(seconds=t)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self._setup()
                self._loop()
            except DataNotReady as exc:
                self.error = str(exc)
                log.info("%s; live twin retries in 30 s", exc)
                self.stop_event.wait(30)
            except Exception as exc:  # noqa: BLE001 - keep the twin alive while data or services come up
                self.error = str(exc)
                log.exception("Live twin stopped, restarting in 30 s")
                self._close_db()
                self.stop_event.wait(30)

    def _setup(self) -> None:
        self.frost.wait_ready()
        missing = missing_data()
        if missing:
            raise DataNotReady("Данните още се зареждат: " + ", ".join(missing))
        world = get_world()
        hubs, lockers = scenario_network_rows(LIVE_SCENARIO_ID)
        if not hubs:
            raise RuntimeError("Базовата мрежа още не е създадена")
        self.network = network_from_rows(world, hubs, lockers)
        self.started_at = datetime.now(timezone.utc)
        self.env = simpy.Environment()
        self.model = DayModel(
            self.network,
            LiveWeather(self),
            env=self.env,
            listener=Listener(self._order_changed, self._drone_changed, self._flight_started),
        )
        self.weather_streams = ensure_weather_thing(self.frost).ids
        self._ensure_drone_things()
        self._read_conditions()
        self._db().execute(
            "UPDATE orders SET state = 'rejected', reason = 'interrupted' WHERE state IN ('waiting', 'in_delivery')"
        )
        for drone in self.model.drones:
            self._post_state(drone, at_hub=True)
        self._flush()
        self.error = None
        log.info("Live twin running with %d drones", len(self.model.drones))

    def _loop(self) -> None:
        last_position = last_conditions = last_trim = 0.0
        while not self.stop_event.is_set():
            now = (datetime.now(timezone.utc) - self.started_at).total_seconds()
            if now > self.env.now:
                self._spawn_orders(now - self.env.now)
                self.env.run(until=now)
            if now - last_conditions >= CONDITIONS_EVERY_S or self._refresh.is_set():
                self._refresh.clear()
                self._read_conditions()
                last_conditions = now
            if now - last_position >= POSITION_EVERY_S:
                self._post_positions()
                last_position = now
            if now - last_trim >= TRIM_EVERY_S:
                self._trim()
                last_trim = now
            self._flush()
            self.stop_event.wait(TICK_S)

    # ----- inputs -----
    def _read_conditions(self) -> None:
        state = db.fetch_one("SELECT wind_limit_ms, rain_limit_mmh, suspended_until, suspension_reason FROM live_state WHERE id = 1")
        if state:
            self.conditions.wind_limit = state["wind_limit_ms"]
            self.conditions.rain_limit = state["rain_limit_mmh"]
            self.conditions.suspended_until = state["suspended_until"]
            self.conditions.suspension_reason = state["suspension_reason"]
        for key, attr in (("wind_gusts", "gusts"), ("precipitation", "precipitation")):
            latest = self.frost.latest(self.weather_streams[key])
            if latest:
                setattr(self.conditions, attr, float(latest[0]["result"]))
                self.conditions.observed_at = datetime.fromisoformat(latest[0]["phenomenonTime"].replace("Z", "+00:00"))
        forecast = self.frost.latest(self.weather_streams["forecast"])
        if forecast:
            f = forecast[0]["result"]
            self.conditions.forecast = [
                (datetime.fromisoformat(t.replace("Z", "+00:00")), g or 0.0, p or 0.0)
                for t, g, p in zip(f["time"], f["wind_gusts_ms"], f["precipitation_mm"])
            ]

    def _spawn_orders(self, dt: float) -> None:
        level = DEMAND_LEVELS["normal"]
        hour = datetime.now(TZ).hour
        rate_per_s = level.orders_per_day * level.hourly_profile[hour] / sum(level.hourly_profile) / 3600
        count = self.rng.poisson(rate_per_s * dt)
        if not count:
            return
        for order in sample_orders(self.model.world, self.rng, np.full(count, self.env.now)):
            locker = self.network.locker_for(order.customer)
            if locker is None:
                continue
            order.id = self._insert_order(order, locker.id)
            self.model.submit(order)

    # ----- persistence -----
    def _db(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(settings.database_url, autocommit=True, row_factory=dict_row)
        return self._conn

    def _close_db(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _insert_order(self, order, locker_id: int) -> int:
        px, py = to_wgs84(*order.pickup)
        cx, cy = to_wgs84(*order.customer)
        row = self._db().execute(
            """
            INSERT INTO orders (created_at, state, pickup_kind, pickup_name, pickup_geom, customer_geom, locker_id)
            VALUES (%s, 'waiting', %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)
            RETURNING id
            """,
            (self.wall(order.t), order.kind, order.pickup_name, px, py, cx, cy, locker_id),
        ).fetchone()
        return row["id"]

    def _order_changed(self, outcome: Outcome) -> None:
        delivered_at = self.wall(outcome.delivered_t) if outcome.delivered_t is not None else None
        self._db().execute(
            """
            UPDATE orders SET state = %s, reason = %s, locker_id = %s, hub_id = %s, drone_code = %s,
                delivered_at = %s, drone_min = %s
            WHERE id = %s
            """,
            (
                outcome.status,
                outcome.reason,
                outcome.locker.id if outcome.locker else None,
                outcome.hub.id if outcome.hub else None,
                outcome.drone,
                delivered_at,
                outcome.drone_min,
                outcome.order.id,
            ),
        )

    # ----- telemetry -----
    def _ensure_drone_things(self) -> None:
        sensor = self.frost.ensure_sensor(SENSOR_NAME, "Симулирани дронове на DroneDash (SimPy, реално време)")
        props = {key: self.frost.ensure_property(label, f"https://dronedash.local/def/{key}", desc)
                 for key, (label, desc, _, _) in DRONE_STREAMS.items()}
        for drone in self.model.drones:
            lon, lat = to_wgs84(*drone.hub.xy)
            thing = self.frost.ensure_thing(
                f"Дрон {drone.code}",
                f"Симулиран дрон за доставки, базиран в {drone.hub.name}",
                {"type": "drone", "code": drone.code, "hub_code": drone.hub.code},
                (float(lon), float(lat)),
            )
            streams = self.frost.datastreams(thing)
            for key, (_label, desc, obs_type, unit) in DRONE_STREAMS.items():
                if key not in streams:
                    streams[key] = self.frost.ensure_datastream(thing, key, f"{desc} – {drone.code}", unit, obs_type, sensor, props[key])
            self.telemetry[drone.code] = DroneTelemetry(thing, streams)
            db.execute("UPDATE drones SET frost_thing_id = %s WHERE code = %s", (thing, drone.code))

    def _queue(self, stream: int, value) -> None:
        self.pending.setdefault(stream, []).append((iso(datetime.now(timezone.utc)), value))

    def _flush(self) -> None:
        if not self.pending:
            return
        pending, self.pending = self.pending, {}
        try:
            self.frost.post_many(pending)
        except Exception:  # noqa: BLE001 - telemetry gaps are acceptable; the simulation must keep running
            log.exception("Posting telemetry to SensorThings failed")

    def _point(self, xy) -> dict:
        lon, lat = to_wgs84(*xy)
        return {"type": "Point", "coordinates": [round(float(lon), 6), round(float(lat), 6)]}

    def _battery_pct(self, drone: Drone) -> float:
        tel = self.telemetry[drone.code]
        if drone.state == "charging" and tel.charging_since is not None:
            gained = (self.env.now - tel.charging_since) / DRONE.full_charge_s * DRONE.range_m
            charge = min(DRONE.range_m, tel.charging_from_m + gained)
        elif drone.state == "flying" and tel.flight is not None:
            charge = drone.charge_m - tel.trip_flown_m - self._progress_m(tel.flight)
        else:
            charge = drone.charge_m
        return round(max(0.0, 100 * charge / DRONE.range_m), 1)

    def _progress_m(self, flight: FlightRecord) -> float:
        airborne = self.env.now - flight.start - DRONE.takeoff_s
        return float(np.clip(airborne * DRONE.speed_ms, 0.0, flight.route.length_m))

    def _post_state(self, drone: Drone, at_hub: bool = False) -> None:
        tel = self.telemetry[drone.code]
        self._queue(tel.streams["state"], drone.state)
        self._queue(tel.streams["battery"], self._battery_pct(drone))
        if at_hub:
            self._queue(tel.streams["position"], self._point(drone.hub.xy))

    def _drone_changed(self, drone: Drone) -> None:
        tel = self.telemetry[drone.code]
        if drone.state == "charging":
            tel.charging_since, tel.charging_from_m = self.env.now, drone.charge_m
        else:
            tel.charging_since = None
        if drone.state != "flying":
            tel.flight, tel.trip_flown_m = None, 0.0
        self._post_state(drone, at_hub=drone.state != "flying")

    def _flight_started(self, drone: Drone, flight: FlightRecord) -> None:
        tel = self.telemetry[drone.code]
        if tel.flight is not None and flight.leg != "to_pickup":
            tel.trip_flown_m += tel.flight.route.length_m
        tel.flight = flight

    def _post_positions(self) -> None:
        for drone in self.model.drones:
            tel = self.telemetry[drone.code]
            if drone.state == "flying" and tel.flight is not None:
                xy = position_along(tel.flight.route.points, self._progress_m(tel.flight))
                self._queue(tel.streams["position"], self._point(xy))
                self._queue(tel.streams["battery"], self._battery_pct(drone))
            elif drone.state == "charging" and self.env.now - tel.last_charging_post >= CHARGING_EVERY_S:
                tel.last_charging_post = self.env.now
                self._queue(tel.streams["battery"], self._battery_pct(drone))

    def _trim(self) -> None:
        self.model.outcomes = [o for o in self.model.outcomes if o.status in ("waiting", "in_delivery")]
        self.model.flights = [f for f in self.model.flights if f.end >= self.env.now]
        self.model.overflight.clear()
        self.model.hub_waits.clear()
        self.model.residential_by_district.clear()

    # ----- status -----
    def status(self) -> dict:
        drones = {"at_hub": 0, "flying": 0, "charging": 0}
        for drone in self.model.drones if self.model else []:
            drones[drone.state] = drones.get(drone.state, 0) + 1
        c = self.conditions
        now = datetime.now(timezone.utc)
        return {
            "running": self.model is not None and self.error is None,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "drones": drones,
            "conditions": {
                "wind_gusts_ms": c.gusts,
                "precipitation_mm": c.precipitation,
                "observed_at": c.observed_at.isoformat() if c.observed_at else None,
                "wind_limit_ms": c.wind_limit,
                "rain_limit_mmh": c.rain_limit,
                "flyable_now": c.flyable_at(now, now),
                "suspended": c.suspended(now),
                "suspension_reason": c.suspension_reason if c.suspended(now) else None,
            },
        }


_twin: LiveTwin | None = None


def start_live() -> LiveTwin:
    global _twin
    if _twin is None:
        _twin = LiveTwin()
        _twin.start()
    return _twin


def live_twin() -> LiveTwin | None:
    return _twin
