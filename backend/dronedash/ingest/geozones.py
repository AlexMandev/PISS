import logging
import re
from dataclasses import dataclass

from shapely import make_valid
from shapely.geometry import Point, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform

from ..common import db
from ..common.config import BG_BBOX, CAA_MIRROR, CAA_WFS, DRONE
from ..common.geo import geom_to_metric, geom_to_wgs84
from ..common.http import SourceUnavailable, get_json
from .osm import to_multipolygon
from .sources import report_issue, tracked

log = logging.getLogger(__name__)

NO_FLY_RESTRICTIONS = {"PROHIBITED", "REQ_AUTHORISATION"}


@dataclass
class Zone:
    code: str
    name: str
    restriction: str
    purpose: str | None
    lower_m: float | None
    upper_m: float | None
    permanent: bool | None
    message: str | None
    geom: BaseGeometry | None


def is_no_fly(restriction: str, lower_m: float | None, upper_m: float | None) -> bool:
    """A zone blocks our flights if it is prohibited or needs a per-flight authorisation
    and its vertical band overlaps the cruise altitude."""
    if restriction not in NO_FLY_RESTRICTIONS:
        return False
    lower = lower_m or 0.0
    upper = upper_m if upper_m is not None else float("inf")
    return lower < DRONE.cruise_altitude_m and upper > 0


def parse_wfs(data: dict) -> list[Zone]:
    zones = []
    for f in data.get("features", []):
        p = f.get("properties", {})
        match = re.search(r"Identifier:\s*(\d+)", p.get("information") or "") or re.search(r"(\d{7})$", p.get("name") or "")
        code = match.group(1) if match else f"wfs-{p.get('zone_id') or f.get('id')}"
        zones.append(
            Zone(
                code=code,
                name=p.get("name") or code,
                restriction=p.get("restriction_code") or "UNKNOWN",
                purpose=p.get("purpose"),
                lower_m=p.get("vertical_min_agl"),
                upper_m=p.get("vertical_max_agl"),
                permanent=p.get("is_permanent"),
                message=p.get("message"),
                geom=shape(f["geometry"]) if f.get("geometry") else None,
            )
        )
    return zones


def _ed269_geometry(g: dict) -> BaseGeometry | None:
    projection = g.get("horizontalProjection") or {}
    if projection.get("type") == "Circle":
        center = geom_to_metric(Point(projection["center"]))
        return geom_to_wgs84(center.buffer(float(projection["radius"]), quad_segs=16))
    return shape(projection) if projection else None


def parse_ed269(data: dict) -> list[Zone]:
    zones = []
    for f in data.get("features", []):
        geoms = f.get("geometry") or []
        first = geoms[0] if geoms else {}
        applicability = (f.get("applicability") or [{}])[0]
        authority = (f.get("zoneAuthority") or [{}])[0]
        zones.append(
            Zone(
                code=f.get("identifier") or f.get("name"),
                name=f.get("name") or f.get("identifier"),
                restriction=f.get("restriction") or "UNKNOWN",
                purpose=authority.get("purpose"),
                lower_m=first.get("lowerLimit"),
                upper_m=first.get("upperLimit"),
                permanent=applicability.get("permanent") == "YES",
                message=f.get("message"),
                geom=_ed269_geometry(first) if first else None,
            )
        )
    return zones


def _inside_bbox(geom: BaseGeometry, bbox: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = geom.bounds
    return x0 >= bbox[0] and x1 <= bbox[2] and y0 >= bbox[1] and y1 <= bbox[3]


def _swap_xy(geom: BaseGeometry) -> BaseGeometry:
    return transform(lambda x, y, z=None: (y, x), geom)


def validate(zones: list[Zone], conn, source: str) -> list[Zone]:
    swapped_bbox = (BG_BBOX[1], BG_BBOX[0], BG_BBOX[3], BG_BBOX[2])
    valid = []
    for z in zones:
        if z.geom is None or z.geom.is_empty:
            report_issue(conn, source, z.code, "Геозона без геометрия", "пропусната")
            continue
        if not z.geom.is_valid:
            z.geom = make_valid(z.geom)
            if to_multipolygon(z.geom) is None:
                report_issue(conn, source, z.code, "Изродена геометрия (полигон с нулева площ)", "пропусната")
                continue
            report_issue(conn, source, z.code, "Невалидна геометрия", "поправена с make_valid")
        if not _inside_bbox(z.geom, BG_BBOX):
            if _inside_bbox(z.geom, swapped_bbox):
                z.geom = _swap_xy(z.geom)
                report_issue(conn, source, z.code, "Разменени географска ширина и дължина", "координатите са разменени обратно")
            else:
                x0, y0, x1, y1 = z.geom.bounds
                report_issue(
                    conn, source, z.code,
                    f"Геозона извън България ({y0:.3f}, {x0:.3f})",
                    "пропусната",
                )
                continue
        multipolygon = to_multipolygon(z.geom)
        if multipolygon is None:
            report_issue(conn, source, z.code, "Геометрията не е полигон", "пропусната")
            continue
        z.geom = multipolygon
        valid.append(z)
    return valid


def fetch_zones() -> tuple[list[Zone], str]:
    try:
        return parse_wfs(get_json(CAA_WFS, attempts=3, timeout=180)), "WFS ГД ГВА"
    except SourceUnavailable as exc:
        log.warning("CAA WFS unavailable (%s); using the public mirror", exc)
        return parse_ed269(get_json(CAA_MIRROR, attempts=3)), "огледало drone-zones-bg"


def load_geozones() -> None:
    with tracked("caa_geozones") as result:
        zones, origin = fetch_zones()
        with db.connect() as conn:
            valid = validate(zones, conn, "caa_geozones")
            has_boundary = conn.execute("SELECT 1 FROM boundary WHERE id = 1").fetchone() is not None
            conn.execute("DELETE FROM geozones")
            for z in valid:
                conn.execute(
                    """
                    INSERT INTO geozones (zone_code, name, restriction, purpose, lower_m, upper_m,
                        is_permanent, is_no_fly, message, source, geom)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))
                    ON CONFLICT (zone_code) DO NOTHING
                    """,
                    (
                        z.code, z.name, z.restriction, z.purpose, z.lower_m, z.upper_m, z.permanent,
                        is_no_fly(z.restriction, z.lower_m, z.upper_m), z.message, origin, z.geom.wkt,
                    ),
                )
            if has_boundary:
                conn.execute(
                    """
                    DELETE FROM geozones g USING boundary b
                    WHERE b.id = 1 AND NOT ST_Intersects(g.geom, ST_Buffer(b.geom::geography, 3000)::geometry)
                    """
                )
            kept = conn.execute("SELECT count(*) AS n, count(*) FILTER (WHERE is_no_fly) AS nf FROM geozones").fetchone()
        result["records"] = kept["n"]
        result["message"] = f"{kept['n']} геозони около София ({kept['nf']} забраняват полетите), източник: {origin}"
        log.info("Loaded %d geozones from %s", kept["n"], origin)
