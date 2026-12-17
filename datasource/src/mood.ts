/** Pure parts of the mood data source: URLs, parsing, daily means, error wording. */

export type DatasetKind = 'personal' | 'synthetic';
export type Aggregate = 'raw' | 'daily';

export interface MoodQueryOptions {
  datasetKind: DatasetKind;
  aggregate: Aggregate;
}

export interface MoodRow {
  time: number;
  score: number | null;
}

export const DEFAULT_URL = 'http://127.0.0.1:8091';
export const MAX_DAYS = 90;

export function baseUrl(raw: string | undefined): string {
  return (raw || DEFAULT_URL).trim().replace(/\/+$/, '');
}

/** Whole days that cover [from, to], at least 1 and at most the service limit. */
export function daysFor(fromMs: number, toMs: number, now = Date.now()): number {
  const span = Math.max(toMs, now) - fromMs;
  return Math.min(MAX_DAYS, Math.max(1, Math.ceil(span / 86_400_000)));
}

export function entriesUrl(url: string, days: number, kind: DatasetKind): string {
  return `${baseUrl(url)}/mood/entries?days=${days}&dataset_kind=${kind}`;
}

/** Validate the service's JSON; anything else is a clear error, not an empty chart. */
export function parseEntries(body: unknown): MoodRow[] {
  const entries = (body as { entries?: unknown })?.entries;
  if (!Array.isArray(entries)) throw new Error('Duygu servisinden beklenmeyen yanıt (entries yok).');
  return entries
    .map((item) => ({ time: Date.parse(String((item as { logged_at_utc?: unknown }).logged_at_utc)), score: Number((item as { score?: unknown }).score) }))
    .filter((row) => Number.isFinite(row.time) && Number.isInteger(row.score) && row.score >= 1 && row.score <= 5)
    .sort((a, b) => a.time - b.time);
}

function istanbulDay(ms: number, timeZone: string): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
}

/** One row per calendar day in [from, to]; a day with no entry has score null (unknown), not 0. */
export function dailyMeans(rows: MoodRow[], fromMs: number, toMs: number, timeZone = 'Europe/Istanbul'): MoodRow[] {
  const sums = new Map<string, { sum: number; n: number }>();
  for (const row of rows) {
    const day = istanbulDay(row.time, timeZone);
    const acc = sums.get(day) ?? { sum: 0, n: 0 };
    acc.sum += row.score ?? 0;
    acc.n += 1;
    sums.set(day, acc);
  }
  const out: MoodRow[] = [];
  const seen = new Set<string>();
  for (let t = fromMs; t <= toMs + 43_200_000; t += 3_600_000) {
    const day = istanbulDay(t, timeZone);
    if (seen.has(day) || t > toMs) continue;
    seen.add(day);
    const acc = sums.get(day);
    // Noon in Istanbul (UTC+3) keeps the point inside its own day on any chart.
    out.push({ time: Date.parse(`${day}T09:00:00Z`), score: acc ? Math.round((acc.sum / acc.n) * 100) / 100 : null });
  }
  return out;
}

/** Turn fetch failures and HTTP errors into one sentence a Grafana user can act on. */
export function describeFailure(url: string, status: number | null, body?: unknown): string {
  const detail = (body as { error?: unknown } | undefined)?.error;
  if (status === null) return `Duygu servisine ulaşılamadı (${baseUrl(url)}). Servis kapalı olabilir: "make up" ile mood-api'yi başlat.`;
  if (status === 403) return `Duygu servisi bu Grafana adresini kabul etmiyor (403). MOOD_ALLOWED_ORIGINS'e Grafana adresini ekle.`;
  if (status === 503) return 'Duygu servisi açık ama veritabanına bağlanamadı (503). "make status" ile db servisine bak.';
  return `Duygu servisi hata döndü (${status}${typeof detail === 'string' ? `: ${detail}` : ''}).`;
}

/** Save & Test checks service health and reads only the synthetic dataset. */
export async function testMoodDatasource(
  url: string,
  getJson: (requestUrl: string) => Promise<unknown>,
): Promise<{ status: 'success' | 'error'; message: string }> {
  try {
    const root = baseUrl(url);
    await getJson(`${root}/health`);
    const body = (await getJson(entriesUrl(root, 7, 'synthetic'))) as { entries?: unknown[] };
    return {
      status: 'success',
      message: `Duygu servisi çalışıyor · son 7 günde ${body.entries?.length ?? 0} sentetik kayıt.`,
    };
  } catch (error) {
    return { status: 'error', message: error instanceof Error ? error.message : String(error) };
  }
}
