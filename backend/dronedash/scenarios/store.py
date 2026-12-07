"""Database access for scenarios and their networks."""
from ..common import db
from ..common.config import BASELINE
from ..network.seed import short_district
from ..sim.runner import Params
from .schemas import NetworkIn

BASELINE_ID = 1
SERVICE_AREA_BUFFER_M = 5000


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


class Invalid(Exception):
    pass


def full_params(params: dict | None) -> dict:
    p = Params.from_dict(params)
    return {
        "drones_per_hub": p.drones_per_hub,
        "wind_limit_ms": p.wind_limit_ms,
        "rain_limit_mmh": p.rain_limit_mmh,
        "demand_level": p.demand_level,
        "historical_date": p.historical_date,
        "seed": p.seed,
    }


def _scenario_json(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "is_baseline": row["is_baseline"],
        "status": row["status"],
        "error": row["error"],
        "created_at": row["created_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
        "params": full_params(row["params"]),
        "kpis": row.get("kpis"),
    }


_SELECT = """
    SELECT s.*, r.kpis FROM scenarios s LEFT JOIN scenario_results r ON r.scenario_id = s.id
"""


def list_scenarios() -> list[dict]:
    rows = db.fetch_all(_SELECT + " ORDER BY s.is_baseline DESC, s.id")
    return [_scenario_json(r) for r in rows]


def get_scenario(scenario_id: int) -> dict:
    row = db.fetch_one(_SELECT + " WHERE s.id = %s", (scenario_id,))
    if row is None:
        raise NotFound(f"Няма сценарий {scenario_id}")
    return _scenario_json(row)


def network(scenario_id: int) -> dict:
    hubs = db.fetch_all(
        "SELECT id, code, name, drones, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM hubs WHERE scenario_id = %s ORDER BY code",
        (scenario_id,),
    )
    lockers = db.fetch_all(
        "SELECT id, code, name, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM lockers WHERE scenario_id = %s ORDER BY code",
        (scenario_id,),
    )
    return {"hubs": hubs, "lockers": lockers}


def warnings(scenario_id: int) -> list[str]:
    rows = db.fetch_all(
        """
        SELECT kind, code, zone FROM (
            SELECT 'Хъб' AS kind, h.code, g.name || ' (' || g.zone_code || ')' AS zone, h.geom
            FROM hubs h JOIN geozones g ON g.is_no_fly AND ST_Intersects(g.geom, h.geom) WHERE h.scenario_id = %(id)s
            UNION ALL
            SELECT 'Шкафче', l.code, g.name || ' (' || g.zone_code || ')', l.geom
            FROM lockers l JOIN geozones g ON g.is_no_fly AND ST_Intersects(g.geom, l.geom) WHERE l.scenario_id = %(id)s
        ) w ORDER BY kind, code
        """,
        {"id": scenario_id},
    )
    out = [f"{r['kind']} {r['code']} е в геозона {r['zone']} – полетите до него ще бъдат отказани." for r in rows]
    outside = db.fetch_all(
        """
        SELECT 'Хъб ' || code AS label FROM hubs h, boundary b WHERE h.scenario_id = %(id)s AND NOT ST_Intersects(b.geom, h.geom)
        UNION ALL
        SELECT 'Шкафче ' || code FROM lockers l, boundary b WHERE l.scenario_id = %(id)s AND NOT ST_Intersects(b.geom, l.geom)
        """,
        {"id": scenario_id},
    )
    out += [f"{r['label']} е извън границите на София." for r in outside]
    hubs = db.fetch_one("SELECT count(*) FILTER (WHERE drones > 0) AS active FROM hubs WHERE scenario_id = %s", (scenario_id,))
    if hubs and hubs["active"] == 0:
        out.append("Няма хъб с дронове – всички поръчки ще бъдат отказани.")
    return out


def detail(scenario_id: int) -> dict:
    scenario = get_scenario(scenario_id)
    return {**scenario, "network": network(scenario_id), "warnings": warnings(scenario_id)}


def _district_names(conn, points: list[tuple[float, float]]) -> list[str]:
    names = []
    for lon, lat in points:
        row = conn.execute(
            "SELECT name FROM districts WHERE ST_Intersects(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) LIMIT 1", (lon, lat)
        ).fetchone()
        names.append(short_district(row["name"]) if row else "извън районите")
    return names


def _check_service_area(conn, points: list[tuple[float, float]]) -> None:
    for lon, lat in points:
        inside = conn.execute(
            "SELECT ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s) AS ok FROM boundary WHERE id = 1",
            (lon, lat, SERVICE_AREA_BUFFER_M),
        ).fetchone()
        if inside is None or not inside["ok"]:
            raise Invalid(f"Точката ({lon:.5f}, {lat:.5f}) е извън София")


def _codes(items, prefix: str, width: int) -> list[str]:
    taken = {i.code for i in items if i.code}
    codes, n = [], 0
    for item in items:
        if item.code and item.code not in codes:
            codes.append(item.code)
            continue
        while True:
            n += 1
            candidate = f"{prefix}{n:0{width}d}"
            if candidate not in taken and candidate not in codes:
                break
        codes.append(candidate)
    return codes


def write_network(conn, scenario_id: int, net: NetworkIn) -> None:
    points = [(h.lon, h.lat) for h in net.hubs] + [(l.lon, l.lat) for l in net.lockers]
    _check_service_area(conn, points)
    districts = _district_names(conn, points)
    hub_codes = _codes(net.hubs, "H", 1)
    locker_codes = _codes(net.lockers, "L", 2)
    conn.execute("DELETE FROM hubs WHERE scenario_id = %s", (scenario_id,))
    conn.execute("DELETE FROM lockers WHERE scenario_id = %s", (scenario_id,))
    for hub, code, district in zip(net.hubs, hub_codes, districts):
        conn.execute(
            "INSERT INTO hubs (scenario_id, code, name, drones, geom) VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (scenario_id, code, hub.name or f"Хъб {district}", hub.drones, hub.lon, hub.lat),
        )
    for locker, code, district in zip(net.lockers, locker_codes, districts[len(net.hubs):]):
        conn.execute(
            "INSERT INTO lockers (scenario_id, code, name, geom) VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            (scenario_id, code, locker.name or f"Шкафче {district}", locker.lon, locker.lat),
        )


def _invalidate(conn, scenario_id: int) -> None:
    conn.execute("DELETE FROM scenario_results WHERE scenario_id = %s", (scenario_id,))
    conn.execute("UPDATE scenarios SET status = 'draft', error = NULL, updated_at = now() WHERE id = %s", (scenario_id,))


def create(name: str, description: str, base_id: int, params: dict, net: NetworkIn | None) -> int:
    base = get_scenario(base_id)
    merged = {**base["params"], **params}
    with db.connect() as conn:
        scenario_id = conn.execute(
            "INSERT INTO scenarios (name, description, is_baseline, status, params) VALUES (%s, %s, false, 'draft', %s) RETURNING id",
            (name, description, db.Jsonb(full_params(merged))),
        ).fetchone()["id"]
        if net is None:
            conn.execute(
                "INSERT INTO hubs (scenario_id, code, name, drones, geom) SELECT %s, code, name, drones, geom FROM hubs WHERE scenario_id = %s",
                (scenario_id, base_id),
            )
            conn.execute(
                "INSERT INTO lockers (scenario_id, code, name, geom) SELECT %s, code, name, geom FROM lockers WHERE scenario_id = %s",
                (scenario_id, base_id),
            )
        else:
            write_network(conn, scenario_id, net)
    return scenario_id


def _editable(scenario_id: int) -> dict:
    scenario = get_scenario(scenario_id)
    if scenario["is_baseline"]:
        raise Conflict("Базовият сценарий не може да се променя – създайте нов сценарий от него.")
    if scenario["status"] == "running":
        raise Conflict("Сценарият се симулира в момента.")
    return scenario


def update(scenario_id: int, name: str | None, description: str | None, params: dict | None) -> None:
    scenario = _editable(scenario_id)
    with db.connect() as conn:
        if name is not None or description is not None:
            conn.execute(
                "UPDATE scenarios SET name = COALESCE(%s, name), description = COALESCE(%s, description), updated_at = now() WHERE id = %s",
                (name, description, scenario_id),
            )
        if params:
            merged = full_params({**scenario["params"], **params})
            conn.execute("UPDATE scenarios SET params = %s WHERE id = %s", (db.Jsonb(merged), scenario_id))
            _invalidate(conn, scenario_id)


def replace_network(scenario_id: int, net: NetworkIn) -> None:
    _editable(scenario_id)
    with db.connect() as conn:
        write_network(conn, scenario_id, net)
        _invalidate(conn, scenario_id)


def delete(scenario_id: int) -> None:
    scenario = get_scenario(scenario_id)
    if scenario["is_baseline"]:
        raise Conflict("Базовият сценарий не може да се изтрие.")
    db.execute("DELETE FROM scenarios WHERE id = %s", (scenario_id,))


def results_row(scenario_id: int) -> dict:
    get_scenario(scenario_id)
    row = db.fetch_one("SELECT * FROM scenario_results WHERE scenario_id = %s", (scenario_id,))
    if row is None:
        raise NotFound("Сценарият още не е симулиран")
    return row


def live_state() -> dict:
    row = db.fetch_one("SELECT * FROM live_state WHERE id = 1")
    return row or {
        "wind_limit_ms": BASELINE.wind_limit_ms,
        "rain_limit_mmh": BASELINE.rain_limit_mmh,
        "suspended_until": None,
        "suspension_reason": None,
    }
