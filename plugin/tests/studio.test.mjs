import assert from 'node:assert/strict';
import test from 'node:test';

import {
  busiestHour,
  clockDistance,
  dailyMood,
  dailyTotals,
  moodLabel,
  formatClock,
  pickCallouts,
  sessions,
  sleepMidpoint,
  sumMetric,
  weatherContrast,
} from '../src/studio.ts';

const TZ = 'Europe/Istanbul';
const row = (iso, values) => ({ time: new Date(iso), values });

test('sumMetric keeps unknown apart from a known zero', () => {
  assert.equal(sumMetric([row('2026-12-08T10:00:00Z', { github_events: null })], 'github_events'), null);
  assert.equal(sumMetric([row('2026-12-08T10:00:00Z', { github_events: 0 })], 'github_events'), 0);
  assert.equal(
    sumMetric([row('2026-12-08T10:00:00Z', { github_events: 2 }), row('2026-12-08T11:00:00Z', { github_events: null })], 'github_events'),
    2,
  );
});

test('dailyTotals groups by Istanbul day and leaves days without data null', () => {
  const rows = [
    row('2026-12-08T21:30:00Z', { screen_seconds: 600 }), // 00:30 on 9 Dec in Istanbul
    row('2026-12-09T08:00:00Z', { screen_seconds: 1200 }),
  ];
  assert.deepEqual(dailyTotals(rows, 'screen_seconds', ['2026-12-08', '2026-12-09'], TZ), [null, 1800]);
});

test('sessions merge consecutive hours and place run edges inside the hour', () => {
  const rows = [
    row('2026-12-08T22:00:00Z', { mac_sleep_seconds: 1800 }), // 01:00–02:00, asleep the last 30 min
    row('2026-12-08T23:00:00Z', { mac_sleep_seconds: 3600 }),
    row('2026-12-09T00:00:00Z', { mac_sleep_seconds: 900 }), // 03:00–03:15
    row('2026-12-09T07:00:00Z', { mac_sleep_seconds: 300 }), // below threshold
  ];
  const [run] = sessions(rows, TZ, ['sleep']);
  assert.equal(run.day, '2026-12-09');
  assert.equal(formatClock(run.start), '01:30');
  assert.equal(formatClock(run.end), '03:15');
  assert.equal(sessions(rows, TZ, ['sleep']).length, 1);
});

test('formatClock writes the end of the day as 24:00', () => {
  assert.equal(formatClock(24), '24:00');
  assert.equal(formatClock(23.5), '23:30');
});

test('count sessions use whole hours and split on gaps', () => {
  const rows = [
    row('2026-12-09T07:00:00Z', { github_events: 3 }),
    row('2026-12-09T08:00:00Z', { github_events: 1 }),
    row('2026-12-09T10:00:00Z', { github_events: 0 }),
    row('2026-12-09T12:00:00Z', { github_events: 2 }),
  ];
  const runs = sessions(rows, TZ, ['code']).map((s) => [s.start, s.end]);
  assert.deepEqual(runs, [[10, 12], [15, 16]]);
});

test('pickCallouts keeps the longest session of each kind', () => {
  const picked = pickCallouts([
    { kind: 'code', day: 'a', start: 10, end: 11 },
    { kind: 'code', day: 'b', start: 10, end: 14 },
    { kind: 'sleep', day: 'a', start: 1, end: 8 },
  ]);
  assert.deepEqual(picked.map((s) => [s.kind, s.day]), [['sleep', 'a'], ['code', 'b']]);
});

test('sleepMidpoint averages on the clock circle across midnight', () => {
  const rows = [
    row('2026-12-08T20:00:00Z', { mac_sleep_seconds: 3600 }), // 23:00 Tue
    row('2026-12-08T22:00:00Z', { mac_sleep_seconds: 3600 }), // 01:00 Wed
  ];
  const mid = sleepMidpoint(rows, TZ);
  assert.ok(clockDistance(mid.all, 0.5) < 0.01, `got ${mid.all}`);
  assert.equal(mid.weekend, null);
  assert.equal(sleepMidpoint([row('2026-12-08T20:00:00Z', { mac_sleep_seconds: null })], TZ).all, null);
});

test('busiestHour reports the local hour with the largest total', () => {
  const rows = [
    row('2026-12-08T12:00:00Z', { github_events: 1 }),
    row('2026-12-09T17:00:00Z', { github_events: 4 }),
  ];
  assert.equal(busiestHour(rows, 'github_events', TZ), 20);
  assert.equal(busiestHour([row('2026-12-08T12:00:00Z', { github_events: 0 })], 'github_events', TZ), null);
});

test('weatherContrast needs enough known wet and dry hours', () => {
  const rows = [];
  for (let i = 0; i < 6; i++) {
    rows.push(row(`2026-12-08T0${i}:00:00Z`, { github_events: 2, precipitation_mm: 1 }));
    rows.push(row(`2026-12-09T0${i}:00:00Z`, { github_events: 1, precipitation_mm: 0 }));
  }
  rows.push(row('2026-12-10T00:00:00Z', { github_events: 9, precipitation_mm: null }));
  const result = weatherContrast(rows, 'github_events');
  assert.deepEqual([result.wet, result.dry, result.wetHours, result.dryHours], [2, 1, 6, 6]);
  assert.equal(weatherContrast(rows.slice(0, 4), 'github_events'), null);
});

test('dailyMood groups by Istanbul day and leaves empty days unknown', () => {
  const entries = [
    { time: new Date('2026-12-08T21:30:00Z'), score: 4 }, // 00:30 on 9 Dec in Istanbul
    { time: new Date('2026-12-09T09:00:00Z'), score: 2 },
    { time: new Date('2026-12-09T10:00:00Z'), score: 9 }, // ignored: off the scale
  ];
  const result = dailyMood(entries, ['2026-12-08', '2026-12-09'], TZ);
  assert.deepEqual(result[0], { date: '2026-12-08', mean: null, count: 0, last: null });
  assert.deepEqual(result[1], { date: '2026-12-09', mean: 3, count: 2, last: 2 });
});

test('moodLabel rounds a mean to the nearest word', () => {
  assert.equal(moodLabel(4.4), 'İyi');
  assert.equal(moodLabel(4.5), 'Süper');
  assert.equal(moodLabel(1), 'Berbat');
});

test('mergeMood keeps queried rows, adds only newer extras, and drops repeats', async () => {
  const { mergeMood } = await import('../src/studio.ts');
  const t = (iso) => new Date(iso);
  const queried = [{ time: t('2026-12-14T10:00:00Z'), score: 3 }];
  const pushed = { time: t('2026-12-14T12:00:00Z'), score: 5 };
  const merged = mergeMood(queried, [pushed, { time: t('2026-12-14T09:00:00Z'), score: 1 }], [pushed]);
  assert.deepEqual(merged.map((e) => e.score), [3, 5]);
});
