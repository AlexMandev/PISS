import type { CompareRow, KPIs } from '../api/types';
import { fmtNumber, fmtSigned } from '../lib/format';
import { deltaTone, findRow, KPI_DEFINITIONS, type KpiDefinition } from '../lib/kpis';

interface KpiCardsProps {
  kpis: KPIs;
  baseline?: KPIs | null;
  rows?: CompareRow[];
  column?: number;
  isBaseline?: boolean;
}

export function KpiCards({ kpis, baseline = null, rows, column = 0, isBaseline = false }: KpiCardsProps) {
  return (
    <div className="kpi-grid">
      {KPI_DEFINITIONS.map((def) => (
        <KpiCard key={def.code} def={def} kpis={kpis} baseline={baseline} rows={rows} column={column} isBaseline={isBaseline} />
      ))}
    </div>
  );
}

interface KpiCardProps {
  def: KpiDefinition;
  kpis: KPIs;
  baseline: KPIs | null;
  rows?: CompareRow[];
  column: number;
  isBaseline: boolean;
}

function KpiCard({ def, kpis, baseline, rows, column, isBaseline }: KpiCardProps) {
  const value = def.value(kpis);
  const target = def.meetsTarget(kpis, baseline);
  return (
    <article className="kpi">
      <header className="kpi__header">
        <span className="kpi__code">{def.code}</span>
        <span className="kpi__title">{def.title}</span>
      </header>
      <div className="kpi__value">
        {fmtNumber(value, def.digits)} <span className="kpi__unit">{def.unit}</span>
      </div>
      {isBaseline ? (
        <div className="kpi__delta kpi__delta--same">базов сценарий</div>
      ) : (
        <KpiDelta def={def} value={value} baseline={baseline} rows={rows} column={column} />
      )}
      <ul className="kpi__details">
        {def.details(kpis).map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <div className={`kpi__target kpi__target--${target === null ? 'unknown' : target ? 'met' : 'missed'}`}>
        {target === null ? '○' : target ? '✓' : '✗'} Цел: {def.target}
      </div>
    </article>
  );
}

interface KpiDeltaProps {
  def: KpiDefinition;
  value: number | undefined;
  baseline: KPIs | null;
  rows?: CompareRow[];
  column: number;
}

function KpiDelta({ def, value, baseline, rows, column }: KpiDeltaProps) {
  const row = findRow(rows, def.rowKey);
  const baselineValue = baseline ? def.value(baseline) : undefined;
  const fallback = value != null && baselineValue != null ? value - baselineValue : null;
  const delta = row?.deltas[column] ?? fallback;
  if (delta == null) return <div className="kpi__delta kpi__delta--same">няма данни за базовия сценарий</div>;
  const tone = deltaTone(delta, row?.better ?? def.better);
  const unit = def.unit.startsWith('%') ? 'п.п.' : def.unit;
  return (
    <div className={`kpi__delta kpi__delta--${tone}`}>
      {fmtSigned(delta, def.digits)} {unit} спрямо базовия
    </div>
  );
}
