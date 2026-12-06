import type { MapMouseEvent } from 'maplibre-gl';
import { useEffect, useRef, useState, type Dispatch } from 'react';
import type { CoverageCollection, FlightCollection } from '../../api/types';
import { useCollection } from '../../hooks/useCollection';
import { fmtNumber } from '../../lib/format';
import { EditableMarker } from '../../map/EditableMarker';
import { GeoJsonLayer } from '../../map/GeoJsonLayer';
import { LayerPanel, type LayerToggle } from '../../map/LayerPanel';
import { KeyLegend } from '../../map/Legend';
import { isMarkerEvent, MapView, useMap } from '../../map/MapView';
import { COLORS, COVERAGE_LAYERS, FLIGHT_LAYERS, GEOZONE_LAYERS } from '../../map/layerStyles';
import { coveragePopup, flightPopup, geozonePopup } from '../../map/popups';
import { GEOZONE_SOURCE } from '../../map/sources';
import { MAX_DRONES, MIN_DRONES, type DraftAction, type DraftHub, type DraftLocker, type NetworkDraft, type SiteKind } from './networkDraft';

type EditorMode = 'view' | SiteKind;

interface NetworkEditorProps {
  draft: NetworkDraft;
  dispatch: Dispatch<DraftAction>;
  editable: boolean;
  newHubDrones: number;
  coverage: CoverageCollection | undefined;
  flights: FlightCollection | undefined;
}

const COVERAGE_LEGEND = [
  { label: 'до 15 мин. (размер – жители)', swatch: { kind: 'dot' as const, color: COLORS.covered } },
  { label: 'над 15 мин. или без доставка', swatch: { kind: 'dot' as const, color: COLORS.uncovered } },
];

const FLIGHT_LEGEND = [
  { label: 'директен маршрут', swatch: { kind: 'line' as const, color: COLORS.flight } },
  { label: 'заобикаля геозона', swatch: { kind: 'line' as const, color: COLORS.rerouted } },
];

export function NetworkEditor({ draft, dispatch, editable, newHubDrones, coverage, flights }: NetworkEditorProps) {
  const [mode, setMode] = useState<EditorMode>('view');
  const [visible, setVisible] = useState({ geozones: true, coverage: true, flights: true });
  const geozones = useCollection('geozones', visible.geozones);
  const activeMode = editable ? mode : 'view';
  const totalDrones = draft.hubs.reduce((sum, hub) => sum + hub.drones, 0);

  const layerItems: LayerToggle[] = [
    {
      key: 'geozones',
      label: 'Геозони',
      swatch: { kind: 'fill', color: COLORS.noFly },
      visible: visible.geozones,
      loading: geozones.loading,
      error: geozones.error,
      count: geozones.data?.features.length,
    },
  ];
  if (coverage) {
    layerItems.push({
      key: 'coverage',
      label: 'Покритие на жителите',
      swatch: { kind: 'dot', color: COLORS.covered },
      visible: visible.coverage,
      count: coverage.features.length,
      legend: <KeyLegend items={COVERAGE_LEGEND} />,
    });
  }
  if (flights) {
    layerItems.push({
      key: 'flights',
      label: 'Маршрути (извадка)',
      swatch: { kind: 'line', color: COLORS.rerouted },
      visible: visible.flights,
      count: flights.features.length,
      legend: <KeyLegend items={FLIGHT_LEGEND} />,
    });
  }

  return (
    <div className="editor">
      <div className="editor__toolbar">
        {editable ? (
          <div className="segmented" role="group" aria-label="Режим на картата">
            <ModeButton mode="view" current={activeMode} onSelect={setMode} label="Преглед" />
            <ModeButton mode="hub" current={activeMode} onSelect={setMode} label="+ Хъб" />
            <ModeButton mode="locker" current={activeMode} onSelect={setMode} label="+ Шкафче" />
          </div>
        ) : (
          <span className="muted small">Мрежата на този сценарий е само за преглед.</span>
        )}
        <span className="editor__summary">
          {fmtNumber(draft.hubs.length, 0)} хъба · {fmtNumber(draft.lockers.length, 0)} шкафчета · {fmtNumber(totalDrones, 0)} дрона
        </span>
      </div>
      {activeMode !== 'view' && (
        <p className="editor__hint">
          Щракнете върху картата, за да добавите {activeMode === 'hub' ? 'хъб' : 'шкафче'}. Маркерите се местят с влачене.
        </p>
      )}
      <div className="map-area map-area--editor">
        <MapView popupsEnabled={activeMode === 'view'} cursor={activeMode === 'view' ? undefined : 'crosshair'}>
          <GeoJsonLayer
            id="geozones"
            data={geozones.data}
            layers={GEOZONE_LAYERS}
            visible={visible.geozones}
            attribution={GEOZONE_SOURCE}
            popup={geozonePopup}
          />
          <GeoJsonLayer id="coverage" data={coverage} layers={COVERAGE_LAYERS} visible={visible.coverage && !!coverage} popup={coveragePopup} />
          <GeoJsonLayer id="flights" data={flights} layers={FLIGHT_LAYERS} visible={visible.flights && !!flights} popup={flightPopup} />
          {draft.lockers.map((locker) => (
            <LockerMarker key={locker.key} locker={locker} editable={editable} dispatch={dispatch} />
          ))}
          {draft.hubs.map((hub) => (
            <HubMarker key={hub.key} hub={hub} editable={editable} dispatch={dispatch} />
          ))}
          {activeMode !== 'view' && (
            <AddOnClick onAdd={(lon, lat) => dispatch({ type: 'add', kind: activeMode, lon, lat, drones: newHubDrones })} />
          )}
        </MapView>
        <LayerPanel
          items={layerItems}
          onToggle={(key) => setVisible((current) => ({ ...current, [key]: !current[key as keyof typeof current] }))}
        />
      </div>
    </div>
  );
}

interface ModeButtonProps {
  mode: EditorMode;
  current: EditorMode;
  label: string;
  onSelect: (mode: EditorMode) => void;
}

function ModeButton({ mode, current, label, onSelect }: ModeButtonProps) {
  return (
    <button type="button" className={mode === current ? 'active' : undefined} aria-pressed={mode === current} onClick={() => onSelect(mode)}>
      {label}
    </button>
  );
}

function AddOnClick({ onAdd }: { onAdd: (lon: number, lat: number) => void }) {
  const map = useMap();
  const onAddRef = useRef(onAdd);

  useEffect(() => {
    onAddRef.current = onAdd;
  });

  useEffect(() => {
    const onClick = (event: MapMouseEvent) => {
      if (!isMarkerEvent(event)) onAddRef.current(event.lngLat.lng, event.lngLat.lat);
    };
    map.on('click', onClick);
    return () => {
      map.off('click', onClick);
    };
  }, [map]);

  return null;
}

interface HubMarkerProps {
  hub: DraftHub;
  editable: boolean;
  dispatch: Dispatch<DraftAction>;
}

function HubMarker({ hub, editable, dispatch }: HubMarkerProps) {
  const title = hub.code ? `${hub.code}${hub.name ? ` · ${hub.name}` : ''}` : 'Нов хъб (незапазен)';
  return (
    <EditableMarker
      lon={hub.lon}
      lat={hub.lat}
      variant="hub"
      label={`${hub.code ?? 'нов'} · ${hub.drones}`}
      draggable={editable}
      onMove={(lon, lat) => dispatch({ type: 'move', kind: 'hub', key: hub.key, lon, lat })}
      popup={
        <div className="popup">
          <div className="popup__title">{title}</div>
          <div className="popup__subtitle">Хъб</div>
          <div className="stepper">
            <span>Дронове:</span>
            <button
              type="button"
              disabled={!editable || hub.drones <= MIN_DRONES}
              aria-label="Един дрон по-малко"
              onClick={() => dispatch({ type: 'setDrones', key: hub.key, drones: hub.drones - 1 })}
            >
              −
            </button>
            <strong>{hub.drones}</strong>
            <button
              type="button"
              disabled={!editable || hub.drones >= MAX_DRONES}
              aria-label="Един дрон повече"
              onClick={() => dispatch({ type: 'setDrones', key: hub.key, drones: hub.drones + 1 })}
            >
              +
            </button>
          </div>
          {editable && (
            <button type="button" className="btn btn--small btn--danger-outline" onClick={() => dispatch({ type: 'remove', kind: 'hub', key: hub.key })}>
              Изтрий хъба
            </button>
          )}
        </div>
      }
    />
  );
}

interface LockerMarkerProps {
  locker: DraftLocker;
  editable: boolean;
  dispatch: Dispatch<DraftAction>;
}

function LockerMarker({ locker, editable, dispatch }: LockerMarkerProps) {
  const title = locker.code ? `${locker.code}${locker.name ? ` · ${locker.name}` : ''}` : 'Ново шкафче (незапазено)';
  return (
    <EditableMarker
      lon={locker.lon}
      lat={locker.lat}
      variant="locker"
      label={locker.code ?? 'ново'}
      draggable={editable}
      onMove={(lon, lat) => dispatch({ type: 'move', kind: 'locker', key: locker.key, lon, lat })}
      popup={
        <div className="popup">
          <div className="popup__title">{title}</div>
          <div className="popup__subtitle">Шкафче</div>
          {editable && (
            <button
              type="button"
              className="btn btn--small btn--danger-outline"
              onClick={() => dispatch({ type: 'remove', kind: 'locker', key: locker.key })}
            >
              Изтрий шкафчето
            </button>
          )}
        </div>
      }
    />
  );
}
