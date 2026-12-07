"""Internal simulator API, called only by the scenario service."""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ..common import db
from ..common.config import settings
from ..common.logs import setup_logging
from ..network.seed import ensure_examples
from . import runner
from .live import live_twin, start_live
from .world import get_world, wait_for_data

setup_logging()
log = logging.getLogger(__name__)

executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="scenario")
running: set[int] = set()
running_lock = threading.Lock()


def _warm_up() -> None:
    wait_for_data()
    db.execute("UPDATE scenarios SET status = 'failed', error = 'Симулаторът беше рестартиран по време на изпълнението' WHERE status = 'running'")
    try:
        world = get_world()
        world.roads  # noqa: B018 - loads the road graph before the first scenario run
        world.history  # noqa: B018
    except Exception:  # noqa: BLE001 - keeps the service up; runs report their own errors
        log.exception("Warm-up failed")
        return
    outdated = db.fetch_all(
        """
        SELECT s.id FROM scenarios s LEFT JOIN scenario_results r ON r.scenario_id = s.id
        WHERE s.id = 1 AND (s.status <> 'done' OR r.scenario_id IS NULL)
           OR r.scenario_id IS NOT NULL AND r.details->>'version' IS DISTINCT FROM %s
        ORDER BY s.id
        """,
        (runner.result_version(world),),
    )
    to_run = [r["id"] for r in outdated] + ensure_examples()
    if to_run:
        log.info("Running scenarios without results for the current data and model: %s", to_run)
    for scenario_id in to_run:
        start_run(scenario_id)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.wait_for_db()
    db.ensure_schema()
    threading.Thread(target=_warm_up, daemon=True).start()
    if settings.live_enabled:
        start_live()
    yield
    twin = live_twin()
    if twin:
        twin.stop()


app = FastAPI(title="DroneDash simulator", lifespan=lifespan)


class EvaluateIn(BaseModel):
    params: dict = {}
    hubs: list[dict]
    lockers: list[dict]


@app.get("/health")
def health() -> dict:
    twin = live_twin()
    return {"status": "ok", "live": twin.status()["running"] if twin else False, "running_scenarios": sorted(running)}


def _run(scenario_id: int) -> None:
    try:
        runner.run_scenario(scenario_id)
    except Exception:  # noqa: BLE001 - run_scenario already stored the error on the scenario
        pass
    finally:
        with running_lock:
            running.discard(scenario_id)


@app.post("/runs/{scenario_id}", status_code=202)
def start_run(scenario_id: int) -> dict:
    with running_lock:
        if scenario_id in running:
            return {"scenario_id": scenario_id, "status": "running"}
        running.add(scenario_id)
    db.execute("UPDATE scenarios SET status = 'running', error = NULL, updated_at = now() WHERE id = %s", (scenario_id,))
    executor.submit(_run, scenario_id)
    return {"scenario_id": scenario_id, "status": "running"}


@app.post("/evaluate")
def evaluate(body: EvaluateIn) -> dict:
    try:
        return runner.evaluate(body.params, body.hubs, body.lockers)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/live/status")
def live_status() -> dict:
    twin = live_twin()
    if twin is None:
        return {"running": False, "error": "Живата симулация е изключена (LIVE_SIM=0)", "drones": {}, "conditions": None}
    return twin.status()


@app.post("/live/refresh", status_code=204)
def live_refresh() -> None:
    twin = live_twin()
    if twin:
        twin.refresh_now()
