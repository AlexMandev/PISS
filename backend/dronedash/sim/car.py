import hashlib
import io
import logging

import numpy as np
from scipy.sparse.csgraph import dijkstra

from ..common import db
from ..common.config import CAR, congestion_factor
from .demand import Order
from .world import World

log = logging.getLogger(__name__)

SNAP_SPEED_MS = 20 / 3.6
CHUNK = 64


def drive(world: World, origins: np.ndarray, targets: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Free-flow seconds and metres of the fastest road route for each origin→target pair."""
    roads = world.roads
    snap_o, origin_nodes = roads.tree.query(origins)
    snap_t, target_nodes = roads.tree.query(targets)
    seconds = np.zeros(len(origins))
    metres = np.zeros(len(origins))
    unique = np.unique(origin_nodes)
    for start in range(0, len(unique), CHUNK):
        sources = unique[start:start + CHUNK]
        dist, pred = dijkstra(roads.time_s, indices=sources, return_predecessors=True)
        row_of = {int(s): r for r, s in enumerate(sources)}
        pairs_from, pairs_to, owner = [], [], []
        for k in np.flatnonzero(np.isin(origin_nodes, sources)):
            row = row_of[int(origin_nodes[k])]
            node = int(target_nodes[k])
            seconds[k] = dist[row, node]
            while pred[row, node] >= 0:
                prev = int(pred[row, node])
                pairs_from.append(prev)
                pairs_to.append(node)
                owner.append(k)
                node = prev
        if pairs_from:
            lengths = np.asarray(roads.length_m[np.array(pairs_from), np.array(pairs_to)]).ravel()
            np.add.at(metres, np.array(owner), lengths)
    unreachable = ~np.isfinite(seconds)
    seconds[unreachable] = np.nan
    metres[unreachable] = np.nan
    snap = snap_o + snap_t
    return seconds + snap / SNAP_SPEED_MS, metres + snap


def courier_minutes(drive_s: float, hour: int) -> float:
    return (CAR.approach_s + CAR.pickup_handling_s + drive_s * congestion_factor(hour) + CAR.handover_s) / 60


def car_trips(world: World, orders: list[Order]) -> tuple[np.ndarray, np.ndarray]:
    origins = np.array([o.pickup for o in orders])
    targets = np.array([o.customer for o in orders])
    key = hashlib.sha1(f"{world.version}|".encode() + origins.tobytes() + targets.tobytes()).hexdigest()
    row = db.fetch_one("SELECT payload FROM car_cache WHERE key = %s", (key,))
    if row:
        data = np.load(io.BytesIO(bytes(row["payload"])))
        return data["seconds"], data["metres"]
    seconds, metres = drive(world, origins, targets)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, seconds=seconds, metres=metres)
    db.execute(
        "INSERT INTO car_cache (key, payload) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET payload = EXCLUDED.payload",
        (key, buffer.getvalue()),
    )
    return seconds, metres
