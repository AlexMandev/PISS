from dataclasses import dataclass

import numpy as np

from ..common.config import DEMAND_CELL_M, DEMAND_LEVELS, PICKUP_CHOICES, PICKUP_PHARMACY_SHARE, RESTAURANT_RADIUS_M
from .world import World

Coord = tuple[float, float]


@dataclass
class Order:
    id: int
    t: float
    customer: Coord
    kind: str
    pickup_index: int
    pickup: Coord
    pickup_name: str

    @property
    def hour(self) -> int:
        return min(int(self.t // 3600), 23)


def order_times(level: str, rng: np.random.Generator) -> np.ndarray:
    spec = DEMAND_LEVELS[level]
    profile = np.array(spec.hourly_profile) / sum(spec.hourly_profile)
    counts = rng.poisson(spec.orders_per_day * profile)
    times = np.concatenate([h * 3600 + rng.uniform(0, 3600, c) for h, c in enumerate(counts)])
    return np.sort(times)


def sample_orders(world: World, rng: np.random.Generator, times: np.ndarray, first_id: int = 1) -> list[Order]:
    n = len(times)
    if n == 0:
        return []
    weights = world.cells_pop / world.cells_pop.sum()
    cells = rng.choice(len(weights), size=n, p=weights)
    customers = world.cells_xy[cells] + rng.uniform(-DEMAND_CELL_M / 2, DEMAND_CELL_M / 2, (n, 2))
    is_pharmacy = rng.random(n) < PICKUP_PHARMACY_SHARE
    choice = rng.integers(0, PICKUP_CHOICES, n)
    orders = []
    picks = np.zeros(n, dtype=int)
    if is_pharmacy.any():
        _, idx = world.pickups["pharmacy"].tree.query(customers[is_pharmacy], k=PICKUP_CHOICES)
        picks[is_pharmacy] = idx[np.arange(is_pharmacy.sum()), choice[is_pharmacy]]
    restaurants = world.pickups["restaurant"]
    for k in np.flatnonzero(~is_pharmacy):
        nearby = restaurants.tree.query_ball_point(customers[k], RESTAURANT_RADIUS_M)
        picks[k] = rng.choice(sorted(nearby)) if nearby else restaurants.tree.query(customers[k])[1]
    for k in range(n):
        kind = "pharmacy" if is_pharmacy[k] else "restaurant"
        source = world.pickups[kind]
        orders.append(
            Order(
                id=first_id + k,
                t=float(times[k]),
                customer=(float(customers[k, 0]), float(customers[k, 1])),
                kind=kind,
                pickup_index=int(picks[k]),
                pickup=(float(source.xy[picks[k], 0]), float(source.xy[picks[k], 1])),
                pickup_name=source.names[picks[k]],
            )
        )
    return orders


def generate_orders(world: World, level: str, seed: int) -> list[Order]:
    """The same seed and demand level always give the same orders, so scenarios are comparable."""
    rng = np.random.default_rng(seed)
    return sample_orders(world, rng, order_times(level, rng))
