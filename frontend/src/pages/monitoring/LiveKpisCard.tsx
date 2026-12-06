import type { LiveKpis } from '../../api/types';
import { AsyncContent, Card, Stat } from '../../components/ui';
import type { AsyncState } from '../../hooks/usePolling';
import { fmtNumber, fmtTime, fmtUnit } from '../../lib/format';
import { DRONE_STATE, REJECT_REASON } from '../../lib/labels';

export function LiveKpisCard({ liveKpis }: { liveKpis: AsyncState<LiveKpis> }) {
  return (
    <Card title="Показатели на живо">
      <AsyncContent state={liveKpis} loadingLabel="Зареждане на показателите…">
        {(kpis) => <LiveKpisDetails kpis={kpis} />}
      </AsyncContent>
    </Card>
  );
}

function LiveKpisDetails({ kpis }: { kpis: LiveKpis }) {
  const rejected = kpis.rejected ?? { range: 0, weather: 0, geozone: 0 };
  const rejectedTotal = rejected.range + rejected.weather + rejected.geozone;
  const rejectedHint = (Object.keys(rejected) as (keyof typeof rejected)[])
    .filter((reason) => rejected[reason] > 0)
    .map((reason) => `${REJECT_REASON[reason]}: ${rejected[reason]}`)
    .join(', ');

  return (
    <>
      <p className="muted">От {fmtTime(kpis.since)} днес</p>
      <div className="stat-grid stat-grid--3">
        <Stat label="Поръчки" value={fmtNumber(kpis.orders, 0)} />
        <Stat label="Доставени" value={fmtNumber(kpis.delivered, 0)} tone="ok" />
        <Stat label="Отказани" value={fmtNumber(rejectedTotal, 0)} hint={rejectedHint || undefined} tone={rejectedTotal ? 'warn' : undefined} />
        <Stat label="Чакат" value={fmtNumber(kpis.waiting, 0)} />
        <Stat label="В доставка" value={fmtNumber(kpis.in_delivery, 0)} />
        <Stat label="Средно време" value={fmtUnit(kpis.avg_delivery_min, 'мин.')} />
      </div>
      <ul className="drone-states">
        {(Object.keys(DRONE_STATE) as (keyof typeof DRONE_STATE)[]).map((state) => (
          <li key={state}>
            <span className="dot" style={{ background: DRONE_STATE[state].color }} />
            {DRONE_STATE[state].label}: <strong>{fmtNumber(kpis.drones?.[state], 0)}</strong>
          </li>
        ))}
      </ul>
    </>
  );
}
