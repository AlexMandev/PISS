import type { Better, CompareRow, KPIs, KpiCode } from '../api/types';
import { fmtNumber, fmtPercent, fmtUnit } from './format';

export interface KpiDefinition {
  code: KpiCode;
  title: string;
  unit: string;
  rowKey: string;
  better: Better;
  digits: number;
  value: (kpis: KPIs) => number | undefined;
  details: (kpis: KPIs) => string[];
  target: string;
  meetsTarget: (kpis: KPIs, baseline: KPIs | null) => boolean | null;
  chart: KpiChart;
}

export interface KpiChart {
  unit: string;
  bars: { key: string; label: string }[];
  target: (baseline: KPIs | null) => number | null;
}

export const KPI_DEFINITIONS: KpiDefinition[] = [
  {
    code: 'К1',
    title: 'Средно време за доставка',
    unit: 'мин.',
    rowKey: 'k1.drone_min',
    better: 'lower',
    digits: 1,
    value: (k) => k.k1?.drone_min,
    details: (k) => [
      `с автомобил: ${fmtUnit(k.k1?.car_min, 'мин.')}`,
      `с ${fmtPercent(k.k1?.improvement_pct)} по-кратко от автомобил`,
    ],
    target: 'поне 30% по-кратко от доставката с автомобил',
    meetsTarget: (k) => compare(k.k1?.improvement_pct, (v) => v >= 30),
    chart: {
      unit: 'мин.',
      bars: [
        { key: 'k1.drone_min', label: 'С дрон' },
        { key: 'k1.car_min', label: 'С автомобил' },
      ],
      target: (baseline) => (baseline?.k1?.car_min == null ? null : baseline.k1.car_min * 0.7),
    },
  },
  {
    code: 'К2',
    title: 'Жители с доставка до 15 мин.',
    unit: '%',
    rowKey: 'k2.covered_pct',
    better: 'higher',
    digits: 1,
    value: (k) => k.k2?.covered_pct,
    details: (k) => [`${fmtNumber(k.k2?.covered_pop, 0)} от ${fmtNumber(k.k2?.total_pop, 0)} жители`],
    target: 'поне +15 процентни пункта спрямо базовия сценарий',
    meetsTarget: (k, baseline) => {
      const base = baseline?.k2?.covered_pct;
      return base == null ? null : compare(k.k2?.covered_pct, (v) => v - base >= 15);
    },
    chart: {
      unit: '%',
      bars: [{ key: 'k2.covered_pct', label: 'Жители с доставка до 15 мин.' }],
      target: (baseline) => (baseline?.k2?.covered_pct == null ? null : baseline.k2.covered_pct + 15),
    },
  },
  {
    code: 'К3',
    title: 'Изпълнени поръчки',
    unit: '%',
    rowKey: 'k3.delivered_pct',
    better: 'higher',
    digits: 1,
    value: (k) => k.k3?.delivered_pct,
    details: (k) => [
      `${fmtNumber(k.k3?.delivered, 0)} от ${fmtNumber(k.k3?.orders_in_area, 0)} поръчки в обхвата`,
      `отказани – обхват: ${fmtNumber(k.k3?.rejected?.range, 0)}, метеорологични условия: ${fmtNumber(
        k.k3?.rejected?.weather,
        0,
      )}, геозона: ${fmtNumber(k.k3?.rejected?.geozone, 0)}`,
    ],
    target: 'поне 90% при нормални метеорологични условия',
    meetsTarget: (k) => compare(k.k3?.delivered_pct, (v) => v >= 90),
    chart: {
      unit: '%',
      bars: [{ key: 'k3.delivered_pct', label: 'Изпълнени поръчки' }],
      target: () => 90,
    },
  },
  {
    code: 'К4',
    title: 'Отменени полети заради метеорологичните условия',
    unit: '% за 2025 г.',
    rowKey: 'k4.cancelled_pct_2025',
    better: 'lower',
    digits: 1,
    value: (k) => k.k4?.cancelled_pct_2025,
    details: (k) => [
      `${fmtNumber(k.k4?.cancelled_flights_day, 1)} отменени полета на ден`,
      `препоръчан лимит на вятъра: ${fmtUnit(k.k4?.recommended_wind_limit_ms, 'м/с')}`,
    ],
    target: 'под 10% отменени полети при препоръчания лимит',
    meetsTarget: (k) => compare(k.k4?.cancelled_pct_2025, (v) => v < 10),
    chart: {
      unit: '%',
      bars: [{ key: 'k4.cancelled_pct_2025', label: 'Отменени полети през 2025 г.' }],
      target: () => 10,
    },
  },
  {
    code: 'К5',
    title: 'Минути полет над жилищни сгради на доставка',
    unit: 'мин.',
    rowKey: 'k5.residential_min_per_delivery',
    better: 'lower',
    digits: 2,
    value: (k) => k.k5?.residential_min_per_delivery,
    details: (k) => [`общо ${fmtUnit(k.k5?.residential_min_total, 'мин.', 0)} на ден`],
    target: 'без увеличение спрямо базовия сценарий',
    meetsTarget: (k, baseline) => {
      const base = baseline?.k5?.residential_min_per_delivery;
      return base == null ? null : compare(k.k5?.residential_min_per_delivery, (v) => v <= base + 1e-6);
    },
    chart: {
      unit: 'мин.',
      bars: [{ key: 'k5.residential_min_per_delivery', label: 'Минути над жилищни сгради на доставка' }],
      target: (baseline) => baseline?.k5?.residential_min_per_delivery ?? null,
    },
  },
  {
    code: 'К6',
    title: 'Спестени км с автомобил и CO₂ на ден',
    unit: 'км',
    rowKey: 'k6.car_km_saved',
    better: 'higher',
    digits: 0,
    value: (k) => k.k6?.car_km_saved,
    details: (k) => [
      `${fmtPercent(k.k6?.car_km_saved_pct)} от автомобилните км`,
      `${fmtUnit(k.k6?.co2_kg_saved, 'кг')} по-малко CO₂`,
    ],
    target: 'поне 80% от автомобилните км за поръчките в обхвата',
    meetsTarget: (k) => compare(k.k6?.car_km_saved_pct, (v) => v >= 80),
    chart: {
      unit: '%',
      bars: [{ key: 'k6.car_km_saved_pct', label: 'Спестени км спрямо автомобил' }],
      target: () => 80,
    },
  },
];

function compare(value: number | undefined, test: (value: number) => boolean): boolean | null {
  return typeof value === 'number' && Number.isFinite(value) ? test(value) : null;
}

export function valueAt(kpis: KPIs | null | undefined, key: string): number | null {
  const value = key.split('.').reduce<unknown>(
    (node, part) => (node && typeof node === 'object' ? (node as Record<string, unknown>)[part] : undefined),
    kpis,
  );
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function findRow(rows: CompareRow[] | undefined, key: string): CompareRow | undefined {
  return rows?.find((row) => row.key === key);
}

export type DeltaTone = 'better' | 'worse' | 'same';

export function deltaTone(delta: number | null | undefined, better: Better): DeltaTone {
  if (delta == null || !Number.isFinite(delta) || Math.abs(delta) < 1e-9) return 'same';
  const improved = better === 'lower' ? delta < 0 : delta > 0;
  return improved ? 'better' : 'worse';
}

export function kpiCodeOfRow(key: string): KpiCode | null {
  const match = /^k([1-6])\./.exec(key);
  return match ? (`К${match[1]}` as KpiCode) : null;
}
