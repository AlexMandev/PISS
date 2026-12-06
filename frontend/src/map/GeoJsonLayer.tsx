import type {
  CircleLayerSpecification,
  FillLayerSpecification,
  LayerSpecification,
  LineLayerSpecification,
  SymbolLayerSpecification,
} from '@maplibre/maplibre-gl-style-spec';
import type { FeatureCollection } from 'geojson';
import type { GeoJSONSource, LngLat } from 'maplibre-gl';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { MapPopup } from './MapPopup';
import { useMapContext } from './MapView';

type WithoutIdAndSource<T> = T extends unknown ? Omit<T, 'id' | 'source'> : never;

export type LayerDef = { id: string } & WithoutIdAndSource<
  CircleLayerSpecification | FillLayerSpecification | LineLayerSpecification | SymbolLayerSpecification
>;

const EMPTY_COLLECTION: FeatureCollection = { type: 'FeatureCollection', features: [] };

interface GeoJsonLayerProps<P> {
  id: string;
  data: FeatureCollection | null | undefined;
  /** Must be a stable (module-level) array: layers are added once per source. */
  layers: LayerDef[];
  visible?: boolean;
  attribution?: string;
  popup?: (properties: P) => ReactNode;
}

interface Selection {
  lngLat: LngLat;
  properties: Record<string, unknown>;
}

export function GeoJsonLayer<P>({ id, data, layers, visible = true, attribution, popup }: GeoJsonLayerProps<P>) {
  const { map, registerClickable } = useMapContext();
  const [selected, setSelected] = useState<Selection | null>(null);
  const layerIds = useMemo(() => layers.map((layer) => `${id}-${layer.id}`), [id, layers]);
  const latest = useRef({ data, visible });

  useEffect(() => {
    latest.current = { data, visible };
  });

  useEffect(() => {
    map.addSource(id, { type: 'geojson', data: latest.current.data ?? EMPTY_COLLECTION, attribution });
    const visibility = latest.current.visible ? 'visible' : 'none';
    layers.forEach((layer, index) => {
      map.addLayer({
        ...layer,
        id: layerIds[index],
        source: id,
        layout: { ...layer.layout, visibility },
      } as LayerSpecification);
    });
    return () => {
      try {
        for (const layerId of layerIds) if (map.getLayer(layerId)) map.removeLayer(layerId);
        if (map.getSource(id)) map.removeSource(id);
      } catch {
        // The whole map was already removed together with its layers.
      }
    };
  }, [map, id, layers, layerIds, attribution]);

  useEffect(() => {
    map.getSource<GeoJSONSource>(id)?.setData(data ?? EMPTY_COLLECTION);
  }, [map, id, data]);

  useEffect(() => {
    for (const layerId of layerIds) {
      if (map.getLayer(layerId)) map.setLayoutProperty(layerId, 'visibility', visible ? 'visible' : 'none');
    }
  }, [map, layerIds, visible]);

  const clickable = popup !== undefined;
  useEffect(() => {
    if (!clickable) return;
    return registerClickable(layerIds, (lngLat, properties) => setSelected({ lngLat, properties }));
  }, [registerClickable, layerIds, clickable]);

  if (!popup || !selected || !visible) return null;
  return (
    <MapPopup lngLat={selected.lngLat} onClose={() => setSelected((current) => (current === selected ? null : current))}>
      {popup(selected.properties as P)}
    </MapPopup>
  );
}
