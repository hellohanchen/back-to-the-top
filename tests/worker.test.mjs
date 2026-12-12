import test from 'node:test';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {build} from 'esbuild';
const bundle=await build({entryPoints:['worker/index.js'],bundle:true,write:false,format:'esm',define:{__ASSETS__:JSON.stringify({'/logo.png':{type:'image/png',binary:true,body:Buffer.from([137,80,78,71,0,255]).toString('base64')}})}});
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'));
const valid={schemaVersion:1,startDate:'2026-10-01',generatedAt:'2026-10-02T07:00:00Z',throughDate:'2026-10-01',days:[{date:'2026-10-01',status:'pending'}],totalDays:1,completedDays:0};
function store(){let data;return {async get(){return data?{json:async()=>JSON.parse(data),body:data}:null;},async put(k,v){data=v;}};}
const request=(data,key='secret')=>new Request('https://example.test/api/data',{method:'POST',headers:{Authorization:'Bearer '+key},body:JSON.stringify(data)});
test('write endpoint rejects unauthorized callers',async()=>{const env={DATA_WRITE_KEY:'secret',BUCKET:store()};assert.equal((await worker.fetch(request(valid,'bad'),env)).status,401);assert.equal((await worker.fetch(request(valid),{BUCKET:store()})).status,401);});
test('invalid dataset cannot overwrite storage',async()=>{assert.equal((await worker.fetch(request({...valid,completedDays:4}),{DATA_WRITE_KEY:'secret',BUCKET:store()})).status,400);});
test('successful update is readable and older writes fail',async()=>{const env={DATA_WRITE_KEY:'secret',BUCKET:store()};assert.equal((await worker.fetch(request(valid),env)).status,200);assert.deepEqual(await (await worker.fetch(new Request('https://example.test/data/daily.json'),env)).json(),valid);assert.equal((await worker.fetch(request({...valid,generatedAt:'2026-10-02T06:00:00Z'}),env)).status,409);});

test('malformed rows and date gaps are rejected',async()=>{const env={DATA_WRITE_KEY:'secret',BUCKET:store()};for(const data of [null,{...valid,days:[null]},{...valid,days:[{date:'2026-10-02',status:'pending'}],throughDate:'2026-10-02'}])assert.equal((await worker.fetch(request(data),env)).status,400);});

test('expanded channel statistics reject nonfinite and inconsistent prices',async()=>{
 const source={sales:1,volume:5,median:5,average:5,highest:5};
 const row={volume:15,sales:3,average:5,median:5,highest:5,active:1,buyers:1,sellers:1,sources:{listing:{...source},offer:{...source},legacy:{...source}}};
 const day={date:'2026-10-01',status:'complete',activityScope:'monitored-topshot-events-v2',active:1,buyers:1,sellers:1,locked:0,unlocked:0,moments:structuredClone(row),packs:structuredClone(row)};
 const data={...valid,days:[day],completedDays:1};
 const env={DATA_WRITE_KEY:'secret',BUCKET:store()};
 assert.equal((await worker.fetch(request(data),env)).status,200);
 day.moments.sources.offer.median=null;
 assert.equal((await worker.fetch(request(data),env)).status,400);
 day.moments.sources.offer.median=9;
 assert.equal((await worker.fetch(request(data),env)).status,400);
});

test('binary brand assets preserve bytes, MIME, query strings and HEAD',async()=>{
 const response=await worker.fetch(new Request('https://example.test/logo.png?v=123'),{});
 assert.equal(response.status,200);assert.equal(response.headers.get('Content-Type'),'image/png');
 assert.deepEqual([...new Uint8Array(await response.arrayBuffer())],[137,80,78,71,0,255]);
 const head=await worker.fetch(new Request('https://example.test/logo.png',{method:'HEAD'}),{});
 assert.equal(head.status,200);assert.equal(await head.text(),'');
});

test('published revenue groups reconcile and cannot omit unknown sales',async()=>{
 const fs=await import('node:fs/promises');
 const data=JSON.parse(await fs.readFile('public/data/daily.json','utf8'));
 const env={DATA_WRITE_KEY:'secret',BUCKET:store()};
 assert.equal((await worker.fetch(request(data),env)).status,200);
 const day=data.days.find(d=>d.marketShare);
 if(day){
  day.marketShare.sets[0].volume+=1;
  assert.equal((await worker.fetch(request(data),env)).status,400);
 }
});

test('cohorts cannot turn unknown history into exact new counts',async()=>{
 const data=JSON.parse(await readFile(new URL('../public/data/daily.json',import.meta.url),'utf8'));
 const day=data.days.find(d=>d.status==='complete');
 day.cohorts={active:day.active,estimatedReturning:0,counts:{new:0,returning:0,other:0,unknown:day.active},new:null,returning180d:null,shares:{new:0,returning:0,other:0,unknown:100}};
 const env={DATA_WRITE_KEY:'secret',BUCKET:store()};
 assert.equal((await worker.fetch(request(data),env)).status,200);
 day.cohorts.estimatedReturning=1;assert.equal((await worker.fetch(request(data),env)).status,400);
 day.cohorts.estimatedReturning=0;
 day.cohorts.new=0;assert.equal((await worker.fetch(request(data),env)).status,400);
 day.cohorts.new=null;day.cohorts.counts.other=1;assert.equal((await worker.fetch(request(data),env)).status,400);
});
