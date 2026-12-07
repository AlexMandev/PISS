import csv
import io
import logging
import time
import zipfile
from collections import defaultdict

import httpx
import numpy as np
from shapely import wkt
from shapely.geometry import Point, Polygon, box
from shapely.ops import transform
from shapely.prepared import prep

from ..common import db
from ..common.config import (
    CRS_EUROSTAT,
    CRS_WGS84,
    DEMAND_CELL_M,
    EUROSTAT_EU_MEMBER,
    EUROSTAT_EU_ZIP,
    settings,
)
from ..common.geo import transformer
from .sources import report_issue, tracked

log = logging.getLogger(__name__)

MAX_MEMBER_BYTES = 2 * 1024**3
MAX_COMPRESSION_RATIO = 100
HIGH_DENSITY_KINDS = {"apartments", "residential", "dormitory"}
HIGH_DENSITY_WEIGHT = 8.0


class HttpRangeFile(io.RawIOBase):
    """Seekable read-only view of a remote file, so zipfile can read one member without downloading the archive."""

    def __init__(self, url: str):
        self.url = url
        self.pos = 0
        self.http = httpx.Client(timeout=120, headers={"User-Agent": settings.user_agent}, follow_redirects=True)
        head = self.http.head(url)
        head.raise_for_status()
        self.size = int(head.headers["content-length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[whence]
        self.pos = base + offset
        return self.pos

    def readinto(self, buffer) -> int:
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buffer), self.size) - 1
        for attempt in range(5):
            try:
                response = self.http.get(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
                if response.status_code == 206:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"Неуспешно изтегляне на байтове {self.pos}-{end}")
        data = response.content
        buffer[: len(data)] = data
        self.pos += len(data)
        return len(data)

    def close(self) -> None:
        self.http.close()
        super().close()


def check_archive(archive: zipfile.ZipFile, member: str) -> zipfile.ZipInfo:
    """Rejects archives with unsafe paths, the wrong member or zip-bomb sized entries before anything is read."""
    infos = archive.infolist()
    for info in infos:
        name = info.filename
        if name.startswith(("/", "\\")) or ".." in name.split("/"):
            raise ValueError(f"Небезопасен път в архива: {name}")
    target = next((i for i in infos if i.filename == member), None)
    if target is None:
        raise ValueError(f"Архивът не съдържа {member}")
    if target.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"{member} е твърде голям ({target.file_size} B)")
    if target.compress_size and target.file_size / target.compress_size > MAX_COMPRESSION_RATIO:
        raise ValueError(f"Подозрително висока степен на компресия за {member}")
    return target


def parse_grid_id(grd_id: str) -> tuple[int, int] | None:
    # Format: CRS3035RES1000mN2683000E4285000 (lower-left corner in EPSG:3035)
    try:
        north = grd_id.index("N")
        east = grd_id.index("E", north)
        return int(grd_id[east + 1:]), int(grd_id[north + 1:east])
    except ValueError:
        return None


def read_sofia_cells(boundary_3035) -> list[tuple[str, int, int, int]]:
    prepared = prep(boundary_3035)
    x0, y0, x1, y1 = boundary_3035.bounds
    cells = []
    with HttpRangeFile(EUROSTAT_EU_ZIP) as remote:
        buffered = io.BufferedReader(remote, buffer_size=8 * 1024 * 1024)
        with zipfile.ZipFile(buffered) as archive:
            check_archive(archive, EUROSTAT_EU_MEMBER)
            with archive.open(EUROSTAT_EU_MEMBER) as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8"))
                for row in reader:
                    if "BG" not in (row.get("CNTR_ID") or "").split("-"):
                        continue
                    corner = parse_grid_id(row["GRD_ID"])
                    if corner is None:
                        continue
                    e, n = corner
                    if e + 1000 < x0 or e > x1 or n + 1000 < y0 or n > y1:
                        continue
                    if not prepared.intersects(box(e, n, e + 1000, n + 1000)):
                        continue
                    cells.append((row["GRD_ID"], int(float(row["T"])), e, n))
    return cells


def load_population() -> None:
    with tracked("eurostat_population") as result:
        row = db.fetch_one("SELECT ST_AsText(geom) AS wkt FROM boundary WHERE id = 1")
        if row is None:
            raise RuntimeError("Няма заредена граница на София")
        to_3035 = transformer(CRS_WGS84, CRS_EUROSTAT)
        boundary_3035 = transform(to_3035.transform, wkt.loads(row["wkt"]))
        cells = read_sofia_cells(boundary_3035)
        to_wgs = transformer(CRS_EUROSTAT, CRS_WGS84)
        total = 0
        with db.connect() as conn:
            conn.execute("DELETE FROM population")
            for grd_id, population, e, n in cells:
                if population < 0:
                    report_issue(conn, "eurostat_population", grd_id, "Поверителна или липсваща стойност", "приета за 0")
                    population = 0
                xs, ys = to_wgs.transform([e, e + 1000, e + 1000, e, e], [n, n, n + 1000, n + 1000, n])
                conn.execute(
                    "INSERT INTO population (grd_id, population, geom) VALUES (%s, %s, ST_GeomFromText(%s, 4326))",
                    (grd_id, population, Polygon(zip(xs, ys)).wkt),
                )
                total += population
        result["records"] = len(cells)
        result["message"] = f"{len(cells)} клетки, {total:,} жители".replace(",", " ")
        log.info("Loaded %d population cells (%d residents)", len(cells), total)
    build_demand_cells()


def build_demand_cells() -> None:
    """Spreads each 1 km census cell over 200 m cells in proportion to the residential buildings in them."""
    to_3035 = transformer(CRS_WGS84, CRS_EUROSTAT)
    to_wgs = transformer(CRS_EUROSTAT, CRS_WGS84)
    with db.connect() as conn:
        cells = conn.execute("SELECT grd_id, population FROM population WHERE population > 0").fetchall()
        buildings = conn.execute(
            "SELECT kind, residential, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM buildings"
        ).fetchall()
        boundary = wkt.loads(conn.execute("SELECT ST_AsText(geom) AS g FROM boundary WHERE id = 1").fetchone()["g"])

    sub = 1000 // DEMAND_CELL_M
    weights: dict[str, np.ndarray] = defaultdict(lambda: np.zeros((2, sub, sub)))
    if buildings:
        lon = np.array([b["lon"] for b in buildings])
        lat = np.array([b["lat"] for b in buildings])
        bx, by = to_3035.transform(lon, lat)
        for b, x, y in zip(buildings, bx, by):
            e, n = int(x // 1000 * 1000), int(y // 1000 * 1000)
            key = f"CRS3035RES1000mN{n}E{e}"
            i, j = int((x - e) // DEMAND_CELL_M), int((y - n) // DEMAND_CELL_M)
            layer = 0 if b["residential"] else 1
            weight = HIGH_DENSITY_WEIGHT if b["kind"] in HIGH_DENSITY_KINDS else 1.0
            weights[key][layer, i, j] += weight

    prepared = prep(boundary)
    rows = []
    for cell in cells:
        corner = parse_grid_id(cell["grd_id"])
        if corner is None:
            continue
        e, n = corner
        w = weights.get(cell["grd_id"])
        grid = None
        if w is not None:
            grid = w[0] if w[0].sum() > 0 else (w[1] if w[1].sum() > 0 else None)
        centres_x = e + (np.arange(sub) + 0.5) * DEMAND_CELL_M
        centres_y = n + (np.arange(sub) + 0.5) * DEMAND_CELL_M
        gx, gy = np.meshgrid(centres_x, centres_y, indexing="ij")
        lon, lat = to_wgs.transform(gx.ravel(), gy.ravel())
        if grid is None:
            inside = np.array([prepared.contains_properly(Point(x, y)) for x, y in zip(lon, lat)])
            grid = inside.reshape(sub, sub).astype(float)
            if grid.sum() == 0:
                grid = np.ones((sub, sub))
        share = grid.ravel() / grid.sum() * cell["population"]
        for value, x, y in zip(share, lon, lat):
            if value > 0:
                rows.append((float(value), x, y))

    with db.connect() as conn:
        conn.execute("DELETE FROM demand_cells")
        with conn.cursor().copy("COPY demand_cells (population, geom) FROM STDIN") as copy:
            for value, x, y in rows:
                copy.write_row((value, f"SRID=4326;POINT({x} {y})"))
        conn.execute(
            """
            UPDATE demand_cells c SET district_id = d.id FROM districts d
            WHERE ST_Contains(d.geom, c.geom)
            """
        )
        conn.execute(
            """
            UPDATE districts d SET population = COALESCE((
                SELECT round(sum(c.population)) FROM demand_cells c WHERE c.district_id = d.id), 0)
            """
        )
    log.info("Built %d demand cells", len(rows))
