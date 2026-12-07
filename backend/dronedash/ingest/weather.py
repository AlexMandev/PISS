import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from ..common.config import HISTORY_YEAR, OPEN_METEO_ARCHIVE, OPEN_METEO_FORECAST, SOFIA_CENTER
from ..common.frost import MEASUREMENT, OBSERVATION, Frost, iso
from ..common.http import get_json
from .sources import tracked

log = logging.getLogger(__name__)

WEATHER_THING = "Метеорологична станция София (Open-Meteo)"
SENSOR = "Open-Meteo"
VARIABLES = {
    "wind_speed": ("wind_speed_10m", "Скорост на вятъра на 10 m", {"name": "metre per second", "symbol": "m/s", "definition": "http://qudt.org/vocab/unit/M-PER-SEC"}),
    "wind_gusts": ("wind_gusts_10m", "Пориви на вятъра на 10 m", {"name": "metre per second", "symbol": "m/s", "definition": "http://qudt.org/vocab/unit/M-PER-SEC"}),
    "precipitation": ("precipitation", "Валежи", {"name": "millimetre", "symbol": "mm", "definition": "http://qudt.org/vocab/unit/MilliM"}),
    "temperature": ("temperature_2m", "Температура на 2 m", {"name": "degree Celsius", "symbol": "°C", "definition": "http://qudt.org/vocab/unit/DEG_C"}),
}
HISTORY_VARIABLES = ("wind_speed", "wind_gusts", "precipitation")
NO_UNIT = {"name": "none", "symbol": "", "definition": "http://www.qudt.org/qudt/owl/1.0.0/unit/Instances.html#Unitless"}


@dataclass
class WeatherStreams:
    thing_id: int
    ids: dict[str, int]


def ensure_weather_thing(frost: Frost) -> WeatherStreams:
    thing = frost.ensure_thing(
        WEATHER_THING,
        "Реални метеорологични условия за центъра на София от Open-Meteo (CC BY 4.0)",
        {"type": "weather", "source": "Open-Meteo", "licence": "CC BY 4.0"},
        SOFIA_CENTER,
    )
    sensor = frost.ensure_sensor(SENSOR, "Open-Meteo Forecast и Historical Weather API")
    existing = frost.datastreams(thing)
    for key, (variable, label, unit) in VARIABLES.items():
        prop = frost.ensure_property(label, f"https://open-meteo.com/en/docs#hourly={variable}", label)
        if key not in existing:
            existing[key] = frost.ensure_datastream(thing, key, f"{label} (текущи стойности на 15 мин)", unit, MEASUREMENT, sensor, prop)
        history = f"{key}_{HISTORY_YEAR}"
        if key in HISTORY_VARIABLES and history not in existing:
            existing[history] = frost.ensure_datastream(
                thing, history, f"{label}, почасови стойности за {HISTORY_YEAR} (исторически архив на Open-Meteo)", unit, MEASUREMENT, sensor, prop,
                {"year": HISTORY_YEAR},
            )
    if "forecast" not in existing:
        prop = frost.ensure_property("Прогноза", "https://open-meteo.com/en/docs", "Почасова прогноза за 48 часа")
        existing["forecast"] = frost.ensure_datastream(
            thing, "forecast", "Почасова прогноза за следващите 48 часа", NO_UNIT, OBSERVATION, sensor, prop,
        )
    return WeatherStreams(thing, existing)


def _location_params() -> dict:
    return {"latitude": SOFIA_CENTER[1], "longitude": SOFIA_CENTER[0], "wind_speed_unit": "ms", "timezone": "GMT"}


def _utc(open_meteo_time: str) -> str:
    return iso(datetime.fromisoformat(open_meteo_time).replace(tzinfo=timezone.utc))


def refresh_current(frost: Frost | None = None) -> None:
    own = frost is None
    frost = frost or Frost()
    try:
        with tracked("open_meteo") as result:
            streams = ensure_weather_thing(frost)
            data = get_json(
                OPEN_METEO_FORECAST,
                {
                    **_location_params(),
                    "current": ",".join(v[0] for v in VARIABLES.values()),
                    "hourly": "wind_speed_10m,wind_gusts_10m,precipitation",
                    "forecast_hours": 48,
                },
            )
            current = data["current"]
            ts = _utc(current["time"])
            groups = {}
            for key, (variable, _, _) in VARIABLES.items():
                last = frost.latest(streams.ids[key])
                if current.get(variable) is not None and not (last and last[0]["phenomenonTime"].startswith(ts[:16])):
                    groups[streams.ids[key]] = [(ts, current[variable])]
            hourly = data["hourly"]
            forecast = {
                "time": [_utc(t) for t in hourly["time"]],
                "wind_speed_ms": hourly["wind_speed_10m"],
                "wind_gusts_ms": hourly["wind_gusts_10m"],
                "precipitation_mm": hourly["precipitation"],
            }
            groups[streams.ids["forecast"]] = [(iso(datetime.now(timezone.utc)), forecast)]
            frost.post_many(groups)
            result["records"] = len(groups)
            result["message"] = (
                f"Пориви {current.get('wind_gusts_10m')} m/s, валежи {current.get('precipitation')} mm в {current['time']} UTC"
            )
    finally:
        if own:
            frost.close()


def load_history(frost: Frost | None = None) -> None:
    own = frost is None
    frost = frost or Frost()
    try:
        with tracked("open_meteo_archive") as result:
            streams = ensure_weather_thing(frost)
            expected = 8760
            missing = [k for k in HISTORY_VARIABLES if frost.count(streams.ids[f"{k}_{HISTORY_YEAR}"]) < expected]
            if missing:
                data = get_json(
                    OPEN_METEO_ARCHIVE,
                    {
                        **_location_params(),
                        "start_date": f"{HISTORY_YEAR}-01-01",
                        "end_date": f"{HISTORY_YEAR}-12-31",
                        "hourly": ",".join(VARIABLES[k][0] for k in HISTORY_VARIABLES),
                    },
                    timeout=180,
                )
                hourly = data["hourly"]
                times = [_utc(t) for t in hourly["time"]]
                for key in missing:
                    ds = streams.ids[f"{key}_{HISTORY_YEAR}"]
                    if frost.count(ds):
                        frost.http.delete(f"{frost.base}/Datastreams({ds})/Observations")
                    values = hourly[VARIABLES[key][0]]
                    frost.post_observations(ds, [(t, v) for t, v in zip(times, values) if v is not None])
            result["records"] = sum(frost.count(streams.ids[f"{k}_{HISTORY_YEAR}"]) for k in HISTORY_VARIABLES)
            result["message"] = f"Почасови данни за {HISTORY_YEAR} г. в SensorThings ({', '.join(HISTORY_VARIABLES)})"
    finally:
        if own:
            frost.close()
