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
