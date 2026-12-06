"""Greedy locker placement: the candidate that adds the most residents with delivery within 15 minutes."""
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy

from ..common.config import COVERAGE_MINUTES, LOCKER_RADIUS_M
from ..common.geo import to_wgs84
from ..network.seed import short_district
from ..sim.kpi import Coverage, PickupIndex, coverage, locker_minutes
from ..sim.model import LockerSpec, Network
from ..sim.world import World

MIN_SPACING_M = 500.0
EXACT_CHECKS = 40


@dataclass
class LockerProposal:
    lon: float
    lat: float
    xy: tuple[float, float]
    minutes: float
    gain_pop: float
    district: str | None


def _nearest_distance(points: np.ndarray, targets: list[tuple[float, float]]) -> np.ndarray:
    if not targets:
        return np.full(len(points), np.inf)
    return cKDTree(np.array(targets)).query(points)[0]


def _gain(world: World, candidate_xy, cells: np.ndarray, covered: np.ndarray, current_dist: np.ndarray) -> tuple[float, np.ndarray]:
    """Uncovered residents within 1 km that would switch to the candidate (it is their nearest locker)."""
    d = np.linalg.norm(world.cells_xy[cells] - np.asarray(candidate_xy), axis=1)
    switching = cells[d < current_dist[cells]]
    gained = switching[~covered[switching]]
    return float(world.cells_pop[gained].sum()), gained


def propose_lockers(world: World, network: Network, hub_wait_min: dict[str, float], count: int = 3) -> tuple[list[LockerProposal], Coverage]:
    """Greedy picks; once a candidate's delivery time is within 15 min, every cell that switches to it is covered,
    so the population bound is exact and only the top bounds need the (slower) flight-time check."""
    pickups = PickupIndex(world)
    cover = coverage(world, network, hub_wait_min, pickups)
    xy = world.cells_xy
    tree = cKDTree(xy)
    allowed = np.ones(len(xy), bool) if world.no_fly is None else ~contains_xy(world.no_fly, xy[:, 0], xy[:, 1])
    base = [l.xy for l in network.lockers]
    base_dist = _nearest_distance(xy, base)

    chosen: list[tuple[tuple[float, float], float]] = []
    covered, current_dist = cover.covered.copy(), base_dist.copy()
    for step in range(count):
        spaced = _nearest_distance(xy, base + [c for c, _ in chosen]) >= MIN_SPACING_M
        candidates = np.flatnonzero(allowed & spaced)
        if not len(candidates):
            break
        neighbours = [np.asarray(n, dtype=int) for n in tree.query_ball_point(xy[candidates], LOCKER_RADIUS_M)]
        bounds = np.array([_gain(world, xy[c], n, covered, current_dist)[0] for c, n in zip(candidates, neighbours)])
        best = None
        for n in np.argsort(-bounds)[:EXACT_CHECKS]:
            if bounds[n] <= 0 or (best is not None and bounds[n] <= best[2]):
                break
            spec = LockerSpec(0, f"NEW{step}", "кандидат", (float(xy[candidates[n], 0]), float(xy[candidates[n], 1])))
            minutes = locker_minutes(world, network, spec, hub_wait_min, pickups)
            if minutes is not None and minutes <= COVERAGE_MINUTES:
                best = (n, spec.xy, bounds[n], minutes)
        if best is None:
            break
        n, point, _, minutes = best
        _, gained = _gain(world, point, neighbours[n], covered, current_dist)
        covered[gained] = True
        current_dist = np.minimum(current_dist, np.linalg.norm(xy - np.asarray(point), axis=1))
        chosen.append((point, minutes))

    proposals = []
    for point, minutes in chosen:
        cells = np.asarray(tree.query_ball_point(point, LOCKER_RADIUS_M), dtype=int)
        gain, _ = _gain(world, point, cells, cover.covered, base_dist)
        lon, lat = to_wgs84(*point)
        district_id = int(world.cells_district[tree.query(point)[1]])
        district = world.districts.get(district_id, {}).get("name")
        proposals.append(
            LockerProposal(round(float(lon), 6), round(float(lat), 6), point, round(minutes, 1), gain,
                           short_district(district) if district else None)
        )
    return proposals, cover
