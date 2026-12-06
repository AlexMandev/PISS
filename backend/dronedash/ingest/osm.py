import logging

from shapely import make_valid
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

from ..common import db
from ..common.config import SOFIA_RELATION_ID
from ..common.http import overpass
from .sources import report_issue, tracked

log = logging.getLogger(__name__)

AREA = f"rel({SOFIA_RELATION_ID});map_to_area->.sofia;"
RESIDENTIAL_KINDS = {
    "apartments", "residential", "house", "detached", "semidetached_house",
    "terrace", "dormitory", "bungalow", "farm",
}
FOOD_AMENITIES = ("restaurant", "fast_food")


def to_multipolygon(geom: BaseGeometry) -> MultiPolygon | None:
    geom = make_valid(geom)
    polygons = []
    if isinstance(geom, Polygon):
        polygons = [geom]
    elif hasattr(geom, "geoms"):
        polygons = [g for g in geom.geoms if isinstance(g, Polygon)]
        for g in geom.geoms:
            if isinstance(g, MultiPolygon):
                polygons.extend(g.geoms)
    polygons = [p for p in polygons if not p.is_empty and p.area > 0]
    return MultiPolygon(polygons) if polygons else None


def _line(points: list[dict]) -> LineString | None:
    coords = [(p["lon"], p["lat"]) for p in points if p]
    return LineString(coords) if len(coords) >= 2 else None


def relation_polygon(element: dict) -> MultiPolygon | None:
    outers, inners = [], []
    for member in element.get("members", []):
        if member.get("type") != "way" or "geometry" not in member:
            continue
        line = _line(member["geometry"])
        if line is not None:
            (inners if member.get("role") == "inner" else outers).append(line)
    if not outers:
        return None
    shape = unary_union(list(polygonize(unary_union(outers))))
    if inners:
        shape = shape.difference(unary_union(list(polygonize(unary_union(inners)))))
    return to_multipolygon(shape)


def way_polygon(element: dict) -> MultiPolygon | None:
    line = _line(element.get("geometry", []))
    if line is None or len(line.coords) < 4 or not line.is_closed:
        return None
    return to_multipolygon(Polygon(line.coords))


def element_point(element: dict) -> Point | None:
    if "lat" in element:
        return Point(element["lon"], element["lat"])
    if "center" in element:
        return Point(element["center"]["lon"], element["center"]["lat"])
    return None


def load_boundaries() -> None:
    with tracked("osm") as result:
        data = overpass(
            f"[out:json][timeout:300];rel({SOFIA_RELATION_ID});out geom;"
            f"{AREA}rel(area.sofia)[\"boundary\"=\"administrative\"][\"admin_level\"=\"6\"];out geom;"
        )
        city = next(e for e in data["elements"] if e["id"] == SOFIA_RELATION_ID)
        city_geom = relation_polygon(city)
        if city_geom is None:
            raise ValueError("Границата на Столична община не може да бъде построена")
        districts = []
        for e in data["elements"]:
            if e["id"] == SOFIA_RELATION_ID:
                continue
            geom = relation_polygon(e)
            if geom is None:
                continue
            districts.append((e["id"], e["tags"].get("name", str(e["id"])), geom))
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO boundary (id, name, geom) VALUES (1, %s, ST_GeomFromText(%s, 4326))
                ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, geom = EXCLUDED.geom
                """,
                ("Столична община", city_geom.wkt),
            )
            for osm_id, name, geom in districts:
                conn.execute(
                    """
                    INSERT INTO districts (osm_id, name, geom) VALUES (%s, %s, ST_GeomFromText(%s, 4326))
                    ON CONFLICT (osm_id) DO UPDATE SET name = EXCLUDED.name, geom = EXCLUDED.geom
                    """,
                    (osm_id, name, geom.wkt),
                )
        result["records"] = len(districts)
        result["message"] = f"Граница и {len(districts)} района"
        log.info("Loaded Sofia boundary and %d districts", len(districts))


def load_pois() -> None:
    with tracked("osm") as result:
        pharmacies = overpass(f'[out:json][timeout:300];{AREA}nwr["amenity"="pharmacy"](area.sofia);out center tags;')
        food = overpass(
            f'[out:json][timeout:300];{AREA}nwr["amenity"~"^({"|".join(FOOD_AMENITIES)})$"](area.sofia);out center tags;'
        )
        with db.connect() as conn:
            conn.execute("DELETE FROM pharmacies")
            conn.execute("DELETE FROM restaurants")
            n_ph = _insert_pois(conn, pharmacies["elements"], "pharmacies")
            n_food = _insert_pois(conn, food["elements"], "restaurants")
        result["message"] = f"{n_ph} аптеки, {n_food} ресторанта"
        log.info("Loaded %d pharmacies, %d restaurants", n_ph, n_food)


def _insert_pois(conn, elements: list[dict], table: str) -> int:
    count = 0
    for e in elements:
        point = element_point(e)
        osm_id = f"{e['type'][0]}{e['id']}"
        if point is None:
            report_issue(conn, "osm", osm_id, "Обект без координати", "пропуснат")
            continue
        tags = e.get("tags", {})
        name = tags.get("name") or tags.get("brand")
        if table == "pharmacies":
            conn.execute(
                "INSERT INTO pharmacies (osm_id, name, geom) VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                (osm_id, name or "Аптека", point.x, point.y),
            )
        else:
            conn.execute(
                "INSERT INTO restaurants (osm_id, name, amenity, geom) VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                (osm_id, name or "Заведение", tags.get("amenity", "restaurant"), point.x, point.y),
            )
        count += 1
    return count


def _district_buildings_query(district_osm_id: str) -> str:
    return (
        f'[out:json][timeout:300];rel({district_osm_id});map_to_area->.d;'
        '(way["landuse"="residential"](area.d);rel["landuse"="residential"](area.d););out geom;'
        'way["building"](area.d);convert b ::id=id(),::geom=center(geom()),building=t["building"];out geom;'
    )


def load_buildings() -> None:
    """Loads building centroids and residential areas one district at a time.

    A single query for the whole city is often refused by overloaded public Overpass servers,
    while per-district queries finish in under a minute.
    """
    with tracked("osm") as result:
        districts = db.fetch_all("SELECT osm_id, name FROM districts ORDER BY osm_id")
        if not districts:
            raise RuntimeError("Няма заредени райони на София")
        areas: dict[str, dict] = {}
        buildings: dict[int, dict] = {}
        for i, district in enumerate(districts, 1):
            data = overpass(_district_buildings_query(district["osm_id"]))
            for e in data["elements"]:
                if e["type"] == "b":
                    buildings[e["id"]] = e
                else:
                    areas[f"{e['type'][0]}{e['id']}"] = e
            log.info("Buildings: %s done (%d/%d), %d so far", district["name"], i, len(districts), len(buildings))
        with db.connect() as conn:
            conn.execute("DELETE FROM residential_areas")
            n_areas = 0
            for osm_id, e in areas.items():
                geom = relation_polygon(e) if e["type"] == "relation" else way_polygon(e)
                if geom is None:
                    report_issue(conn, "osm", osm_id, "Невалидна геометрия на жилищна зона", "пропусната")
                    continue
                conn.execute(
                    "INSERT INTO residential_areas (osm_id, geom) VALUES (%s, ST_GeomFromText(%s, 4326)) ON CONFLICT DO NOTHING",
                    (osm_id, geom.wkt),
                )
                n_areas += 1
            conn.execute("DELETE FROM buildings")
            n_buildings = 0
            with conn.cursor().copy("COPY buildings (osm_id, kind, residential, geom) FROM STDIN") as copy:
                for e in buildings.values():
                    geometry = e.get("geometry") or {}
                    coords = geometry.get("coordinates")
                    if not coords:
                        continue
                    kind = e.get("tags", {}).get("building", "yes")
                    copy.write_row(
                        (f"w{e['id']}", kind, kind in RESIDENTIAL_KINDS, f"SRID=4326;POINT({coords[0]} {coords[1]})")
                    )
                    n_buildings += 1
            conn.execute(
                """
                UPDATE buildings b SET residential = true
                WHERE b.kind = 'yes' AND EXISTS (
                    SELECT 1 FROM residential_areas r WHERE ST_Contains(r.geom, b.geom))
                """
            )
        result["message"] = f"{n_buildings} сгради, {n_areas} жилищни зони"
        log.info("Loaded %d buildings and %d residential areas", n_buildings, n_areas)
