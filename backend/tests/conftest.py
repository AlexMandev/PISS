import numpy as np
import pytest
from scipy.spatial import cKDTree
from shapely.geometry import box

from dronedash.common.config import DEMAND_CELL_M, RESIDENTIAL_CELL_M
from dronedash.sim.model import HubSpec, LockerSpec, Network
from dronedash.sim.routing import Router
from dronedash.sim.world import Pickups, ResidentialMask, World

X0, Y0 = 690_000.0, 4_725_000.0
SIZE_M = 8_000.0
ZONE = box(X0 + 3_500, Y0 + 3_500, X0 + 4_500, Y0 + 4_500)


def _pickups(kind: str, points: list[tuple[float, float]]) -> Pickups:
    xy = np.array(points)
    return Pickups(kind, xy, [f"{kind} {i}" for i in range(len(xy))], cKDTree(xy))


def make_world(no_fly=ZONE) -> World:
    """8×8 km square in UTM 34N near Sofia with one 1 km geozone in the middle and uniform population."""
    bounds = (X0, Y0, X0 + SIZE_M, Y0 + SIZE_M)
    steps = np.arange(DEMAND_CELL_M / 2, SIZE_M, DEMAND_CELL_M)
    gx, gy = np.meshgrid(X0 + steps, Y0 + steps, indexing="ij")
    cells = np.column_stack([gx.ravel(), gy.ravel()])
    pharmacies = [(X0 + x, Y0 + y) for x in (1_000, 4_000, 7_000) for y in (1_000, 4_000, 7_000) if (x, y) != (4_000, 4_000)]
    restaurants = [(X0 + x, Y0 + y) for x in (2_000, 6_000) for y in (2_000, 6_000)]
    grid = np.zeros((int(SIZE_M // RESIDENTIAL_CELL_M), int(SIZE_M // RESIDENTIAL_CELL_M)), dtype=bool)
    grid[: grid.shape[0] // 2] = True
    return World(
        version="test",
        bounds=bounds,
        no_fly=no_fly,
        zones=[],
        router=Router(no_fly, bounds),
        cells_xy=cells,
        cells_lonlat=np.zeros_like(cells),
        cells_pop=np.full(len(cells), 100.0),
        cells_district=np.zeros(len(cells), dtype=int),
        districts={0: {"name": "Район Тестов"}},
        pickups={"pharmacy": _pickups("pharmacy", pharmacies), "restaurant": _pickups("restaurant", restaurants)},
        residential=ResidentialMask(X0, Y0, RESIDENTIAL_CELL_M, grid),
    )


@pytest.fixture(scope="session")
def world() -> World:
    return make_world()


@pytest.fixture
def network(world) -> Network:
    hubs = [
        HubSpec(1, "H1", "Хъб запад", (X0 + 2_000, Y0 + 4_000), 3),
        HubSpec(2, "H2", "Хъб изток", (X0 + 6_000, Y0 + 4_000), 3),
    ]
    lockers = [
        LockerSpec(i + 1, f"L{i + 1:02d}", f"Шкафче {i + 1}", (X0 + x, Y0 + y))
        for i, (x, y) in enumerate([(1_500, 1_500), (1_500, 6_500), (6_500, 1_500), (6_500, 6_500), (2_500, 4_000)])
    ]
    return Network(world, hubs, lockers)
