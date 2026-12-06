import { useState } from 'react';
import { Link } from 'react-router-dom';
import { suspendFlights } from '../../api/rest';
import type { LiveKpis, Recommendation, SuspendRequest } from '../../api/types';
import { Badge, Card, ErrorNote, Note } from '../../components/ui';
import { useAction } from '../../hooks/useAction';
import type { AsyncState } from '../../hooks/usePolling';
import { fmtUntil } from '../../lib/format';
import { SEVERITY } from '../../lib/labels';

const SUSPEND_HOURS = [1, 3, 6, 12];

interface FlightStatusCardProps {
  liveKpis: AsyncState<LiveKpis>;
  recommendations: AsyncState<Recommendation[]>;
  onChanged: () => void;
}

const isUrgent = (recommendation: Recommendation) =>
  recommendation.severity === 'critical' || recommendation.action?.kind === 'suspend_flights';

export function FlightStatusCard({ liveKpis, recommendations, onChanged }: FlightStatusCardProps) {
  const suspend = useAction(async (request: SuspendRequest) => {
    await suspendFlights(request);
    onChanged();
  });
  const suspended = liveKpis.data?.flights_suspended ?? false;
  const urgent = recommendations.data?.filter(isUrgent) ?? [];

  return (
    <Card
      title="Полети"
      actions={
        liveKpis.data && (
          <Badge tone={suspended ? 'error' : 'ok'}>{suspended ? 'полетите са спрени' : 'полетите са разрешени'}</Badge>
        )
      }
    >
      {suspended && liveKpis.data?.suspended_until && (
        <p className="muted">Спрени до {fmtUntil(liveKpis.data.suspended_until)}</p>
      )}
      {suspended && liveKpis.data?.suspension_reason && <p className="muted">Причина: {liveKpis.data.suspension_reason}</p>}
      {liveKpis.error && !liveKpis.data && <Note tone="warn">Състоянието на полетите не е известно ({liveKpis.error}).</Note>}

      {urgent.map((recommendation) => (
        <UrgentRecommendation
          key={recommendation.id}
          recommendation={recommendation}
          suspended={suspended}
          busy={suspend.busy}
          onSuspend={(until) => void suspend.run({ until, reason: recommendation.title })}
        />
      ))}
      {recommendations.error && !recommendations.data && (
        <Note tone="warn">Препоръките не са достъпни ({recommendations.error}).</Note>
      )}

      {suspended ? (
        <button
          type="button"
          className="btn"
          disabled={suspend.busy}
          onClick={() => void suspend.run({ until: null, reason: 'Ръчно възобновяване от планиращия' })}
        >
          Възобнови полетите
        </button>
      ) : (
        <ManualSuspend busy={suspend.busy} onSuspend={(until) => void suspend.run({ until, reason: 'Ръчно спиране от планиращия' })} />
      )}
      {suspend.error && <ErrorNote message={suspend.error} />}
      <p className="muted">
        <Link to="/recommendations">Всички препоръки за текущата мрежа →</Link>
      </p>
    </Card>
  );
}

interface UrgentRecommendationProps {
  recommendation: Recommendation;
  suspended: boolean;
  busy: boolean;
  onSuspend: (until: string) => void;
}

function UrgentRecommendation({ recommendation, suspended, busy, onSuspend }: UrgentRecommendationProps) {
  const { action } = recommendation;
  return (
    <div className={`alert alert--${SEVERITY[recommendation.severity]?.tone ?? 'warn'}`}>
      <div className="alert__title">{recommendation.title}</div>
      <p>{recommendation.text}</p>
      {recommendation.effect?.text && <p className="muted">Ефект: {recommendation.effect.text}</p>}
      {action?.kind === 'suspend_flights' && !suspended && (
        <button type="button" className="btn btn--danger" disabled={busy} onClick={() => onSuspend(action.until)}>
          Спри полетите до {fmtUntil(action.until)}
        </button>
      )}
    </div>
  );
}

function ManualSuspend({ busy, onSuspend }: { busy: boolean; onSuspend: (until: string) => void }) {
  const [hours, setHours] = useState(SUSPEND_HOURS[1]);
  const submit = () => onSuspend(new Date(Date.now() + hours * 3_600_000).toISOString());
  return (
    <div className="inline-form">
      <label htmlFor="suspend-hours">Ръчно спиране за</label>
      <select id="suspend-hours" value={hours} onChange={(event) => setHours(Number(event.target.value))}>
        {SUSPEND_HOURS.map((option) => (
          <option key={option} value={option}>
            {option} ч.
          </option>
        ))}
      </select>
      <button type="button" className="btn btn--danger-outline" disabled={busy} onClick={submit}>
        Спри полетите
      </button>
    </div>
  );
}
