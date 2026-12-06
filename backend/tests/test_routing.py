import math

from shapely.geometry import LineString

from conftest import X0, Y0, ZONE


def test_route_around_geozone_keeps_out_and_is_longer(world):
    a, b = (X0 + 2_000, Y0 + 4_000), (X0 + 6_000, Y0 + 4_000)

    route = world.router.route(a, b, anchor=a)

    assert route.rerouted
    assert not LineString(route.points).intersects(ZONE)
    assert route.length_m > math.dist(a, b)
    assert route.points[0] == a and route.points[-1] == b


def test_clear_route_is_a_straight_line(world):
    a, b = (X0 + 1_000, Y0 + 1_000), (X0 + 7_000, Y0 + 1_000)

    route = world.router.route(a, b, anchor=a)

    assert not route.rerouted
    assert route.length_m == math.dist(a, b)


def test_in_no_fly(world):
    assert world.router.in_no_fly((X0 + 4_000, Y0 + 4_000))
    assert not world.router.in_no_fly((X0 + 1_000, Y0 + 1_000))
