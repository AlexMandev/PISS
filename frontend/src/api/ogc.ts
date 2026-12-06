import type { FeatureCollection, MultiPolygon, Point, Polygon } from 'geojson';
import { OGC_BASE, requestJson } from './http';

export const LIVE_SCENARIO_ID = 1;
const ITEM_LIMIT = 5000;

export interface HubFeatureProps {
  id: number;
  scenario_id: number;
  code: string;
  name: string;
  drones: number;
}

export interface LockerFeatureProps {
  id: number;
  scenario_id: number;
  code: string;
  name: string;
}

export type GeozoneRestriction = 'PROHIBITED' | 'REQ_AUTHORISATION' | 'CONDITIONAL';

export interface GeozoneProps {
  id: number;
  zone_code: string;
  name: string;
  restriction: GeozoneRestriction | string;
  is_no_fly: boolean;
  lower_m: number | null;
  upper_m: number | null;
  message: string | null;
}

export interface PharmacyProps {
  id: number;
  osm_id: number | string;
  name: string | null;
}

export interface RestaurantProps extends PharmacyProps {
  amenity: string | null;
}

export interface PopulationProps {
  id: number;
  grd_id: string;
  population: number;
}

export interface DistrictProps {
  id: number;
  name: string;
  population: number;
}

interface CollectionTypes {
  hubs: FeatureCollection<Point, HubFeatureProps>;
  lockers: FeatureCollection<Point, LockerFeatureProps>;
  geozones: FeatureCollection<Polygon | MultiPolygon, GeozoneProps>;
  pharmacies: FeatureCollection<Point, PharmacyProps>;
  restaurants: FeatureCollection<Point, RestaurantProps>;
  population: FeatureCollection<Polygon, PopulationProps>;
  districts: FeatureCollection<Polygon | MultiPolygon, DistrictProps>;
}

export type CollectionId = keyof CollectionTypes;

export function getCollection<C extends CollectionId>(
  collection: C,
  filters: Record<string, string | number> = {},
  signal?: AbortSignal,
): Promise<CollectionTypes[C]> {
  const query = new URLSearchParams({ f: 'json', limit: String(ITEM_LIMIT) });
  for (const [key, value] of Object.entries(filters)) query.set(key, String(value));
  return requestJson<CollectionTypes[C]>(`${OGC_BASE}/collections/${collection}/items?${query}`, {
    signal,
    timeoutMs: 30_000,
  });
}

export const OGC_LINKS: { label: string; href: string }[] = [
  { label: 'Начална страница на услугата', href: `${OGC_BASE}/` },
  { label: 'Съответствие със стандарта (conformance)', href: `${OGC_BASE}/conformance` },
  { label: 'Колекции', href: `${OGC_BASE}/collections` },
  { label: 'Геозони (GeoJSON)', href: `${OGC_BASE}/collections/geozones/items?f=json` },
  { label: 'Хъбове на текущата мрежа (GeoJSON)', href: `${OGC_BASE}/collections/hubs/items?f=json&scenario_id=${LIVE_SCENARIO_ID}` },
];
