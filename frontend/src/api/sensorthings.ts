import { FROST_BASE, requestJson } from './http';

interface StObservation {
  result: unknown;
  phenomenonTime: string;
}

interface StDatastream {
  '@iot.id': number | string;
  name: string;
  unitOfMeasurement?: { name?: string; symbol?: string };
  Observations?: StObservation[];
}

interface StThing {
  '@iot.id': number | string;
  name: string;
  properties?: Record<string, unknown>;
  Datastreams?: StDatastream[];
}

interface StCollection<T> {
  value: T[];
}

export type DroneState = 'at_hub' | 'flying' | 'charging';

export interface DroneTelemetry {
  id: string;
  code: string;
  hubCode: string | null;
  name: string;
  lon: number;
  lat: number;
  battery: number | null;
  state: DroneState | null;
  observedAt: string | null;
}

export interface LatestObservation {
  datastream: string;
  unit: string | null;
  result: unknown;
  time: string;
}

const DRONE_QUERY = {
  $filter: "properties/type eq 'drone'",
  $top: '1000',
  $expand:
    'Datastreams($select=@iot.id,name;$expand=Observations($orderby=phenomenonTime desc;$top=1;$select=result,phenomenonTime))',
};

const WEATHER_QUERY = {
  $filter: "properties/type eq 'weather'",
  $expand: 'Datastreams($expand=Observations($orderby=phenomenonTime desc;$top=1))',
};

const thingsUrl = (query: Record<string, string>) => {
  const params = Object.entries(query)
    .map(([key, value]) => `${key}=${encodeURIComponent(value)}`)
    .join('&');
  return `${FROST_BASE}/Things?${params}`;
};

export const WEATHER_THINGS_URL = thingsUrl(WEATHER_QUERY);
export const DRONE_THINGS_URL = thingsUrl(DRONE_QUERY);

export async function getDrones(signal?: AbortSignal): Promise<DroneTelemetry[]> {
  const things = await requestJson<StCollection<StThing>>(DRONE_THINGS_URL, { signal });
  return (things.value ?? []).flatMap((thing) => {
    const drone = toDrone(thing);
    return drone ? [drone] : [];
  });
}

export async function getWeatherObservations(signal?: AbortSignal): Promise<LatestObservation[]> {
  const things = await requestJson<StCollection<StThing>>(WEATHER_THINGS_URL, { signal });
  return (things.value ?? []).flatMap((thing) =>
    (thing.Datastreams ?? []).flatMap((datastream) => {
      const observation = datastream.Observations?.[0];
      if (!observation) return [];
      return [
        {
          datastream: datastream.name,
          unit: datastream.unitOfMeasurement?.symbol ?? null,
          result: observation.result,
          time: observation.phenomenonTime,
        },
      ];
    }),
  );
}

function toDrone(thing: StThing): DroneTelemetry | null {
  const latest = (name: string) => thing.Datastreams?.find((d) => d.name === name)?.Observations?.[0];
  const position = parsePoint(latest('position')?.result);
  if (!position) return null;
  const code = stringProp(thing.properties?.code) ?? thing.name;
  const battery = Number(latest('battery')?.result);
  const state = latest('state')?.result;
  return {
    id: String(thing['@iot.id']),
    code,
    hubCode: stringProp(thing.properties?.hub_code),
    name: thing.name,
    lon: position[0],
    lat: position[1],
    battery: Number.isFinite(battery) ? battery : null,
    state: isDroneState(state) ? state : null,
    observedAt: latest('position')?.phenomenonTime ?? null,
  };
}

function parsePoint(result: unknown): [number, number] | null {
  const value = typeof result === 'string' ? safeJson(result) : result;
  if (!value || typeof value !== 'object' || !('coordinates' in value)) return null;
  const { coordinates } = value as { coordinates: unknown };
  if (!Array.isArray(coordinates) || coordinates.length < 2) return null;
  const [lon, lat] = coordinates.map(Number);
  return Number.isFinite(lon) && Number.isFinite(lat) ? [lon, lat] : null;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

const stringProp = (value: unknown) => (typeof value === 'string' && value ? value : null);

const isDroneState = (value: unknown): value is DroneState =>
  value === 'at_hub' || value === 'flying' || value === 'charging';
