"""Committed OpenStreetMap extract, loaded on the first start so it doesn't depend on public Overpass servers.

Regenerate from a database with fresh Overpass data: python -m dronedash.ingest.snapshot
"""

import gzip
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

from ..common import db
from ..common.config import SOFIA_RELATION_ID
from .sources import tracked

log = logging.getLogger(__name__)

SNAPSHOT_DIR = "osm_snapshot"


@dataclass(frozen=True)
class Table:
    source: str
    name: str
    columns: str
    select: str
    order: str


TABLES = (
    Table("osm", "boundary", "id, name, geom", "id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "id"),
    Table("osm", "districts", "osm_id, name, geom", "osm_id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table("osm", "pharmacies", "osm_id, name, geom", "osm_id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table(
        "osm",
        "restaurants",
        "osm_id, name, amenity, geom",
        "osm_id, name, amenity, 'SRID=4326;' || ST_AsText(geom, 7) AS geom",
        "osm_id",
    ),
    Table("osm", "residential_areas", "osm_id, geom", "osm_id, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table(
        "osm",
        "buildings",
        "osm_id, kind, residential, geom",
        "osm_id, kind, residential, 'SRID=4326;' || ST_AsText(geom, 7) AS geom",
        "osm_id",
    ),
    Table("osm_roads", "road_nodes", "id, geom", "id, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "id"),
    Table(
        "osm_roads",
        "road_edges",
        "u, v, length_m, speed_kph, highway, geom",
        "u, v, length_m, speed_kph, highway, 'SRID=4326;' || ST_AsText(geom, 7) AS geom",
        "id",
    ),
)
TABLE_NAMES = tuple(t.name for t in TABLES)


def _resource(name: str):
    return resources.files(__package__).joinpath(SNAPSHOT_DIR, name)


def available() -> bool:
    return _resource("meta.json").is_file()


def meta() -> dict:
    return json.loads(_resource("meta.json").read_text(encoding="utf-8"))


def load() -> None:
    """Fills the empty tables from the snapshot; tables that already hold data are left alone."""
    info = meta()
    for source in dict.fromkeys(t.source for t in TABLES):
        with db.connect() as conn:
            empty = [
                t for t in TABLES
                if t.source == source
                and not conn.execute(f"SELECT EXISTS (SELECT 1 FROM {t.name}) AS present").fetchone()["present"]
            ]
        if empty:
            _load_source(source, empty, info)


def _load_source(source: str, tables: list[Table], info: dict) -> None:
    as_of = datetime.fromisoformat(info["as_of"][source])
    counts = info["counts"]
    with tracked(source) as result, db.connect() as conn:
        for table in tables:
            with (
                _resource(f"{table.name}.csv.gz").open("rb") as raw,
                gzip.open(raw) as rows,
                conn.cursor().copy(f"COPY {table.name} ({table.columns}) FROM STDIN (FORMAT csv, HEADER)") as copy,
            ):
                while chunk := rows.read(1 << 20):
                    copy.write(chunk)
        result["as_of"] = as_of
        if source == "osm":
            summary = f"{counts['pharmacies']} аптеки, {counts['restaurants']} ресторанта, {counts['buildings']} сгради"
        else:
            result["records"] = counts["road_edges"]
            summary = f"{counts['road_nodes']} възела и {counts['road_edges']} отсечки"
        result["message"] = f"Моментна снимка от {as_of:%d.%m.%Y}: {summary}"
        log.info("Loaded %s snapshot from %s into %s", source, as_of.isoformat(), ", ".join(t.name for t in tables))


def export(target: Path) -> dict:
    target.mkdir(exist_ok=True)
    counts = {}
    with db.connect() as conn:
        as_of = {}
        for source in dict.fromkeys(t.source for t in TABLES):
            row = conn.execute("SELECT last_success FROM data_sources WHERE key = %s", (source,)).fetchone()
            if not row or not row["last_success"]:
                raise RuntimeError(f"No successful {source} load to export")
            as_of[source] = row["last_success"].astimezone(timezone.utc).isoformat(timespec="seconds")
        for table in TABLES:
            counts[table.name] = conn.execute(f"SELECT count(*) AS n FROM {table.name}").fetchone()["n"]
            if counts[table.name] == 0:
                raise RuntimeError(f"Table {table.name} is empty")
            # mtime=0 keeps the files byte-identical when the data hasn't changed.
            with (
                gzip.GzipFile(target / f"{table.name}.csv.gz", "wb", mtime=0) as out,
                conn.cursor().copy(
                    f"COPY (SELECT {table.select} FROM {table.name} ORDER BY {table.order}) TO STDOUT (FORMAT csv, HEADER)"
                ) as copy,
            ):
                for chunk in copy:
                    out.write(chunk)
    info = {
        "as_of": as_of,
        "source": f"OpenStreetMap via Overpass API, Sofia relation {SOFIA_RELATION_ID}",
        "licence": "ODbL 1.0",
        "attribution": "© OpenStreetMap contributors",
        "counts": counts,
    }
    (target / "meta.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return info


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(export(Path(__file__).with_name(SNAPSHOT_DIR)), ensure_ascii=False, indent=2))
