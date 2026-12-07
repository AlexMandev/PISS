import type { StyleSpecification } from '@maplibre/maplibre-gl-style-spec';

export const SOFIA_CENTER: [number, number] = [23.33, 42.69];
export const SOFIA_ZOOM = 11;
export const LABEL_FONT = ['Noto Sans Regular'];

const BASEMAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron';
const STYLE_TIMEOUT_MS = 6000;

export const OSM_ATTRIBUTION =
  '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>';

// Used when the basemap is unreachable so our own layers still render (НФИ5).
const FALLBACK_STYLE: StyleSpecification = {
  version: 8,
  glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
  sources: {},
  layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#eef1f5' } }],
};

let stylePromise: Promise<StyleSpecification> | null = null;

export function loadBasemapStyle(): Promise<StyleSpecification> {
  stylePromise ??= fetch(BASEMAP_STYLE_URL, { signal: AbortSignal.timeout(STYLE_TIMEOUT_MS) })
    .then((response) => {
      if (!response.ok) throw new Error(`Basemap style: HTTP ${response.status}`);
      return response.json() as Promise<StyleSpecification>;
    })
    .catch(() => {
      stylePromise = null;
      return FALLBACK_STYLE;
    });
  return stylePromise;
}
