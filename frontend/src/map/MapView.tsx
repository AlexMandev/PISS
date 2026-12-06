import {
  AttributionControl,
  Map as MapLibreMap,
  NavigationControl,
  ScaleControl,
  setWorkerUrl,
  type LngLat,
  type MapMouseEvent,
} from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { loadBasemapStyle, OSM_ATTRIBUTION, SOFIA_CENTER, SOFIA_ZOOM } from './basemap';

// The bundler moves maplibre into a hashed chunk, so the worker cannot be found relative to it.
setWorkerUrl(workerUrl);

export type FeatureClickHandler = (lngLat: LngLat, properties: Record<string, unknown>) => void;

interface MapContextValue {
  map: MapLibreMap;
  registerClickable: (layerIds: string[], handler: FeatureClickHandler) => () => void;
}

const MapContext = createContext<MapContextValue | null>(null);

export function useMapContext(): MapContextValue {
  const context = useContext(MapContext);
  if (!context) throw new Error('Map components must be rendered inside <MapView>.');
  return context;
}

export const useMap = () => useMapContext().map;

export const isMarkerEvent = (event: MapMouseEvent) =>
  event.originalEvent.target instanceof Element && event.originalEvent.target.closest('.maplibregl-marker') !== null;

interface MapViewProps {
  children?: ReactNode;
  className?: string;
  popupsEnabled?: boolean;
  cursor?: string;
  printable?: boolean;
}

export function MapView({ children, className, popupsEnabled = true, cursor, printable = false }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MapLibreMap | null>(null);
  const clickables = useRef(new Map<string, FeatureClickHandler>());
  const popupsEnabledRef = useRef(popupsEnabled);
  const cursorRef = useRef(cursor);

  useEffect(() => {
    let disposed = false;
    let instance: MapLibreMap | undefined;
    void loadBasemapStyle().then((style) => {
      if (disposed || !containerRef.current) return;
      instance = new MapLibreMap({
        container: containerRef.current,
        style,
        center: SOFIA_CENTER,
        zoom: SOFIA_ZOOM,
        attributionControl: false,
        canvasContextAttributes: { preserveDrawingBuffer: printable },
      });
      instance.addControl(new AttributionControl({ compact: false, customAttribution: OSM_ATTRIBUTION }));
      instance.addControl(new NavigationControl({ showCompass: false }), 'top-right');
      instance.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-left');
      const ready = instance;
      ready.once('style.load', () => {
        if (!disposed) setMap(ready);
      });
    });
    return () => {
      disposed = true;
      setMap(null);
      instance?.remove();
    };
  }, [printable]);

  useEffect(() => {
    popupsEnabledRef.current = popupsEnabled;
    cursorRef.current = cursor;
    if (map) map.getCanvas().style.cursor = cursor ?? '';
  }, [map, popupsEnabled, cursor]);

  useEffect(() => {
    if (!map) return;
    const interactiveLayers = () => [...clickables.current.keys()].filter((id) => map.getLayer(id));
    const topFeature = (event: MapMouseEvent) => {
      const layers = interactiveLayers();
      return layers.length ? map.queryRenderedFeatures(event.point, { layers })[0] : undefined;
    };
    const onClick = (event: MapMouseEvent) => {
      if (!popupsEnabledRef.current || isMarkerEvent(event)) return;
      const feature = topFeature(event);
      if (feature) clickables.current.get(feature.layer.id)?.(event.lngLat, feature.properties ?? {});
    };
    const onMove = (event: MapMouseEvent) => {
      if (cursorRef.current) return;
      const hit = popupsEnabledRef.current && topFeature(event) !== undefined;
      map.getCanvas().style.cursor = hit ? 'pointer' : '';
    };
    map.on('click', onClick);
    map.on('mousemove', onMove);
    return () => {
      map.off('click', onClick);
      map.off('mousemove', onMove);
    };
  }, [map]);

  const registerClickable = useCallback((layerIds: string[], handler: FeatureClickHandler) => {
    for (const id of layerIds) clickables.current.set(id, handler);
    return () => {
      for (const id of layerIds) if (clickables.current.get(id) === handler) clickables.current.delete(id);
    };
  }, []);

  const context = useMemo(() => (map ? { map, registerClickable } : null), [map, registerClickable]);

  return (
    <div className={className ? `map ${className}` : 'map'}>
      <div ref={containerRef} className="map__canvas" />
      {context ? (
        <MapContext.Provider value={context}>{children}</MapContext.Provider>
      ) : (
        <div className="map__loading">Зареждане на картата…</div>
      )}
    </div>
  );
}
