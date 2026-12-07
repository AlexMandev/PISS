"""Rule-based recommendations (ФИ8). Each states the KPI it improves, by how much, the constraint it respects and the rule."""
import logging
import threading
from datetime import datetime, timedelta, timezone

import httpx

from ..common.config import COVERAGE_MINUTES, DEMAND_LEVELS, LOCKER_RADIUS_M, settings
from ..sim.kpi import K4_TARGET_PCT, weather_share
from ..sim.runner import network_from_rows
from ..sim.world import get_world
from . import store, weather
from .optimizer import propose_lockers

log = logging.getLogger(__name__)

WAIT_THRESHOLD_MIN = 10.0
FORECAST_LOOKAHEAD_H = 6
WIND_LIMIT_LOWER_MARGIN = 1.0
SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}

_cache: dict[tuple, list[dict]] = {}
_cache_lock = threading.Lock()


def _thousands(n: float) -> str:
    return f"{round(n):,}".replace(",", " ")


def _hub_in(h: dict, drones: int | None = None) -> dict:
    return {"code": h["code"], "name": h["name"], "drones": h["drones"] if drones is None else drones, "lon": h["lon"], "lat": h["lat"]}


def _locker_in(l: dict) -> dict:
    return {"code": l["code"], "name": l["name"], "lon": l["lon"], "lat": l["lat"]}


def _effective_hubs(net: dict, params: dict) -> list[dict]:
    per_hub = params.get("drones_per_hub")
    return [{**h, "drones": h["drones"] if per_hub is None else per_hub} for h in net["hubs"]]


def stop_flights(now: datetime | None = None) -> list[dict]:
    state = store.live_state()
    wind_limit, rain_limit = state["wind_limit_ms"], state["rain_limit_mmh"]
    current, forecast = weather.current_and_forecast()
    now = now or datetime.now(timezone.utc)
    exceeded_now = current is not None and not weather.flyable(current["wind_gusts_ms"], current["precipitation_mm"], wind_limit, rain_limit)
    bad = weather.forecast_window(forecast, wind_limit, rain_limit, FORECAST_LOOKAHEAD_H)
    if not exceeded_now and not bad:
        return []
    window = _bad_window(forecast, wind_limit, rain_limit, now if exceeded_now else datetime.fromisoformat(bad[0]["time"]))
    start = now if exceeded_now else datetime.fromisoformat(window[0]["time"])
    until = datetime.fromisoformat(window[-1]["time"]) + timedelta(hours=1) if window else now + timedelta(hours=1)
    suspended_until = state.get("suspended_until")
    if suspended_until is not None and suspended_until >= until:
        return []
    max_gusts = max([h["wind_gusts_ms"] for h in window] + ([current["wind_gusts_ms"]] if exceeded_now else []))
    max_rain = max([h["precipitation_mm"] for h in window] + ([current["precipitation_mm"]] if exceeded_now else []))
    at_risk = _expected_orders(start, until)
    local = weather.TZ
    hours = max(1, round((until - start).total_seconds() / 3600))
    when = "още сега" if exceeded_now else f"от {start.astimezone(local):%H:%M}"
    until_local = until.astimezone(local)
    until_text = f"{until_local:%H:%M}" if until_local.date() == now.astimezone(local).date() else f"{until_local:%d.%m %H:%M}"
    reasons = []
    if max_gusts > wind_limit:
        reasons.append(f"пориви до {max_gusts:.1f} m/s при лимит {wind_limit:g} m/s")
    if max_rain > rain_limit:
        reasons.append(f"валежи до {max_rain:.1f} mm/h при лимит {rain_limit:g} mm/h")
    return [
        {
            "id": f"stop_flights:{until:%Y%m%d%H}",
            "type": "stop_flights",
            "title": f"Спрете полетите {when} до {until_text}",
            "text": f"Прогнозата от Open-Meteo показва {' и '.join(reasons)} в следващите {hours} ч. "
                    f"Спирането предотвратява около {at_risk} полета при неподходящи метеорологични условия.",
            "kpi": "К4",
            "effect": {
                "before": at_risk,
                "after": 0,
                "unit": "полета при условия над лимита",
                "text": f"{at_risk} → 0 полета над лимита; поръчките през прозореца се отчитат като отказани заради метеорологичните условия (К3, К4)",
            },
            "constraint": f"Лимит на поривите {wind_limit:g} m/s и на валежите {rain_limit:g} mm/h (настройки на живата мрежа)",
            "rule": "R1: порив или валеж над лимита сега или в прогнозата за следващите 6 ч. → спиране на полетите до края на прозореца",
            "evidence": {
                "source": "Open-Meteo прогноза в SensorThings (Datastream forecast)",
                "current": current,
                "hours_over_limit": window,
                "limits": {"wind_limit_ms": wind_limit, "rain_limit_mmh": rain_limit},
            },
            "severity": "critical" if exceeded_now else "warning",
            "action": {"kind": "suspend_flights", "until": until.isoformat()},
        }
    ]


def _bad_window(forecast: list[dict], wind_limit: float, rain_limit: float, start: datetime) -> list[dict]:
    window = []
    for hour in forecast:
        at = datetime.fromisoformat(hour["time"])
        if at + timedelta(hours=1) <= start:
            continue
        if weather.flyable(hour["wind_gusts_ms"], hour["precipitation_mm"], wind_limit, rain_limit):
            if window or at > start:
                break
            continue
        window.append(hour)
    return window


def _expected_orders(start: datetime, until: datetime) -> int:
    """Live orders expected in the window: the normal demand profile × the share of customers near a locker."""
    level = DEMAND_LEVELS["normal"]
    total = sum(level.hourly_profile)
    hour, expected = start, 0.0
    while hour < until:
        step = min(until, (hour + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)) - hour
        local_hour = hour.astimezone(weather.TZ).hour
        expected += level.orders_per_day * level.hourly_profile[local_hour] / total * step.total_seconds() / 3600
        hour += step
    return round(expected * _in_area_share())


def _in_area_share() -> float:
    baseline = store.get_scenario(store.BASELINE_ID)["kpis"]
    if not baseline:
        return 1.0
    k3 = baseline["k3"]
    total = k3["orders_in_area"] + k3["outside_area"]
    return k3["orders_in_area"] / total if total else 1.0


def add_drone(scenario: dict, results: dict, net: dict) -> list[dict]:
    params = scenario["params"]
    hubs = _effective_hubs(net, params)
    busy = [h for h in results["details"]["hubs"] if h["avg_wait_min"] > WAIT_THRESHOLD_MIN and h["drones"] > 0]
    before = results["kpis"]["k1"]["drone_min"]
    out = []
    for stats in busy:
        variant = [_hub_in(h, h["drones"] + 1 if h["code"] == stats["code"] else None) for h in hubs]
        variant_params = {**params, "drones_per_hub": None}
        try:
            evaluated = _evaluate(variant_params, variant, net["lockers"])
        except httpx.HTTPError:
            log.warning("Evaluation of +1 drone in %s failed", stats["code"], exc_info=True)
            continue
        after = evaluated["kpis"]["k1"]["drone_min"]
        if before is None or after is None or after >= before:
            continue
        wait_after = next((h["avg_wait_min"] for h in evaluated["hubs"] if h["code"] == stats["code"]), None)
        out.append(
            {
                "id": f"add_drone:{scenario['id']}:{stats['code']}",
                "type": "add_drone",
                "title": f"Добавете дрон в {stats['name']} ({stats['code']})",
                "text": f"Средното чакане за дрон в {stats['code']} е {stats['avg_wait_min']:.1f} мин. при {stats['drones']} дрона. "
                        f"С още един дрон симулацията дава {wait_after:.1f} мин. чакане и средно време за доставка {after:.1f} мин. вместо {before:.1f} мин.",
                "kpi": "К1",
                "effect": {
                    "before": before,
                    "after": after,
                    "unit": "мин.",
                    "text": f"Средно време за доставка {before:.1f} → {after:.1f} мин. ({after - before:+.1f} мин.)",
                },
                "constraint": "Скоростта, обхватът и товарът на дроните са непроменени; същите поръчки и метеорологични условия",
                "rule": f"R2: средно чакане в хъб > {WAIT_THRESHOLD_MIN:g} мин. → симулация с +1 дрон, предлага се само ако К1 се подобри",
                "evidence": {
                    "hub": stats,
                    "variant_hub_wait_min": wait_after,
                    "variant_kpis": evaluated["kpis"],
                    "variant_runtime_s": evaluated["runtime_s"],
                },
                "severity": "warning",
                "action": {
                    "kind": "create_scenario",
                    "body": {
                        "name": f"{scenario['name']} + дрон в {stats['code']}",
                        "description": f"Препоръка: +1 дрон в {stats['name']} (чакане {stats['avg_wait_min']:.1f} мин.)",
                        "base_id": scenario["id"],
                        "params": {"drones_per_hub": None},
                        "network": {"hubs": variant, "lockers": [_locker_in(l) for l in net["lockers"]]},
                    },
                },
            }
        )
    return out


def _evaluate(params: dict, hubs: list[dict], lockers: list[dict]) -> dict:
    response = httpx.post(f"{settings.sim_url}/evaluate", json={"params": params, "hubs": hubs, "lockers": lockers}, timeout=180)
    response.raise_for_status()
    return response.json()


def add_locker(scenario: dict, results: dict, net: dict) -> list[dict]:
    world = get_world()
    params = scenario["params"]
    hub_wait = {h["code"]: h["avg_wait_min"] for h in results["details"]["hubs"]}
    network = network_from_rows(world, net["hubs"], net["lockers"], params.get("drones_per_hub"))
    proposals, cover = propose_lockers(world, network, hub_wait)
    total = float(world.cells_pop.sum())
    covered = cover.covered_pop(world)
    before_pct = round(100 * covered / total, 1)
    out = []
    for n, p in enumerate(proposals, start=1):
        after_pct = round(100 * (covered + p.gain_pop) / total, 1)
        place = p.district or "София"
        new_locker = {"name": f"Шкафче {place} (препоръка)", "lon": p.lon, "lat": p.lat}
        out.append(
            {
                "id": f"add_locker:{scenario['id']}:{p.lon:.5f},{p.lat:.5f}",
                "type": "add_locker",
                "title": f"Поставете шкафче в {place} – +{_thousands(round(p.gain_pop, -1))} жители",
                "text": f"Шкафче в ({p.lat:.5f}, {p.lon:.5f}) дава доставка до {COVERAGE_MINUTES:g} мин. "
                        f"на още {_thousands(p.gain_pop)} жители (очаквано време {p.minutes:.1f} мин.).",
                "kpi": "К2",
                "effect": {
                    "before": before_pct,
                    "after": after_pct,
                    "unit": "%",
                    "text": f"Жители с доставка до {COVERAGE_MINUTES:g} мин.: {before_pct:.1f}% → {after_pct:.1f}% (+{_thousands(p.gain_pop)} души)",
                },
                "constraint": f"Извън геозони, поне 500 m от друго шкафче, обслужване в радиус {LOCKER_RADIUS_M:g} m, "
                              f"доставка до шкафчето за ≤ {COVERAGE_MINUTES:g} мин. при сегашното чакане в хъбовете",
                "rule": f"R3: алчен избор №{n} – мястото, което добавя най-много жители с доставка до {COVERAGE_MINUTES:g} мин.",
                "evidence": {
                    "greedy_rank": n,
                    "gain_population": round(p.gain_pop),
                    "locker_minutes": p.minutes,
                    "hub_wait_min": hub_wait,
                    "population_source": "Евростат, преброяване 2021, разпределено по жилищни сгради (OSM)",
                },
                "severity": "info",
                "action": {
                    "kind": "create_scenario",
                    "body": {
                        "name": f"{scenario['name']} + шкафче в {place}",
                        "description": f"Препоръка: шкафче в {place}, +{int(round(p.gain_pop))} жители с доставка до {COVERAGE_MINUTES:g} мин.",
                        "base_id": scenario["id"],
                        "network": {
                            "hubs": [_hub_in(h) for h in net["hubs"]],
                            "lockers": [_locker_in(l) for l in net["lockers"]] + [new_locker],
                        },
                    },
                },
            }
        )
    return out


def wind_limit(scenario: dict, results: dict) -> list[dict]:
    history = get_world().history
    params = scenario["params"]
    recommended = results["kpis"]["k4"].get("recommended_wind_limit_ms")
    if history is None or recommended is None:
        return []
    current = params["wind_limit_ms"]
    before = round(weather_share(history, current, params["rain_limit_mmh"], params["demand_level"]), 1)
    after = round(weather_share(history, recommended, params["rain_limit_mmh"], params["demand_level"]), 1)
    if before >= K4_TARGET_PCT and recommended > current:
        title = f"Вдигнете лимита на вятъра до {recommended:g} m/s"
        text = (f"При лимит {current:g} m/s {before:.1f}% от полетите през 2025 г. биха били отменени – над целта от {K4_TARGET_PCT:g}%. "
                f"{recommended:g} m/s е най-ниският лимит, при който отменените полети са под целта.")
        severity = "warning"
    elif current - recommended >= WIND_LIMIT_LOWER_MARGIN:
        title = f"Намалете лимита на вятъра до {recommended:g} m/s"
        text = (f"Лимит {current:g} m/s е по-разрешителен от нужното. При {recommended:g} m/s полетите са по-безопасни, "
                f"а отменените полети през 2025 г. остават под {K4_TARGET_PCT:g}% ({before:.1f}% → {after:.1f}%).")
        severity = "info"
    else:
        return []
    return [
        {
            "id": f"wind_limit:{scenario['id']}:{recommended:g}",
            "type": "wind_limit",
            "title": title,
            "text": text,
            "kpi": "К4",
            "effect": {"before": before, "after": after, "unit": "%", "text": f"Отменени полети за 2025 г.: {before:.1f}% → {after:.1f}%"},
            "constraint": f"Отменените полети да са под {K4_TARGET_PCT:g}% за 2025 г. (цел на К4); лимит на валежите {params['rain_limit_mmh']:g} mm/h",
            "rule": "R4: най-ниският лимит на поривите (стъпка 0,5 m/s), при който отменените полети за 2025 г. са под 10%",
            "evidence": {
                "source": "Open-Meteo, почасови исторически данни за 2025 г. в SensorThings",
                "hours": len(history.index),
                "demand_level": params["demand_level"],
                "current_limit_ms": current,
                "recommended_limit_ms": recommended,
            },
            "severity": severity,
            "action": {
                "kind": "create_scenario",
                "body": {
                    "name": f"{scenario['name']} – лимит {recommended:g} m/s",
                    "description": f"Препоръка: лимит на поривите {recommended:g} m/s",
                    "base_id": scenario["id"],
                    "params": {"wind_limit_ms": recommended},
                },
            },
        }
    ]


def recommendations(scenario_id: int) -> list[dict]:
    scenario = store.get_scenario(scenario_id)
    out = stop_flights() if scenario_id == store.BASELINE_ID else []
    try:
        results = store.results_row(scenario_id)
    except store.NotFound:
        return out
    key = (scenario_id, results["created_at"])
    with _cache_lock:
        cached = _cache.get(key)
    if cached is None:
        net = store.network(scenario_id)
        cached = add_drone(scenario, results, net) + add_locker(scenario, results, net) + wind_limit(scenario, results)
        with _cache_lock:
            _cache[key] = cached
    return sorted(out + cached, key=lambda r: SEVERITY_ORDER[r["severity"]])
