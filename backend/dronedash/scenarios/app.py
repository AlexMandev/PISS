"""Scenario and recommendation service (public REST API under /api)."""
import logging
import threading
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse

from ..common import db
from ..common.config import settings
from ..common.logs import setup_logging
from ..sim.world import get_world, wait_for_data
from . import live, recommendations, report, store, weather
from .schemas import LiveSettings, NetworkIn, ScenarioCreate, ScenarioPatch, SuspendIn

setup_logging()
log = logging.getLogger(__name__)


def _warm_up() -> None:
    wait_for_data()
    try:
        get_world().history  # noqa: B018 - loads the world and the 2025 weather used by recommendations
    except Exception:  # noqa: BLE001 - keeps the API up; the first request retries
        log.exception("Warm-up failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.wait_for_db()
    db.ensure_schema()
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(
    title="DroneDash – цифров двойник на мрежата за доставки с дронове в София",
    description="Сценарии, сравнение с базовия сценарий, препоръки и справка за общината.",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    lifespan=lifespan,
)
api = APIRouter(prefix="/api")


@app.exception_handler(store.NotFound)
def _not_found(_: Request, exc: store.NotFound) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(store.Conflict)
def _conflict(_: Request, exc: store.Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(store.Invalid)
def _invalid(_: Request, exc: store.Invalid) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=422)


@api.get("/health")
def health() -> dict:
    db.fetch_one("SELECT 1")
    return {"status": "ok"}


@api.get("/network/live")
def network_live() -> dict:
    return live.network_live()


@api.put("/network/live/settings")
def network_live_settings(body: LiveSettings) -> dict:
    return live.update_settings(body.wind_limit_ms, body.rain_limit_mmh)


@api.get("/scenarios")
def list_scenarios() -> list[dict]:
    return store.list_scenarios()


@api.post("/scenarios", status_code=201)
def create_scenario(body: ScenarioCreate) -> dict:
    params = body.params.changes() if body.params else {}
    scenario_id = store.create(body.name, body.description, body.base_id, params, body.network)
    return store.detail(scenario_id)


@api.get("/scenarios/{scenario_id}")
def get_scenario(scenario_id: int) -> dict:
    return store.detail(scenario_id)


@api.patch("/scenarios/{scenario_id}")
def patch_scenario(scenario_id: int, body: ScenarioPatch) -> dict:
    store.update(scenario_id, body.name, body.description, body.params.changes() if body.params else None)
    return store.detail(scenario_id)


@api.put("/scenarios/{scenario_id}/network")
def put_network(scenario_id: int, body: NetworkIn) -> dict:
    store.replace_network(scenario_id, body)
    return store.detail(scenario_id)


@api.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: int) -> Response:
    store.delete(scenario_id)
    return Response(status_code=204)


@api.post("/scenarios/{scenario_id}/run", status_code=202)
def run_scenario(scenario_id: int) -> dict:
    store.get_scenario(scenario_id)
    try:
        httpx.post(f"{settings.sim_url}/runs/{scenario_id}", timeout=10).raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Симулаторът не е достъпен в момента") from exc
    return store.get_scenario(scenario_id)


@api.get("/scenarios/{scenario_id}/results")
def scenario_results(scenario_id: int) -> dict:
    return report.results(scenario_id)


@api.get("/scenarios/{scenario_id}/coverage")
def scenario_coverage(scenario_id: int) -> dict:
    return report.coverage_geojson(scenario_id)


@api.get("/scenarios/{scenario_id}/flights")
def scenario_flights(scenario_id: int) -> dict:
    return report.flights_geojson(scenario_id)


@api.get("/compare")
def compare(ids: str = Query("", description="Comma-separated scenario ids, e.g. 2,3")) -> dict:
    try:
        parsed = [int(i) for i in ids.split(",") if i.strip()]
    except ValueError as exc:
        raise HTTPException(422, "ids трябва да са числа, разделени със запетая") from exc
    return report.compare(parsed)


@api.get("/recommendations")
def get_recommendations(scenario_id: int = store.BASELINE_ID) -> list[dict]:
    return recommendations.recommendations(scenario_id)


@api.get("/report/municipality")
def municipality_report(scenario_id: int = store.BASELINE_ID) -> dict:
    return report.municipality(scenario_id)


@api.get("/weather")
def get_weather() -> dict:
    return weather.weather_view()


@api.get("/weather/days-2025")
def weather_days() -> list[dict]:
    state = store.live_state()
    return weather.days_2025(state["wind_limit_ms"], state["rain_limit_mmh"])


@api.post("/live/suspend")
def live_suspend(body: SuspendIn) -> dict:
    return live.suspend(body.until, body.reason)


@api.get("/live/kpis")
def live_kpis() -> dict:
    return live.live_kpis()


@api.get("/live/orders")
def live_orders(limit: int = Query(50, ge=1, le=500)) -> list[dict]:
    return live.live_orders(limit)


@api.get("/data-status")
def data_status() -> dict:
    return live.data_status()


app.include_router(api)
