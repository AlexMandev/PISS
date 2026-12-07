import { useMemo, type CSSProperties } from 'react';
import type { Comparison, HubResult, Results, ScenarioDetail } from '../../api/types';
import { Chart } from '../../components/Chart';
import { KpiCards } from '../../components/KpiCards';
import { AsyncContent, Card, Note } from '../../components/ui';
import type { AsyncState } from '../../hooks/usePolling';
import { fmtDate, fmtNumber, fmtUnit } from '../../lib/format';
import { ordersChartOption, weatherChartOption } from './hourlyCharts';

const LONG_WAIT_MIN = 10;

interface ScenarioResultsProps {
  scenario: ScenarioDetail;
  results: AsyncState<Results>;
  comparison: AsyncState<Comparison> | null;
}

export function ScenarioResults({ scenario, results, comparison }: ScenarioResultsProps) {
  return (
    <section className="results">
      <h2>Резултати от симулацията</h2>
      <AsyncContent state={results} loadingLabel="Зареждане на резултатите…">
        {(data) => <ResultsBody scenario={scenario} results={data} comparison={comparison} />}
      </AsyncContent>
    </section>
  );
}

interface ResultsBodyProps {
  scenario: ScenarioDetail;
  results: Results;
  comparison: AsyncState<Comparison> | null;
}

function ResultsBody({ scenario, results, comparison }: ResultsBodyProps) {
  const ordersOption = useMemo(() => ordersChartOption(results.hourly ?? []), [results.hourly]);
  const weatherOption = useMemo(() => weatherChartOption(results.hourly ?? [], scenario.params), [results.hourly, scenario.params]);
  const compared = comparison?.data;
  const column = compared ? Math.max(0, compared.scenarios.findIndex((s) => s.id === scenario.id)) : 0;
  const weatherSource =
    results.weather_source === 'typical' ? 'типичен ден' : `исторически ден ${fmtDate(results.weather_source)}`;

  return (
    <>
      <p className="muted">
        Симулиран ден: {fmtDate(results.simulated_date)} · метеорологични условия: {weatherSource} · изчислено за{' '}
        {fmtUnit(results.runtime_s, 's')}
      </p>
      {comparison?.error && !compared && (
        <Note tone="warn">Сравнението с базовия сценарий не е достъпно ({comparison.error}).</Note>
      )}
      <KpiCards
        kpis={results.kpis}
        baseline={compared?.baseline.kpis ?? null}
        rows={compared?.rows}
        column={column}
        isBaseline={scenario.is_baseline}
      />
      <div className="grid-2">
        <Card title="Поръчки и време за доставка по часове">
          {results.hourly?.length ? <Chart option={ordersOption} /> : <p className="muted">Няма почасови данни.</p>}
        </Card>
        <Card title="Метеорологични условия по часове">
          {results.hourly?.length ? (
            <>
              <Chart option={weatherOption} />
              <p className="source-note">Оцветените часове са без полети заради метеорологичните условия.</p>
            </>
          ) : (
            <p className="muted">Няма почасови данни.</p>
          )}
        </Card>
      </div>
      <Card title="Натоварване по хъбове">
        <HubTable hubs={results.hubs ?? []} />
      </Card>
    </>
  );
}

function HubTable({ hubs }: { hubs: HubResult[] }) {
  if (hubs.length === 0) return <p className="muted">Няма данни за хъбовете.</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Хъб</th>
            <th className="num">Дронове</th>
            <th className="num">Поръчки</th>
            <th className="num">Средно чакане</th>
            <th className="num">Натоварване</th>
          </tr>
        </thead>
        <tbody>
          {hubs.map((hub) => (
            <tr key={hub.hub_id}>
              <td>
                <strong>{hub.code}</strong> {hub.name}
              </td>
              <td className="num">{fmtNumber(hub.drones, 0)}</td>
              <td className="num">{fmtNumber(hub.orders, 0)}</td>
              <td className={hub.avg_wait_min > LONG_WAIT_MIN ? 'num error-text' : 'num'}>{fmtUnit(hub.avg_wait_min, 'мин.')}</td>
              <td className="num">
                <span className="bar" style={{ '--value': `${Math.min(100, Math.max(0, hub.utilization_pct))}%` } as CSSProperties} />
                {fmtUnit(hub.utilization_pct, '%', 0)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="source-note">Средно чакане над {LONG_WAIT_MIN} мин. е знак, че хъбът има нужда от още дронове.</p>
    </div>
  );
}
