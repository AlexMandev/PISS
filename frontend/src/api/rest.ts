import { API_BASE, requestJson } from './http';
import type {
  Comparison,
  CoverageCollection,
  DataStatus,
  FlightCollection,
  HistoricalDay,
  LiveKpis,
  LiveNetwork,
  LiveOrder,
  LiveSettings,
  MunicipalityReport,
  NetworkIn,
  Recommendation,
  Results,
  Scenario,
  ScenarioCreate,
  ScenarioDetail,
  ScenarioPatch,
  SuspendRequest,
  Weather,
} from './types';

const get = <T>(path: string, signal?: AbortSignal) => requestJson<T>(`${API_BASE}${path}`, { signal });

export const getLiveNetwork = (signal?: AbortSignal) => get<LiveNetwork>('/network/live', signal);

export const updateLiveSettings = (settings: LiveSettings) =>
  requestJson<LiveNetwork>(`${API_BASE}/network/live/settings`, { method: 'PUT', body: settings });

export const suspendFlights = (request: SuspendRequest) =>
  requestJson<LiveNetwork>(`${API_BASE}/live/suspend`, { method: 'POST', body: request });

export const getLiveKpis = (signal?: AbortSignal) => get<LiveKpis>('/live/kpis', signal);

export const getLiveOrders = (limit: number, signal?: AbortSignal) =>
  get<LiveOrder[]>(`/live/orders?limit=${limit}`, signal);

export const getScenarios = (signal?: AbortSignal) => get<Scenario[]>('/scenarios', signal);

export const getScenario = (id: number, signal?: AbortSignal) => get<ScenarioDetail>(`/scenarios/${id}`, signal);

export const createScenario = (body: ScenarioCreate) =>
  requestJson<ScenarioDetail>(`${API_BASE}/scenarios`, { method: 'POST', body });

export const updateScenario = (id: number, body: ScenarioPatch) =>
  requestJson<ScenarioDetail>(`${API_BASE}/scenarios/${id}`, { method: 'PATCH', body });

export const saveScenarioNetwork = (id: number, network: NetworkIn) =>
  requestJson<ScenarioDetail>(`${API_BASE}/scenarios/${id}/network`, { method: 'PUT', body: network });

export const deleteScenario = (id: number) =>
  requestJson<void>(`${API_BASE}/scenarios/${id}`, { method: 'DELETE' });

export const runScenario = (id: number) =>
  requestJson<Scenario>(`${API_BASE}/scenarios/${id}/run`, { method: 'POST' });

export const getResults = (id: number, signal?: AbortSignal) => get<Results>(`/scenarios/${id}/results`, signal);

export const getCoverage = (id: number, signal?: AbortSignal) =>
  get<CoverageCollection>(`/scenarios/${id}/coverage`, signal);

export const getFlights = (id: number, signal?: AbortSignal) => get<FlightCollection>(`/scenarios/${id}/flights`, signal);

export const getComparison = (ids: number[], signal?: AbortSignal) =>
  get<Comparison>(`/compare?ids=${ids.join(',')}`, signal);

export const getRecommendations = (scenarioId: number, signal?: AbortSignal) =>
  get<Recommendation[]>(`/recommendations?scenario_id=${scenarioId}`, signal);

export const getMunicipalityReport = (scenarioId: number, signal?: AbortSignal) =>
  get<MunicipalityReport>(`/report/municipality?scenario_id=${scenarioId}`, signal);

export const getWeather = (signal?: AbortSignal) => get<Weather>('/weather', signal);

export const getHistoricalDays = (signal?: AbortSignal) => get<HistoricalDay[]>('/weather/days-2025', signal);

export const getDataStatus = (signal?: AbortSignal) => get<DataStatus>('/data-status', signal);

export async function createAndRunScenario(body: ScenarioCreate): Promise<ScenarioDetail> {
  const created = await createScenario(body);
  try {
    const running = await runScenario(created.id);
    return { ...created, ...running };
  } catch {
    // The scenario exists even if the run could not start; the user can start it from its page.
    return created;
  }
}
