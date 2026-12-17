export type WeatherVisualKind =
  | 'sun'
  | 'moon'
  | 'partly_night'
  | 'mostly_sunny'
  | 'partly_cloudy'
  | 'cloudy'
  | 'fog'
  | 'drizzle'
  | 'rain'
  | 'snow'
  | 'storm';

export interface WeatherDescriptor {
  kind: WeatherVisualKind;
  label: string;
  bg: string;
  fg: string;
}

export function describeWmoWeather(code: number | null, hourLocal: number): WeatherDescriptor | null {
  if (code === null || !Number.isFinite(code)) {
    return null;
  }
  const c = Math.round(code);
  const night = hourLocal < 6 || hourLocal >= 20;

  if (c === 0) {
    return night
      ? { kind: 'moon', label: 'Açık gece', bg: '#2B3347', fg: '#F8FAFC' }
      : { kind: 'sun', label: 'Güneşli', bg: '#FEF3C7', fg: '#78350F' };
  }
  if (c === 1) {
    return night
      ? { kind: 'partly_night', label: 'Az bulutlu gece', bg: '#343D52', fg: '#F1F5F9' }
      : { kind: 'mostly_sunny', label: 'Az bulutlu', bg: '#FDE68A', fg: '#78350F' };
  }
  if (c === 2) {
    return night
      ? { kind: 'partly_night', label: 'Parçalı bulutlu', bg: '#3E4759', fg: '#F1F5F9' }
      : { kind: 'partly_cloudy', label: 'Parçalı bulutlu', bg: '#E5E7EB', fg: '#1F2937' };
  }
  if (c === 3) {
    return { kind: 'cloudy', label: 'Bulutlu', bg: '#D6D9DF', fg: '#1E293B' };
  }
  if (c === 45 || c === 48) {
    return { kind: 'fog', label: 'Sisli', bg: '#DFE3E6', fg: '#334155' };
  }
  if (c >= 51 && c <= 57) {
    return { kind: 'drizzle', label: 'Çisenti', bg: '#DBEAFE', fg: '#1E3A8A' };
  }
  if ((c >= 61 && c <= 67) || (c >= 80 && c <= 82)) {
    return { kind: 'rain', label: 'Yağmurlu', bg: '#BFDBFE', fg: '#1E3A8A' };
  }
  if ((c >= 71 && c <= 77) || c === 85 || c === 86) {
    return { kind: 'snow', label: 'Karlı', bg: '#E0F2FE', fg: '#0C4A6E' };
  }
  if (c >= 95) {
    return { kind: 'storm', label: 'Fırtınalı', bg: '#DDD6FE', fg: '#3B0764' };
  }
  return { kind: 'cloudy', label: 'Bulutlu', bg: '#E2E8F0', fg: '#1E293B' };
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export interface CalendarCell {
  date: string;
  count: number;
  weekday: number; // 0 = Sun .. 6 = Sat
}

export function buildYearGrid(countsByDate: Map<string, number>, anchorEnd?: Date): {
  weeks: Array<Array<CalendarCell | null>>;
  monthHeaders: Array<{ label: string; col: number }>;
  total: number;
} {
  const end = anchorEnd
    ? new Date(Date.UTC(anchorEnd.getUTCFullYear(), anchorEnd.getUTCMonth(), anchorEnd.getUTCDate()))
    : new Date();
  const endUtc = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth(), end.getUTCDate()));
  const startUtc = new Date(endUtc.getTime() - 364 * 86_400_000);
  // Align first column to Sunday (GitHub standard) so Mon/Wed/Fri rows match github.com 1-to-1.
  const alignedStart = new Date(startUtc.getTime() - startUtc.getUTCDay() * 86_400_000);

  const weeks: Array<Array<CalendarCell | null>> = [];
  const monthHeaders: Array<{ label: string; col: number }> = [];
  let lastMonth = -1;
  let total = 0;

  let cursor = new Date(alignedStart.getTime());
  let col = 0;
  while (cursor <= endUtc) {
    const week: Array<CalendarCell | null> = [];
    for (let dow = 0; dow < 7; dow++) {
      if (cursor < startUtc || cursor > endUtc) {
        week.push(null);
      } else {
        const iso = cursor.toISOString().slice(0, 10);
        const count = countsByDate.get(iso) ?? 0;
        total += count;
        const m = cursor.getUTCMonth();
        if (m !== lastMonth && cursor.getUTCDate() <= 7) {
          monthHeaders.push({ label: MONTHS[m], col });
          lastMonth = m;
        }
        week.push({ date: iso, count, weekday: dow });
      }
      cursor = new Date(cursor.getTime() + 86_400_000);
    }
    weeks.push(week);
    col++;
  }
  return { weeks, monthHeaders, total };
}

export function splitCourseLabel(raw: string): { code: string; title: string } {
  const cleaned = raw.trim().replace(/\s+/g, ' ');
  const match = cleaned.match(/^([A-Z]{2,6}\s?\d{3}(?:\.\d{2})?)\s+(.*)$/i);
  if (!match) {
    return { code: cleaned.slice(0, 14), title: '' };
  }
  const code = match[1].toUpperCase().replace(/\s+/, '');
  const titleWords = match[2]
    .toLowerCase()
    .split(' ')
    .map((w) => (w.length > 2 ? w[0].toUpperCase() + w.slice(1) : w.toUpperCase()));
  return { code, title: titleWords.join(' ') };
}
