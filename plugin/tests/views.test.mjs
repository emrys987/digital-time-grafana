import assert from 'node:assert/strict';
import test from 'node:test';
import { buildYearGrid, describeWmoWeather, splitCourseLabel } from '../src/viewHelpers.ts';

test('describeWmoWeather maps daytime sun, night moon, clouds, and rain', () => {
  assert.equal(describeWmoWeather(0, 13)?.kind, 'sun');
  assert.equal(describeWmoWeather(0, 23)?.kind, 'moon');
  assert.equal(describeWmoWeather(2, 14)?.kind, 'partly_cloudy');
  assert.equal(describeWmoWeather(61, 10)?.kind, 'rain');
  assert.equal(describeWmoWeather(null, 10), null);
});

test('buildYearGrid sums 365 days and aligns columns to 7-day weeks', () => {
  const counts = new Map([
    ['2026-11-28', 5],
    ['2026-12-05', 3],
  ]);
  const built = buildYearGrid(counts, new Date('2026-12-17T00:00:00Z'));
  assert.equal(built.total, 8);
  assert.ok(built.weeks.length >= 52 && built.weeks.length <= 54);
  assert.ok(built.weeks.every((w) => w.length === 7));
});

test('splitCourseLabel separates BOUN course codes from titles cleanly', () => {
  assert.deepEqual(splitCourseLabel('MIS233.01 WEB BASED APPLICATION PROGRAMMING'), {
    code: 'MIS233.01',
    title: 'Web Based Application Programming',
  });
});
