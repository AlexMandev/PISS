import { Fragment, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { getComparison, getScenarios } from '../../api/rest';
import type { Comparison, CompareRow, Scenario } from '../../api/types';
import { Chart } from '../../components/Chart';
import { AsyncContent, Badge, Card, Note } from '../../components/ui';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useAsync } from '../../hooks/usePolling';
import { fmtNumber, fmtSigned } from '../../lib/format';
import { deltaTone, KPI_DEFINITIONS, kpiCodeOfRow, type KpiDefinition } from '../../lib/kpis';
import { SCENARIO_STATUS } from '../../lib/labels';
import { kpiChartOption } from './compareCharts';

function parseIds(text: string | null): number[] {
  if (!text) return [];
  return [...new Set(text.split(',').map(Number))].filter((id) => Number.isInteger(id) && id > 0);
}

export default function ComparePage() {
  usePageTitle('Сравнение');
  const [params, setParams] = useSearchParams();
  const ids = parseIds(params.get('ids'));
  const idsKey = ids.join(',');
  const scenarios = useAsync(getScenarios, []);
  const comparison = useAsync((signal) => getComparison(ids, signal), [idsKey], { enabled: ids.length > 0 });

  const toggle = (id: number) => {
    const next = ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id];
    setParams(next.length ? { ids: next.join(',') } : {}, { replace: true });
  };

  return (
    <div className="page page--wide">
      <header className="page__header">
        <div>
          <h1>Сравнение на сценарии</h1>
          <p className="muted">
            Изберете изпълнени сценарии. Всеки се сравнява с базовия; зелено означава подобрение, червено – влошаване.
          </p>
        </div>
      </header>

      <Card title="Сценарии">
        <AsyncContent state={scenarios} loadingLabel="Зареждане на сценариите…">
          {(list) => <ScenarioPicker scenarios={list} selected={ids} onToggle={toggle} />}
        </AsyncContent>
      </Card>

      {ids.length === 0 ? (
        <Note tone="info">Изберете поне един сценарий, за да го сравните с базовия.</Note>
      ) : (
        <AsyncContent state={comparison} loadingLabel="Изчисляване на сравнението…">
          {(data) => <ComparisonView comparison={data} />}
        </AsyncContent>
      )}
    </div>
  );
}

interface ScenarioPickerProps {
  scenarios: Scenario[];
  selected: number[];
  onToggle: (id: number) => void;
}

function ScenarioPicker({ scenarios, selected, onToggle }: ScenarioPickerProps) {
  const candidates = scenarios.filter((scenario) => !scenario.is_baseline);
  if (candidates.length === 0) {
    return (
      <p className="muted">
        Все още няма други сценарии. <Link to="/scenarios">Създайте сценарий</Link>.
      </p>
    );
  }
  return (
    <ul className="checklist">
      {candidates.map((scenario) => {
        const done = scenario.status === 'done';
        return (
          <li key={scenario.id}>
            <label className={done ? undefined : 'disabled'}>
              <input
                type="checkbox"
                checked={selected.includes(scenario.id)}
                disabled={!done && !selected.includes(scenario.id)}
                onChange={() => onToggle(scenario.id)}
              />
              {scenario.name}
              {!done && <Badge tone={SCENARIO_STATUS[scenario.status]?.tone}>{SCENARIO_STATUS[scenario.status]?.label}</Badge>}
            </label>
          </li>
        );
      })}
    </ul>
  );
}

function ComparisonView({ comparison }: { comparison: Comparison }) {
  const groups = useMemo(() => groupRows(comparison.rows), [comparison.rows]);
  const charts = useMemo(
    () => KPI_DEFINITIONS.map((def) => ({ def, option: kpiChartOption(def, comparison) })),
    [comparison],
  );
  const columns = [comparison.baseline, ...comparison.scenarios];

  return (
    <>
      <Card title="Показатели спрямо базовия сценарий">
        <div className="table-wrap">
          <table className="table compare-table">
            <thead>
              <tr>
                <th>Показател</th>
                {columns.map((scenario) => (
                  <th key={scenario.id} className="num">
                    {scenario.is_baseline ? (
                      <>
                        {scenario.name} <Badge tone="info">базов</Badge>
                      </>
                    ) : (
                      <Link to={`/scenarios/${scenario.id}`}>{scenario.name}</Link>
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {groups.map(({ def, rows }) => (
                <Fragment key={def?.code ?? 'other'}>
                  <tr className="group-row">
                    <th>
                      {def ? `${def.code} ${def.title}` : 'Други показатели'}
                      {def && <div className="small muted">Цел: {def.target}</div>}
                    </th>
                    {columns.map((scenario) => (
                      <td key={scenario.id} className="num">
                        {def && <TargetMark def={def} scenario={scenario} baseline={comparison.baseline} />}
                      </td>
                    ))}
                  </tr>
                  {rows.map((row) => (
                    <ValueRow key={row.key} row={row} digits={def?.digits ?? 2} />
                  ))}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid-3">
        {charts.map(({ def, option }) => (
          <Card key={def.code} title={`${def.code} ${def.title}`}>
            <Chart option={option} height={240} />
          </Card>
        ))}
      </div>
    </>
  );
}

function TargetMark({ def, scenario, baseline }: { def: KpiDefinition; scenario: Scenario; baseline: Scenario }) {
  if (!scenario.kpis) return <span className="muted small">няма резултати</span>;
  const met = def.meetsTarget(scenario.kpis, scenario.is_baseline ? null : baseline.kpis);
  if (met === null) return <span className="muted small">—</span>;
  return <Badge tone={met ? 'ok' : 'error'}>{met ? '✓ целта е постигната' : '✗ целта не е постигната'}</Badge>;
}

function ValueRow({ row, digits }: { row: CompareRow; digits: number }) {
  return (
    <tr>
      <td>{row.label}</td>
      <td className="num">{fmtNumber(row.baseline, digits)}</td>
      {row.values.map((value, index) => {
        const delta = row.deltas[index];
        const tone = deltaTone(delta, row.better);
        return (
          <td key={index} className="num">
            {fmtNumber(value, digits)}
            {delta != null && <span className={`delta delta--${tone}`}> ({fmtSigned(delta, digits)})</span>}
          </td>
        );
      })}
    </tr>
  );
}

function groupRows(rows: CompareRow[]): { def: KpiDefinition | null; rows: CompareRow[] }[] {
  const groups = KPI_DEFINITIONS.map((def) => ({
    def: def as KpiDefinition | null,
    rows: rows.filter((row) => kpiCodeOfRow(row.key) === def.code),
  }));
  const other = rows.filter((row) => kpiCodeOfRow(row.key) === null);
  if (other.length) groups.push({ def: null, rows: other });
  return groups.filter((group) => group.rows.length > 0);
}
