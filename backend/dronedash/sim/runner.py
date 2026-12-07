import logging
import time
from dataclasses import asdict, dataclass
from datetime import date

import numpy as np
from shapely.geometry import box

from ..common import db
from ..common.config import BASELINE, OVERFLIGHT_CELL_M, TYPICAL_WEATHER
from ..common.geo import geom_to_wgs84, to_metric, to_wgs84
from .car import car_trips, courier_minutes
from .demand import generate_orders
from .kpi import Coverage, compute_kpis, coverage
from .model import DayModel, DayResult, HubSpec, LockerSpec, Network, Weather
from .world import World, get_world

log = logging.getLogger(__name__)
FLIGHT_SAMPLE = 300
MODEL_VERSION = "4"


def result_version(world: World) -> str:
    return f"{world.version}:{MODEL_VERSION}"


@dataclass
class Params:
    drones_per_hub: int | None = None
    wind_limit_ms: float = BASELINE.wind_limit_ms
    rain_limit_mmh: float = BASELINE.rain_limit_mmh
    demand_level: str = BASELINE.demand_level
    historical_date: str | None = None
    seed: int = BASELINE.seed

    @classmethod
    def from_dict(cls, data: dict | None) -> "Params":
        known = {k: v for k, v in (data or {}).items() if k in cls.__dataclass_fields__}
        return cls(**known)


def network_from_rows(world: World, hubs: list[dict], lockers: list[dict], drones_per_hub: int | None = None) -> Network:
    hub_specs = []
    for h in hubs:
        x, y = to_metric(h["lon"], h["lat"])
        drones = drones_per_hub if drones_per_hub is not None else h["drones"]
        hub_specs.append(HubSpec(h.get("id") or 0, h["code"], h["name"], (float(x), float(y)), int(drones)))
    locker_specs = []
    for l in lockers:
        x, y = to_metric(l["lon"], l["lat"])
        locker_specs.append(LockerSpec(l.get("id") or 0, l["code"], l["name"], (float(x), float(y))))
    return Network(world, hub_specs, locker_specs)


def scenario_network_rows(scenario_id: int) -> tuple[list[dict], list[dict]]:
    hubs = db.fetch_all(
        "SELECT id, code, name, drones, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM hubs WHERE scenario_id = %s ORDER BY code",
        (scenario_id,),
    )
    lockers = db.fetch_all(
        "SELECT id, code, name, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM lockers WHERE scenario_id = %s ORDER BY code",
        (scenario_id,),
    )
    return hubs, lockers


def day_weather(world: World, params: Params) -> tuple[Weather, str]:
    if params.historical_date:
        day = date.fromisoformat(params.historical_date)
        history = world.history
        hours = history.day(day) if history else None
        if hours is None:
            raise ValueError(f"Няма исторически метеорологични данни за {params.historical_date}")
        return Weather(hours["wind_gusts_ms"], hours["precipitation_mm"], params.wind_limit_ms, params.rain_limit_mmh), params.historical_date
    gusts = [TYPICAL_WEATHER["wind_gusts_ms"]] * 24
    rain = [TYPICAL_WEATHER["precipitation_mm"]] * 24
    return Weather(gusts, rain, params.wind_limit_ms, params.rain_limit_mmh), "typical"


@dataclass
class Simulation:
    params: Params
    network: Network
    result: DayResult
    weather: Weather
    weather_source: str
    car_min: np.ndarray
    car_m: np.ndarray
    cover: Coverage
    kpis: dict
    runtime_s: float


def simulate(world: World, network: Network, params: Params) -> Simulation:
    started = time.perf_counter()
    orders = generate_orders(world, params.demand_level, params.seed)
    car_s, car_m = car_trips(world, orders)
    car_min = np.array([courier_minutes(s, o.hour) if np.isfinite(s) else np.nan for s, o in zip(car_s, orders)])
    weather, source = day_weather(world, params)
    model = DayModel(network, weather)
    model.schedule(orders)
    result = model.run()
    hub_wait = {code: stats["avg_wait_min"] for code, stats in result.hub_stats.items()}
    cover = coverage(world, network, hub_wait)
    kpis = compute_kpis(world, result, car_s, car_m, car_min, cover, world.history, asdict(params))
    return Simulation(params, network, result, weather, source, car_min, car_m, cover, kpis, time.perf_counter() - started)


def hub_rows(sim: Simulation) -> list[dict]:
    return [
        {
            "hub_id": h.id,
            "code": h.code,
            "name": h.name,
            "drones": h.drones,
            "orders": sim.result.hub_stats[h.code]["orders"],
            "avg_wait_min": round(sim.result.hub_stats[h.code]["avg_wait_min"], 1),
            "utilization_pct": round(sim.result.hub_stats[h.code]["utilization_pct"], 1),
        }
        for h in sim.network.hubs
    ]


def hourly_rows(sim: Simulation) -> list[dict]:
    rows = []
    for hour in range(24):
        idx = [k for k, o in enumerate(sim.result.outcomes) if o.order.hour == hour]
        delivered = [k for k in idx if sim.result.outcomes[k].status == "delivered"]
        rejected = [k for k in idx if sim.result.outcomes[k].status == "rejected" and sim.result.outcomes[k].reason != "outside_area"]
        rows.append(
            {
                "hour": hour,
                "orders": len(idx),
                "delivered": len(delivered),
                "rejected": len(rejected),
                "avg_drone_min": round(float(np.mean([sim.result.outcomes[k].drone_min for k in delivered])), 1) if delivered else None,
                "avg_car_min": round(float(np.nanmean(sim.car_min[delivered])), 1) if delivered else None,
                "wind_gusts_ms": round(sim.weather.gusts[hour], 1),
                "precipitation_mm": round(sim.weather.precipitation[hour], 1),
                "flyable": sim.weather.flyable_hours[hour],
            }
        )
    return rows


def _lonlat(points) -> list[list[float]]:
    xs, ys = to_wgs84([p[0] for p in points], [p[1] for p in points])
    return [[round(x, 6), round(y, 6)] for x, y in zip(xs, ys)]


def flight_sample(sim: Simulation) -> list[dict]:
    flights = sim.result.flights
    rerouted = [f for f in flights if f.route.rerouted]
    straight = [f for f in flights if not f.route.rerouted]
    chosen = rerouted[: FLIGHT_SAMPLE // 2]
    room = FLIGHT_SAMPLE - len(chosen)
    if straight and room > 0:
        step = max(1, len(straight) // room)
        chosen += straight[::step][:room]
    return [
        {"order_id": f.order_id, "hub_code": f.hub_code, "leg": f.leg, "rerouted": f.route.rerouted, "coords": _lonlat(f.route.points)}
        for f in chosen
    ]


def coverage_cells(world: World, cover: Coverage) -> list[list]:
    cells = []
    for k in range(len(world.cells_xy)):
        minutes = cover.cell_minutes[k]
        cells.append(
            [
                round(float(world.cells_lonlat[k, 0]), 6),
                round(float(world.cells_lonlat[k, 1]), 6),
                round(float(world.cells_pop[k]), 1),
                None if np.isnan(minutes) else round(float(minutes), 1),
                cover.cell_locker[k],
                int(world.cells_district[k]),
            ]
        )
    return cells


def overflight_cells(world: World, result: DayResult) -> dict:
    x0, y0 = world.bounds[0], world.bounds[1]
    cells = []
    for (i, j), seconds in result.overflight.items():
        cell = box(x0 + i * OVERFLIGHT_CELL_M, y0 + j * OVERFLIGHT_CELL_M, x0 + (i + 1) * OVERFLIGHT_CELL_M, y0 + (j + 1) * OVERFLIGHT_CELL_M)
        ring = [[round(x, 6), round(y, 6)] for x, y in geom_to_wgs84(cell).exterior.coords]
        cells.append({"ring": ring, "minutes": round(seconds / 60, 2)})
    by_district = {str(k): round(v / 60, 1) for k, v in result.residential_by_district.items()}
    return {"cells": cells, "residential_by_district": by_district}


def run_scenario(scenario_id: int) -> dict:
    scenario = db.fetch_one("SELECT id, params FROM scenarios WHERE id = %s", (scenario_id,))
    if scenario is None:
        raise LookupError(f"Няма сценарий {scenario_id}")
    db.execute("UPDATE scenarios SET status = 'running', error = NULL, updated_at = now() WHERE id = %s", (scenario_id,))
    try:
        world = get_world()
        params = Params.from_dict(scenario["params"])
        hubs, lockers = scenario_network_rows(scenario_id)
        network = network_from_rows(world, hubs, lockers, params.drones_per_hub)
        sim = simulate(world, network, params)
        details = {
            "simulated_date": params.historical_date,
            "version": result_version(world),
            "weather_source": sim.weather_source,
            "hubs": hub_rows(sim),
            "hourly": hourly_rows(sim),
            "locker_minutes": {k: (None if v is None else round(v, 1)) for k, v in sim.cover.locker_minutes.items()},
        }
        db.execute(
            """
            INSERT INTO scenario_results (scenario_id, kpis, details, coverage, flights, overflight, runtime_s)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (scenario_id) DO UPDATE SET kpis = EXCLUDED.kpis, details = EXCLUDED.details,
                coverage = EXCLUDED.coverage, flights = EXCLUDED.flights, overflight = EXCLUDED.overflight,
                runtime_s = EXCLUDED.runtime_s, created_at = now()
            """,
            (
                scenario_id,
                db.Jsonb(sim.kpis),
                db.Jsonb(details),
                db.Jsonb({"cells": coverage_cells(world, sim.cover)}),
                db.Jsonb(flight_sample(sim)),
                db.Jsonb(overflight_cells(world, sim.result)),
                sim.runtime_s,
            ),
        )
        db.execute("UPDATE scenarios SET status = 'done', updated_at = now() WHERE id = %s", (scenario_id,))
        log.info("Scenario %s done in %.1f s: %s", scenario_id, sim.runtime_s, sim.kpis)
        return sim.kpis
    except Exception as exc:
        log.exception("Scenario %s failed", scenario_id)
        db.execute(
            "UPDATE scenarios SET status = 'failed', error = %s, updated_at = now() WHERE id = %s",
            (str(exc)[:500], scenario_id),
        )
        raise


def evaluate(params: dict, hubs: list[dict], lockers: list[dict]) -> dict:
    """Runs a temporary variant without storing it (used to test recommendations before proposing them)."""
    world = get_world()
    p = Params.from_dict(params)
    sim = simulate(world, network_from_rows(world, hubs, lockers, p.drones_per_hub), p)
    return {"kpis": sim.kpis, "hubs": hub_rows(sim), "runtime_s": round(sim.runtime_s, 2)}
