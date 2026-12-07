import type { Network, NetworkIn } from '../../api/types';

export type SiteKind = 'hub' | 'locker';

export interface DraftHub {
  key: string;
  code?: string;
  name?: string;
  drones: number;
  lon: number;
  lat: number;
}

export interface DraftLocker {
  key: string;
  code?: string;
  name?: string;
  lon: number;
  lat: number;
}

export interface NetworkDraft {
  hubs: DraftHub[];
  lockers: DraftLocker[];
  dirty: boolean;
  nextKey: number;
}

export type DraftAction =
  | { type: 'reset'; network: Network }
  | { type: 'add'; kind: SiteKind; lon: number; lat: number; drones: number }
  | { type: 'move'; kind: SiteKind; key: string; lon: number; lat: number }
  | { type: 'remove'; kind: SiteKind; key: string }
  | { type: 'setDrones'; key: string; drones: number };

export const MIN_DRONES = 1;
export const MAX_DRONES = 20;

export const EMPTY_DRAFT: NetworkDraft = { hubs: [], lockers: [], dirty: false, nextKey: 1 };

const round = (value: number) => Math.round(value * 1e6) / 1e6;
const clampDrones = (drones: number) => Math.min(MAX_DRONES, Math.max(MIN_DRONES, Math.round(drones)));

export function networkReducer(draft: NetworkDraft, action: DraftAction): NetworkDraft {
  switch (action.type) {
    case 'reset':
      return {
        hubs: (action.network.hubs ?? []).map((hub) => ({ ...hub, key: `hub-${hub.id}` })),
        lockers: (action.network.lockers ?? []).map((locker) => ({ ...locker, key: `locker-${locker.id}` })),
        dirty: false,
        nextKey: draft.nextKey,
      };
    case 'add': {
      const key = `new-${action.kind}-${draft.nextKey}`;
      const position = { lon: round(action.lon), lat: round(action.lat) };
      return action.kind === 'hub'
        ? { ...draft, hubs: [...draft.hubs, { key, drones: clampDrones(action.drones), ...position }], dirty: true, nextKey: draft.nextKey + 1 }
        : { ...draft, lockers: [...draft.lockers, { key, ...position }], dirty: true, nextKey: draft.nextKey + 1 };
    }
    case 'move': {
      const move = <T extends { key: string }>(site: T) =>
        site.key === action.key ? { ...site, lon: round(action.lon), lat: round(action.lat) } : site;
      return action.kind === 'hub'
        ? { ...draft, hubs: draft.hubs.map(move), dirty: true }
        : { ...draft, lockers: draft.lockers.map(move), dirty: true };
    }
    case 'remove':
      return action.kind === 'hub'
        ? { ...draft, hubs: draft.hubs.filter((hub) => hub.key !== action.key), dirty: true }
        : { ...draft, lockers: draft.lockers.filter((locker) => locker.key !== action.key), dirty: true };
    case 'setDrones':
      return {
        ...draft,
        hubs: draft.hubs.map((hub) => (hub.key === action.key ? { ...hub, drones: clampDrones(action.drones) } : hub)),
        dirty: true,
      };
  }
}

export function toNetworkIn(draft: NetworkDraft): NetworkIn {
  return {
    hubs: draft.hubs.map(({ code, name, drones, lon, lat }) => ({ code, name, drones, lon, lat })),
    lockers: draft.lockers.map(({ code, name, lon, lat }) => ({ code, name, lon, lat })),
  };
}
