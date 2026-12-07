import { useMemo, useState } from 'react';
import { getMunicipalityReport } from '../../api/rest';
import type { DistrictReport, MunicipalityReport } from '../../api/types';
import { ScenarioSelect } from '../../components/ScenarioSelect';
import { AsyncContent, Card, Stat } from '../../components/ui';
import { useCollection } from '../../hooks/useCollection';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useAsync } from '../../hooks/usePolling';
import { useScenarioParam } from '../../hooks/useScenarioParam';
import { fmtDateTime, fmtNumber, fmtPercent, fmtUnit } from '../../lib/format';
import { GeoJsonLayer } from '../../map/GeoJsonLayer';
import { StepLegend } from '../../map/Legend';
import { MapView } from '../../map/MapView';
import { DISTRICT_LAYERS, OVERFLIGHT_LAYERS, OVERFLIGHT_STEPS } from '../../map/layerStyles';
import { PopupBody } from '../../map/popups';

type SortKey = 'name' | 'population' | 'covered_pct' | 'residential_flight_min';

const SORT_LABELS: Record<SortKey, string> = {
  name: 'Район',
  population: 'Население',
  covered_pct: 'Покрити жители (%)',
  residential_flight_min: 'Минути полет над жилищни сгради',
};

const overflightPopup = (p: { minutes: number }) => (
  <PopupBody title="Полети над жилищни сгради" rows={[['На ден', fmtUnit(p.minutes, 'мин.')]]} />
);

export default function ReportPage() {
  usePageTitle('Справка за общината');
  const [scenarioId, setScenarioId] = useScenarioParam();
  const report = useAsync((signal) => getMunicipalityReport(scenarioId, signal), [scenarioId]);

  return (
    <div className="page report">
      <header className="page__header">
        <div>
          <h1>Справка за Столична община</h1>
          <p className="muted">Покритие на жителите и шум от полетите на дронове по райони.</p>
        </div>
        <div className="toolbar no-print">
          <ScenarioSelect id="report-scenario" label="Сценарий" value={scenarioId} onChange={setScenarioId} />
          <button type="button" className="btn btn--primary" onClick={() => window.print()} disabled={!report.data}>
            Печат
          </button>
        </div>
      </header>
      <AsyncContent state={report} loadingLabel="Подготвяне на справката…">
        {(data) => <ReportBody report={data} />}
      </AsyncContent>
    </div>
  );
}

function ReportBody({ report }: { report: MunicipalityReport }) {
  const districts = useCollection('districts', true);
  return (
    <>
      <p className="report__meta">
        Сценарий: <strong>{report.scenario.name}</strong> · изготвена на {fmtDateTime(report.generated_at)} · DroneDash –
        цифров двойник на мрежата за доставки с дронове в София
      </p>
      <div className="stat-grid stat-grid--4">
        <Stat label="Жители с доставка до 15 мин." value={fmtPercent(report.coverage.covered_pct)} />
        <Stat
          label="Покрити жители"
          value={fmtNumber(report.coverage.covered_pop, 0)}
          hint={`от ${fmtNumber(report.coverage.total_pop, 0)}`}
        />
        <Stat label="Полет над жилищни сгради" value={fmtUnit(report.residential_flight_min_total, 'мин./ден', 0)} />
        <Stat label="На една доставка" value={fmtUnit(report.residential_min_per_delivery, 'мин.', 2)} />
      </div>

      <Card title="Минути полет над жилищни сгради (показател за шум)">
        <div className="map-area map-area--report">
          <MapView printable>
            <GeoJsonLayer id="overflight" data={report.overflight} layers={OVERFLIGHT_LAYERS} popup={overflightPopup} />
            <GeoJsonLayer id="districts" data={districts.data} layers={DISTRICT_LAYERS} />
          </MapView>
          <div className="map-legend">
            <StepLegend steps={OVERFLIGHT_STEPS} unit="мин./ден" />
          </div>
        </div>
        {districts.error && <p className="muted small">Границите на районите не са заредени ({districts.error}).</p>}
      </Card>

      <Card title="По райони">
        <DistrictTable districts={report.districts ?? []} />
      </Card>

      <p className="source-note">
        Методика: търсенето се моделира по населението от Eurostat Census 2021 (решетка 1 км), а маршрутите заобикалят
        геозоните на ГД ГВА. Минутите полет над жилищни сгради се изчисляват по сградите от OpenStreetMap и служат като
        приблизителна мярка за шума (К5). Местата на хъбовете и шкафчетата са хипотетични. Данни: © OpenStreetMap
        contributors (ODbL); © European Union, Eurostat; Weather data by Open-Meteo.com (CC BY 4.0).
      </p>
    </>
  );
}

function DistrictTable({ districts }: { districts: DistrictReport[] }) {
  const [sort, setSort] = useState<{ key: SortKey; descending: boolean }>({ key: 'population', descending: true });
  const sorted = useMemo(() => {
    const direction = sort.descending ? -1 : 1;
    return [...districts].sort((a, b) => {
      const result = sort.key === 'name' ? a.name.localeCompare(b.name, 'bg') : a[sort.key] - b[sort.key];
      return result * direction;
    });
  }, [districts, sort]);

  if (districts.length === 0) return <p className="muted">Няма данни по райони.</p>;

  const totals = districts.reduce(
    (sum, d) => ({
      population: sum.population + d.population,
      covered: sum.covered + d.covered_pop,
      minutes: sum.minutes + d.residential_flight_min,
    }),
    { population: 0, covered: 0, minutes: 0 },
  );

  const header = (key: SortKey, numeric = true) => (
    <th className={numeric ? 'num' : undefined} aria-sort={sort.key === key ? (sort.descending ? 'descending' : 'ascending') : undefined}>
      <button
        type="button"
        className="sort-button"
        onClick={() => setSort((current) => ({ key, descending: current.key === key ? !current.descending : key !== 'name' }))}
      >
        {SORT_LABELS[key]}
        {sort.key === key && (sort.descending ? ' ▼' : ' ▲')}
      </button>
    </th>
  );

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            {header('name', false)}
            {header('population')}
            <th className="num">Покрити жители</th>
            {header('covered_pct')}
            {header('residential_flight_min')}
          </tr>
        </thead>
        <tbody>
          {sorted.map((district) => (
            <tr key={district.name}>
              <td>{district.name}</td>
              <td className="num">{fmtNumber(district.population, 0)}</td>
              <td className="num">{fmtNumber(district.covered_pop, 0)}</td>
              <td className="num">{fmtPercent(district.covered_pct)}</td>
              <td className="num">{fmtNumber(district.residential_flight_min, 0)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th>Общо</th>
            <th className="num">{fmtNumber(totals.population, 0)}</th>
            <th className="num">{fmtNumber(totals.covered, 0)}</th>
            <th className="num">{fmtPercent(totals.population ? (totals.covered / totals.population) * 100 : null)}</th>
            <th className="num">{fmtNumber(totals.minutes, 0)}</th>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
