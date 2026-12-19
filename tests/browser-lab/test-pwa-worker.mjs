import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {webcrypto,createHash} from 'node:crypto';
import vm from 'node:vm';
const template=readFileSync(new URL('../../tools/browser-lab/service-worker.js',import.meta.url),'utf8');
const scope='https://example.test/toolkit/';
const prefix='rac-shell-v1:'+scope+':';
const digest=s=>createHash('sha256').update(s).digest('hex');
function harness(content='correct'){
 const handlers={},store=new Map(),fetches=[];
 const open=async key=>{if(!store.has(key))store.set(key,new Map());const m=store.get(key);return {put:async(k,v)=>m.set(k,v),match:async k=>m.get(k)?.clone()};};
 const caches={open,keys:async()=>[...store.keys()],delete:async k=>store.delete(k)};
 let claimed=false;
 const self={registration:{scope},clients:{claim:async()=>{claimed=true;}},addEventListener:(k,fn)=>handlers[k]=fn};
 vm.runInNewContext('const SHELL='+JSON.stringify({'index.html':digest('correct')})+';const VERSION="new";\n'+template,{self,caches,fetch:async u=>{fetches.push(u);return new Response(content);},URL,Response,crypto:webcrypto,Uint8Array,Map,Object,Array,Error});
 const lifecycle=async name=>{let promise;handlers[name]({waitUntil:p=>promise=p});await promise;};
 const request=async(url,{method='GET',mode='cors',range=false}={})=>{let promise;handlers.fetch({request:{url,method,mode,headers:new Headers(range?{'Range':'bytes=0-63'}:{})},respondWith:p=>promise=p});return promise;};
 return {store,open,fetches,lifecycle,request,claimed:()=>claimed};
}
test('install verifies hash; corrupt network response rejects install',async()=>{const h=harness('wrong');await assert.rejects(h.lifecycle('install'),/hash mismatch/);assert.equal(h.store.get(prefix+'new').size,0);assert.equal(h.claimed(),false);});
test('activate deletes only older caches for same application scope',async()=>{const h=harness();await h.open(prefix+'old');await h.open('unrelated');await h.open('rac-shell-v1:https://example.test/other/:old');await h.lifecycle('install');assert(h.store.has(prefix+'old'));await h.lifecycle('activate');assert.deepEqual([...h.store.keys()].sort(),[prefix+'new','unrelated','rac-shell-v1:https://example.test/other/:old'].sort());assert(h.claimed());});
test('only exact shell assets and start navigation are served; ZIP and Range untouched',async()=>{const h=harness();await h.lifecycle('install');assert.equal(await (await h.request(scope,{mode:'navigate'})).text(),'correct');assert.equal(await (await h.request(scope+'index.html')).text(),'correct');for(const u of [scope+'catalogues/x/catalogue.sqlite.zip',scope+'other.mjs','https://other.test/toolkit/index.html',scope+'index.html?different=1'])assert.equal(await h.request(u),undefined);assert.equal(await h.request(scope+'index.html',{range:true}),undefined);assert.equal(await h.request(scope+'index.html',{method:'POST'}),undefined);assert.equal(h.fetches.length,1);h.store.get(prefix+'new').clear();assert.equal((await h.request(scope,{mode:'navigate'})).status,503);});

// A server-build probe must bypass the exact shell URL and distinguish offline,
// unreachable, equal and differing builds without touching stored catalogue data.
const pwaSource=readFileSync(new URL('../../browser-lab/pwa.mjs',import.meta.url),'utf8').replace('export async function setupPwa','async function setupPwa');
async function probe({online=true,remote='a'.repeat(40),local='a'.repeat(40),fail=false,waiting=false,controlled=true,active=controlled}={}){
 const elements=new Map(),requests=[],listeners={},workerListeners={},registrationListeners={};let updates=0;
 const reg={waiting:waiting?{}:null,active:active?{}:null,addEventListener:(name,fn)=>registrationListeners[name]=fn,update:async()=>{updates++;}};
 const nav={onLine:online,serviceWorker:{controller:controlled?{}:null,register:async()=>reg,addEventListener:(name,fn)=>workerListeners[name]=fn}};
 const context={document:{getElementById(id){if(!elements.has(id))elements.set(id,{});return elements.get(id);}},navigator:nav,isSecureContext:true,location:{href:scope},URL,AbortController,setTimeout,clearTimeout,addEventListener:(name,fn)=>listeners[name]=fn,fetch:async(url,options)=>{requests.push({url,options});if(fail)throw Error('offline');return new Response(JSON.stringify({toolkitCommit:remote}));}};
 await vm.runInNewContext(pwaSource+'\nsetupPwa(Promise.resolve('+JSON.stringify({toolkitCommit:local})+'))',context);
 return {elements,requests,reg,nav,listeners,workerListeners,registrationListeners,updates:()=>updates};
}
test('published build probe reports real local identity and bypasses cached shell metadata',async()=>{const p=await probe();assert.equal(p.elements.get('appBuild').textContent,'· Build aaaaaaa');assert.match(p.elements.get('appUpdateStatus').textContent,/entspricht/);assert.equal(p.requests.length,1);assert.equal(p.requests[0].url.pathname,'/toolkit/build-info.json');assert(p.requests[0].url.searchParams.has('rac-update'));assert.equal(p.requests[0].options.cache,'no-store');const other=await probe({remote:'b'.repeat(40)});assert.match(other.elements.get('appUpdateStatus').textContent,/Anderer Build verfügbar \(bbbbbbb\)/);await other.elements.get('pwaUpdate').onclick();assert.equal(other.updates(),1);});
test('published build probe distinguishes offline, unknown and waiting state',async()=>{const off=await probe({online:false});assert.equal(off.requests.length,0);assert.match(off.elements.get('appUpdateStatus').textContent,/Offline/);for(const opts of [{fail:true},{remote:'invalid'},{local:'invalid'}]){const p=await probe(opts);assert.match(p.elements.get('appUpdateStatus').textContent,/nicht überprüfbar/);}const waiting=await probe({waiting:true});assert.match(waiting.elements.get('appUpdateStatus').textContent,/Update bereit/);});

test('first service-worker install must not report a software update',async()=>{
 const p=await probe({waiting:true,controlled:false,active:false});
 const version=p.elements.get('appUpdateStatus'),status=p.elements.get('pwaStatus');
 assert.match(version.textContent,/entspricht/);
 assert.match(status.textContent,/wird geprüft/);
 p.reg.waiting=null;p.reg.active={};p.nav.serviceWorker.controller=p.reg.active;
 p.workerListeners.controllerchange();
 assert.match(version.textContent,/entspricht/);
 assert.equal(status.textContent,'Offline-Anwendung bereit.');
});
test('waiting update is cleared on lifecycle transition; offline has precedence',async()=>{
 const p=await probe({waiting:true,remote:'b'.repeat(40)});
 const version=p.elements.get('appUpdateStatus');
 assert.match(version.textContent,/Update bereit/);
 p.nav.onLine=false;p.listeners.offline();assert.match(version.textContent,/Offline/);
 p.nav.onLine=true;p.reg.waiting=null;p.workerListeners.controllerchange();
 assert.match(version.textContent,/Anderer Build verfügbar/);
 // Also verify restoration of the confirmed equal-build message.
 const equal=await probe({waiting:true});
 equal.reg.waiting=null;equal.workerListeners.controllerchange();
 assert.match(equal.elements.get('appUpdateStatus').textContent,/entspricht/);
});
