import math
from dataclasses import dataclass

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.prepared import prep

from ..common.config import ROUTE_CLEARANCE_M, ROUTE_GRID_M

Coord = tuple[float, float]

_NEIGHBOURS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


@dataclass(frozen=True)
class Route:
    points: tuple[Coord, ...]
    length_m: float
    rerouted: bool


def _length(points: list[Coord]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


class Router:
    """Plans flight paths in a metric CRS that keep ROUTE_CLEARANCE_M away from no-fly zones.

    Every flight leg starts or ends at a hub or a locker ("anchor"), so a shortest-path field is
    computed once per anchor on a grid and reused for all legs that touch it.
    """

    def __init__(self, no_fly: BaseGeometry | None, bounds: tuple[float, float, float, float],
                 cell_m: float = ROUTE_GRID_M, clearance_m: float = ROUTE_CLEARANCE_M):
        self.cell = cell_m
        self.empty = no_fly is None or no_fly.is_empty
        self.zone = None if self.empty else no_fly
        self.keep_out = None if self.empty else no_fly.buffer(clearance_m)
        self._zone_prepared = None if self.empty else prep(self.zone)
        self._keep_out_prepared = None if self.empty else prep(self.keep_out)
        self._fields: dict[Coord, tuple[np.ndarray, np.ndarray]] = {}
        self._cache: dict[tuple[Coord, Coord], Route | None] = {}
        if not self.empty:
            self._build_grid(bounds, clearance_m)

    def _build_grid(self, bounds, clearance_m: float) -> None:
        x0, y0, x1, y1 = bounds
        self.x0, self.y0 = x0, y0
        self.nx = int(math.ceil((x1 - x0) / self.cell)) + 1
        self.ny = int(math.ceil((y1 - y0) / self.cell)) + 1
        xs = x0 + np.arange(self.nx) * self.cell
        ys = y0 + np.arange(self.ny) * self.cell
        gx, gy = np.meshgrid(xs, ys, indexing="ij")
        grid_keep_out = self.zone.buffer(clearance_m + self.cell * 0.75)
        self.blocked = shapely.contains_xy(grid_keep_out, gx.ravel(), gy.ravel()).reshape(self.nx, self.ny)

        index = np.arange(self.nx * self.ny).reshape(self.nx, self.ny)
        rows, cols, weights = [], [], []
        free = ~self.blocked
        for di, dj in _NEIGHBOURS:
            i0, i1 = max(0, -di), self.nx - max(0, di)
            j0, j1 = max(0, -dj), self.ny - max(0, dj)
            src = index[i0:i1, j0:j1]
            dst = index[i0 + di:i1 + di, j0 + dj:j1 + dj]
            ok = free.ravel()[src.ravel()] & free.ravel()[dst.ravel()]
            rows.append(src.ravel()[ok])
            cols.append(dst.ravel()[ok])
            weights.append(np.full(ok.sum(), self.cell * math.hypot(di, dj)))
        n = self.nx * self.ny
        self.graph = coo_matrix(
            (np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)
        ).tocsr()

    def in_no_fly(self, p: Coord) -> bool:
        return not self.empty and self._zone_prepared.contains(Point(p))

    def is_clear(self, a: Coord, b: Coord) -> bool:
        return self.empty or not self._keep_out_prepared.intersects(LineString([a, b]))

    def _cell_of(self, p: Coord) -> int | None:
        i = int(round((p[0] - self.x0) / self.cell))
        j = int(round((p[1] - self.y0) / self.cell))
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            return None
        if not self.blocked[i, j]:
            return i * self.ny + j
        best, best_d = None, math.inf
        for r in range(1, 4):
            for ii in range(max(0, i - r), min(self.nx, i + r + 1)):
                for jj in range(max(0, j - r), min(self.ny, j + r + 1)):
                    if not self.blocked[ii, jj]:
                        d = math.hypot(ii - i, jj - j)
                        if d < best_d:
                            best, best_d = ii * self.ny + jj, d
            if best is not None:
                return best
        return None

    def _centre(self, cell: int) -> Coord:
        i, j = divmod(cell, self.ny)
        return (self.x0 + i * self.cell, self.y0 + j * self.cell)

    def _field(self, anchor: Coord):
        if anchor not in self._fields:
            cell = self._cell_of(anchor)
            if cell is None:
                self._fields[anchor] = None
            else:
                dist, pred = dijkstra(self.graph, directed=False, indices=cell, return_predecessors=True)
                self._fields[anchor] = (dist, pred)
        return self._fields[anchor]

    def _smooth(self, points: list[Coord]) -> list[Coord]:
        out = [points[0]]
        i = 0
        while i < len(points) - 1:
            j = i + 1
            while j + 1 < len(points) and self.is_clear(points[i], points[j + 1]):
                j += 1
            out.append(points[j])
            i = j
        return out

    def _detour(self, anchor: Coord, other: Coord) -> list[Coord] | None:
        field = self._field(anchor)
        start = self._cell_of(other)
        if field is None or start is None:
            return None
        dist, pred = field
        if not np.isfinite(dist[start]):
            return None
        cells = [start]
        while pred[cells[-1]] >= 0:
            cells.append(int(pred[cells[-1]]))
        return [other] + [self._centre(c) for c in cells] + [anchor]

    def route(self, a: Coord, b: Coord, anchor: Coord | None = None) -> Route | None:
        """Returns None if no route avoids the no-fly zones. `anchor` (a or b) is the hub or locker end."""
        key = (a, b)
        if key in self._cache:
            return self._cache[key]
        if self.is_clear(a, b):
            result = Route((a, b), math.dist(a, b), False)
        else:
            anchor = anchor or b
            other = a if anchor == b else b
            path = self._detour(anchor, other)
            if path is None:
                result = None
            else:
                if anchor == a:
                    path.reverse()
                path = self._smooth(path)
                result = Route(tuple(path), _length(path), True)
        self._cache[key] = result
        return result


def sample_path(points: tuple[Coord, ...], step_m: float) -> np.ndarray:
    """Points every step_m along a polyline (used for overflight statistics)."""
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(seg // step_m))
        t = (np.arange(n) + 0.5) / n
        out.append(np.column_stack([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t]))
    return np.vstack(out) if out else np.empty((0, 2))


def position_along(points: tuple[Coord, ...], distance_m: float) -> Coord:
    remaining = distance_m
    for a, b in zip(points, points[1:]):
        seg = math.dist(a, b)
        if remaining <= seg:
            t = remaining / seg if seg else 0.0
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        remaining -= seg
    return points[-1]
