// Run after building site/; use exactly the same SQL helper as the browser worker.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const site=resolve(process.env.RAC_LAB_SITE||'site');
const {default:initSqlite}=await import(pathToFileURL(resolve(site,'vendor/sqlite/dist/node.mjs')));
const {rows,one}=await import(pathToFileURL(resolve(site,'sql.mjs')));
const sqlite=await initSqlite();
// OO1 returns null-prototype records; compare their own fields, not prototypes.
const plain=records=>records.map(record=>({...record}));
function withDb(fn){const db=new sqlite.oo1.DB(':memory:','c');try{return fn(db);}finally{db.close();}}
test('regression: original empty bind throws; corrected scalar helper succeeds',()=>withDb(db=>{
  assert.throws(()=>db.selectValue('SELECT 1',[]),/no bindable parameters/i);
  assert.equal(one(db,'SELECT 1'),1);
  assert.equal(one(db,'SELECT 1',[]),1);
}));
test('parameterless object rows, metadata and PRAGMAs',()=>withDb(db=>{
  db.exec("CREATE TABLE meta(key TEXT,value TEXT); INSERT INTO meta VALUES('schema','1'); PRAGMA query_only=ON;");
  assert.deepEqual(plain(rows(db,'SELECT key,value FROM meta')),[{key:'schema',value:'1'}]);
  assert.equal(one(db,'PRAGMA query_only'),1);
  assert.equal(one(db,'PRAGMA integrity_check'),'ok');
  assert.equal(one(db,'PRAGMA quick_check'),'ok');
  assert.deepEqual(rows(db,'PRAGMA foreign_key_check'),[]);
}));
test('FTS5 smoke and bound search on exact WASM',()=>withDb(db=>{
  db.exec("CREATE VIRTUAL TABLE f USING fts5(t); INSERT INTO f VALUES('Nelson Rockefeller');");
  assert.equal(one(db,"SELECT count(*) FROM f WHERE f MATCH 'Nelson'"),1);
  assert.equal(one(db,'SELECT count(*) FROM f WHERE f MATCH ?',['Nelson']),1);
  assert.deepEqual(plain(rows(db,'SELECT t FROM f WHERE f MATCH ?',['Nelson'])),[{t:'Nelson Rockefeller'}]);
}));
test('nonempty bind remains data, not executable SQL',()=>withDb(db=>{
  const text="x' OR 1=1 --";
  assert.equal(one(db,'SELECT ?',[text]),text);
  assert.deepEqual(plain(rows(db,'SELECT ? AS value',[text])),[{value:text}]);
}));
