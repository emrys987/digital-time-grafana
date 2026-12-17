import assert from 'node:assert/strict';
import test from 'node:test';
import { buildFacts, extractNumbers, groundingCheck, moodCorrelations, offlineSummary, pearson, permutationP } from '../src/insights.ts';

const TZ = 'Europe/Istanbul';

test('pearson: perfect, inverse and flat series', () => {
  assert.equal(pearson([1, 2, 3, 4], [2, 4, 6, 8]).toFixed(6), '1.000000');
  assert.equal(pearson([1, 2, 3, 4], [8, 6, 4, 2]).toFixed(6), '-1.000000');
  assert.equal(pearson([1, 2, 3], [5, 5, 5]), null);
  assert.equal(pearson([1, 2], [1, 2]), null);
});

test('permutationP is deterministic and small for a strong relation', () => {
  const xs = [1, 2, 3, 4, 5, 6, 7, 8];
  const ys = [1.2, 1.9, 3.1, 4.2, 4.8, 6.1, 7.2, 7.9];
  const a = permutationP(xs, ys);
  assert.equal(a, permutationP(xs, ys));
  assert.ok(a < 0.01);
});

test('mood correlations need five paired days; unknown days are skipped', () => {
  const days = ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06'];
  const rows = [];
  const mood = [];
  days.forEach((day, i) => {
    rows.push({ time: new Date(`${day}T10:00:00+03:00`), values: { github_events: i === 5 ? null : i * 3 } });
    mood.push({ time: new Date(`${day}T20:00:00+03:00`), score: 1 + (i % 5) });
  });
  const result = moodCorrelations(rows, mood, days, TZ);
  assert.equal(result.length, 1);
  assert.equal(result[0].n, 5);
  assert.equal(moodCorrelations(rows, mood.slice(0, 3), days, TZ).length, 0);
});

test('extractNumbers reads Turkish decimals and clock times', () => {
  assert.deepEqual(extractNumbers('r = 0,46, p 0.03; uyku ortası 03:16, 7 gün, -0,2'), [0.46, 0.03, 3, 16, 7, -0.2]);
});

test('grounding check passes restated facts and flags invented numbers', () => {
  const facts = [{ id: 'x', text: '', values: [0.46, 0.03, 7] }];
  assert.deepEqual(groundingCheck('İlişki 0,46 (p 0,03), 7 gün.', facts), { checked: 3, matched: 3, unmatched: [] });
  const bad = groundingCheck('Mutluluk %40 arttı, r 0,46.', facts);
  assert.equal(bad.matched, 1);
  assert.deepEqual(bad.unmatched, [40]);
});

test('offline summary is always fully grounded', () => {
  const days = ['2026-12-01', '2026-12-02'];
  const rows = days.map((day) => ({ time: new Date(`${day}T10:00:00+03:00`), values: { github_events: 2, rain_mm: 0 } }));
  const mood = [{ time: new Date('2026-12-02T20:00:00+03:00'), score: 4 }];
  const facts = buildFacts(rows, mood, days, TZ);
  const text = offlineSummary(facts);
  const g = groundingCheck(text, facts);
  assert.equal(g.unmatched.length, 0, `unmatched ${g.unmatched}`);
  assert.ok(g.checked > 0);
});
