from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from dronedash.scenarios import recommendations
from dronedash.scenarios.weather import forecast_window
from dronedash.sim.kpi import K4_TARGET_PCT, recommended_wind_limit, weather_share
from dronedash.sim.world import History

NOW = datetime(2026, 12, 6, 10, 20, tzinfo=timezone.utc)
CALM, WINDY = 4.0, 14.0


def _forecast(gusts: list[float], start: datetime = NOW.replace(minute=0)) -> list[dict]:
    return [
        {"time": (start + timedelta(hours=h)).isoformat(), "wind_speed_ms": g / 2, "wind_gusts_ms": g, "precipitation_mm": 0.0}
        for h, g in enumerate(gusts)
    ]


def _history() -> History:
    index = pd.date_range("2025-01-01", periods=365 * 24, freq="h", tz="UTC")
    gusts = np.random.default_rng(3).gamma(2.0, 3.0, len(index))
    return History(index, gusts, gusts * 0.6, np.zeros(len(index)))


def test_forecast_window_only_looks_six_hours_ahead():
    forecast = _forecast([CALM] * 6 + [WINDY] * 3)

    assert forecast_window(forecast, 10.0, 2.0, hours=6) == []
    assert len(forecast_window(forecast, 10.0, 2.0, hours=8)) == 2


def test_bad_window_covers_consecutive_bad_hours_only():
    forecast = _forecast([CALM, WINDY, WINDY, CALM, WINDY])
    start = datetime.fromisoformat(forecast[1]["time"])

    window = recommendations._bad_window(forecast, 10.0, 2.0, start)

    assert [h["time"] for h in window] == [forecast[1]["time"], forecast[2]["time"]]


def test_bad_window_includes_the_current_hour_when_exceeded_now():
    forecast = _forecast([WINDY, WINDY, CALM])

    window = recommendations._bad_window(forecast, 10.0, 2.0, NOW)

    assert len(window) == 2


def test_recommended_wind_limit_is_the_lowest_under_the_k4_target():
    history = _history()

    limit = recommended_wind_limit(history, 2.0, "normal")

    assert weather_share(history, limit, 2.0, "normal") < K4_TARGET_PCT
    assert weather_share(history, limit - 0.5, 2.0, "normal") >= K4_TARGET_PCT


@pytest.fixture
def history(monkeypatch):
    history = _history()
    monkeypatch.setattr(recommendations, "get_world", lambda: SimpleNamespace(history=history))
    return history


def _wind_rule(current: float, recommended: float) -> list[dict]:
    scenario = {"id": 4, "name": "Тест", "params": {"wind_limit_ms": current, "rain_limit_mmh": 2.0, "demand_level": "normal"}}
    results = {"kpis": {"k4": {"recommended_wind_limit_ms": recommended}}}
    return recommendations.wind_limit(scenario, results)


def test_wind_rule_raises_a_limit_that_cancels_too_many_flights(history):
    recommended = recommended_wind_limit(history, 2.0, "normal")

    [rec] = _wind_rule(recommended - 2, recommended)

    assert rec["severity"] == "warning"
    assert rec["effect"]["before"] >= K4_TARGET_PCT > rec["effect"]["after"]
    assert rec["action"]["body"]["params"] == {"wind_limit_ms": recommended}


def test_wind_rule_suggests_lowering_an_unnecessarily_high_limit(history):
    recommended = recommended_wind_limit(history, 2.0, "normal")

    [rec] = _wind_rule(recommended + 2, recommended)

    assert rec["severity"] == "info"
    assert rec["effect"]["after"] < K4_TARGET_PCT


def test_wind_rule_is_silent_near_the_recommended_limit(history):
    recommended = recommended_wind_limit(history, 2.0, "normal")

    assert _wind_rule(recommended, recommended) == []
    assert _wind_rule(recommended + 0.5, recommended) == []
