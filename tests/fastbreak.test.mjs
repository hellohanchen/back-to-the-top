import test from 'node:test';
import assert from 'node:assert/strict';
import {fastbreakSeries} from '../src/fastbreak.js';

test('off days have no point, including legacy zero snapshots, and later observations connect', () => {
  const days = [
    {fastbreak: {status: 'final', lineups: 1900}},
    {fastbreak: {status: 'no-contest', lineups: 0}},
    {fastbreak: {status: 'no-contest', lineups: null}},
    {},
  ];
  assert.deepEqual(fastbreakSeries(days).data, [1900, null, null, null]);
  days.push({fastbreak: {status: 'pending', lineups: 1800}});
  const series = fastbreakSeries(days);
  assert.deepEqual(series.data, [1900, null, null, null, 1800]);
  assert.equal(series.connectNulls, true);
});

test('a contest with zero observed entries remains a real zero', () => {
  assert.deepEqual(fastbreakSeries([{fastbreak: {status: 'final', lineups: 0}}]).data, [0]);
});
