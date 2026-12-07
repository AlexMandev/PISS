import { Fragment, type ReactNode } from 'react';
import type { GeozoneProps, HubFeatureProps, LockerFeatureProps, PharmacyProps, PopulationProps, RestaurantProps } from '../api/ogc';
import type { CoverageProperties, FlightProperties } from '../api/types';
import { Badge } from '../components/ui';
import { fmtNumber, fmtUnit } from '../lib/format';
import { FLIGHT_LEG, GEOZONE_RESTRICTION, labelOf } from '../lib/labels';

interface PopupBodyProps {
  title: ReactNode;
  subtitle?: ReactNode;
  rows?: [string, ReactNode][];
  children?: ReactNode;
}

export function PopupBody({ title, subtitle, rows, children }: PopupBodyProps) {
  return (
    <div className="popup">
      <div className="popup__title">{title}</div>
      {subtitle && <div className="popup__subtitle">{subtitle}</div>}
      {rows && rows.length > 0 && (
        <dl className="popup__rows">
          {rows.map(([label, value]) => (
            <Fragment key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </Fragment>
          ))}
        </dl>
      )}
      {children}
    </div>
  );
}

export const hubPopup = (p: HubFeatureProps) => (
  <PopupBody title={p.name || `Хъб ${p.code}`} subtitle={`Хъб ${p.code ?? ''}`} rows={[['Дронове', fmtNumber(p.drones, 0)]]} />
);

export const lockerPopup = (p: LockerFeatureProps) => (
  <PopupBody title={p.name || `Шкафче ${p.code}`} subtitle={`Шкафче ${p.code ?? ''}`} />
);

function altitudeRange(lower: number | null | undefined, upper: number | null | undefined) {
  if (lower == null && upper == null) return '—';
  return `${fmtNumber(lower ?? 0, 0)}–${upper == null ? '…' : fmtNumber(upper, 0)} м`;
}

export const geozonePopup = (p: GeozoneProps) => (
  <PopupBody
    title={p.name || `Геозона ${p.zone_code}`}
    subtitle={
      <>
        Геозона {p.zone_code} {p.is_no_fly && <Badge tone="error">без полети</Badge>}
      </>
    }
    rows={[
      ['Ограничение', labelOf(GEOZONE_RESTRICTION, p.restriction)],
      ['Височина', altitudeRange(p.lower_m, p.upper_m)],
    ]}
  >
    {p.message && <p className="popup__text">{p.message}</p>}
  </PopupBody>
);

export const pharmacyPopup = (p: PharmacyProps) => (
  <PopupBody title={p.name || 'Аптека без име'} subtitle="Аптека (OpenStreetMap)" />
);

export const restaurantPopup = (p: RestaurantProps) => (
  <PopupBody title={p.name || 'Заведение без име'} subtitle={`Заведение (${p.amenity ?? 'OpenStreetMap'})`} />
);

export const populationPopup = (p: PopulationProps) => (
  <PopupBody title="Клетка 1 км²" subtitle={p.grd_id} rows={[['Население', fmtNumber(p.population, 0)]]} />
);

export const coveragePopup = (p: CoverageProperties) => (
  <PopupBody
    title={p.covered ? 'Покрита клетка' : 'Непокрита клетка'}
    subtitle="Клетка 200 × 200 м"
    rows={[
      ['Жители', fmtNumber(p.population, 0)],
      ['Време за доставка', fmtUnit(p.minutes, 'мин.')],
      ['Най-близко шкафче', p.locker_code ?? '—'],
    ]}
  />
);

export const flightPopup = (p: FlightProperties) => (
  <PopupBody
    title={`Полет по поръчка ${p.order_id}`}
    subtitle={p.rerouted ? <Badge tone="warn">заобикаля геозона</Badge> : 'директен маршрут'}
    rows={[
      ['Хъб', p.hub_code ?? '—'],
      ['Етап', labelOf(FLIGHT_LEG, p.leg)],
    ]}
  />
);
