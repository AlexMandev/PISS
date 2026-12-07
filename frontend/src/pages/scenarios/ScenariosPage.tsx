import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { deleteScenario, getScenarios } from '../../api/rest';
import type { Scenario } from '../../api/types';
import { DEFAULT_PARAMS } from '../../components/scenarioForm';
import { AsyncContent, Badge, ErrorNote, Spinner } from '../../components/ui';
import { useAction } from '../../hooks/useAction';
import { usePageTitle } from '../../hooks/usePageTitle';
import { usePolling } from '../../hooks/usePolling';
import { fmtDate, fmtDateTime, fmtNumber, fmtUnit } from '../../lib/format';
import { DEMAND_LEVEL, labelOf, SCENARIO_STATUS } from '../../lib/labels';
import { NewScenarioForm } from './NewScenarioForm';

const RUNNING_POLL_MS = 3000;
const IDLE_POLL_MS = 30_000;

export default function ScenariosPage() {
  usePageTitle('Сценарии');
  const [anyRunning, setAnyRunning] = useState(false);
  const [creating, setCreating] = useState(false);
  const scenarios = usePolling(getScenarios, [], { intervalMs: anyRunning ? RUNNING_POLL_MS : IDLE_POLL_MS });
  const remove = useAction(deleteScenario);

  useEffect(() => {
    setAnyRunning(scenarios.data?.some((scenario) => scenario.status === 'running') ?? false);
  }, [scenarios.data]);

  const baseline = scenarios.data?.find((scenario) => scenario.is_baseline);
  const defaultName = nextScenarioName(scenarios.data ?? []);

  const handleDelete = async (scenario: Scenario) => {
    if (!window.confirm(`Да се изтрие ли сценарият „${scenario.name}“?`)) return;
    await remove.run(scenario.id);
    scenarios.reload();
  };

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <h1>Сценарии</h1>
          <p className="muted">
            Всеки сценарий променя мрежата или условията и се сравнява с базовия: 5 хъба, 30 шкафчета, 3 дрона на хъб,
            лимит на вятъра 10 м/с, нормално търсене.
          </p>
        </div>
        {!creating && (
          <button type="button" className="btn btn--primary" onClick={() => setCreating(true)}>
            Нов сценарий
          </button>
        )}
      </header>

      {creating && (
        <NewScenarioForm
          defaultName={defaultName}
          baselineParams={baseline?.params ?? DEFAULT_PARAMS}
          onCancel={() => setCreating(false)}
        />
      )}
      {remove.error && <ErrorNote message={`Сценарият не беше изтрит: ${remove.error}`} />}

      <AsyncContent state={scenarios} loadingLabel="Зареждане на сценариите…">
        {(list) =>
          list.length === 0 ? (
            <p className="muted">Няма сценарии.</p>
          ) : (
            <ScenarioTable scenarios={list} deleting={remove.busy} onDelete={(scenario) => void handleDelete(scenario)} />
          )
        }
      </AsyncContent>
    </div>
  );
}

interface ScenarioTableProps {
  scenarios: Scenario[];
  deleting: boolean;
  onDelete: (scenario: Scenario) => void;
}

function ScenarioTable({ scenarios, deleting, onDelete }: ScenarioTableProps) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Сценарий</th>
            <th>Статус</th>
            <th>Параметри</th>
            <th className="num">К1 дрон / автомобил</th>
            <th className="num">К2 покритие</th>
            <th className="num">К3 изпълнени</th>
            <th>Обновен</th>
            <th aria-label="Действия" />
          </tr>
        </thead>
        <tbody>
          {scenarios.map((scenario) => (
            <ScenarioRow key={scenario.id} scenario={scenario} deleting={deleting} onDelete={onDelete} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ScenarioRow({ scenario, deleting, onDelete }: { scenario: Scenario; deleting: boolean; onDelete: (s: Scenario) => void }) {
  const status = SCENARIO_STATUS[scenario.status] ?? { label: scenario.status, tone: 'neutral' as const };
  const { params, kpis } = scenario;
  return (
    <tr>
      <td>
        <Link to={`/scenarios/${scenario.id}`} className="strong-link">
          {scenario.name}
        </Link>{' '}
        {scenario.is_baseline && <Badge tone="info">базов</Badge>}
        {scenario.description && <div className="muted small">{scenario.description}</div>}
      </td>
      <td>
        <Badge tone={status.tone}>
          {scenario.status === 'running' && <Spinner small />} {status.label}
        </Badge>
        {scenario.status === 'failed' && scenario.error && <div className="small error-text">{scenario.error}</div>}
      </td>
      <td className="small">
        {params.drones_per_hub == null ? 'дронове по хъбове' : `${params.drones_per_hub} дрона/хъб`} · вятър до{' '}
        {fmtUnit(params.wind_limit_ms, 'м/с')} · валеж до {fmtUnit(params.rain_limit_mmh, 'мм/ч')} · търсене{' '}
        {labelOf(DEMAND_LEVEL, params.demand_level)}
        {params.historical_date && ` · ден ${fmtDate(params.historical_date)}`}
      </td>
      <td className="num">
        {kpis ? `${fmtNumber(kpis.k1?.drone_min)} / ${fmtNumber(kpis.k1?.car_min)} мин.` : '—'}
      </td>
      <td className="num">{kpis ? fmtUnit(kpis.k2?.covered_pct, '%') : '—'}</td>
      <td className="num">{kpis ? fmtUnit(kpis.k3?.delivered_pct, '%') : '—'}</td>
      <td className="small">{fmtDateTime(scenario.updated_at)}</td>
      <td className="actions">
        <Link to={`/scenarios/${scenario.id}`} className="btn btn--small">
          Отвори
        </Link>
        {!scenario.is_baseline && (
          <button
            type="button"
            className="btn btn--small btn--danger-outline"
            disabled={deleting || scenario.status === 'running'}
            onClick={() => onDelete(scenario)}
          >
            Изтрий
          </button>
        )}
      </td>
    </tr>
  );
}

function nextScenarioName(scenarios: Scenario[]): string {
  const taken = new Set(scenarios.map((scenario) => scenario.name));
  let number = scenarios.filter((scenario) => !scenario.is_baseline).length + 1;
  while (taken.has(`Сценарий ${number}`)) number += 1;
  return `Сценарий ${number}`;
}
