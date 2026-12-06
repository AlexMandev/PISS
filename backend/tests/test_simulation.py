import numpy as np
import pytest

from dronedash.common.config import CAR
from dronedash.sim.demand import generate_orders
from dronedash.sim.kpi import compute_kpis, coverage
from dronedash.sim.model import DayModel, Weather


def _day(network, orders, gusts: float = 5.0):
    model = DayModel(network, Weather([gusts] * 24, [0.0] * 24, wind_limit=10.0, rain_limit=2.0))
    model.schedule(orders)
    return model.run()


def _signature(orders):
    return [(o.t, o.customer, o.pickup) for o in orders]


def test_same_seed_gives_same_orders_for_every_scenario(world):
    assert _signature(generate_orders(world, "normal", 42)) == _signature(generate_orders(world, "normal", 42))
    assert _signature(generate_orders(world, "normal", 42)) != _signature(generate_orders(world, "normal", 7))


def test_simulated_day_is_deterministic(world, network):
    orders = generate_orders(world, "normal", 42)

    first = _day(network, orders)
    second = _day(network, orders)

    assert [(o.status, o.reason, o.drone_min) for o in first.outcomes] == [(o.status, o.reason, o.drone_min) for o in second.outcomes]
    assert first.residential_s == second.residential_s


def test_flights_never_cross_the_geozone(world, network):
    result = _day(network, generate_orders(world, "normal", 42))

    assert result.flights
    assert not any(world.router.in_no_fly(p) for f in result.flights for p in f.route.points)


def test_gusts_over_the_limit_ground_every_flight(world, network):
    result = _day(network, generate_orders(world, "normal", 42), gusts=15.0)

    in_area = [o for o in result.outcomes if o.reason != "outside_area"]
    assert in_area
    assert all(o.status == "rejected" and o.reason == "weather" for o in in_area)
    assert result.flights == []


def test_kpis_match_their_definitions(world, network):
    orders = generate_orders(world, "normal", 42)
    result = _day(network, orders)
    hub_wait = {code: stats["avg_wait_min"] for code, stats in result.hub_stats.items()}
    car_min = np.full(len(orders), 30.0)
    car_m = np.full(len(orders), 5_000.0)
    params = {"wind_limit_ms": 10.0, "rain_limit_mmh": 2.0, "demand_level": "normal"}

    kpis = compute_kpis(world, result, car_m / 10, car_m, car_min, coverage(world, network, hub_wait), None, params)

    delivered = [o for o in result.outcomes if o.status == "delivered"]
    drone_avg = np.mean([o.drone_min for o in delivered])
    k3 = kpis["k3"]
    assert k3["delivered"] == len(delivered)
    assert k3["orders_in_area"] + k3["outside_area"] == len(orders)
    assert kpis["k1"]["drone_min"] == pytest.approx(drone_avg, abs=0.05)
    assert kpis["k1"]["improvement_pct"] == pytest.approx((30 - drone_avg) / 30 * 100, abs=0.2)
    assert kpis["k6"]["car_km_saved"] == pytest.approx(5.0 * len(delivered), abs=0.05)
    assert kpis["k6"]["co2_kg_saved"] == pytest.approx(5.0 * len(delivered) * CAR.co2_g_per_km / 1000, abs=0.05)
    assert 0 < kpis["k2"]["covered_pct"] <= 100


def test_noise_map_counts_only_flight_time_over_residential_buildings(world, network):
    result = _day(network, generate_orders(world, "normal", 42))

    assert result.overflight
    assert sum(result.overflight.values()) == pytest.approx(result.residential_s)
