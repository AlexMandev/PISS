import logging
import os

import osmnx as ox
from shapely import wkt

from ..common import db
from ..common.config import settings
from ..common.http import SourceUnavailable
from .sources import tracked

log = logging.getLogger(__name__)

# Bulgarian road traffic act: 50 km/h in built-up areas unless signed otherwise; used when OSM has no maxspeed.
DEFAULT_SPEEDS_KPH = {
    "motorway": 120,
    "motorway_link": 60,
    "trunk": 80,
    "trunk_link": 50,
    "primary": 50,
    "primary_link": 40,
    "secondary": 50,
    "secondary_link": 40,
    "tertiary": 40,
    "tertiary_link": 30,
    "unclassified": 40,
    "residential": 30,
    "living_street": 20,
    "service": 20,
}
FALLBACK_SPEED_KPH = 30


def _configure_osmnx() -> None:
    ox.settings.use_cache = True
    ox.settings.cache_folder = os.path.join(settings.data_dir, "osmnx-cache")
    ox.settings.http_user_agent = settings.user_agent
    ox.settings.overpass_rate_limit = False
    ox.settings.requests_timeout = 600
    ox.settings.log_console = False


def download_graph(boundary):
    _configure_osmnx()
    errors = []
    for _ in range(2):
        for interpreter in settings.overpass_urls:
            ox.settings.overpass_url = interpreter.rsplit("/", 1)[0]
            try:
                return ox.graph_from_polygon(boundary, network_type="drive", simplify=True, retain_all=False)
            except Exception as exc:  # noqa: BLE001 - mirrors fail in many different ways
                log.warning("OSMnx via %s failed: %s", ox.settings.overpass_url, exc)
                errors.append(f"{ox.settings.overpass_url}: {exc}")
    raise SourceUnavailable("; ".join(errors[-4:]))


def load_roads() -> None:
    with tracked("osm_roads") as result:
        row = db.fetch_one("SELECT ST_AsText(geom) AS wkt FROM boundary WHERE id = 1")
        if row is None:
            raise RuntimeError("Няма заредена граница на София")
        graph = download_graph(wkt.loads(row["wkt"]))
        graph = ox.truncate.largest_component(graph, strongly=True)
        graph = ox.add_edge_speeds(graph, hwy_speeds=DEFAULT_SPEEDS_KPH, fallback=FALLBACK_SPEED_KPH)
        nodes, edges = ox.graph_to_gdfs(graph)
        edges = edges.reset_index()
        with db.connect() as conn:
            conn.execute("TRUNCATE road_nodes, road_edges RESTART IDENTITY")
            with conn.cursor().copy("COPY road_nodes (id, geom) FROM STDIN") as copy:
                for node_id, node in nodes.iterrows():
                    copy.write_row((int(node_id), f"SRID=4326;POINT({node['x']} {node['y']})"))
            with conn.cursor().copy("COPY road_edges (u, v, length_m, speed_kph, highway, geom) FROM STDIN") as copy:
                for edge in edges.itertuples(index=False):
                    highway = edge.highway[0] if isinstance(edge.highway, list) else edge.highway
                    copy.write_row(
                        (int(edge.u), int(edge.v), float(edge.length), float(edge.speed_kph), highway, f"SRID=4326;{edge.geometry.wkt}")
                    )
        result["records"] = len(edges)
        result["message"] = f"{len(nodes)} възела и {len(edges)} отсечки (най-голям силно свързан компонент)"
        log.info("Loaded road graph: %d nodes, %d edges", len(nodes), len(edges))
