import math

import pytest
from shapely.geometry import box

from dronedash.common.geo import geom_to_metric
from dronedash.ingest.geozones import Zone, is_no_fly, parse_ed269, validate


class FakeConnection:
    def __init__(self):
        self.issues = []

    def execute(self, sql, params):
        self.issues.append(params)


def _zone(code: str, geom) -> Zone:
    return Zone(code, code, "PROHIBITED", None, 0, 120, True, None, geom)


@pytest.mark.parametrize(
    ("restriction", "lower", "upper", "expected"),
    [
        ("PROHIBITED", 0, 120, True),
        ("REQ_AUTHORISATION", None, None, True),
        ("PROHIBITED", 60, 120, False),
        ("CONDITIONAL", 0, 120, False),
        ("NO_RESTRICTION", 0, 120, False),
    ],
)
def test_is_no_fly_checks_restriction_and_cruise_altitude(restriction, lower, upper, expected):
    assert is_no_fly(restriction, lower, upper) is expected


def test_validate_swaps_lat_lon_back_and_reports_it():
    conn = FakeConnection()
    swapped = _zone("0000502", box(42.65, 23.30, 42.70, 23.35))

    [fixed] = validate([swapped], conn, "caa_geozones")

    x0, y0, x1, y1 = fixed.geom.bounds
    assert (x0, y0, x1, y1) == pytest.approx((23.30, 42.65, 23.35, 42.70))
    assert fixed.geom.geom_type == "MultiPolygon"
    assert conn.issues[0][1] == "0000502"
    assert "Разменени" in conn.issues[0][2]


def test_validate_drops_zone_outside_bulgaria():
    conn = FakeConnection()

    assert validate([_zone("0001133", box(10.0, 10.0, 10.1, 10.1))], conn, "caa_geozones") == []
    assert conn.issues[0][3] == "пропусната"


def test_validate_drops_degenerate_polygon():
    conn = FakeConnection()
    flat = _zone("flat", box(23.3, 42.6, 23.3, 42.7))

    assert validate([flat], conn, "caa_geozones") == []


def test_parse_ed269_turns_circle_into_polygon_with_the_right_radius():
    data = {
        "features": [
            {
                "identifier": "0000001",
                "name": "LBSF",
                "restriction": "PROHIBITED",
                "geometry": [{
                    "lowerLimit": 0,
                    "upperLimit": 120,
                    "horizontalProjection": {"type": "Circle", "center": [23.41, 42.69], "radius": 1000},
                }],
            }
        ]
    }

    [zone] = parse_ed269(data)

    assert zone.code == "0000001"
    assert zone.lower_m == 0 and zone.upper_m == 120
    assert geom_to_metric(zone.geom).area == pytest.approx(math.pi * 1000**2, rel=0.01)
