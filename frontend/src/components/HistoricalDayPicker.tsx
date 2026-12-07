import { useMemo } from 'react';
import { getHistoricalDays } from '../api/rest';
import type { HistoricalDay } from '../api/types';
import { useAsync } from '../hooks/usePolling';
import { fmtDate, fmtNumber } from '../lib/format';

const HIGHLIGHTED_DAYS = 10;

interface HistoricalDayPickerProps {
  id: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

const describe = (day: HistoricalDay) =>
  `${fmtDate(day.date)} – пориви ${fmtNumber(day.max_gusts_ms)} м/с, валеж ${fmtNumber(day.precipitation_mm)} мм, ${fmtNumber(
    day.flyable_hours,
    0,
  )} ч. с полети`;

export function HistoricalDayPicker({ id, value, onChange, disabled }: HistoricalDayPickerProps) {
  const days = useAsync(getHistoricalDays, []);

  const groups = useMemo(() => {
    const list = days.data ?? [];
    const top = (score: (day: HistoricalDay) => number) =>
      [...list].sort((a, b) => score(b) - score(a)).slice(0, HIGHLIGHTED_DAYS);
    return {
      windy: top((day) => day.max_gusts_ms),
      rainy: top((day) => day.precipitation_mm).filter((day) => day.precipitation_mm > 0),
      all: [...list].sort((a, b) => a.date.localeCompare(b.date)),
    };
  }, [days.data]);

  if (days.error && !days.data) {
    return (
      <>
        <input
          id={id}
          type="date"
          min="2025-01-01"
          max="2025-12-31"
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
        />
        <small className="field__hint">Списъкът с дни не е достъпен ({days.error}); изберете дата ръчно.</small>
      </>
    );
  }

  return (
    <select id={id} value={value} disabled={disabled || days.loading} onChange={(event) => onChange(event.target.value)}>
      <option value="">Типичен делничен ден (без исторически данни)</option>
      {value && !groups.all.some((day) => day.date === value) && <option value={value}>{fmtDate(value)}</option>}
      <DayGroup label="Най-ветровити дни" days={groups.windy} />
      <DayGroup label="Най-дъждовни дни" days={groups.rainy} />
      <DayGroup label="Всички дни от 2025 г." days={groups.all} />
    </select>
  );
}

function DayGroup({ label, days }: { label: string; days: HistoricalDay[] }) {
  if (days.length === 0) return null;
  return (
    <optgroup label={label}>
      {days.map((day) => (
        <option key={day.date} value={day.date}>
          {describe(day)}
        </option>
      ))}
    </optgroup>
  );
}
