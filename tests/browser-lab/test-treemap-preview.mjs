import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DEMO_ASSETS,demoAsset,rankPreviewTiles,createPreviewQueue,loadDemoAsset} from '../../browser-lab/treemap-preview.mjs';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const wait=async predicate=>{for(let i=0;i<200;i++){if(predicate())return;await sleep(5);}assert.fail('queue timeout');};
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const box={left:0,top:0,width:800,height:420},vp={width:800,height:420};
test('visible screen area, stable order, minimum size and cap',()=>{
 const t=[{id:3,x:0,y:0,w:300,h:180},{id:1,x:300,y:0,w:300,h:180},{id:2,x:0,y:180,w:800,h:240},{id:4,x:0,y:0,w:87,h:100},{id:5,x:900,y:0,w:800,h:400}];
 assert.deepEqual(rankPreviewTiles(t,box,vp).map(n=>n.id),[2,1,3]);
 assert.deepEqual(rankPreviewTiles(t,{...box,top:500},vp),[]);
 assert.deepEqual(rankPreviewTiles(t,box,vp,{max:1}).map(n=>n.id),[2]);
 assert.deepEqual(rankPreviewTiles([t[0]],{...box,width:200,height:105},vp),[]);
 assert.deepEqual(rankPreviewTiles(t,{...box,top:-410},vp),[]);
});
test('deterministic fixed synthetic assets, no title or real identity inference',()=>{
 assert.equal(demoAsset(1),demoAsset(4));assert.equal(new Set([0,1,2].map(demoAsset)).size,3);assert.ok(DEMO_ASSETS.includes(demoAsset(-1)));
});
test('dwell cancels queued work before any request',async()=>{
 let calls=0;const q=createPreviewQueue({delay:30,load:async()=>++calls});q.replace([1,2]);q.cancel();await sleep(65);assert.equal(calls,0);assert.equal(q.state().queued,0);
});
test('largest jobs first and no more than two in flight',async()=>{
 const calls=[],gates=[];const q=createPreviewQueue({delay:0,load:job=>{calls.push(job);const g=deferred();gates.push(g);return g.promise;}});
 q.replace([3,1,2]);await wait(()=>calls.length===2);assert.deepEqual(calls,[3,1]);assert.equal(q.state().active,2);gates[0].resolve('ok');await wait(()=>calls.length===3);gates[1].resolve();gates[2].resolve();await wait(()=>q.state().active===0);assert.equal(q.state().completed,3);
});
test('navigation aborts old request and never paints stale completion or exceeds limit',async()=>{
 const calls=[],paint=[],gates=[];const q=createPreviewQueue({delay:0,limit:1,load:(job,signal)=>{const g=deferred();gates.push(g);calls.push({job,signal});return g.promise;},onResult:job=>paint.push(job)});
 q.replace(['old']);await wait(()=>calls.length===1);q.replace(['new']);assert.equal(calls[0].signal.aborted,true);await sleep(20);assert.equal(calls.length,1);gates[0].resolve();await wait(()=>calls.length===2);gates[1].resolve();await wait(()=>q.state().active===0);assert.deepEqual(paint,['new']);assert.equal(q.state().discarded,1);assert.equal(q.state().aborted,1);
});
test('ordinary failure does not block subsequent jobs',async()=>{
 const errors=[],paint=[];const q=createPreviewQueue({delay:0,limit:1,load:async job=>{if(job===1)throw Error('missing');return 'ok';},onError:job=>errors.push(job),onResult:job=>paint.push(job)});q.replace([1,2]);await wait(()=>q.state().completed===1&&q.state().active===0);assert.deepEqual(errors,[1]);assert.deepEqual(paint,[2]);assert.equal(q.state().failed,1);
});
test('loader rejects arbitrary remote URLs before any fetch, checks MIME and redirects',async()=>{
 let calls=0;const signal=new AbortController().signal;
 const fetcher=async(url,options)=>{calls++;assert.ok(url.href.endsWith(DEMO_ASSETS[0]));assert.equal(options.redirect,'error');assert.equal(options.credentials,'same-origin');return new Response('<svg xmlns="http://www.w3.org/2000/svg"/>',{headers:{'content-type':'image/svg+xml'}});};
 await assert.rejects(loadDemoAsset('https://iiif.rockarch.org/image',signal,{fetcher,locks:null}));assert.equal(calls,0);
 assert.match(await loadDemoAsset(DEMO_ASSETS[0],signal,{fetcher,locks:null}),/^data:image\/svg\+xml/);assert.equal(calls,1);
 await assert.rejects(loadDemoAsset(DEMO_ASSETS[0],signal,{fetcher:async()=>new Response('html',{headers:{'content-type':'text/html'}}),locks:null}));
 await assert.rejects(loadDemoAsset(DEMO_ASSETS[0],signal,{fetcher:async()=>new Response('',{status:404}),locks:null}));
});
test('same-origin lock wraps reads; aborted waits do not fetch',async()=>{
 const a=new AbortController();let reads=0,lockName;
 const locks={request:async(name,options,fn)=>{lockName=name;assert.equal(options.signal,a.signal);return fn();}};
 const fetcher=async()=>{reads++;return new Response('<svg/>',{headers:{'content-type':'image/svg+xml'}});};
 await loadDemoAsset(DEMO_ASSETS[0],a.signal,{fetcher,locks});assert.match(lockName,/^rac-demo-preview-v1:/);a.abort();await assert.rejects(loadDemoAsset(DEMO_ASSETS[0],a.signal,{fetcher,locks}));assert.equal(reads,1);
});
