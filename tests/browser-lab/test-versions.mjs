import {test} from 'node:test';import assert from 'node:assert/strict';
import {registry,pathFor,markerFor,matchingRecord,hasFullVerification,validateCatalogueDb,downloadRoutes} from '../../browser-lab/versions.mjs';
const m={tag:'catalogue-a',schema_version:'1',source_commit:'a'.repeat(40),status:'complete',node_rows:1,database:{bytes:4096,sha256:'b'.repeat(64)},assets:{'catalogue.sqlite.zip':{bytes:500,sha256:'c'.repeat(64)}}};
test('additive registry with distinct version keys',()=>{const v={...m,tag:'catalogue-b'};assert.equal(registry(m,[v]).size,2);assert.notEqual(pathFor(m),pathFor(v));assert.notEqual(markerFor(m),markerFor(v));assert.throws(()=>registry(m,[m]));});
test('manifest validation rejects unsafe tag, unsupported schema and bad hashes',()=>{for(const bad of [{tag:'../x'},{schema_version:'3'},{database:{bytes:4096,sha256:'x'}},{assets:{}},{node_rows:0}])assert.throws(()=>registry({...m,...bad}));});
test('local marker requires full identity and file presence',()=>{const r={path:pathFor(m),tag:m.tag,bytes:m.database.bytes,sha256:m.database.sha256,sourceCommit:m.source_commit};assert.ok(matchingRecord(m,r,[r.path]));assert.ok(!matchingRecord(m,r,[]));assert.ok(!matchingRecord(m,{...r,bytes:0},[r.path]));});
test('mirror enabled only for matching version and ZIP hash; paths relative to project',()=>{const base='https://newyear2006.github.io/rac-research-toolkit/';const mirror={tag:m.tag,...m.assets['catalogue.sqlite.zip']};const routes=downloadRoutes(m,base,'https://api.github.com/repos/newyear2006/rac-research-data/releases/assets/123',mirror);assert.deepEqual(routes.map(x=>x.kind),['release','api','pages']);assert.equal(routes[2].url,base+'catalogues/catalogue-a/catalogue.sqlite.zip');assert.equal(downloadRoutes(m,base,'https://evil.invalid/',{...mirror,sha256:'bad'}).length,1);});
test('schema 2 registry remains additive with schema 1',()=>{const v={...m,tag:'catalogue-b',schema_version:'2'};assert.equal(registry(m,[v]).get(v.tag).schema_version,'2');assert.notEqual(pathFor(m),pathFor(v));});

const evidence={integrity:'ok',foreignKeys:'ok',nativeReadOnly:1,readOnly:true,fts5:true,count:1,meta:{schema:'1',source_commit:m.source_commit,status:m.status}};
test('fast reopen requires complete historic verification evidence',()=>{
 assert.ok(hasFullVerification(m,evidence));
 for(const change of [{integrity:null},{foreignKeys:null},{readOnly:false},{nativeReadOnly:0},{fts5:false},{count:0},{meta:{...evidence.meta,source_commit:'x'}}])assert.equal(hasFullVerification(m,{...evidence,...change}),false);
 assert.equal(hasFullVerification(m,null),false);
});
function probeDb(overrides={}){
 const calls=[];
 const scalar={'PRAGMA page_size':4096,'PRAGMA page_count':1,'SELECT count(*) FROM nodes':1,'PRAGMA integrity_check':'ok','PRAGMA query_only':1,...overrides};
 const table={'SELECT key,value FROM meta':Object.entries(evidence.meta).map(([key,value])=>({key,value})),'SELECT id FROM nodes LIMIT 1':[{id:1}],"SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ? LIMIT 1":[{rowid:1}],'PRAGMA foreign_key_check':[],...overrides};
 return {calls,selectValue(sql){calls.push(sql);assert.ok(sql in scalar,sql);return scalar[sql];},exec(arg){const sql=typeof arg==='string'?arg:arg.sql;calls.push(sql);if(sql==='PRAGMA query_only=ON')return;assert.ok(sql in table,sql);return table[sql];}};
}
test('fast reopen uses probes but never expensive scans or fabricated fresh integrity results',()=>{
 const db=probeDb(),r=validateCatalogueDb(db,m,1,false,evidence);
 assert.equal(r.validationMode,'fast');assert.equal(r.countSource,'verified-marker');assert.equal(r.integrity,null);assert.equal(r.foreignKeys,null);
 assert.ok(db.calls.includes('SELECT id FROM nodes LIMIT 1'));for(const sql of ['SELECT count(*) FROM nodes','PRAGMA integrity_check','PRAGMA quick_check','PRAGMA foreign_key_check'])assert.ok(!db.calls.includes(sql));
});
test('full validation still performs count, integrity and foreign-key scans',()=>{
 const db=probeDb(),r=validateCatalogueDb(db,m,1,true);assert.equal(r.validationMode,'full');assert.equal(r.countSource,'query');assert.ok(hasFullVerification(m,r));for(const sql of ['SELECT count(*) FROM nodes','PRAGMA integrity_check','PRAGMA foreign_key_check'])assert.ok(db.calls.includes(sql));
});
test('validation rejects missing evidence, wrong size/identity, missing nodes, failed scans and writable database',()=>{
 assert.throws(()=>validateCatalogueDb(probeDb(),m,1,false,{}),/evidence/);
 assert.throws(()=>validateCatalogueDb(probeDb({'PRAGMA page_count':2}),m,1,false,evidence),/size mismatch/);
 assert.throws(()=>validateCatalogueDb(probeDb({'SELECT key,value FROM meta':[]}),m,1,false,evidence),/identity mismatch/);
 assert.throws(()=>validateCatalogueDb(probeDb({'SELECT id FROM nodes LIMIT 1':[]}),m,1,false,evidence),/nodes probe/);
 assert.throws(()=>validateCatalogueDb(probeDb({'PRAGMA integrity_check':'bad'}),m,1,true),/integrity check/);
 assert.throws(()=>validateCatalogueDb(probeDb({'PRAGMA foreign_key_check':[{table:'nodes'}]}),m,1,true),/Foreign key/);
 assert.throws(()=>validateCatalogueDb(probeDb(),m,0,false,evidence),/read-only/);
});
