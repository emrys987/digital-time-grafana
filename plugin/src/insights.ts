import { dailyMood, dailyTotals, formatClock, moodLabel, sleepMidpoint, weatherContrast, type HourRow, type MoodEntry } from './studio.ts';

/** A number the panel computed itself. The AI summary may only restate these. */
export interface Fact {
  id: string;
  text: string;
  values: number[];
}

/** Seeded PRNG (mulberry32), so a permutation test gives the same p-value on every render. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function pearson(xs: number[], ys: number[]): number | null {
  const n = Math.min(xs.length, ys.length);
  if (n < 3) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  for (let i = 0; i < n; i++) {
    sxy += (xs[i] - mx) * (ys[i] - my);
    sxx += (xs[i] - mx) ** 2;
    syy += (ys[i] - my) ** 2;
  }
  return sxx === 0 || syy === 0 ? null : sxy / Math.sqrt(sxx * syy);
}

/** Two-sided permutation p-value for a Pearson r: how often shuffled pairs give |r| at least as large. */
export function permutationP(xs: number[], ys: number[], rounds = 2000, seed = 233): number | null {
  const observed = pearson(xs, ys);
  if (observed === null) return null;
  const rand = mulberry32(seed);
  const shuffled = ys.slice();
  let extreme = 0;
  for (let k = 0; k < rounds; k++) {
    for (let i = shuffled.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    const r = pearson(xs, shuffled);
    if (r !== null && Math.abs(r) >= Math.abs(observed) - 1e-12) extreme++;
  }
  return (extreme + 1) / (rounds + 1);
}

export interface Correlation {
  name: string;
  r: number;
  p: number;
  n: number;
}

const PAIRED: Array<{ field: string; name: string; scale: number }> = [
  { field: 'mac_sleep_seconds', name: 'Mac uyku saati', scale: 1 / 3600 },
  { field: 'github_events', name: 'GitHub olayı', scale: 1 },
  { field: 'spotify_listened_seconds', name: 'dinlenen müzik saati', scale: 1 / 3600 },
  { field: 'screen_seconds', name: 'ekran saati', scale: 1 / 3600 },
];

/** Daily mood mean against daily totals. Only days where both are known take part; needs 5 such days. */
export function moodCorrelations(rows: HourRow[], mood: MoodEntry[], days: string[], timeZone: string, minDays = 5): Correlation[] {
  const moodDays = dailyMood(mood, days, timeZone);
  const result: Correlation[] = [];
  for (const pair of PAIRED) {
    const totals = dailyTotals(rows, pair.field, days, timeZone);
    const xs: number[] = [];
    const ys: number[] = [];
    days.forEach((_, i) => {
      const m = moodDays[i].mean;
      const t = totals[i];
      if (m !== null && t !== null) {
        xs.push(t * pair.scale);
        ys.push(m);
      }
    });
    if (xs.length < minDays) continue;
    const r = pearson(xs, ys);
    const p = permutationP(xs, ys);
    if (r !== null && p !== null) result.push({ name: pair.name, r, p, n: xs.length });
  }
  return result.sort((a, b) => a.p - b.p);
}

const round = (value: number, digits: number) => Number(value.toFixed(digits));
const tr = (value: number, digits: number) => value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits });

/** Everything the summary is allowed to talk about, worded once, numbers rounded as shown. */
export function buildFacts(rows: HourRow[], mood: MoodEntry[], days: string[], timeZone: string): Fact[] {
  const facts: Fact[] = [];
  const moodDays = dailyMood(mood, days, timeZone).filter((day) => day.mean !== null);
  if (moodDays.length > 0) {
    const mean = moodDays.reduce((s, d) => s + (d.mean ?? 0), 0) / moodDays.length;
    facts.push({
      id: 'mood_mean',
      text: `Duygu ortalaması ${tr(mean, 1)} / 5 (${moodLabel(mean)}), ${moodDays.length} günün kaydı.`,
      values: [round(mean, 1), 5, moodDays.length],
    });
  }
  for (const c of moodCorrelations(rows, mood, days, timeZone)) {
    facts.push({
      id: `corr_${c.name}`,
      text: `Günlük duygu ile ${c.name}: r = ${tr(c.r, 2)}, permütasyon p = ${tr(c.p, 2)}, ${c.n} gün${c.p < 0.05 ? '' : ' (anlamlı değil)'}.`,
      values: [round(c.r, 2), round(c.p, 2), c.n],
    });
  }
  const sleep = sleepMidpoint(rows, timeZone);
  if (sleep.all !== null) {
    const parts = [formatClock(sleep.all)];
    if (sleep.weekday !== null && sleep.weekend !== null) parts.push(formatClock(sleep.weekday), formatClock(sleep.weekend));
    facts.push({
      id: 'sleep_mid',
      text:
        parts.length === 3
          ? `Mac uyku ortası ${parts[0]}; hafta içi ${parts[1]}, hafta sonu ${parts[2]}.`
          : `Mac uyku ortası ${parts[0]}.`,
      values: parts.flatMap((p) => p.split(':').map(Number)),
    });
  }
  const contrast = weatherContrast(rows, 'github_events');
  if (contrast) {
    facts.push({
      id: 'rain_github',
      text: `Yağışlı saatlerde ${tr(contrast.wet, 2)} GitHub olayı/saat, kuru saatlerde ${tr(contrast.dry, 2)} (${contrast.wetHours} ve ${contrast.dryHours} saat).`,
      values: [round(contrast.wet, 2), round(contrast.dry, 2), contrast.wetHours, contrast.dryHours],
    });
  }
  return facts;
}

/** Numbers in a Turkish or English text: "0,46", "3.6", "-0,32", "03:16" (as 3 and 16). */
export function extractNumbers(text: string): number[] {
  const matches = text.match(/-?\d+(?:[.,]\d+)?/g) ?? [];
  return matches.map((m) => Number(m.replace(',', '.'))).filter((n) => Number.isFinite(n));
}

export interface Grounding {
  checked: number;
  matched: number;
  unmatched: number[];
}

/** Every number in the reply must appear among the facts (within rounding). Day counts like "7" also count. */
export function groundingCheck(reply: string, facts: Fact[]): Grounding {
  const allowed = facts.flatMap((fact) => fact.values.concat(fact.values.map((v) => Math.abs(v))));
  const numbers = extractNumbers(reply);
  const unmatched = numbers.filter((n) => !allowed.some((v) => Math.abs(v - n) <= 0.011 || Math.abs(v - Math.abs(n)) <= 0.011));
  return { checked: numbers.length, matched: numbers.length - unmatched.length, unmatched };
}

/** The summary without AI: the facts themselves, joined. */
export function offlineSummary(facts: Fact[]): string {
  if (facts.length === 0) return 'Bu aralıkta özetlenecek kadar veri yok.';
  return facts.map((fact) => fact.text).join(' ') + ' İlişkiler neden-sonuç göstermez.';
}
