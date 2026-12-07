import type { DroneState } from '../api/sensorthings';
import type {
  DemandLevel,
  FlightLeg,
  OrderState,
  RecommendationType,
  ScenarioStatus,
  Severity,
  SourceStatus,
} from '../api/types';

export type Tone = 'ok' | 'warn' | 'error' | 'info' | 'neutral';

export const DRONE_STATE: Record<DroneState, { label: string; color: string }> = {
  at_hub: { label: 'на хъба', color: '#2563eb' },
  flying: { label: 'в полет', color: '#16a34a' },
  charging: { label: 'зарежда', color: '#f59e0b' },
};

export const UNKNOWN_DRONE_COLOR = '#64748b';

export const ORDER_STATE: Record<OrderState, { label: string; tone: Tone }> = {
  waiting: { label: 'чака', tone: 'neutral' },
  in_delivery: { label: 'в доставка', tone: 'info' },
  delivered: { label: 'доставена', tone: 'ok' },
  rejected: { label: 'отказана', tone: 'error' },
};

export const SCENARIO_STATUS: Record<ScenarioStatus, { label: string; tone: Tone }> = {
  draft: { label: 'чернова', tone: 'neutral' },
  running: { label: 'изпълнява се', tone: 'info' },
  done: { label: 'готов', tone: 'ok' },
  failed: { label: 'грешка', tone: 'error' },
};

export const DEMAND_LEVEL: Record<DemandLevel, string> = {
  normal: 'нормално',
  peak: 'пиково',
  night: 'нощно',
};

export const REJECT_REASON: Record<string, string> = {
  range: 'обхват',
  weather: 'метеорологични условия',
  geozone: 'геозона',
  outside_area: 'извън зоната на обслужване',
  interrupted: 'прекъсната при рестарт на симулатора',
};

export const GEOZONE_RESTRICTION: Record<string, string> = {
  PROHIBITED: 'забранени полети',
  REQ_AUTHORISATION: 'изисква разрешение',
  CONDITIONAL: 'при условия',
};

export const SEVERITY: Record<Severity, { label: string; tone: Tone }> = {
  critical: { label: 'критична', tone: 'error' },
  warning: { label: 'предупреждение', tone: 'warn' },
  info: { label: 'информация', tone: 'info' },
};

export const RECOMMENDATION_TYPE: Record<RecommendationType, string> = {
  stop_flights: 'Спиране на полетите',
  add_drone: 'Дронове в хъб',
  add_locker: 'Ново шкафче',
  wind_limit: 'Лимит на вятъра',
};

export const SOURCE_STATUS: Record<SourceStatus, { label: string; tone: Tone }> = {
  ok: { label: 'актуални', tone: 'ok' },
  stale: { label: 'остарели', tone: 'warn' },
  error: { label: 'грешка', tone: 'error' },
  pending: { label: 'очаква се', tone: 'neutral' },
};

export const FLIGHT_LEG: Record<FlightLeg, string> = {
  to_pickup: 'към мястото за вземане',
  to_locker: 'към шкафчето',
  return: 'връщане към хъба',
};

export function labelOf<K extends string>(labels: Record<K, string>, key: string | null | undefined): string {
  if (!key) return '—';
  return (labels as Record<string, string>)[key] ?? key;
}
