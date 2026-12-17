import assert from 'node:assert/strict';
import test from 'node:test';
import { baseUrl, dailyMeans, daysFor, describeFailure, entriesUrl, parseEntries, testMoodDatasource } from '../src/mood.ts';

test('urls trim slashes and default to the local service', () => {
  assert.equal(baseUrl(undefined), 'http://127.0.0.1:8091');
  assert.equal(entriesUrl('http://x:1//', 7, 'synthetic'), 'http://x:1/mood/entries?days=7&dataset_kind=synthetic');
});

test('daysFor covers the range and stays within the service limit', () => {
  const now = Date.parse('2026-12-15T12:00:00Z');
  assert.equal(daysFor(now - 6.5 * 86_400_000, now, now), 7);
  assert.equal(daysFor(now - 400 * 86_400_000, now, now), 90);
  assert.equal(daysFor(now - 1000, now, now), 1);
});

test('parseEntries keeps valid 1-5 rows in time order and rejects odd bodies', () => {
  const rows = parseEntries({ entries: [
    { logged_at_utc: '2026-12-14T10:00:00Z', score: 4 },
    { logged_at_utc: '2026-12-13T10:00:00Z', score: 2 },
    { logged_at_utc: 'nope', score: 3 },
    { logged_at_utc: '2026-12-14T11:00:00Z', score: 9 },
  ] });
  assert.deepEqual(rows.map((r) => r.score), [2, 4]);
  assert.throws(() => parseEntries({ error: 'x' }), /beklenmeyen/);
});

test('daily means leave days without entries as null, never 0', () => {
  const from = Date.parse('2026-12-12T21:00:00Z'); // 13 Dec 00:00 Istanbul
  const to = Date.parse('2026-12-15T20:59:00Z');
  const rows = [
    { time: Date.parse('2026-12-13T08:00:00Z'), score: 2 },
    { time: Date.parse('2026-12-13T18:00:00Z'), score: 5 },
    { time: Date.parse('2026-12-15T10:00:00Z'), score: 4 },
  ];
  assert.deepEqual(dailyMeans(rows, from, to).map((r) => r.score), [3.5, null, 4]);
});

test('failures become actionable messages', () => {
  assert.match(describeFailure('http://127.0.0.1:8091', null), /ulaşılamadı.*make up/);
  assert.match(describeFailure('u', 403), /MOOD_ALLOWED_ORIGINS/);
  assert.match(describeFailure('u', 503), /veritabanına/);
  assert.match(describeFailure('u', 400, { error: 'days must be' }), /400: days must be/);
});

test('Save & Test checks health and uses only the synthetic dataset', async () => {
  const requested = [];
  const result = await testMoodDatasource('http://127.0.0.1:8091/', async (url) => {
    requested.push(url);
    return url.endsWith('/health') ? { status: 'ok' } : { entries: [{ score: 4 }] };
  });
  assert.deepEqual(requested, [
    'http://127.0.0.1:8091/health',
    'http://127.0.0.1:8091/mood/entries?days=7&dataset_kind=synthetic',
  ]);
  assert.equal(result.status, 'success');
  assert.match(result.message, /1 sentetik kayıt/);
});
