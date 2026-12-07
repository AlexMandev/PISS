import logging
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..common import db

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    url: str
    licence: str
    attribution: str
    max_age_h: float | None


SOURCES = {
    s.key: s
    for s in (
        Source(
            "osm",
            "OpenStreetMap – граници, аптеки, ресторанти, сгради",
            "https://www.openstreetmap.org/",
            "ODbL 1.0",
            "© OpenStreetMap contributors",
            24 * 35,
        ),
        Source(
            "osm_roads",
            "OpenStreetMap – пътна мрежа (OSMnx)",
            "https://www.openstreetmap.org/",
            "ODbL 1.0",
            "© OpenStreetMap contributors",
            24 * 35,
        ),
        Source(
            "caa_geozones",
            "ГД ГВА – географски зони за БЛС (WFS)",
            "https://uas.caa.bg/",
            "Публични данни на ГД ГВА (без посочен лиценз)",
            "ГД „Гражданска въздухоплавателна администрация“",
            48,
        ),
        Source(
            "eurostat_population",
            "Евростат – население, преброяване 2021 (мрежа 1 km)",
            "https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/geostat",
            "© European Union, Eurostat – повторна употреба с посочване на източника",
            "Eurostat, Census 2021 population grid (данните са разпределени по сгради от екипа)",
            None,
        ),
        Source(
            "open_meteo",
            "Open-Meteo – текущи метеорологични условия и прогноза",
            "https://open-meteo.com/",
            "CC BY 4.0",
            "Weather data by Open-Meteo.com",
            1,
        ),
        Source(
            "open_meteo_archive",
            "Open-Meteo – исторически данни за 2025 г. (ECMWF IFS, ERA5, ERA5-Land)",
            "https://open-meteo.com/en/docs/historical-weather-api",
            "CC BY 4.0",
            "Weather data by Open-Meteo.com (ERA5, Copernicus)",
            None,
        ),
    )
}


def register_sources() -> None:
    with db.connect() as conn:
        for s in SOURCES.values():
            conn.execute(
                """
                INSERT INTO data_sources (key, name, url, licence, attribution, max_age_h)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (key) DO UPDATE SET name = EXCLUDED.name, url = EXCLUDED.url,
                    licence = EXCLUDED.licence, attribution = EXCLUDED.attribution, max_age_h = EXCLUDED.max_age_h
                """,
                (s.key, s.name, s.url, s.licence, s.attribution, s.max_age_h),
            )


@contextmanager
def tracked(key: str):
    """Records the outcome of an ingestion job; on failure the previous data stays in place (НФИ5)."""
    db.execute("UPDATE data_sources SET last_attempt = now() WHERE key = %s", (key,))
    result = {"records": None, "message": None, "as_of": None}
    try:
        yield result
    except Exception as exc:
        log.exception("Ingestion of %s failed", key)
        db.execute(
            """
            UPDATE data_sources
            SET status = CASE WHEN last_success IS NULL THEN 'error' ELSE 'stale' END,
                message = %s
            WHERE key = %s
            """,
            (f"Последният опит за обновяване е неуспешен: {str(exc)[:300]}", key),
        )
        raise
    db.execute(
        """
        UPDATE data_sources SET last_success = COALESCE(%s, now()), status = 'ok', message = %s,
            records = COALESCE(%s, records)
        WHERE key = %s
        """,
        (result["as_of"], result["message"], result["records"], key),
    )


def is_fresh(key: str, max_age: timedelta | None = None) -> bool:
    row = db.fetch_one("SELECT last_success, max_age_h FROM data_sources WHERE key = %s", (key,))
    if not row or not row["last_success"]:
        return False
    if max_age is None:
        if row["max_age_h"] is None:
            return True
        max_age = timedelta(hours=row["max_age_h"])
    return datetime.now(timezone.utc) - row["last_success"] < max_age


def report_issue(conn, source: str, object_id: str, issue: str, action: str) -> None:
    conn.execute(
        """
        INSERT INTO data_quality (source, object_id, issue, action) VALUES (%s, %s, %s, %s)
        ON CONFLICT (source, object_id, issue) DO UPDATE SET action = EXCLUDED.action, detected_at = now()
        """,
        (source, object_id, issue, action),
    )
