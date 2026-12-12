import test from 'node:test';
import assert from 'node:assert/strict';
import {cohortSeries,cohortCell} from '../src/cohorts.js';
test('unknown totals are chart gaps, known zero remains zero',()=>{
 const series=cohortSeries([{status:'pending'},{status:'complete',cohorts:{new:null,returning180d:null,counts:{other:4,unknown:2}}},{status:'complete',cohorts:{new:0,returning180d:1,counts:{other:4,unknown:0}}}]);
 assert.deepEqual(series[0].data,[null,null,0]);assert.deepEqual(series[1].data,[null,null,1]);assert.deepEqual(series[3].data,[null,2,0]);
 assert.equal(cohortCell(null,6),'Unknown');assert.equal(cohortCell(3,6),'3 · 50.0%');assert.equal(cohortCell(0,0),'0 · —');
});
