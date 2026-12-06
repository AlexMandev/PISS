import { useState } from 'react';
import { LIVE_SCENARIO_ID } from '../../api/ogc';
import { getDrones } from '../../api/sensorthings';
import { Badge } from '../../components/ui';
import { useCollection } from '../../hooks/useCollection';
import { usePolling } from '../../hooks/usePolling';
import { fmtNumber, fmtTime } from '../../lib/format';
import { DRONE_STATE, labelOf } from '../../lib/labels';
import { GeoJsonLayer } from '../../map/GeoJsonLayer';
import { LayerPanel, type LayerToggle } from '../../map/LayerPanel';
import { KeyLegend, StepLegend } from '../../map/Legend';
import { MapView } from '../../map/MapView';
import {
  COLORS,
  DRONE_LAYERS,
  GEOZONE_LAYERS,
  HUB_LAYERS,
  LOCKER_LAYERS,
  PHARMACY_LAYERS,
  POPULATION_LAYERS,
  POPULATION_STEPS,
  RESTAURANT_LAYERS,
} from '../../map/layerStyles';
import {
  geozonePopup,
  hubPopup,
  lockerPopup,
  pharmacyPopup,
  populationPopup,
  PopupBody,
  restaurantPopup,
} from '../../map/popups';
import { useAnimatedDrones, type DroneFeatureProps } from './useAnimatedDrones';

const DRONE_POLL_MS = 5000;
const LIVE_FILTER = { scenario_id: LIVE_SCENARIO_ID };
const OSM_SOURCE = 'Данни: OpenStreetMap (ODbL)';
const POPULATION_SOURCE = 'Население: © European Union, Eurostat, Census 2021';
const GEOZONE_SOURCE = 'Геозони: ГД ГВА';

type LayerKey = 'drones' | 'hubs' | 'lockers' | 'geozones' | 'pharmacies' | 'restaurants' | 'population';

const INITIAL_VISIBILITY: Record<LayerKey, boolean> = {
  drones: true,
  hubs: true,
  lockers: true,
  geozones: true,
  pharmacies: true,
  restaurants: false,
  population: false,
};

const DRONE_LEGEND = Object.values(DRONE_STATE).map((state) => ({
  label: state.label,
  swatch: { kind: 'dot' as const, color: state.color },
}));

const GEOZONE_LEGEND = [
  { label: 'забранени полети', swatch: { kind: 'fill' as const, color: COLORS.noFly } },
  { label: 'с ограничения', swatch: { kind: 'dash' as const, color: COLORS.restricted } },
];

const DRONE_STATE_LABELS = Object.fromEntries(Object.entries(DRONE_STATE).map(([key, value]) => [key, value.label]));

const dronePopup = (p: DroneFeatureProps) => (
  <PopupBody
    title={`Дрон ${p.code}`}
    subtitle={p.state ? <Badge tone="info">{labelOf(DRONE_STATE_LABELS, p.state)}</Badge> : 'състоянието е неизвестно'}
    rows={[
      ['Батерия', p.battery == null ? '—' : `${fmtNumber(p.battery, 0)} %`],
      ['Хъб', p.hub_code ?? '—'],
      ['Последно измерване', fmtTime(p.observed_at)],
    ]}
  />
);

export function LiveMap() {
  const [visible, setVisible] = useState(INITIAL_VISIBILITY);
  const toggle = (key: string) => setVisible((current) => ({ ...current, [key]: !current[key as LayerKey] }));

  const hubs = useCollection('hubs', visible.hubs, LIVE_FILTER);
  const lockers = useCollection('lockers', visible.lockers, LIVE_FILTER);
  const geozones = useCollection('geozones', visible.geozones);
  const pharmacies = useCollection('pharmacies', visible.pharmacies);
  const restaurants = useCollection('restaurants', visible.restaurants);
  const population = useCollection('population', visible.population);
  const drones = usePolling(getDrones, [], { intervalMs: DRONE_POLL_MS, enabled: visible.drones });
  const droneFeatures = useAnimatedDrones(drones.data, DRONE_POLL_MS);

  const items: LayerToggle[] = [
    {
      key: 'drones',
      label: 'Дронове (на живо)',
      swatch: { kind: 'dot', color: DRONE_STATE.flying.color },
      visible: visible.drones,
      loading: drones.loading,
      error: drones.error,
      count: drones.data?.length,
      legend: <KeyLegend items={DRONE_LEGEND} />,
    },
    {
      key: 'hubs',
      label: 'Хъбове',
      swatch: { kind: 'dot', color: COLORS.hub },
      visible: visible.hubs,
      loading: hubs.loading,
      error: hubs.error,
      count: hubs.data?.features.length,
    },
    {
      key: 'lockers',
      label: 'Шкафчета',
      swatch: { kind: 'dot', color: COLORS.locker },
      visible: visible.lockers,
      loading: lockers.loading,
      error: lockers.error,
      count: lockers.data?.features.length,
    },
    {
      key: 'geozones',
      label: 'Геозони',
      swatch: { kind: 'fill', color: COLORS.noFly },
      visible: visible.geozones,
      loading: geozones.loading,
      error: geozones.error,
      count: geozones.data?.features.length,
      legend: <KeyLegend items={GEOZONE_LEGEND} />,
    },
    {
      key: 'pharmacies',
      label: 'Аптеки',
      swatch: { kind: 'dot', color: COLORS.pharmacy },
      visible: visible.pharmacies,
      loading: pharmacies.loading,
      error: pharmacies.error,
      count: pharmacies.data?.features.length,
    },
    {
      key: 'restaurants',
      label: 'Ресторанти',
      swatch: { kind: 'dot', color: COLORS.restaurant },
      visible: visible.restaurants,
      loading: restaurants.loading,
      error: restaurants.error,
      count: restaurants.data?.features.length,
    },
    {
      key: 'population',
      label: 'Население (клетки 1 км²)',
      swatch: { kind: 'fill', color: POPULATION_STEPS[4].color },
      visible: visible.population,
      loading: population.loading,
      error: population.error,
      count: population.data?.features.length,
      legend: <StepLegend steps={POPULATION_STEPS} unit="жители" />,
    },
  ];

  return (
    <div className="map-area">
      <MapView>
        <GeoJsonLayer
          id="population"
          data={population.data}
          layers={POPULATION_LAYERS}
          visible={visible.population}
          attribution={POPULATION_SOURCE}
          popup={populationPopup}
        />
        <GeoJsonLayer
          id="geozones"
          data={geozones.data}
          layers={GEOZONE_LAYERS}
          visible={visible.geozones}
          attribution={GEOZONE_SOURCE}
          popup={geozonePopup}
        />
        <GeoJsonLayer
          id="restaurants"
          data={restaurants.data}
          layers={RESTAURANT_LAYERS}
          visible={visible.restaurants}
          attribution={OSM_SOURCE}
          popup={restaurantPopup}
        />
        <GeoJsonLayer
          id="pharmacies"
          data={pharmacies.data}
          layers={PHARMACY_LAYERS}
          visible={visible.pharmacies}
          attribution={OSM_SOURCE}
          popup={pharmacyPopup}
        />
        <GeoJsonLayer id="lockers" data={lockers.data} layers={LOCKER_LAYERS} visible={visible.lockers} popup={lockerPopup} />
        <GeoJsonLayer id="hubs" data={hubs.data} layers={HUB_LAYERS} visible={visible.hubs} popup={hubPopup} />
        <GeoJsonLayer id="drones" data={droneFeatures} layers={DRONE_LAYERS} visible={visible.drones} popup={dronePopup} />
      </MapView>
      <LayerPanel items={items} onToggle={toggle} />
    </div>
  );
}
