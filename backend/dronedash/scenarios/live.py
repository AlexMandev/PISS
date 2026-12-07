"""Live network state: settings, suspension, today's orders and the data-source status."""
import logging
from datetime import datetime, timedelta, timezone

import httpx

from ..common import db
from ..common.config import settings
from . import store
from .weather import TZ

log = logging.getLogger(__name__)
REJECT_REASONS = ("range", "weather", "geozone")


def _suspended(state: dict, now: datetime) -> bool:
    return state.get("suspended_until") is not None and state["suspended_until"] > now


def network_live() -> dict:
    state = store.live_state()
    net = store.network(store.BASELINE_ID)
    suspended = _suspended(state, datetime.now(timezone.utc))
    return {
        "scenario_id": store.BASELINE_ID,
        "hubs": net["hubs"],
        "lockers": net["lockers"],
        "settings": {"wind_limit_ms": state["wind_limit_ms"], "rain_limit_mmh": state["rain_limit_mmh"]},
        "flights_suspended": suspended,
        "suspension_reason": state.get("suspension_reason") if suspended else None,
        "suspended_until": state["suspended_until"].isoformat() if suspended else None,
    }


def refresh_sim() -> None:
    try:
        httpx.post(f"{settings.sim_url}/live/refresh", timeout=5).raise_for_status()
    except httpx.HTTPError:
        log.warning("The simulator did not confirm the live refresh; it re-reads the state within 30 s")


def update_settings(wind_limit: float, rain_limit: float) -> dict:
    db.execute(
        """
        INSERT INTO live_state (id, wind_limit_ms, rain_limit_mmh) VALUES (1, %s, %s)
        ON CONFLICT (id) DO UPDATE SET wind_limit_ms = EXCLUDED.wind_limit_ms, rain_limit_mmh = EXCLUDED.rain_limit_mmh, updated_at = now()
        """,
        (wind_limit, rain_limit),
    )
    refresh_sim()
    return network_live()


def suspend(until: str | None, reason: str) -> dict:
    if until is None:
        db.execute("UPDATE live_state SET suspended_until = NULL, suspension_reason = NULL, updated_at = now() WHERE id = 1")
    else:
        end = datetime.fromisoformat(until.replace("Z", "+00:00"))
        if end.tzinfo is None:
            end = end.replace(tzinfo=TZ)
        now = datetime.now(timezone.utc)
        if end <= now:
            raise store.Invalid("Краят на спирането трябва да е в бъдещето")
        if end > now + timedelta(days=7):
            raise store.Invalid("Полетите могат да се спрат за най-много 7 дни")
        db.execute(
            "UPDATE live_state SET suspended_until = %s, suspension_reason = %s, updated_at = now() WHERE id = 1",
            (end, reason or "Спрени от оператора"),
        )
    refresh_sim()
    return network_live()


def sim_status() -> dict | None:
    try:
        response = httpx.get(f"{settings.sim_url}/live/status", timeout=5)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError:
        return None


def live_kpis() -> dict:
    since = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    row = db.fetch_one(
        """
        SELECT count(*) AS orders,
               count(*) FILTER (WHERE state = 'delivered') AS delivered,
               count(*) FILTER (WHERE state = 'waiting') AS waiting,
               count(*) FILTER (WHERE state = 'in_delivery') AS in_delivery,
               count(*) FILTER (WHERE state = 'rejected' AND reason = 'range') AS range,
               count(*) FILTER (WHERE state = 'rejected' AND reason = 'weather') AS weather,
               count(*) FILTER (WHERE state = 'rejected' AND reason = 'geozone') AS geozone,
               avg(drone_min) FILTER (WHERE state = 'delivered') AS avg_delivery_min,
               avg(car_min) FILTER (WHERE state = 'delivered') AS avg_car_min
        FROM orders WHERE created_at >= %s
        """,
        (since,),
    )
    status = sim_status()
    state = store.live_state()
    suspended = _suspended(state, datetime.now(timezone.utc))
    return {
        "since": since.isoformat(),
        "orders": row["orders"],
        "delivered": row["delivered"],
        "rejected": {r: row[r] for r in REJECT_REASONS},
        "waiting": row["waiting"],
        "in_delivery": row["in_delivery"],
        "avg_delivery_min": None if row["avg_delivery_min"] is None else round(float(row["avg_delivery_min"]), 1),
        "avg_car_min": None if row["avg_car_min"] is None else round(float(row["avg_car_min"]), 1),
        "drones": (status or {}).get("drones") or {"at_hub": 0, "flying": 0, "charging": 0},
        "simulator_running": bool(status and status.get("running")),
        "simulator_error": None if status is None else status.get("error"),
        "flights_suspended": suspended,
        "suspension_reason": state.get("suspension_reason") if suspended else None,
        "suspended_until": state["suspended_until"].isoformat() if suspended else None,
    }


def live_orders(limit: int) -> list[dict]:
    rows = db.fetch_all(
        """
        SELECT o.id, o.created_at, o.state, o.reason, o.pickup_name, l.code AS locker_code, o.drone_code, o.delivered_at
        FROM orders o LEFT JOIN lockers l ON l.id = o.locker_id
        ORDER BY o.created_at DESC, o.id DESC LIMIT %s
        """,
        (limit,),
    )
    for r in rows:
        r["created_at"] = r["created_at"].isoformat()
        r["delivered_at"] = r["delivered_at"].isoformat() if r["delivered_at"] else None
    return rows


def data_status() -> dict:
    now = datetime.now(timezone.utc)
    sources = []
    for s in db.fetch_all("SELECT * FROM data_sources ORDER BY key"):
        status = s["status"]
        if status == "ok" and s["max_age_h"] and s["last_success"] and now - s["last_success"] > timedelta(hours=s["max_age_h"]):
            status = "stale"
        sources.append(
            {
                "key": s["key"],
                "name": s["name"],
                "url": s["url"],
                "licence": s["licence"],
                "attribution": s["attribution"],
                "last_success": s["last_success"].isoformat() if s["last_success"] else None,
                "last_attempt": s["last_attempt"].isoformat() if s["last_attempt"] else None,
                "status": status,
                "message": s["message"],
                "records": s["records"],
            }
        )
    quality = db.fetch_all("SELECT id, source, object_id, issue, action, detected_at FROM data_quality ORDER BY detected_at DESC, id LIMIT 500")
    for q in quality:
        q["detected_at"] = q["detected_at"].isoformat()
    return {"sources": sources, "quality": quality}
