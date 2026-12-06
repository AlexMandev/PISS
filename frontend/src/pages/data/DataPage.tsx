import { FROST_BASE } from '../../api/http';
import { OGC_LINKS } from '../../api/ogc';
import { DRONE_THINGS_URL, getWeatherObservations, WEATHER_THINGS_URL, type LatestObservation } from '../../api/sensorthings';
import type { DataSource, QualityIssue } from '../../api/types';
import { useDataStatus } from '../../components/DataStatusContext';
import { AsyncContent, Badge, Card } from '../../components/ui';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useAsync } from '../../hooks/usePolling';
import { fmtDateTime, fmtNumber, fmtRelative } from '../../lib/format';
import { SOURCE_STATUS } from '../../lib/labels';

const ATTRIBUTIONS = [
  {
    source: 'OpenStreetMap',
    text: '© OpenStreetMap contributors',
    licence: 'ODbL 1.0',
    href: 'https://www.openstreetmap.org/copyright',
    use: 'сгради, пътна мрежа, аптеки, ресторанти; основа на картата (OpenFreeMap)',
  },
  {
    source: 'Open-Meteo',
    text: 'Weather data by Open-Meteo.com',
    licence: 'CC BY 4.0',
    href: 'https://open-meteo.com/',
    use: 'текущи метеорологични условия, прогноза и почасови данни за цялата 2025 година',
  },
  {
    source: 'Eurostat',
    text: '© European Union, Eurostat, Census 2021 population grid',
    licence: 'повторна употреба с посочване на източника',
    href: 'https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/geostat',
    use: 'разпределение на населението (решетка 1 км)',
  },
  {
    source: 'ГД ГВА',
    text: 'Геозони за безпилотни летателни системи – ГД „Гражданска въздухоплавателна администрация“',
    licence: 'без посочен лиценз',
    href: 'https://www.caa.bg/',
    use: 'геозони (ED-269), получени чрез WFS',
  },
];

const HIDDEN_DATASTREAM = /(_2025|^forecast)$/;

function formatResult(result: unknown): string {
  if (typeof result === 'number') return fmtNumber(result);
  if (result !== null && typeof result === 'object') return JSON.stringify(result);
  return String(result ?? '—');
}

export default function DataPage() {
  usePageTitle('Данни');
  const status = useDataStatus();

  return (
    <div className="page page--wide">
      <header className="page__header">
        <div>
          <h1>Данни и източници</h1>
          <p className="muted">
            Състояние на източниците, лицензи и открити проблеми с качеството. Данните се обновяват автоматично; при
            неуспех системата продължава с последните запазени данни.
          </p>
        </div>
        <button type="button" className="btn" onClick={status.reload} disabled={status.loading}>
          Обнови
        </button>
      </header>

      <Card title="Източници на данни">
        <AsyncContent state={status} loadingLabel="Зареждане на състоянието на източниците…">
          {(data) => <SourcesTable sources={data.sources ?? []} />}
        </AsyncContent>
      </Card>

      <Card title="Проблеми с качеството на данните">
        <AsyncContent state={status}>{(data) => <QualityTable issues={data.quality ?? []} />}</AsyncContent>
      </Card>

      <div className="grid-2">
        <Card title="Достъп чрез стандарти на OGC">
          <StandardsLinks />
        </Card>
        <Card title="Метеорологични наблюдения в SensorThings">
          <SensorThingsWeather />
        </Card>
      </div>

      <Card title="Лицензи и посочване на източниците">
        <ul className="attribution-list">
          {ATTRIBUTIONS.map((item) => (
            <li key={item.source}>
              <strong>{item.source}</strong> –{' '}
              <a href={item.href} target="_blank" rel="noreferrer">
                {item.text}
              </a>{' '}
              <span className="muted">({item.licence}). Използва се за: {item.use}.</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function SourcesTable({ sources }: { sources: DataSource[] }) {
  if (sources.length === 0) return <p className="muted">Няма регистрирани източници.</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Източник</th>
            <th>Състояние</th>
            <th>Последно обновяване</th>
            <th>Последен опит</th>
            <th className="num">Записи</th>
            <th>Лиценз и посочване</th>
          </tr>
        </thead>
        <tbody>
          {sources.map((source) => {
            const status = SOURCE_STATUS[source.status] ?? { label: source.status, tone: 'neutral' as const };
            return (
              <tr key={source.key}>
                <td>
                  {source.url ? (
                    <a href={source.url} target="_blank" rel="noreferrer">
                      {source.name}
                    </a>
                  ) : (
                    source.name
                  )}
                </td>
                <td>
                  <Badge tone={status.tone}>{status.label}</Badge>
                  {source.message && <div className="small muted">{source.message}</div>}
                </td>
                <td>
                  {fmtDateTime(source.last_success)}
                  {source.last_success && <div className="small muted">{fmtRelative(source.last_success)}</div>}
                </td>
                <td>{fmtDateTime(source.last_attempt)}</td>
                <td className="num">{fmtNumber(source.records, 0)}</td>
                <td className="small">
                  {source.licence}
                  {source.attribution && <div className="muted">{source.attribution}</div>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function QualityTable({ issues }: { issues: QualityIssue[] }) {
  if (issues.length === 0) return <p className="muted">Няма открити проблеми.</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Източник</th>
            <th>Обект</th>
            <th>Проблем</th>
            <th>Действие</th>
            <th>Открит</th>
          </tr>
        </thead>
        <tbody>
          {issues.map((issue) => (
            <tr key={issue.id}>
              <td>{issue.source}</td>
              <td>{issue.object_id ?? '—'}</td>
              <td>{issue.issue}</td>
              <td>{issue.action}</td>
              <td className="small">{fmtDateTime(issue.detected_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StandardsLinks() {
  return (
    <>
      <h3 className="subheading">OGC API – Features (pygeoapi)</h3>
      <ul className="link-list">
        {OGC_LINKS.map((link) => (
          <li key={link.href}>
            <a href={link.href} target="_blank" rel="noreferrer">
              {link.label}
            </a>
          </li>
        ))}
      </ul>
      <h3 className="subheading">OGC SensorThings API (FROST-Server)</h3>
      <ul className="link-list">
        <li>
          <a href={`${FROST_BASE}`} target="_blank" rel="noreferrer">
            Начална страница на услугата
          </a>
        </li>
        <li>
          <a href={DRONE_THINGS_URL} target="_blank" rel="noreferrer">
            Телеметрия на дроновете
          </a>
        </li>
        <li>
          <a href={WEATHER_THINGS_URL} target="_blank" rel="noreferrer">
            Метеорологични наблюдения
          </a>
        </li>
      </ul>
      <h3 className="subheading">WFS (клиент)</h3>
      <p className="small">Геозоните на ГД ГВА се изтеглят от WFS слоя caa-uas:VGeoCAAZonesPublic и се публикуват отново като колекция „geozones“.</p>
      <h3 className="subheading">REST API на двойника</h3>
      <p className="small">
        <a href="/api/docs" target="_blank" rel="noreferrer">
          Документация на API (OpenAPI)
        </a>
      </p>
    </>
  );
}

function SensorThingsWeather() {
  const observations = useAsync(getWeatherObservations, []);
  return (
    <AsyncContent state={observations} loadingLabel="Зареждане от SensorThings…">
      {(list) => <ObservationTable observations={list.filter((o) => !HIDDEN_DATASTREAM.test(o.datastream))} />}
    </AsyncContent>
  );
}

function ObservationTable({ observations }: { observations: LatestObservation[] }) {
  if (observations.length === 0) return <p className="muted">Все още няма наблюдения.</p>;
  return (
    <>
      <table className="table">
        <thead>
          <tr>
            <th>Поток от данни</th>
            <th className="num">Последна стойност</th>
            <th>Време</th>
          </tr>
        </thead>
        <tbody>
          {observations.map((observation, index) => (
            <tr key={`${observation.datastream}-${index}`}>
              <td>{observation.datastream}</td>
              <td className="num">
                {formatResult(observation.result)}{' '}
                {observation.unit}
              </td>
              <td className="small">{fmtDateTime(observation.time)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="source-note">Weather data by Open-Meteo.com (CC BY 4.0), записани като наблюдения в SensorThings.</p>
    </>
  );
}
