/** Local calendar day and clock hour of an instant in a time zone. */
export function localDayHour(value: Date, timeZone: string): { day: string; hour: number } {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(value);
  const get = (type: string) => parts.find((part) => part.type === type)?.value ?? '';
  return { day: `${get('year')}-${get('month')}-${get('day')}`, hour: Number(get('hour')) };
}

/** One hourly bucket from the `hourly_activity` view. `null` means unknown, `0` means a known zero. */
export interface HourRow {
  time: Date;
  values: Record<string, number | null>;
}

export type SessionKind = 'sleep' | 'class' | 'code' | 'music' | 'ai' | 'screen';

/** A run of consecutive active hours on one local day. Start and end are local hours (0–24, fractional). */
export interface Session {
  kind: SessionKind;
  day: string;
  start: number;
  end: number;
}

interface KindRule {
  field: string;
  /** Hourly value from which the hour counts as active. */
  threshold: number;
  /** Duration fields hold seconds inside the hour, which lets run edges be placed within the hour. */
  seconds: boolean;
}

export const SESSION_RULES: Record<SessionKind, KindRule> = {
  sleep: { field: 'mac_sleep_seconds', threshold: 600, seconds: true },
  class: { field: 'class_seconds', threshold: 600, seconds: true },
  screen: { field: 'screen_seconds', threshold: 600, seconds: true },
  music: { field: 'spotify_listened_seconds', threshold: 300, seconds: true },
  code: { field: 'github_events', threshold: 1, seconds: false },
  ai: { field: 'ai_tokens', threshold: 1, seconds: false },
};

export function knownNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

/** Sum of a field; `null` when no hour in range has a known value. */
export function sumMetric(rows: HourRow[], field: string): number | null {
  let total = 0;
  let known = false;
  for (const row of rows) {
    const value = knownNumber(row.values[field]);
    if (value !== null) {
      total += value;
      known = true;
    }
  }
  return known ? total : null;
}

/** Per-day totals in local time; a day with no known hour stays `null`. */
export function dailyTotals(rows: HourRow[], field: string, days: string[], timeZone: string): Array<number | null> {
  const totals = new Map<string, number>();
  for (const row of rows) {
    const value = knownNumber(row.values[field]);
    if (value === null) {
      continue;
    }
    const { day } = localDayHour(row.time, timeZone);
    totals.set(day, (totals.get(day) ?? 0) + value);
  }
  return days.map((day) => (totals.has(day) ? (totals.get(day) as number) : null));
}

export function sessions(rows: HourRow[], timeZone: string, kinds: SessionKind[] = Object.keys(SESSION_RULES) as SessionKind[]): Session[] {
  const result: Session[] = [];
  for (const kind of kinds) {
    const rule = SESSION_RULES[kind];
    const active = new Map<string, Map<number, number>>();
    for (const row of rows) {
      const value = knownNumber(row.values[rule.field]);
      if (value === null || value < rule.threshold) {
        continue;
      }
      const { day, hour } = localDayHour(row.time, timeZone);
      const hours = active.get(day) ?? new Map<number, number>();
      hours.set(hour, rule.seconds ? Math.min(1, value / 3600) : 1);
      active.set(day, hours);
    }
    for (const [day, hours] of active) {
      const sorted = [...hours.keys()].sort((a, b) => a - b);
      let runStart = 0;
      for (let i = 0; i < sorted.length; i++) {
        const isRunEnd = i === sorted.length - 1 || sorted[i + 1] !== sorted[i] + 1;
        if (!isRunEnd) {
          continue;
        }
        const first = sorted[runStart];
        const last = sorted[i];
        const firstShare = hours.get(first) ?? 1;
        const lastShare = hours.get(last) ?? 1;
        // A run enters its first hour late and leaves its last hour early.
        const start = first === last ? first : first + 1 - firstShare;
        const end = first === last ? first + firstShare : last + lastShare;
        result.push({ kind, day, start, end });
        runStart = i + 1;
      }
    }
  }
  return result;
}

export function formatClock(hours: number): string {
  const total = Math.round(hours * 60);
  if (total === 24 * 60) {
    return '24:00';
  }
  const h = Math.floor(total / 60) % 24;
  const m = total % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}

/** The longest session of each kind, longest first: these get a time label on the week drawing. */
export function pickCallouts(all: Session[], limit = 4): Session[] {
  const best = new Map<SessionKind, Session>();
  for (const session of all) {
    const current = best.get(session.kind);
    if (!current || session.end - session.start > current.end - current.start) {
      best.set(session.kind, session);
    }
  }
  return [...best.values()].sort((a, b) => b.end - b.start - (a.end - a.start)).slice(0, limit);
}

function isWeekend(day: string): boolean {
  const weekday = new Date(`${day}T12:00:00Z`).getUTCDay();
  return weekday === 0 || weekday === 6;
}

function circularMeanHour(weights: Array<[number, number]>): number | null {
  let x = 0;
  let y = 0;
  let sum = 0;
  for (const [hour, weight] of weights) {
    const angle = (hour / 24) * 2 * Math.PI;
    x += Math.cos(angle) * weight;
    y += Math.sin(angle) * weight;
    sum += weight;
  }
  if (sum <= 0 || (Math.abs(x) < 1e-9 && Math.abs(y) < 1e-9)) {
    return null;
  }
  const angle = Math.atan2(y, x);
  return (((angle / (2 * Math.PI)) * 24) + 24) % 24;
}

/**
 * Midpoint of Mac sleep as a clock hour, averaged on the 24-hour circle so 23:00 and 01:00 meet at 00:00.
 * This is when the Mac slept, not proof of the person's sleep.
 */
export function sleepMidpoint(rows: HourRow[], timeZone: string): { all: number | null; weekday: number | null; weekend: number | null } {
  const all: Array<[number, number]> = [];
  const weekday: Array<[number, number]> = [];
  const weekend: Array<[number, number]> = [];
  for (const row of rows) {
    const value = knownNumber(row.values.mac_sleep_seconds);
    if (value === null || value <= 0) {
      continue;
    }
    const { day, hour } = localDayHour(row.time, timeZone);
    const entry: [number, number] = [hour + 0.5, value];
    all.push(entry);
    (isWeekend(day) ? weekend : weekday).push(entry);
  }
  return { all: circularMeanHour(all), weekday: circularMeanHour(weekday), weekend: circularMeanHour(weekend) };
}

/** Shortest distance between two clock hours, in hours. */
export function clockDistance(a: number, b: number): number {
  const d = Math.abs(a - b) % 24;
  return Math.min(d, 24 - d);
}

/** Local hour of day with the largest known total for a field. */
export function busiestHour(rows: HourRow[], field: string, timeZone: string): number | null {
  const totals = new Array<number>(24).fill(0);
  let known = false;
  for (const row of rows) {
    const value = knownNumber(row.values[field]);
    if (value === null) {
      continue;
    }
    known = true;
    totals[localDayHour(row.time, timeZone).hour] += value;
  }
  if (!known) {
    return null;
  }
  const max = Math.max(...totals);
  return max > 0 ? totals.indexOf(max) : null;
}

export interface WeatherContrast {
  field: string;
  wet: number;
  dry: number;
  wetHours: number;
  dryHours: number;
}

/**
 * Mean hourly value in wet hours against dry hours. Only hours where both the metric and the
 * precipitation are known take part. Returns `null` below `minHours` on either side.
 */
export function weatherContrast(rows: HourRow[], field: string, minHours = 6, wetMm = 0.1): WeatherContrast | null {
  let wetSum = 0;
  let drySum = 0;
  let wetHours = 0;
  let dryHours = 0;
  for (const row of rows) {
    const value = knownNumber(row.values[field]);
    const rain = knownNumber(row.values.precipitation_mm);
    if (value === null || rain === null) {
      continue;
    }
    if (rain >= wetMm) {
      wetSum += value;
      wetHours++;
    } else {
      drySum += value;
      dryHours++;
    }
  }
  if (wetHours < minHours || dryHours < minHours) {
    return null;
  }
  return { field, wet: wetSum / wetHours, dry: drySum / dryHours, wetHours, dryHours };
}

/** Daylio-style 1–5 scale. The panel shows the word on the block; colour does not encode the score. */
export const MOOD_LABELS: Record<number, string> = { 5: 'Süper', 4: 'İyi', 3: 'İdare', 2: 'Kötü', 1: 'Berbat' };

export interface MoodEntry {
  time: Date;
  score: number;
}

export interface MoodDay {
  date: string;
  mean: number | null;
  count: number;
  last: number | null;
}

/** Mood per local day: mean of that day's entries, entry count and the last score. No entry → `null`, never 0. */
export function dailyMood(entries: MoodEntry[], days: string[], timeZone: string): MoodDay[] {
  const byDay = new Map<string, MoodEntry[]>();
  for (const entry of entries) {
    if (!Number.isInteger(entry.score) || entry.score < 1 || entry.score > 5 || Number.isNaN(entry.time.getTime())) {
      continue;
    }
    const { day } = localDayHour(entry.time, timeZone);
    byDay.set(day, [...(byDay.get(day) ?? []), entry]);
  }
  return days.map((date) => {
    const list = (byDay.get(date) ?? []).slice().sort((a, b) => a.time.getTime() - b.time.getTime());
    if (list.length === 0) {
      return { date, mean: null, count: 0, last: null };
    }
    const mean = list.reduce((sum, entry) => sum + entry.score, 0) / list.length;
    return { date, mean, count: list.length, last: list[list.length - 1].score };
  });
}

/** Label for a (possibly fractional) mean: rounded to the nearest scale step. */
export function moodLabel(mean: number): string {
  return MOOD_LABELS[Math.min(5, Math.max(1, Math.round(mean)))];
}

/**
 * Queried entries plus ones that arrived later (live socket, button presses).
 * Extras at or before the newest queried entry are already in the query; repeats are dropped.
 */
export function mergeMood(queried: MoodEntry[], ...extra: MoodEntry[][]): MoodEntry[] {
  const latest = queried.reduce((max, entry) => Math.max(max, entry.time.getTime()), 0);
  const seen = new Set(queried.map((entry) => `${entry.time.getTime()}:${entry.score}`));
  const out = queried.slice();
  for (const entry of extra.flat()) {
    const id = `${entry.time.getTime()}:${entry.score}`;
    if (entry.time.getTime() > latest && !seen.has(id)) {
      seen.add(id);
      out.push(entry);
    }
  }
  return out;
}
