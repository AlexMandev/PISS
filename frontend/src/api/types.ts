import type { FeatureCollection, LineString, Point, Polygon, MultiPolygon } from 'geojson';

export type ScenarioStatus = 'draft' | 'running' | 'done' | 'failed';
export type DemandLevel = 'normal' | 'peak' | 'night';
export type Better = 'lower' | 'higher';
export type KpiCode = 'К1' | 'К2' | 'К3' | 'К4' | 'К5' | 'К6';

export interface Hub {
  id: number;
  code: string;
  name: string;
  drones: number;
  lon: number;
  lat: number;
}

export interface Locker {
  id: number;
  code: string;
  name: string;
  lon: number;
  lat: number;
}

export interface HubIn {
  code?: string;
  name?: string;
  drones: number;
  lon: number;
  lat: number;
}

export interface LockerIn {
  code?: string;
  name?: string;
  lon: number;
  lat: number;
}

export interface Network {
  hubs: Hub[];
  lockers: Locker[];
}

export interface NetworkIn {
  hubs: HubIn[];
  lockers: LockerIn[];
}

export interface LiveSettings {
  wind_limit_ms: number;
  rain_limit_mmh: number;
}

export interface LiveNetwork extends Network {
  scenario_id: number;
  settings: LiveSettings;
  flights_suspended: boolean;
  suspension_reason: string | null;
}

export interface ScenarioParams {
  drones_per_hub: number | null;
  wind_limit_ms: number;
  rain_limit_mmh: number;
  demand_level: DemandLevel;
  historical_date: string | null;
  seed: number;
}

export interface KPIs {
  k1: { drone_min: number; car_min: number; improvement_pct: number };
  k2: { covered_pct: number; covered_pop: number; total_pop: number };
  k3: {
    delivered_pct: number;
    delivered: number;
    orders_in_area: number;
    rejected: RejectedCounts;
    outside_area: number;
  };
  k4: { cancelled_pct_2025: number; cancelled_flights_day: number; recommended_wind_limit_ms: number };
  k5: { residential_min_per_delivery: number; residential_min_total: number };
  k6: { car_km_saved: number; car_km_saved_pct: number; co2_kg_saved: number };
}

export interface RejectedCounts {
  range: number;
  weather: number;
  geozone: number;
}

export interface Scenario {
  id: number;
  name: string;
  description: string;
  is_baseline: boolean;
  status: ScenarioStatus;
  error: string | null;
  created_at: string;
  updated_at: string;
  params: ScenarioParams;
  kpis: KPIs | null;
}

export interface ScenarioDetail extends Scenario {
  network: Network;
  warnings: string[];
}

export interface ScenarioCreate {
  name: string;
  description?: string;
  base_id?: number;
  params?: Partial<ScenarioParams>;
  network?: NetworkIn;
}

export interface ScenarioPatch {
  name?: string;
  description?: string;
  params?: Partial<ScenarioParams>;
}

export interface HubResult {
  hub_id: number;
  code: string;
  name: string;
  drones: number;
  orders: number;
  avg_wait_min: number;
  utilization_pct: number;
}

export interface HourlyResult {
  hour: number;
  orders: number;
  delivered: number;
  rejected: number;
  avg_drone_min: number | null;
  avg_car_min: number | null;
  wind_gusts_ms: number;
  precipitation_mm: number;
  flyable: boolean;
}

export interface Results {
  scenario_id: number;
  kpis: KPIs;
  runtime_s: number;
  simulated_date: string;
  weather_source: string;
  hubs: HubResult[];
  hourly: HourlyResult[];
}

export interface CoverageProperties {
  population: number;
  minutes: number | null;
  covered: boolean;
  locker_code: string | null;
}

export type FlightLeg = 'to_pickup' | 'to_locker' | 'return';

export interface FlightProperties {
  order_id: number | string;
  hub_code: string;
  leg: FlightLeg;
  rerouted: boolean;
}

export type CoverageCollection = FeatureCollection<Point, CoverageProperties>;
export type FlightCollection = FeatureCollection<LineString, FlightProperties>;

export interface CompareRow {
  key: string;
  label: string;
  better: Better;
  baseline: number;
  values: (number | null)[];
  deltas: (number | null)[];
}

export interface Comparison {
  baseline: Scenario;
  scenarios: Scenario[];
  rows: CompareRow[];
}

export type RecommendationType = 'stop_flights' | 'add_drone' | 'add_locker' | 'wind_limit';
export type Severity = 'info' | 'warning' | 'critical';

export type RecommendationAction =
  | { kind: 'create_scenario'; body: ScenarioCreate }
  | { kind: 'suspend_flights'; until: string };

export interface Recommendation {
  id: string;
  type: RecommendationType;
  title: string;
  text: string;
  kpi: KpiCode;
  effect: { before: number; after: number; unit: string; text: string };
  constraint: string;
  rule: string;
  evidence: Record<string, unknown>;
  severity: Severity;
  action: RecommendationAction | null;
}

export interface SuspendRequest {
  until: string | null;
  reason: string;
}

export interface CoverageSummary {
  covered_pct: number;
  covered_pop: number;
  total_pop: number;
}

export interface DistrictReport {
  name: string;
  population: number;
  covered_pop: number;
  covered_pct: number;
  residential_flight_min: number;
}

export type OverflightCollection = FeatureCollection<Polygon | MultiPolygon, { minutes: number }>;

export interface MunicipalityReport {
  scenario: Scenario;
  generated_at: string;
  coverage: CoverageSummary;
  residential_flight_min_total: number;
  residential_min_per_delivery: number;
  districts: DistrictReport[];
  overflight: OverflightCollection;
}

export interface WeatherNow {
  time: string;
  wind_speed_ms: number;
  wind_gusts_ms: number;
  precipitation_mm: number;
  temperature_c: number;
}

export interface ForecastHour {
  time: string;
  wind_speed_ms: number;
  wind_gusts_ms: number;
  precipitation_mm: number;
}

export interface Weather {
  current: WeatherNow | null;
  forecast: ForecastHour[];
  updated_at: string | null;
  stale: boolean;
  limits: LiveSettings;
  flyable_now: boolean;
}

export interface HistoricalDay {
  date: string;
  max_gusts_ms: number;
  precipitation_mm: number;
  flyable_hours: number;
}

export type OrderState = 'waiting' | 'in_delivery' | 'delivered' | 'rejected';

export interface LiveKpis {
  since: string;
  orders: number;
  delivered: number;
  rejected: RejectedCounts;
  waiting: number;
  in_delivery: number;
  avg_delivery_min: number | null;
  drones: { at_hub: number; flying: number; charging: number };
  flights_suspended: boolean;
  suspension_reason: string | null;
  suspended_until: string | null;
}

export interface LiveOrder {
  id: number | string;
  created_at: string;
  state: OrderState;
  reason: string | null;
  pickup_name: string | null;
  locker_code: string | null;
  drone_code: string | null;
  delivered_at: string | null;
}

export type SourceStatus = 'ok' | 'stale' | 'error' | 'pending';

export interface DataSource {
  key: string;
  name: string;
  url: string;
  licence: string;
  attribution: string;
  last_success: string | null;
  last_attempt: string | null;
  status: SourceStatus;
  message: string | null;
  records: number | null;
}

export interface QualityIssue {
  id: number | string;
  source: string;
  object_id: string | number | null;
  issue: string;
  action: string;
  detected_at: string;
}

export interface DataStatus {
  sources: DataSource[];
  quality: QualityIssue[];
}
