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
from .sources import tracked

log = logging.getLogger(__name__)

SNAPSHOT_DIR = "osm_snapshot"


@dataclass(frozen=True)
class Table:
    name: str
    columns: str
    select: str
    order: str


TABLES = (
    Table("boundary", "id, name, geom", "id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "id"),
    Table("districts", "osm_id, name, geom", "osm_id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table("pharmacies", "osm_id, name, geom", "osm_id, name, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table(
        "restaurants",
        "osm_id, name, amenity, geom",
        "osm_id, name, amenity, 'SRID=4326;' || ST_AsText(geom, 7) AS geom",
        "osm_id",
    ),
    Table("residential_areas", "osm_id, geom", "osm_id, 'SRID=4326;' || ST_AsText(geom, 7) AS geom", "osm_id"),
    Table(
        "buildings",
        "osm_id, kind, residential, geom",
        "osm_id, kind, residential, 'SRID=4326;' || ST_AsText(geom, 7) AS geom",
        "osm_id",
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
    """Fills the empty OSM tables from the snapshot; tables that already hold data are left alone."""
    info = meta()
    as_of = datetime.fromisoformat(info["as_of"])
    with tracked("osm") as result:
        loaded = []
        with db.connect() as conn:
            for table in TABLES:
                if conn.execute(f"SELECT EXISTS (SELECT 1 FROM {table.name}) AS present").fetchone()["present"]:
                    continue
                with (
                    _resource(f"{table.name}.csv.gz").open("rb") as raw,
                    gzip.open(raw) as rows,
                    conn.cursor().copy(f"COPY {table.name} ({table.columns}) FROM STDIN (FORMAT csv, HEADER)") as copy,
                ):
                    while chunk := rows.read(1 << 20):
                        copy.write(chunk)
                loaded.append(table.name)
        counts = info["counts"]
        result["as_of"] = as_of
        result["message"] = (
            f"Моментна снимка от {as_of:%d.%m.%Y}: {counts['pharmacies']} аптеки, "
            f"{counts['restaurants']} ресторанта, {counts['buildings']} сгради"
        )
        log.info("Loaded OSM snapshot from %s into %s", info["as_of"], ", ".join(loaded))


def export(target: Path) -> dict:
    target.mkdir(exist_ok=True)
    counts = {}
    with db.connect() as conn:
        row = conn.execute("SELECT last_success FROM data_sources WHERE key = 'osm'").fetchone()
        if not row or not row["last_success"]:
            raise RuntimeError("No successful OSM load to export")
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
        "as_of": row["last_success"].astimezone(timezone.utc).isoformat(timespec="seconds"),
        "source": "OpenStreetMap via Overpass API, Sofia relation 1739543",
        "licence": "ODbL 1.0",
        "attribution": "© OpenStreetMap contributors",
        "counts": counts,
    }
    (target / "meta.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return info


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(export(Path(__file__).with_name(SNAPSHOT_DIR)), ensure_ascii=False, indent=2))
