import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

from apscheduler.schedulers.blocking import BlockingScheduler

from ..common import db
from ..common.frost import Frost
from ..common.logs import setup_logging
from ..network.seed import ensure_baseline
from . import geozones, osm, population, roads, snapshot, weather
from .sources import is_fresh, register_sources

log = logging.getLogger("dronedash.ingest")

OSM_REFRESH_AFTER = timedelta(days=30)


@dataclass
class Step:
    name: str
    run: Callable[[], None]
    missing: Callable[[], bool]
    requires: tuple[str, ...] = ()


def _empty(*tables: str) -> Callable[[], bool]:
    return lambda: any(
        db.fetch_one(f"SELECT EXISTS (SELECT 1 FROM {table}) AS present")["present"] is False for table in tables
    )


def _geozones_need_reload() -> bool:
    row = db.fetch_one(
        """
        SELECT NOT EXISTS (SELECT 1 FROM geozones)
            OR EXISTS (
                SELECT 1 FROM geozones g, boundary b
                WHERE b.id = 1 AND NOT ST_Intersects(g.geom, ST_Buffer(b.geom::geography, 3000)::geometry)
            ) AS needed
        """
    )
    return row["needed"]


def _weather_stale() -> bool:
    return not is_fresh("open_meteo", timedelta(minutes=15))


def _history_missing() -> bool:
    row = db.fetch_one("SELECT status FROM data_sources WHERE key = 'open_meteo_archive'")
    return row is None or row["status"] != "ok"


BOOTSTRAP = [
    Step("Текущи метеорологични условия (Open-Meteo)", weather.refresh_current, _weather_stale),
    Step(
        "OpenStreetMap от моментната снимка в хранилището",
        snapshot.load,
        lambda: snapshot.available() and _empty(*snapshot.TABLE_NAMES)(),
    ),
    Step("Граници на София и районите (OSM)", osm.load_boundaries, _empty("districts")),
    Step("Геозони (WFS ГД ГВА)", geozones.load_geozones, _geozones_need_reload),
    Step("Аптеки и ресторанти (OSM)", osm.load_pois, _empty("pharmacies", "restaurants")),
    Step("Сгради (OSM)", osm.load_buildings, _empty("buildings")),
    Step("Население (Евростат)", population.load_population, _empty("demand_cells"), requires=("boundary", "buildings")),
    Step("Пътна мрежа (OSMnx)", roads.load_roads, _empty("road_edges"), requires=("boundary",)),
    Step("Исторически данни 2025 (Open-Meteo)", weather.load_history, _history_missing),
    Step("Базов сценарий", ensure_baseline, lambda: True),
]


def bootstrap() -> list[str]:
    failed = []
    for step in BOOTSTRAP:
        if not step.missing():
            continue
        if step.requires and _empty(*step.requires)():
            # Running without its inputs would store degraded data that later retries never replace.
            log.warning("Bootstrap: %s postponed until %s are loaded", step.name, ", ".join(step.requires))
            failed.append(step.name)
            continue
        log.info("Bootstrap: %s", step.name)
        try:
            step.run()
        except Exception:  # noqa: BLE001 - one source failing must not stop the others (НФИ5)
            log.exception("Bootstrap step failed: %s", step.name)
            failed.append(step.name)
    return failed


def refresh_osm() -> None:
    osm.load_boundaries()
    osm.load_pois()
    osm.load_buildings()
    population.build_demand_cells()


def refresh_if_due(key: str, refresh: Callable[[], None]) -> None:
    if not is_fresh(key, OSM_REFRESH_AFTER):
        refresh()


def main() -> None:
    setup_logging()
    db.wait_for_db()
    db.ensure_schema()
    register_sources()
    frost = Frost()
    frost.wait_ready()
    frost.close()

    failed = bootstrap()
    if failed:
        log.warning("Bootstrap incomplete, will retry: %s", ", ".join(failed))

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(weather.refresh_current, "interval", minutes=15, id="weather", max_instances=1, coalesce=True)
    scheduler.add_job(geozones.load_geozones, "interval", hours=24, id="geozones", max_instances=1, coalesce=True)
    for key, refresh in (("osm", refresh_osm), ("osm_roads", roads.load_roads)):
        scheduler.add_job(
            refresh_if_due, "interval", args=(key, refresh), days=1, id=key, max_instances=1, coalesce=True,
            next_run_time=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
    scheduler.add_job(bootstrap, "interval", minutes=10, id="bootstrap-retry", max_instances=1, coalesce=True)
    log.info("Ingestion scheduler started")
    while True:
        try:
            scheduler.start()
        except Exception:  # noqa: BLE001
            log.exception("Scheduler crashed; restarting in 30 s")
            time.sleep(30)


if __name__ == "__main__":
    main()
