import os
from dataclasses import dataclass


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    database_url: str = _env("DATABASE_URL", "postgresql://dronedash:dronedash@localhost:5433/dronedash")
    frost_url: str = _env("FROST_URL", "http://localhost:8080/FROST-Server/v1.1")
    sim_url: str = _env("SIM_URL", "http://localhost:8001")
    data_dir: str = _env("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", ".data"))
    user_agent: str = _env("HTTP_USER_AGENT", "DroneDash-PISS/1.0 (FMI student project; digital twin prototype)")
    overpass_urls: tuple[str, ...] = tuple(
        _env(
            "OVERPASS_URLS",
            "https://overpass-api.de/api/interpreter,"
            "https://overpass.private.coffee/api/interpreter,"
            "https://overpass.kumi.systems/api/interpreter,"
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        ).split(",")
    )
    live_enabled: bool = _env("LIVE_SIM", "1") == "1"
    log_level: str = _env("LOG_LEVEL", "INFO")


settings = Settings()

TIMEZONE = "Europe/Sofia"
CRS_WGS84 = "EPSG:4326"
CRS_METRIC = "EPSG:32634"
CRS_EUROSTAT = "EPSG:3035"

SOFIA_RELATION_ID = 7276261
SOFIA_CENTER = (23.3219, 42.6977)
BG_BBOX = (22.3, 41.2, 28.7, 44.25)

OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
HISTORY_YEAR = 2025

CAA_WFS = (
    "https://uas.caa.bg/geoserver/caa-uas/ows?service=WFS&version=2.0.0&request=GetFeature"
    "&typeNames=caa-uas:VGeoCAAZonesPublic&outputFormat=application/json"
)
CAA_MIRROR = "https://raw.githubusercontent.com/MartinovEm/drone-zones-bg/main/data/bgr_zones_current.json"

EUROSTAT_BG_ZIP = "https://gisco-services.ec.europa.eu/census/2021/INSPIRE/Data/BG_PD_3035_CSV.zip"
EUROSTAT_EU_ZIP = "https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip"
EUROSTAT_EU_MEMBER = "Eurostat_Census-GRID_2021_V3/ESTAT_Census_2021_V3.csv"


@dataclass(frozen=True)
class DroneSpec:
    speed_ms: float = 15.0
    range_m: float = 20_000.0
    payload_kg: float = 2.5
    cruise_altitude_m: float = 45.0
    reserve: float = 0.2
    takeoff_s: float = 60.0
    landing_s: float = 60.0
    pickup_handling_s: float = 120.0
    drop_s: float = 60.0
    full_charge_s: float = 40 * 60.0
    recharge_below: float = 0.5


@dataclass(frozen=True)
class CarSpec:
    # Assumed courier timings; the road part comes from the OSM graph.
    approach_s: float = 8 * 60.0
    pickup_handling_s: float = 3 * 60.0
    handover_s: float = 4 * 60.0
    co2_g_per_km: float = 184.9  # EEA, average new van registered in the EU in 2024 (WLTP)


@dataclass(frozen=True)
class DemandLevel:
    orders_per_day: int
    hourly_profile: tuple[float, ...]


_DAY_PROFILE = (
    0.3, 0.15, 0.1, 0.1, 0.1, 0.2, 0.5, 1.0, 1.6, 1.8, 2.0, 2.6,
    3.4, 3.2, 2.4, 2.0, 2.2, 2.8, 3.4, 3.6, 3.0, 2.0, 1.2, 0.6,
)
_NIGHT_PROFILE = (
    2.2, 1.6, 1.0, 0.7, 0.5, 0.4, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3,
    0.3, 0.3, 0.3, 0.3, 0.4, 0.6, 1.0, 1.8, 2.8, 3.4, 3.4, 2.8,
)

DEMAND_LEVELS: dict[str, DemandLevel] = {
    # Calibrated to the baseline fleet (15 drones, ~500 orders/day capacity): "normal" is busy but stable,
    # "peak" pushes hub waits over the 10-minute recommendation rule.
    "normal": DemandLevel(400, _DAY_PROFILE),
    "peak": DemandLevel(500, _DAY_PROFILE),
    "night": DemandLevel(200, _NIGHT_PROFILE),
}

PICKUP_PHARMACY_SHARE = 0.35
PICKUP_CHOICES = 3
# Assumed delivery radius of a food platform: a restaurant is picked at random within it.
RESTAURANT_RADIUS_M = 4000.0
LOCKER_RADIUS_M = 1000.0
COVERAGE_MINUTES = 15.0
WEATHER_MAX_WAIT_S = 60 * 60.0
TYPICAL_WEATHER = {"wind_gusts_ms": 4.0, "wind_speed_ms": 2.0, "precipitation_mm": 0.0}
DEMAND_CELL_M = 200
RESIDENTIAL_CELL_M = 50
OVERFLIGHT_CELL_M = 250
ROUTE_GRID_M = 150
ROUTE_CLEARANCE_M = 30


def congestion_factor(hour: int) -> float:
    # Assumed peak-hour slowdown for Sofia; free-flow speeds come from OSM.
    if 7 <= hour < 10 or 17 <= hour < 20:
        return 1.5
    if 10 <= hour < 17:
        return 1.25
    return 1.0


@dataclass(frozen=True)
class BaselineDefaults:
    hubs: int = 5
    lockers: int = 30
    drones_per_hub: int = 3
    wind_limit_ms: float = 10.0
    rain_limit_mmh: float = 2.0
    demand_level: str = "normal"
    seed: int = 42


BASELINE = BaselineDefaults()
DRONE = DroneSpec()
CAR = CarSpec()
