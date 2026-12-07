import csv
import gzip
import re

import pytest

from dronedash.ingest import snapshot

POINT = re.compile(r"^SRID=4326;POINT\(([\d.]+) ([\d.]+)\)$")
MINIMUM_ROWS = {
    "boundary": 1, "districts": 24, "pharmacies": 400, "restaurants": 1500, "residential_areas": 500, "buildings": 100_000,
    "road_nodes": 10_000, "road_edges": 30_000,
}
csv.field_size_limit(64 * 1024 * 1024)


def read(table: str) -> tuple[list[str], list[dict]]:
    with snapshot._resource(f"{table}.csv.gz").open("rb") as raw, gzip.open(raw, "rt", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


@pytest.mark.parametrize("table", snapshot.TABLES, ids=lambda t: t.name)
def test_snapshot_table_is_complete(table):
    header, rows = read(table.name)
    assert header == [c.strip() for c in table.columns.split(",")]
    assert len(rows) == snapshot.meta()["counts"][table.name] >= MINIMUM_ROWS[table.name]


@pytest.mark.parametrize("table", ["pharmacies", "restaurants", "buildings", "road_nodes"])
def test_snapshot_points_lie_in_sofia(table):
    for row in read(table)[1]:
        lon, lat = map(float, POINT.match(row["geom"]).groups())
        assert 23.0 < lon < 23.7 and 42.4 < lat < 42.95, row
