import type { DemandLevel, ScenarioParams } from '../api/types';

export interface ScenarioFormValue {
  name: string;
  dronesPerHub: string;
  windLimit: string;
  rainLimit: string;
  demandLevel: DemandLevel;
  historicalDate: string;
  seed: string;
}

export type ScenarioFormErrors = Partial<Record<keyof ScenarioFormValue, string>>;

// Must match ParamsIn/LiveSettings in backend/dronedash/scenarios/schemas.py.
export const PARAM_LIMITS = {
  dronesPerHub: { min: 1, max: 20 },
  windLimit: { min: 1, max: 25 },
  rainLimit: { min: 0, max: 20 },
} as const;

export const DEFAULT_PARAMS: ScenarioParams = {
  drones_per_hub: 3,
  wind_limit_ms: 10,
  rain_limit_mmh: 2,
  demand_level: 'normal',
  historical_date: null,
  seed: 42,
};

export function toFormValue(name: string, params: ScenarioParams): ScenarioFormValue {
  return {
    name,
    dronesPerHub: params.drones_per_hub == null ? '' : String(params.drones_per_hub),
    windLimit: String(params.wind_limit_ms),
    rainLimit: String(params.rain_limit_mmh),
    demandLevel: params.demand_level,
    historicalDate: params.historical_date ?? '',
    seed: String(params.seed),
  };
}

const parseNumber = (text: string) => (text.trim() === '' ? NaN : Number(text.replace(',', '.')));

function checkRange(value: number, min: number, max: number, integer: boolean): string | undefined {
  if (!Number.isFinite(value)) return 'Въведете число.';
  if (integer && !Number.isInteger(value)) return 'Въведете цяло число.';
  if (value < min || value > max) return `Допустимо: от ${min} до ${max}.`;
  return undefined;
}

export function parseFormValue(value: ScenarioFormValue): {
  name: string;
  params: ScenarioParams;
  errors: ScenarioFormErrors;
} {
  const errors: ScenarioFormErrors = {};
  const name = value.name.trim();
  if (!name) errors.name = 'Въведете име.';

  const drones = value.dronesPerHub.trim() === '' ? null : parseNumber(value.dronesPerHub);
  const windLimit = parseNumber(value.windLimit);
  const rainLimit = parseNumber(value.rainLimit);
  const seed = parseNumber(value.seed);

  if (drones !== null) errors.dronesPerHub = checkRange(drones, PARAM_LIMITS.dronesPerHub.min, PARAM_LIMITS.dronesPerHub.max, true);
  errors.windLimit = checkRange(windLimit, PARAM_LIMITS.windLimit.min, PARAM_LIMITS.windLimit.max, false);
  errors.rainLimit = checkRange(rainLimit, PARAM_LIMITS.rainLimit.min, PARAM_LIMITS.rainLimit.max, false);
  errors.seed = checkRange(seed, 0, 2_147_483_647, true);
  if (value.historicalDate && !/^2025-\d{2}-\d{2}$/.test(value.historicalDate)) {
    errors.historicalDate = 'Изберете ден от 2025 г.';
  }

  return {
    name,
    params: {
      drones_per_hub: drones,
      wind_limit_ms: windLimit,
      rain_limit_mmh: rainLimit,
      demand_level: value.demandLevel,
      historical_date: value.historicalDate || null,
      seed,
    },
    errors: Object.fromEntries(Object.entries(errors).filter(([, message]) => message)) as ScenarioFormErrors,
  };
}

export const hasErrors = (errors: ScenarioFormErrors) => Object.keys(errors).length > 0;
