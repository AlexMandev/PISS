import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAndRunScenario, getRecommendations, suspendFlights } from '../../api/rest';
import type { Recommendation, Severity } from '../../api/types';
import { ScenarioSelect } from '../../components/ScenarioSelect';
import { AsyncContent, Badge, ErrorNote, Note } from '../../components/ui';
import { useAction } from '../../hooks/useAction';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useAsync } from '../../hooks/usePolling';
import { useScenarioParam } from '../../hooks/useScenarioParam';
import { fmtNumber, fmtTime } from '../../lib/format';
import { RECOMMENDATION_TYPE, labelOf, SEVERITY } from '../../lib/labels';

const SEVERITY_ORDER: Record<Severity, number> = { critical: 0, warning: 1, info: 2 };

export default function RecommendationsPage() {
  usePageTitle('Препоръки');
  const [scenarioId, setScenarioId] = useScenarioParam();
  const recommendations = useAsync((signal) => getRecommendations(scenarioId, signal), [scenarioId]);

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <h1>Препоръки</h1>
          <p className="muted">
            Препоръките следват прости правила върху показателите К1–К6. Всяка посочва кой показател подобрява, с колко и
            кое ограничение спазва.
          </p>
        </div>
        <ScenarioSelect id="recommendations-scenario" label="Сценарий" value={scenarioId} onChange={setScenarioId} />
      </header>

      <AsyncContent state={recommendations} loadingLabel="Изчисляване на препоръките…">
        {(list) =>
          list.length === 0 ? (
            <Note tone="ok">Няма препоръки: показателите са в целевите граници и прогнозата позволява полети.</Note>
          ) : (
            <div className="recommendations">
              {[...list]
                .sort((a, b) => (SEVERITY_ORDER[a.severity] ?? 3) - (SEVERITY_ORDER[b.severity] ?? 3))
                .map((recommendation) => (
                  <RecommendationCard key={recommendation.id} recommendation={recommendation} onApplied={recommendations.reload} />
                ))}
            </div>
          )
        }
      </AsyncContent>
    </div>
  );
}

function RecommendationCard({ recommendation, onApplied }: { recommendation: Recommendation; onApplied: () => void }) {
  const severity = SEVERITY[recommendation.severity] ?? { label: recommendation.severity, tone: 'neutral' as const };
  const { effect } = recommendation;
  return (
    <article className={`recommendation recommendation--${severity.tone}`}>
      <header className="recommendation__header">
        <Badge tone={severity.tone}>{severity.label}</Badge>
        <span className="recommendation__type">{labelOf(RECOMMENDATION_TYPE, recommendation.type)}</span>
        <span className="kpi-chip">{recommendation.kpi}</span>
      </header>
      <h2 className="recommendation__title">{recommendation.title}</h2>
      <p>{recommendation.text}</p>
      {effect && (
        <div className="effect">
          <span className="effect__label">Ефект върху {recommendation.kpi}:</span>
          <span className="effect__values">
            {fmtNumber(effect.before, 2)} → <strong>{fmtNumber(effect.after, 2)}</strong> {effect.unit}
          </span>
          {effect.text && <span className="muted">{effect.text}</span>}
        </div>
      )}
      <dl className="recommendation__facts">
        <dt>Ограничение</dt>
        <dd>{recommendation.constraint || '—'}</dd>
        <dt>Правило</dt>
        <dd>{recommendation.rule || '—'}</dd>
      </dl>
      <details className="evidence">
        <summary>Обосновка (използвани данни)</summary>
        <pre>{JSON.stringify(recommendation.evidence ?? {}, null, 2)}</pre>
      </details>
      <RecommendationAction recommendation={recommendation} onApplied={onApplied} />
    </article>
  );
}

function RecommendationAction({ recommendation, onApplied }: { recommendation: Recommendation; onApplied: () => void }) {
  const navigate = useNavigate();
  const [message, setMessage] = useState<string | null>(null);
  const createScenario = useAction(createAndRunScenario);
  const suspend = useAction(suspendFlights);
  const { action } = recommendation;
  if (!action) return null;

  if (action.kind === 'create_scenario') {
    const apply = async () => {
      const created = await createScenario.run(action.body);
      if (created) navigate(`/scenarios/${created.id}`);
    };
    return (
      <div className="recommendation__action">
        <button type="button" className="btn btn--primary" disabled={createScenario.busy} onClick={() => void apply()}>
          {createScenario.busy ? 'Създаване…' : 'Създай сценарий и го стартирай'}
        </button>
        {createScenario.error && <ErrorNote message={createScenario.error} />}
      </div>
    );
  }

  const apply = async () => {
    const result = await suspend.run({ until: action.until, reason: recommendation.title });
    if (!result) return;
    setMessage(`Полетите в живия двойник са спрени до ${fmtTime(action.until)}.`);
    onApplied();
  };
  return (
    <div className="recommendation__action">
      <button type="button" className="btn btn--danger" disabled={suspend.busy || message !== null} onClick={() => void apply()}>
        Спри полетите до {fmtTime(action.until)}
      </button>
      {suspend.error && <ErrorNote message={suspend.error} />}
      {message && <Note tone="ok">{message}</Note>}
    </div>
  );
}
