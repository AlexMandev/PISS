"""Scenario comparison against the baseline and the municipality report (ФИ7, ФИ10)."""
from datetime import datetime, timezone

from ..common import db
from . import store

COMPARE_ROWS = (
    ("k1.drone_min", "К1 Средно време за доставка с дрон (мин.)", "lower"),
    ("k1.car_min", "К1 Средно време с куриер с кола (мин.)", "lower"),
    ("k1.improvement_pct", "К1 По-бързо от куриер с кола (%)", "higher"),
    ("k2.covered_pct", "К2 Жители с доставка до 15 мин. (%)", "higher"),
    ("k2.covered_pop", "К2 Жители с доставка до 15 мин.", "higher"),
    ("k3.delivered_pct", "К3 Доставени поръчки (%)", "higher"),
    ("k3.delivered", "К3 Доставени поръчки (бр.)", "higher"),
    ("k3.rejected.range", "К3 Отказани – извън обхват", "lower"),
    ("k3.rejected.weather", "К3 Отказани – метеорологични условия", "lower"),
    ("k3.rejected.geozone", "К3 Отказани – геозони", "lower"),
    ("k4.cancelled_pct_2025", "К4 Отменени полети за 2025 г. (%)", "lower"),
    ("k4.cancelled_flights_day", "К4 Отменени полети за симулирания ден", "lower"),
    ("k5.residential_min_total", "К5 Минути полет над жилищни сгради", "lower"),
    ("k5.residential_min_per_delivery", "К5 Минути над жилищни сгради на доставка", "lower"),
    ("k6.car_km_saved", "К6 Спестени км с кола", "higher"),
    ("k6.car_km_saved_pct", "К6 Спестени км с кола (%)", "higher"),
    ("k6.co2_kg_saved", "К6 Спестен CO2 (kg)", "higher"),
)


def kpi_value(kpis: dict | None, path: str) -> float | None:
    value = kpis
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value if isinstance(value, (int, float)) else None


def _delta(value: float | None, base: float | None) -> float | None:
    return None if value is None or base is None else round(value - base, 2)


def compare(ids: list[int]) -> dict:
    baseline = store.get_scenario(store.BASELINE_ID)
    scenarios = [store.get_scenario(i) for i in ids if i != store.BASELINE_ID]
    rows = []
    for key, label, better in COMPARE_ROWS:
        base = kpi_value(baseline["kpis"], key)
        values = [kpi_value(s["kpis"], key) if s["status"] == "done" else None for s in scenarios]
        rows.append(
            {"key": key, "label": label, "better": better, "baseline": base, "values": values, "deltas": [_delta(v, base) for v in values]}
        )
    return {"baseline": baseline, "scenarios": scenarios, "rows": rows}


def coverage_geojson(scenario_id: int) -> dict:
    row = store.results_row(scenario_id)
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"population": pop, "minutes": minutes, "covered": minutes is not None and minutes <= 15, "locker_code": locker},
        }
        for lon, lat, pop, minutes, locker, _district in row["coverage"]["cells"]
    ]
    return {"type": "FeatureCollection", "features": features}


def flights_geojson(scenario_id: int) -> dict:
    row = store.results_row(scenario_id)
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": f["coords"]},
            "properties": {"order_id": f["order_id"], "hub_code": f["hub_code"], "leg": f["leg"], "rerouted": f["rerouted"]},
        }
        for f in row["flights"]
    ]
    return {"type": "FeatureCollection", "features": features}


def results(scenario_id: int) -> dict:
    row = store.results_row(scenario_id)
    details = row["details"]
    return {
        "scenario_id": scenario_id,
        "kpis": row["kpis"],
        "runtime_s": round(row["runtime_s"], 2),
        "simulated_date": details["simulated_date"],
        "weather_source": details["weather_source"],
        "hubs": details["hubs"],
        "hourly": details["hourly"],
        "locker_minutes": details.get("locker_minutes", {}),
        "created_at": row["created_at"].isoformat(),
    }


def municipality(scenario_id: int) -> dict:
    scenario = store.get_scenario(scenario_id)
    row = store.results_row(scenario_id)
    kpis = row["kpis"]
    districts = {d["id"]: {"name": d["name"], "population": 0.0, "covered_pop": 0.0} for d in db.fetch_all("SELECT id, name FROM districts")}
    for _lon, _lat, pop, minutes, _locker, district_id in row["coverage"]["cells"]:
        target = districts.get(district_id)
        if target is None:
            continue
        target["population"] += pop
        if minutes is not None and minutes <= 15:
            target["covered_pop"] += pop
    by_district = row["overflight"].get("residential_by_district", {})
    rows = [
        {
            "name": d["name"],
            "population": round(d["population"]),
            "covered_pop": round(d["covered_pop"]),
            "covered_pct": round(100 * d["covered_pop"] / d["population"], 1) if d["population"] else 0.0,
            "residential_flight_min": by_district.get(str(district_id), 0.0),
        }
        for district_id, d in districts.items()
    ]
    rows.sort(key=lambda r: r["name"])
    overflight = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [c["ring"]]}, "properties": {"minutes": c["minutes"]}}
            for c in row["overflight"]["cells"]
        ],
    }
    return {
        "scenario": scenario,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "coverage": {k: kpis["k2"][k] for k in ("covered_pct", "covered_pop", "total_pop")},
        "residential_flight_min_total": kpis["k5"]["residential_min_total"],
        "residential_min_per_delivery": kpis["k5"]["residential_min_per_delivery"],
        "districts": rows,
        "overflight": overflight,
        "sources": [
            "Население: Евростат, преброяване 2021 (мрежа 1 km), разпределено по жилищни сгради от OpenStreetMap",
            "Сгради и райони: © OpenStreetMap contributors (ODbL)",
            "Полети: симулация DroneDash за един ден със същите поръчки",
        ],
    }
