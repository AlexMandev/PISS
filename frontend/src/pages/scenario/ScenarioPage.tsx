import { useEffect, useReducer, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  createScenario,
  deleteScenario,
  getComparison,
  getCoverage,
  getFlights,
  getResults,
  getScenario,
  runScenario,
  saveScenarioNetwork,
  updateScenario,
} from '../../api/rest';
import type { ScenarioDetail } from '../../api/types';
import { ScenarioParamsFields } from '../../components/ScenarioParamsFields';
import { hasErrors, parseFormValue, toFormValue, type ScenarioFormValue } from '../../components/scenarioForm';
import { AsyncContent, Badge, Card, ErrorNote, Note } from '../../components/ui';
import { useAction } from '../../hooks/useAction';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useAsync, usePolling } from '../../hooks/usePolling';
import { SCENARIO_STATUS } from '../../lib/labels';
import { NetworkEditor } from './NetworkEditor';
import { EMPTY_DRAFT, networkReducer, toNetworkIn } from './networkDraft';
import { RunProgress } from './RunProgress';
import { ScenarioResults } from './ScenarioResults';

const SCENARIO_POLL_MS = 1500;
const DEFAULT_NEW_HUB_DRONES = 3;

export default function ScenarioPage() {
  const { id } = useParams();
  const scenarioId = Number(id);
  if (!Number.isInteger(scenarioId) || scenarioId <= 0) {
    return (
      <div className="page">
        <ErrorNote message="Невалиден номер на сценарий." />
        <Link to="/scenarios">Към списъка със сценарии</Link>
      </div>
    );
  }
  return <ScenarioView key={scenarioId} id={scenarioId} />;
}

function ScenarioView({ id }: { id: number }) {
  const navigate = useNavigate();
  const [running, setRunning] = useState(false);
  const scenario = usePolling((signal) => getScenario(id, signal), [id], {
    intervalMs: running ? SCENARIO_POLL_MS : null,
  });
  const detail = scenario.data;
  usePageTitle(detail?.name ?? 'Сценарий');

  useEffect(() => {
    setRunning(detail?.status === 'running');
  }, [detail?.status]);

  const [draft, dispatch] = useReducer(networkReducer, EMPTY_DRAFT);
  const network = detail?.network;
  useEffect(() => {
    if (network && !draft.dirty) dispatch({ type: 'reset', network });
  }, [network, draft.dirty]);

  const [paramsForm, setParamsForm] = useState<ScenarioFormValue | null>(null);
  const [showParamErrors, setShowParamErrors] = useState(false);
  const dirty = draft.dirty || paramsForm !== null;

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  const done = detail?.status === 'done';
  const resultKey = detail?.updated_at;
  const results = useAsync((signal) => getResults(id, signal), [id, resultKey], { enabled: done });
  const coverage = useAsync((signal) => getCoverage(id, signal), [id, resultKey], { enabled: done });
  const flights = useAsync((signal) => getFlights(id, signal), [id, resultKey], { enabled: done });
  const comparison = useAsync((signal) => getComparison([id], signal), [id, resultKey], {
    enabled: done && detail?.is_baseline === false,
  });

  const persist = async (current: ScenarioDetail): Promise<ScenarioDetail> => {
    let latest = current;
    if (paramsForm) {
      const parsed = parseFormValue(paramsForm);
      if (hasErrors(parsed.errors)) {
        setShowParamErrors(true);
        throw new Error('Поправете грешките в параметрите на сценария.');
      }
      latest = await updateScenario(id, { name: parsed.name, params: parsed.params });
      scenario.setData(latest);
      setParamsForm(null);
      setShowParamErrors(false);
    }
    if (draft.dirty) {
      latest = await saveScenarioNetwork(id, toNetworkIn(draft));
      scenario.setData(latest);
      dispatch({ type: 'reset', network: latest.network });
    }
    return latest;
  };

  const save = useAction(persist);
  const run = useAction(async (current: ScenarioDetail) => {
    const saved = dirty ? await persist(current) : current;
    const started = await runScenario(id);
    scenario.setData({ ...saved, ...started });
  });
  const copy = useAction(async (current: ScenarioDetail) => {
    const created = await createScenario({ name: `${current.name} – копие`, base_id: id, params: current.params });
    navigate(`/scenarios/${created.id}`);
  });
  const remove = useAction(async () => {
    await deleteScenario(id);
    navigate('/scenarios');
  });

  if (!detail) {
    if (scenario.errorStatus === 404) {
      return (
        <div className="page">
          <h1>Сценарият не е намерен</h1>
          <p>
            Сценарий №{id} не съществува или е изтрит. <Link to="/scenarios">Към списъка със сценарии</Link>
          </p>
        </div>
      );
    }
    return (
      <div className="page">
        <AsyncContent state={scenario} loadingLabel="Зареждане на сценария…">
          {() => null}
        </AsyncContent>
      </div>
    );
  }

  const status = SCENARIO_STATUS[detail.status] ?? { label: detail.status, tone: 'neutral' as const };
  const isRunning = detail.status === 'running';
  const editable = !detail.is_baseline && !isRunning;
  const busy = save.busy || run.busy || copy.busy || remove.busy;
  const formValue = paramsForm ?? toFormValue(detail.name, detail.params);
  const formErrors = showParamErrors ? parseFormValue(formValue).errors : {};
  const actionError = save.error ?? run.error ?? copy.error ?? remove.error;

  return (
    <div className="page page--wide">
      <header className="page__header">
        <div>
          <div className="breadcrumb">
            <Link to="/scenarios">Сценарии</Link> /
          </div>
          <h1>
            {detail.name} <Badge tone={status.tone}>{status.label}</Badge>{' '}
            {detail.is_baseline && <Badge tone="info">базов сценарий</Badge>}
          </h1>
          {detail.description && <p className="muted">{detail.description}</p>}
        </div>
        <div className="toolbar">
          {editable && (
            <button type="button" className="btn" disabled={!dirty || busy} onClick={() => void save.run(detail)}>
              {save.busy ? 'Запазване…' : 'Запази'}
            </button>
          )}
          <button type="button" className="btn btn--primary" disabled={busy || isRunning} onClick={() => void run.run(detail)}>
            {run.busy ? 'Стартиране…' : dirty ? 'Запази и стартирай' : done ? 'Стартирай отново' : 'Стартирай'}
          </button>
          <button type="button" className="btn" disabled={busy} onClick={() => void copy.run(detail)}>
            Създай копие
          </button>
          {done && !detail.is_baseline && (
            <Link className="btn" to={`/compare?ids=${id}`}>
              Сравни
            </Link>
          )}
          {!detail.is_baseline && (
            <button
              type="button"
              className="btn btn--danger-outline"
              disabled={busy || isRunning}
              onClick={() => {
                if (window.confirm(`Да се изтрие ли сценарият „${detail.name}“?`)) void remove.run();
              }}
            >
              Изтрий
            </button>
          )}
        </div>
      </header>

      {actionError && <ErrorNote message={actionError} />}
      {scenario.error && <ErrorNote message={`${scenario.error} Показани са последните получени данни.`} onRetry={scenario.reload} />}
      {isRunning && <RunProgress startedAt={detail.updated_at} />}
      {detail.status === 'failed' && (
        <ErrorNote message={`Симулацията завърши с грешка${detail.error ? `: ${detail.error}` : '.'}`} />
      )}
      {detail.is_baseline && (
        <Note tone="info">
          Базовият сценарий описва текущата мрежа и е само за преглед. Създайте копие, за да го промените.
        </Note>
      )}
      {dirty && <Note tone="warn">Има незапазени промени. Те се записват с „Запази“ или „Запази и стартирай“.</Note>}

      <div className="scenario-layout">
        <NetworkEditor
          draft={draft}
          dispatch={dispatch}
          editable={editable}
          newHubDrones={detail.params.drones_per_hub ?? DEFAULT_NEW_HUB_DRONES}
          coverage={done ? coverage.data : undefined}
          flights={done ? flights.data : undefined}
        />
        <div className="scenario-side">
          <Card title="Параметри">
            <ScenarioParamsFields
              idPrefix={`scenario-${id}`}
              value={formValue}
              errors={formErrors}
              disabled={!editable || busy}
              onChange={setParamsForm}
            />
          </Card>
          <Card title="Проверка на мрежата">
            {detail.warnings?.length ? (
              <ul className="warning-list">
                {detail.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">Няма предупреждения за запазената мрежа.</p>
            )}
            {(coverage.error || flights.error) && done && (
              <Note tone="warn">Някои слоеве с резултати не са заредени: {coverage.error ?? flights.error}</Note>
            )}
          </Card>
        </div>
      </div>

      {done && <ScenarioResults scenario={detail} results={results} comparison={detail.is_baseline ? null : comparison} />}
      {detail.status === 'draft' && (
        <Note tone="info">Сценарият още не е изпълнен. Натиснете „Стартирай“, за да видите показателите К1–К6.</Note>
      )}
    </div>
  );
}
