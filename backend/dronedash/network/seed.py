"""Baseline network (5 hubs, 30 lockers, 3 drones per hub) generated once from the ingested data.

The positions are hypothetical (DroneDash is not a real operator). `python -m dronedash.network.seed generate`
rewrites baseline_network.geojson; ensure_baseline() loads it as scenario 1, which is also the live network.
"""
import json
import logging
import sys
from importlib import resources
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import Point

from ..common import db
from ..common.config import BASELINE, LOCKER_RADIUS_M
from ..common.geo import to_wgs84

log = logging.getLogger(__name__)
SEED_FILE = "baseline_network.geojson"
BASELINE_NAME = "Базов сценарий"
BASELINE_DESCRIPTION = (
    "5 хъба, 30 шкафчета, 3 дрона на хъб, лимит на поривите 10 m/s и на валежите 2 mm/h, "
    "нормално търсене, типичен делничен ден. Това е и текущата (жива) мрежа."
)
HUB_ZONE_CLEARANCE_M = 300
LOCKER_MIN_SPACING_M = 800


def short_district(name: str | None) -> str:
    return (name or "София").replace("Район ", "")


def _geometric_median(xy: np.ndarray, weights: np.ndarray, start: np.ndarray, iterations: int = 50) -> np.ndarray:
    m = start
    for _ in range(iterations):
        d = np.maximum(np.linalg.norm(xy - m, axis=1), 1.0)
        updated = (xy * (weights / d)[:, None]).sum(0) / (weights / d).sum()
        if np.linalg.norm(updated - m) < 1.0:
            return updated
        m = updated
    return m


def _kmedian_once(xy: np.ndarray, weights: np.ndarray, k: int, rng: np.random.Generator, iterations: int) -> tuple[np.ndarray, float]:
    centres = [xy[rng.choice(len(xy), p=weights / weights.sum())]]
    for _ in range(1, k):
        d = np.min(np.linalg.norm(xy[:, None, :] - np.array(centres)[None], axis=-1), axis=1)
        p = weights * d
        centres.append(xy[rng.choice(len(xy), p=p / p.sum())])
    centres = np.array(centres)
    for _ in range(iterations):
        _, label = cKDTree(centres).query(xy)
        updated = np.array([
            _geometric_median(xy[label == c], weights[label == c], centres[c]) if (label == c).any() else centres[c]
            for c in range(k)
        ])
        if np.allclose(updated, centres, atol=1.0):
            break
        centres = updated
    d, _ = cKDTree(centres).query(xy)
    return centres, float((weights * d).sum())


def weighted_kmedian(xy: np.ndarray, weights: np.ndarray, k: int, seed: int, restarts: int = 20, iterations: int = 100) -> np.ndarray:
    """Hub sites that minimise the population-weighted straight-line distance to the nearest hub."""
    rng = np.random.default_rng(seed)
    runs = [_kmedian_once(xy, weights, k, rng, iterations) for _ in range(restarts)]
    return min(runs, key=lambda run: run[1])[0]


def _free(world, x: float, y: float, clearance: float) -> bool:
    return world.no_fly is None or world.no_fly.distance(Point(x, y)) > clearance


def _move_outside(world, xy: np.ndarray, clearance: float) -> np.ndarray:
    if _free(world, *xy, clearance):
        return xy
    for radius in range(100, 10000, 100):
        for angle in np.linspace(0, 2 * np.pi, 36, endpoint=False):
            candidate = xy + radius * np.array([np.cos(angle), np.sin(angle)])
            if _free(world, *candidate, clearance):
                return candidate
    raise RuntimeError("Не е намерено място извън геозоните")


def greedy_lockers(world, count: int) -> list[int]:
    """Indices of demand cells that, one by one, add the most residents within LOCKER_RADIUS_M."""
    xy, pop = world.cells_xy, world.cells_pop
    allowed = ~contains_xy(world.no_fly, xy[:, 0], xy[:, 1]) if world.no_fly is not None else np.ones(len(xy), bool)
    neighbours = cKDTree(xy).query_ball_point(xy, LOCKER_RADIUS_M)
    covered = np.zeros(len(xy), bool)
    chosen: list[int] = []
    for _ in range(count):
        gains = np.array([pop[n][~covered[n]].sum() if allowed[i] else -1.0 for i, n in enumerate(neighbours)])
        if chosen:
            d, _ = cKDTree(xy[chosen]).query(xy)
            gains[d < LOCKER_MIN_SPACING_M] = -1
        best = int(np.argmax(gains))
        if gains[best] <= 0:
            break
        chosen.append(best)
        covered[neighbours[best]] = True
    return chosen


def _feature(xy, properties: dict) -> dict:
    lon, lat = to_wgs84(xy[0], xy[1])
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}, "properties": properties}


def generate(path: Path) -> None:
    from ..sim.world import load_world

    world = load_world()
    cell_tree = cKDTree(world.cells_xy)

    def district_of(xy) -> str:
        _, i = cell_tree.query(xy)
        return short_district(world.districts.get(int(world.cells_district[i]), {}).get("name"))

    centres = weighted_kmedian(world.cells_xy, world.cells_pop, BASELINE.hubs, BASELINE.seed)
    centres = np.array([_move_outside(world, c, HUB_ZONE_CLEARANCE_M) for c in centres])
    centres = centres[np.lexsort((centres[:, 0], -np.round(centres[:, 1], -3)))]
    features = [
        _feature(c, {"kind": "hub", "code": f"H{n}", "name": f"Хъб {district_of(c)}", "drones": BASELINE.drones_per_hub})
        for n, c in enumerate(centres, start=1)
    ]
    counts: dict[str, int] = {}
    for n, i in enumerate(greedy_lockers(world, BASELINE.lockers), start=1):
        district = district_of(world.cells_xy[i])
        counts[district] = counts.get(district, 0) + 1
        features.append(_feature(world.cells_xy[i], {"kind": "locker", "code": f"L{n:02d}", "name": f"Шкафче {district} {counts[district]}"}))
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log.info("Wrote %d features to %s", len(features), path)


def baseline_features() -> list[dict]:
    text = resources.files(__package__).joinpath(SEED_FILE).read_text(encoding="utf-8")
    return json.loads(text)["features"]


def ensure_baseline() -> None:
    """Creates scenario 1 from the committed seed file if it does not exist yet."""
    with db.connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(4242)")
        conn.execute(
            "INSERT INTO live_state (id, wind_limit_ms, rain_limit_mmh) VALUES (1, %s, %s) ON CONFLICT (id) DO NOTHING",
            (BASELINE.wind_limit_ms, BASELINE.rain_limit_mmh),
        )
        if conn.execute("SELECT 1 FROM scenarios WHERE id = 1").fetchone():
            return
        params = {
            "drones_per_hub": None,
            "wind_limit_ms": BASELINE.wind_limit_ms,
            "rain_limit_mmh": BASELINE.rain_limit_mmh,
            "demand_level": BASELINE.demand_level,
            "historical_date": None,
            "seed": BASELINE.seed,
        }
        conn.execute(
            "INSERT INTO scenarios (id, name, description, is_baseline, status, params) VALUES (1, %s, %s, true, 'draft', %s)",
            (BASELINE_NAME, BASELINE_DESCRIPTION, db.Jsonb(params)),
        )
        conn.execute("SELECT setval(pg_get_serial_sequence('scenarios', 'id'), (SELECT max(id) FROM scenarios))")
        for f in baseline_features():
            p, (lon, lat) = f["properties"], f["geometry"]["coordinates"]
            if p["kind"] == "hub":
                hub_id = conn.execute(
                    "INSERT INTO hubs (scenario_id, code, name, drones, geom) VALUES (1, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) RETURNING id",
                    (p["code"], p["name"], p["drones"], lon, lat),
                ).fetchone()["id"]
                for n in range(1, p["drones"] + 1):
                    conn.execute("INSERT INTO drones (hub_id, code) VALUES (%s, %s)", (hub_id, f"{p['code']}-D{n}"))
            else:
                conn.execute(
                    "INSERT INTO lockers (scenario_id, code, name, geom) VALUES (1, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                    (p["code"], p["name"], lon, lat),
                )
    log.info("Baseline scenario created")


EXAMPLES = (
    ("Пиково търсене", "Базовата мрежа при пиково търсене (500 поръчки на ден).", {"demand_level": "peak"}),
    ("Пиково търсене, 4 дрона на хъб", "Пиково търсене с по един дрон повече във всеки хъб.", {"demand_level": "peak", "drones_per_hub": 4}),
    ("Ветровит ден 10.04.2025", "Базовата мрежа при реалните метеорологични условия от 10.04.2025 г. (Open-Meteo ERA5).",
     {"historical_date": "2025-04-10"}),
)


def ensure_examples() -> list[int]:
    """Creates the example alternatives once (HW2: the baseline is compared with at least three alternatives)."""
    with db.connect() as conn:
        claimed = conn.execute("UPDATE live_state SET examples_seeded = true WHERE id = 1 AND NOT examples_seeded RETURNING id").fetchone()
        if claimed is None:
            return []
        base = conn.execute("SELECT params FROM scenarios WHERE id = 1").fetchone()
        if base is None:
            return []
        ids = []
        for name, description, params in EXAMPLES:
            scenario_id = conn.execute(
                "INSERT INTO scenarios (name, description, status, params) VALUES (%s, %s, 'draft', %s) RETURNING id",
                (name, description, db.Jsonb({**base["params"], **params})),
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO hubs (scenario_id, code, name, drones, geom) SELECT %s, code, name, drones, geom FROM hubs WHERE scenario_id = 1",
                (scenario_id,),
            )
            conn.execute(
                "INSERT INTO lockers (scenario_id, code, name, geom) SELECT %s, code, name, geom FROM lockers WHERE scenario_id = 1",
                (scenario_id,),
            )
            ids.append(scenario_id)
    log.info("Example scenarios created: %s", ids)
    return ids


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) > 1 and sys.argv[1] == "generate":
        generate(Path(__file__).with_name(SEED_FILE))
    else:
        ensure_baseline()
