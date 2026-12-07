const TIME_ZONE = 'Europe/Sofia';
const numberFormats = new Map<number, Intl.NumberFormat>();

const isNumber = (value: number | null | undefined): value is number =>
  typeof value === 'number' && Number.isFinite(value);

function numberFormat(digits: number) {
  let format = numberFormats.get(digits);
  if (!format) {
    format = new Intl.NumberFormat('bg-BG', { maximumFractionDigits: digits });
    numberFormats.set(digits, format);
  }
  return format;
}

export function fmtNumber(value: number | null | undefined, digits = 1): string {
  return isNumber(value) ? numberFormat(digits).format(value) : '—';
}

export function fmtUnit(value: number | null | undefined, unit: string, digits = 1): string {
  return isNumber(value) ? `${fmtNumber(value, digits)} ${unit}` : '—';
}

export function fmtPercent(value: number | null | undefined, digits = 1): string {
  return fmtUnit(value, '%', digits);
}

export function fmtSigned(value: number | null | undefined, digits = 1): string {
  if (!isNumber(value)) return '—';
  const formatted = fmtNumber(Math.abs(value), digits);
  if (formatted === '0') return '0';
  return `${value > 0 ? '+' : '−'}${formatted}`;
}

const dateTimeFormat = new Intl.DateTimeFormat('bg-BG', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: TIME_ZONE,
});
const timeFormat = new Intl.DateTimeFormat('bg-BG', { hour: '2-digit', minute: '2-digit', timeZone: TIME_ZONE });
const dayHourFormat = new Intl.DateTimeFormat('bg-BG', {
  weekday: 'short',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: TIME_ZONE,
});
const dateFormat = new Intl.DateTimeFormat('bg-BG', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  timeZone: 'UTC',
});
const relativeFormat = new Intl.RelativeTimeFormat('bg', { numeric: 'auto' });

function parseDate(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function fmtDateTime(iso: string | null | undefined): string {
  const date = parseDate(iso);
  return date ? dateTimeFormat.format(date) : '—';
}

export function fmtTime(iso: string | null | undefined): string {
  const date = parseDate(iso);
  return date ? timeFormat.format(date) : '—';
}

const localDayFormat = new Intl.DateTimeFormat('bg-BG', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: TIME_ZONE });

export function fmtUntil(iso: string | null | undefined, now = new Date()): string {
  const date = parseDate(iso);
  if (!date) return '—';
  return localDayFormat.format(date) === localDayFormat.format(now) ? timeFormat.format(date) : dateTimeFormat.format(date);
}

export function fmtDayHour(iso: string | null | undefined): string {
  const date = parseDate(iso);
  return date ? dayHourFormat.format(date) : '—';
}

export function fmtDate(isoDate: string | null | undefined): string {
  const date = parseDate(isoDate ? `${isoDate.slice(0, 10)}T00:00:00Z` : null);
  return date ? dateFormat.format(date) : '—';
}

export function fmtRelative(iso: string | null | undefined, now = Date.now()): string {
  const date = parseDate(iso);
  if (!date) return '—';
  const minutes = Math.round((date.getTime() - now) / 60_000);
  if (Math.abs(minutes) < 60) return relativeFormat.format(minutes, 'minute');
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 48) return relativeFormat.format(hours, 'hour');
  return relativeFormat.format(Math.round(hours / 24), 'day');
}
