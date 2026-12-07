"""Weather for the API, read from SensorThings (FROST) where the ingestion service stores it."""
import threading
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from ..common import db
from ..common.config import TIMEZONE
from ..common.frost import Frost
from ..sim.world import get_world
from . import store

TZ = ZoneInfo(TIMEZONE)
STALE_AFTER = timedelta(minutes=30)
FORECAST_HOURS = 48

_streams: dict[str, int] = {}
_lock = threading.Lock()
_days_cache: dict[tuple, list[dict]] = {}


def _ids(frost: Frost) -> dict[str, int]:
    with _lock:
        if not _streams:
            thing = frost.first("Things", "properties/type eq 'weather'")
            if thing is None:
                return {}
            _streams.update(frost.datastreams(thing["@iot.id"]))
        return dict(_streams)


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def current_and_forecast() -> tuple[dict | None, list[dict]]:
    frost = Frost(timeout=10)
    try:
        ids = _ids(frost)
        if not ids:
            return None, []
        current = {}
        times = []
        for key, field in (("wind_speed", "wind_speed_ms"), ("wind_gusts", "wind_gusts_ms"), ("precipitation", "precipitation_mm"), ("temperature", "temperature_c")):
            latest = frost.latest(ids[key]) if key in ids else []
            current[field] = latest[0]["result"] if latest else None
            if latest:
                times.append(_parse(latest[0]["phenomenonTime"]))
        current = {"time": max(times).isoformat(), **current} if times else None
        forecast = []
        latest = frost.latest(ids["forecast"]) if "forecast" in ids else []
        if latest:
            f = latest[0]["result"]
            now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
            for t, wind, gusts, rain in zip(f["time"], f["wind_speed_ms"], f["wind_gusts_ms"], f["precipitation_mm"]):
                at = _parse(t)
                if now <= at < now + timedelta(hours=FORECAST_HOURS):
                    forecast.append({"time": at.isoformat(), "wind_speed_ms": wind, "wind_gusts_ms": gusts, "precipitation_mm": rain})
        return current, forecast
    finally:
        frost.close()


def flyable(gusts: float | None, rain: float | None, wind_limit: float, rain_limit: float) -> bool:
    return (gusts is None or gusts <= wind_limit) and (rain is None or rain <= rain_limit)


def weather_view() -> dict:
    current, forecast = current_and_forecast()
    state = store.live_state()
    source = db.fetch_one("SELECT last_success FROM data_sources WHERE key = 'open_meteo'")
    updated = source["last_success"] if source else None
    stale = updated is None or datetime.now(timezone.utc) - updated > STALE_AFTER
    flyable_now = current is not None and flyable(
        current["wind_gusts_ms"], current["precipitation_mm"], state["wind_limit_ms"], state["rain_limit_mmh"]
    )
    return {
        "current": current,
        "forecast": forecast,
        "updated_at": updated.isoformat() if updated else None,
        "stale": stale,
        "limits": {"wind_limit_ms": state["wind_limit_ms"], "rain_limit_mmh": state["rain_limit_mmh"]},
        "flyable_now": flyable_now,
    }


def days_2025(wind_limit: float, rain_limit: float) -> list[dict]:
    key = (wind_limit, rain_limit)
    if key in _days_cache:
        return _days_cache[key]
    history = get_world().history
    if history is None:
        return []
    frame = pd.DataFrame(
        {"gusts": history.gusts, "rain": history.precipitation},
        index=history.index.tz_convert(TIMEZONE),
    )
    frame["ok"] = (frame["gusts"] <= wind_limit) & (frame["rain"] <= rain_limit)
    daily = frame.groupby(frame.index.date).agg(max_gusts=("gusts", "max"), rain=("rain", "sum"), ok=("ok", "sum"), n=("ok", "size"))
    out = [
        {
            "date": d.isoformat(),
            "max_gusts_ms": round(float(r.max_gusts), 1),
            "precipitation_mm": round(float(r.rain), 1),
            "flyable_hours": int(r.ok),
        }
        for d, r in daily.iterrows()
        if isinstance(d, date) and r.n >= 23
    ]
    _days_cache[key] = out
    return out


def forecast_window(forecast: list[dict], wind_limit: float, rain_limit: float, hours: int = 6) -> list[dict]:
    """Forecast hours within the next `hours` whose gusts or precipitation exceed the limits."""
    soon = forecast[:hours]
    return [h for h in soon if not flyable(h["wind_gusts_ms"], h["precipitation_mm"], wind_limit, rain_limit)]


def hours_share(values: np.ndarray) -> float:
    return float(values.mean() * 100) if len(values) else 0.0
