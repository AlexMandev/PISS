import logging
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree
from shapely import wkb
from shapely.geometry import Point
from shapely.ops import unary_union

from ..common import db
from ..common.config import HISTORY_YEAR, RESIDENTIAL_CELL_M, TIMEZONE
from ..common.frost import Frost
from ..common.geo import geom_to_metric, to_metric
from .routing import Router

log = logging.getLogger(__name__)
TZ = ZoneInfo(TIMEZONE)
MARGIN_M = 5000


@dataclass
class Pickups:
    kind: str
    xy: np.ndarray
    names: list[str]
    tree: cKDTree


@dataclass
class ResidentialMask:
    x0: float
    y0: float
    cell: float
    grid: np.ndarray

    def hits(self, xy: np.ndarray) -> np.ndarray:
        i = ((xy[:, 0] - self.x0) // self.cell).astype(int)
        j = ((xy[:, 1] - self.y0) // self.cell).astype(int)
        inside = (i >= 0) & (i < self.grid.shape[0]) & (j >= 0) & (j < self.grid.shape[1])
        out = np.zeros(len(xy), dtype=bool)
        out[inside] = self.grid[i[inside], j[inside]]
        return out


@dataclass
class RoadGraph:
    xy: np.ndarray
    tree: cKDTree
    time_s: csr_matrix
    length_m: csr_matrix


@dataclass
class History:
    """Hourly 2025 weather from SensorThings, indexed by UTC hour."""
    index: pd.DatetimeIndex
    gusts: np.ndarray
    wind: np.ndarray
    precipitation: np.ndarray

    def day(self, day: date) -> dict[str, list[float]] | None:
        start = datetime(day.year, day.month, day.day, tzinfo=TZ)
        hours = pd.DatetimeIndex([start + timedelta(hours=h) for h in range(24)]).tz_convert("UTC")
        pos = self.index.get_indexer(hours)
        if (pos < 0).any():
            return None
        return {
            "wind_gusts_ms": self.gusts[pos].tolist(),
            "wind_speed_ms": self.wind[pos].tolist(),
            "precipitation_mm": self.precipitation[pos].tolist(),
        }

    def local_hours(self) -> np.ndarray:
        return self.index.tz_convert(TIMEZONE).hour.to_numpy()


@dataclass
class World:
    version: str
    bounds: tuple[float, float, float, float]
    no_fly: object
    zones: list[dict]
    router: Router
    cells_xy: np.ndarray
    cells_lonlat: np.ndarray
    cells_pop: np.ndarray
    cells_district: np.ndarray
    districts: dict[int, dict]
    pickups: dict[str, Pickups]
    residential: ResidentialMask
    _roads: RoadGraph | None = None
    _history: History | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def roads(self) -> RoadGraph:
        with self._lock:
            if self._roads is None:
                self._roads = load_roads()
            return self._roads

    @property
    def history(self) -> History | None:
        with self._lock:
            if self._history is None:
                self._history = load_history()
            return self._history

    def zone_at(self, xy) -> dict | None:
        p = Point(xy)
        return next((z for z in self.zones if z["geom"].contains(p)), None)


def data_version() -> str:
    row = db.fetch_one(
        """
        SELECT string_agg(key || ':' || COALESCE(last_success::text, '-'), ',' ORDER BY key) AS v
        FROM data_sources WHERE key IN ('osm', 'osm_roads', 'caa_geozones', 'eurostat_population')
        """
    )
    return row["v"] if row else "-"


def _points(sql: str) -> tuple[np.ndarray, list[dict]]:
    rows = db.fetch_all(sql)
    if not rows:
        return np.empty((0, 2)), []
    lon = np.array([r["lon"] for r in rows])
    lat = np.array([r["lat"] for r in rows])
    x, y = to_metric(lon, lat)
    return np.column_stack([x, y]), rows


def load_world() -> World:
    version = data_version()
    boundary_row = db.fetch_one("SELECT ST_AsBinary(geom) AS g FROM boundary WHERE id = 1")
    if boundary_row is None:
        raise RuntimeError("Данните още не са заредени (няма граница на София)")
    boundary = geom_to_metric(wkb.loads(bytes(boundary_row["g"])))
    x0, y0, x1, y1 = boundary.bounds
    bounds = (x0 - MARGIN_M, y0 - MARGIN_M, x1 + MARGIN_M, y1 + MARGIN_M)

    zones = []
    for z in db.fetch_all("SELECT zone_code, name, restriction, ST_AsBinary(geom) AS g FROM geozones WHERE is_no_fly"):
        zones.append({"code": z["zone_code"], "name": z["name"], "restriction": z["restriction"],
                      "geom": geom_to_metric(wkb.loads(bytes(z["g"])))})
    no_fly = unary_union([z["geom"] for z in zones]) if zones else None
    router = Router(no_fly, bounds)

    cells_xy, cells = _points(
        "SELECT population, COALESCE(district_id, -1) AS district_id, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM demand_cells ORDER BY id"
    )
    districts = {
        d["id"]: {"name": d["name"], "population": d["population"]}
        for d in db.fetch_all("SELECT id, name, population FROM districts")
    }

    pickups = {}
    for kind, table in (("pharmacy", "pharmacies"), ("restaurant", "restaurants")):
        xy, rows = _points(f"SELECT name, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM {table} ORDER BY id")
        names = [r["name"] or ("Аптека" if kind == "pharmacy" else "Ресторант") for r in rows]
        pickups[kind] = Pickups(kind, xy, names, cKDTree(xy) if len(xy) else None)

    residential_xy, _ = _points("SELECT ST_X(geom) AS lon, ST_Y(geom) AS lat FROM buildings WHERE residential")
    nx = int((bounds[2] - bounds[0]) // RESIDENTIAL_CELL_M) + 1
    ny = int((bounds[3] - bounds[1]) // RESIDENTIAL_CELL_M) + 1
    grid = np.zeros((nx, ny), dtype=bool)
    if len(residential_xy):
        i = ((residential_xy[:, 0] - bounds[0]) // RESIDENTIAL_CELL_M).astype(int).clip(0, nx - 1)
        j = ((residential_xy[:, 1] - bounds[1]) // RESIDENTIAL_CELL_M).astype(int).clip(0, ny - 1)
        grid[i, j] = True

    log.info("World loaded: %d demand cells, %d no-fly zones, %d residential cells", len(cells), len(zones), grid.sum())
    return World(
        version=version,
        bounds=bounds,
        no_fly=no_fly,
        zones=zones,
        router=router,
        cells_xy=cells_xy,
        cells_lonlat=np.array([[c["lon"], c["lat"]] for c in cells]) if cells else np.empty((0, 2)),
        cells_pop=np.array([c["population"] for c in cells], dtype=float),
        cells_district=np.array([c["district_id"] for c in cells], dtype=int),
        districts=districts,
        pickups=pickups,
        residential=ResidentialMask(bounds[0], bounds[1], RESIDENTIAL_CELL_M, grid),
    )


def load_roads() -> RoadGraph:
    nodes = db.fetch_all("SELECT id, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM road_nodes ORDER BY id")
    if not nodes:
        raise RuntimeError("Пътната мрежа още не е заредена")
    ids = np.array([n["id"] for n in nodes], dtype=np.int64)
    x, y = to_metric(np.array([n["lon"] for n in nodes]), np.array([n["lat"] for n in nodes]))
    xy = np.column_stack([x, y])
    edges = db.fetch_all("SELECT u, v, length_m, speed_kph FROM road_edges")
    u = np.searchsorted(ids, np.array([e["u"] for e in edges], dtype=np.int64))
    v = np.searchsorted(ids, np.array([e["v"] for e in edges], dtype=np.int64))
    length = np.array([e["length_m"] for e in edges], dtype=float)
    seconds = length / (np.array([e["speed_kph"] for e in edges], dtype=float) / 3.6)
    n = len(ids)
    # Parallel edges: keep the fastest one (csr_matrix would add them up).
    order = np.lexsort((seconds, v, u))
    u, v, length, seconds = u[order], v[order], length[order], seconds[order]
    first = np.ones(len(u), dtype=bool)
    first[1:] = (u[1:] != u[:-1]) | (v[1:] != v[:-1])
    u, v, length, seconds = u[first], v[first], np.maximum(length[first], 0.1), np.maximum(seconds[first], 0.01)
    log.info("Road graph: %d nodes, %d edges", n, len(u))
    return RoadGraph(
        xy=xy,
        tree=cKDTree(xy),
        time_s=csr_matrix((seconds, (u, v)), shape=(n, n)),
        length_m=csr_matrix((length, (u, v)), shape=(n, n)),
    )


def load_history() -> History | None:
    frost = Frost()
    try:
        things = frost.get("Things", {"$filter": "properties/type eq 'weather'", "$expand": "Datastreams($select=id,name)"})["value"]
        if not things:
            return None
        streams = {d["name"]: d["@iot.id"] for d in things[0]["Datastreams"]}
        series = {}
        for key in ("wind_gusts", "wind_speed", "precipitation"):
            name = f"{key}_{HISTORY_YEAR}"
            if name not in streams:
                return None
            obs = frost.all_observations(streams[name])
            series[key] = pd.Series(
                [o["result"] for o in obs], index=pd.to_datetime([o["phenomenonTime"] for o in obs], utc=True)
            )
        frame = pd.DataFrame(series).sort_index().ffill().fillna(0.0)
        return History(frame.index, frame["wind_gusts"].to_numpy(), frame["wind_speed"].to_numpy(), frame["precipitation"].to_numpy())
    except Exception:  # noqa: BLE001 - without history К4 is reported as unavailable
        log.exception("Could not load 2025 weather history from SensorThings")
        return None
    finally:
        frost.close()


_world: World | None = None
_world_lock = threading.Lock()

REQUIRED_TABLES = ("boundary", "districts", "geozones", "pharmacies", "restaurants", "buildings", "demand_cells", "road_edges")


def missing_data() -> list[str]:
    """What is still missing before the simulator can run (the ingestion service loads it on first start)."""
    present = db.fetch_one(
        "SELECT " + ", ".join(f"EXISTS (SELECT 1 FROM {t}) AS {t}" for t in REQUIRED_TABLES)
        + ", EXISTS (SELECT 1 FROM scenarios WHERE id = 1) AS baseline"
    )
    return [name for name, ok in present.items() if not ok]


def wait_for_data(stop: threading.Event | None = None, poll_s: float = 15) -> bool:
    stop = stop or threading.Event()
    while not stop.is_set():
        missing = missing_data()
        if not missing:
            return True
        log.info("Waiting for ingestion: %s", ", ".join(missing))
        stop.wait(poll_s)
    return False


def get_world() -> World:
    global _world
    with _world_lock:
        if _world is None or _world.version != data_version():
            _world = load_world()
        return _world
