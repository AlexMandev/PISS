import type { ExpressionSpecification } from '@maplibre/maplibre-gl-style-spec';
import { DRONE_STATE, UNKNOWN_DRONE_COLOR } from '../lib/labels';
import { LABEL_FONT } from './basemap';
import type { LayerDef } from './GeoJsonLayer';

export const COLORS = {
  hub: '#1d4ed8',
  locker: '#7c3aed',
  noFly: '#dc2626',
  restricted: '#ea580c',
  pharmacy: '#059669',
  restaurant: '#db2777',
  covered: '#16a34a',
  uncovered: '#dc2626',
  flight: '#2563eb',
  rerouted: '#c026d3',
  district: '#334155',
};

export interface ColorStep {
  from: number;
  color: string;
}

export const POPULATION_STEPS: ColorStep[] = [
  { from: 0, color: '#fff7ec' },
  { from: 250, color: '#fee8c8' },
  { from: 1000, color: '#fdd49e' },
  { from: 2500, color: '#fdbb84' },
  { from: 5000, color: '#fc8d59' },
  { from: 8000, color: '#e34a33' },
  { from: 12000, color: '#b30000' },
];

export const OVERFLIGHT_STEPS: ColorStep[] = [
  { from: 0, color: '#fef9c3' },
  { from: 5, color: '#fde68a' },
  { from: 15, color: '#fbbf24' },
  { from: 30, color: '#f97316' },
  { from: 60, color: '#dc2626' },
  { from: 120, color: '#7f1d1d' },
];

function stepColor(property: string, steps: ColorStep[]): ExpressionSpecification {
  const [first, ...rest] = steps;
  return ['step', ['to-number', ['get', property], 0], first.color, ...rest.flatMap((s) => [s.from, s.color])] as ExpressionSpecification;
}

const zoomRadius = (atCity: number, atStreet: number): ExpressionSpecification => [
  'interpolate',
  ['linear'],
  ['zoom'],
  10,
  atCity,
  15,
  atStreet,
];

const codeLabel = (color: string, minzoom: number): LayerDef => ({
  id: 'label',
  type: 'symbol',
  minzoom,
  layout: {
    'text-field': ['get', 'code'],
    'text-font': LABEL_FONT,
    'text-size': 11,
    'text-offset': [0, 1.3],
    'text-anchor': 'top',
    'text-optional': true,
  },
  paint: { 'text-color': color, 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 },
});

export const HUB_LAYERS: LayerDef[] = [
  {
    id: 'circle',
    type: 'circle',
    paint: {
      'circle-color': COLORS.hub,
      'circle-radius': zoomRadius(7, 12),
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 2.5,
    },
  },
  codeLabel(COLORS.hub, 10),
];

export const LOCKER_LAYERS: LayerDef[] = [
  {
    id: 'circle',
    type: 'circle',
    paint: {
      'circle-color': COLORS.locker,
      'circle-radius': zoomRadius(4, 8),
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 1.5,
    },
  },
  codeLabel(COLORS.locker, 13),
];

const isNoFly: ExpressionSpecification = ['==', ['get', 'is_no_fly'], true];

export const GEOZONE_LAYERS: LayerDef[] = [
  {
    id: 'fill',
    type: 'fill',
    paint: {
      'fill-color': ['case', isNoFly, COLORS.noFly, COLORS.restricted],
      'fill-opacity': ['case', isNoFly, 0.22, 0.06],
    },
  },
  {
    id: 'outline-no-fly',
    type: 'line',
    filter: isNoFly,
    paint: { 'line-color': COLORS.noFly, 'line-width': 1.5 },
  },
  {
    id: 'outline-restricted',
    type: 'line',
    filter: ['!', isNoFly],
    paint: { 'line-color': COLORS.restricted, 'line-width': 1.5, 'line-dasharray': [3, 2] },
  },
];

const poiLayers = (color: string): LayerDef[] => [
  {
    id: 'circle',
    type: 'circle',
    paint: {
      'circle-color': color,
      'circle-radius': zoomRadius(2.5, 6),
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 1,
    },
  },
];

export const PHARMACY_LAYERS = poiLayers(COLORS.pharmacy);
export const RESTAURANT_LAYERS = poiLayers(COLORS.restaurant);

export const POPULATION_LAYERS: LayerDef[] = [
  {
    id: 'fill',
    type: 'fill',
    paint: {
      'fill-color': stepColor('population', POPULATION_STEPS),
      'fill-opacity': 0.55,
      'fill-outline-color': 'rgba(255,255,255,0.4)',
    },
  },
];

export const DRONE_LAYERS: LayerDef[] = [
  {
    id: 'circle',
    type: 'circle',
    paint: {
      'circle-color': [
        'match',
        ['get', 'state'],
        'at_hub',
        DRONE_STATE.at_hub.color,
        'flying',
        DRONE_STATE.flying.color,
        'charging',
        DRONE_STATE.charging.color,
        UNKNOWN_DRONE_COLOR,
      ],
      'circle-radius': zoomRadius(5, 8),
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 2,
    },
  },
  codeLabel('#0f172a', 13),
];

export const COVERAGE_LAYERS: LayerDef[] = [
  {
    id: 'circle',
    type: 'circle',
    paint: {
      'circle-color': ['case', ['==', ['get', 'covered'], true], COLORS.covered, COLORS.uncovered],
      'circle-opacity': 0.6,
      'circle-radius': [
        'interpolate',
        ['linear'],
        ['zoom'],
        10,
        ['interpolate', ['linear'], ['to-number', ['get', 'population'], 0], 0, 1, 500, 3, 2000, 5],
        15,
        ['interpolate', ['linear'], ['to-number', ['get', 'population'], 0], 0, 3, 500, 9, 2000, 16],
      ],
    },
  },
];

const isRerouted: ExpressionSpecification = ['==', ['get', 'rerouted'], true];

export const FLIGHT_LAYERS: LayerDef[] = [
  {
    id: 'direct',
    type: 'line',
    filter: ['!', isRerouted],
    layout: { 'line-cap': 'round' },
    paint: { 'line-color': COLORS.flight, 'line-width': 1.2, 'line-opacity': 0.4 },
  },
  {
    id: 'rerouted',
    type: 'line',
    filter: isRerouted,
    layout: { 'line-cap': 'round' },
    paint: { 'line-color': COLORS.rerouted, 'line-width': 3, 'line-opacity': 0.9 },
  },
];

export const OVERFLIGHT_LAYERS: LayerDef[] = [
  {
    id: 'fill',
    type: 'fill',
    paint: {
      'fill-color': stepColor('minutes', OVERFLIGHT_STEPS),
      'fill-opacity': 0.65,
    },
  },
];

export const DISTRICT_LAYERS: LayerDef[] = [
  {
    id: 'outline',
    type: 'line',
    paint: { 'line-color': COLORS.district, 'line-width': 1.2, 'line-opacity': 0.8 },
  },
  {
    id: 'label',
    type: 'symbol',
    layout: {
      'text-field': ['get', 'name'],
      'text-font': LABEL_FONT,
      'text-size': 11,
      'text-optional': true,
    },
    paint: { 'text-color': COLORS.district, 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 },
  },
];
