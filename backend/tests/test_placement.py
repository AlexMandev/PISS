import math

import numpy as np
from shapely.geometry import Point

from dronedash.network.seed import LOCKER_MIN_SPACING_M, greedy_lockers, weighted_kmedian
from dronedash.scenarios.optimizer import MIN_SPACING_M, propose_lockers
from dronedash.sim.kpi import coverage
from dronedash.sim.model import LockerSpec, Network

from conftest import X0, Y0, ZONE


def test_kmedian_finds_both_population_clusters():
    rng = np.random.default_rng(0)
    west = rng.normal((0, 0), 300, (200, 2))
    east = rng.normal((10_000, 0), 300, (200, 2))
    xy = np.vstack([west, east])

    centres = weighted_kmedian(xy, np.ones(len(xy)), k=2, seed=1, restarts=3)

    centres = centres[np.argsort(centres[:, 0])]
    assert math.dist(centres[0], (0, 0)) < 150
    assert math.dist(centres[1], (10_000, 0)) < 150


def test_greedy_lockers_are_spaced_and_outside_geozones(world):
    chosen = greedy_lockers(world, 6)

    points = world.cells_xy[chosen]
    assert len(chosen) == 6
    assert all(math.dist(a, b) >= LOCKER_MIN_SPACING_M for i, a in enumerate(points) for b in points[i + 1:])
    assert not any(world.router.in_no_fly(tuple(p)) for p in points)


def test_proposed_locker_gain_equals_the_real_coverage_increase(world, network):
    hub_wait = {"H1": 2.0, "H2": 2.0}
    before = coverage(world, network, hub_wait).covered_pop(world)

    proposals, _ = propose_lockers(world, network, hub_wait, count=3)

    assert proposals
    for p in proposals:
        assert min(math.dist(p.xy, l.xy) for l in network.lockers) >= MIN_SPACING_M
        assert not ZONE.contains(Point(p.xy))
        extended = Network(world, network.hubs, network.lockers + [LockerSpec(99, "NEW", "нов", p.xy)])
        after = coverage(world, extended, hub_wait).covered_pop(world)
        assert after - before == p.gain_pop
        assert p.gain_pop > 0
    assert proposals[0].gain_pop >= proposals[-1].gain_pop
    assert X0 <= proposals[0].xy[0] <= X0 + 8_000 and Y0 <= proposals[0].xy[1] <= Y0 + 8_000
