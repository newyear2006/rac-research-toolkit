import {test} from 'node:test';
import assert from 'node:assert/strict';
import init from '../../site/vendor/sqlite/dist/node.mjs';
import {timeline} from '../../browser-lab/timeline.mjs';
import {querySpec} from '../../browser-lab/search.mjs';
import {rows} from '../../browser-lab/sql.mjs';
const sqlite=await init();const db=new sqlite.oo1.DB(':memory:','c');
db.exec(`CREATE TABLE nodes(id INTEGER PRIMARY KEY,kind TEXT,title TEXT,dimes_links TEXT DEFAULT '[]');CREATE VIRTUAL TABLE catalogue_fts USING fts5(title,hierarchy,description,terms,signature,date_text);CREATE VIRTUAL TABLE catalogue_extra_fts USING fts5(access_notes,use_notes,aspace_uri);CREATE VIRTUAL TABLE catalogue_mets_fts USING fts5(title);CREATE TABLE catalogue_mets_titles(id INTEGER,path TEXT);CREATE TABLE digital_objects(path TEXT,node_id INTEGER,status TEXT);CREATE TABLE archival_date_fields(node_id INTEGER,lower_bound TEXT,upper_bound TEXT,start_precision TEXT,end_precision TEXT);CREATE INDEX date_lower ON archival_date_fields(lower_bound,upper_bound,node_id) WHERE lower_bound IS NOT NULL;
INSERT INTO nodes(id,kind,title) VALUES(1,'component','Kennedy'),(2,'component','Kennedy'),(3,'resource','Kennedy'),(4,'component','Kennedy'),(5,'component','other'),(6,'component','Kennedy'),(7,'component','Kennedy');
UPDATE nodes SET dimes_links='["/objects/Fixture"]' WHERE id IN (1,2,6);
INSERT INTO catalogue_fts(rowid,title) SELECT id,title FROM nodes;
INSERT INTO catalogue_extra_fts(rowid,access_notes) VALUES(1,'Restricted');
INSERT INTO catalogue_mets_fts(rowid,title) VALUES(1,'Digitized');INSERT INTO catalogue_mets_titles VALUES(1,'mets1');INSERT INTO digital_objects VALUES('mets1',1,'exact'),('mets-only',4,'exact'),('ambiguous',3,'ambiguous');
INSERT INTO archival_date_fields VALUES(1,'1963-11-22','1963-11-22','day','day'),(1,'1963-01-01','1963-12-31','year','year'),(1,'1963-11-22','1963-11-22','day','day'),(2,'1963-11-01','1963-11-30','month','month'),(3,'1963-11-22','1963-11-22','day','day'),(4,'1963-11-21','1963-11-21','day','day'),(4,'1963-11-23','1963-11-23','day','day'),(5,'1963-11-22','1963-11-24','day','day'),(6,NULL,NULL,NULL,NULL);PRAGMA query_only=ON;`);
const q={anchor:'1963-11-22',scale:'day',include_resources:true};
const find=(r,day='1963-11-22')=>r.bins.find(b=>b.from<=day&&b.to>=day);
test('per-bin distinct counts; duplicates, gaps, no dates, mixed granularity',()=>{const r=timeline(db,2,q),b=find(r);assert.deepEqual(b,{from:'1963-11-22',to:'1963-11-22',total:4,exact:2,contained:0,overlap_only:2});assert.equal(r.unknown,2);assert.equal(find(r,'1963-11-21').exact,1);assert.equal(find(timeline(db,2,{...q,scale:'month'})).contained,2);});
test('same scope and literal search semantics as regular search; all modes agree',()=>{for(const filter of [{query:'Kennedy',include_resources:false},{query:'',include_resources:true},{query:'notfound',include_resources:true}]){const r=timeline(db,2,{...q,...filter}),b=find(r);for(const [mode,count] of [['overlap',b.total],['contained',b.exact+b.contained],['exact',b.exact]]){const s=querySpec({...filter,date:'1963-11-22',date_match:mode},'2');assert.equal(rows(db,s.countSql,s.countBind)[0].total,count);}assert.ok(r.bins.every(x=>x.exact+x.contained+x.overlap_only===x.total));}assert.equal(timeline(db,2,{...q,query:'notfound'}).unknown,0);});
test('schema 1 rejected; punctuation-only input rejected; zero bins retained',()=>{assert.throws(()=>timeline(db,1,q),/schema 2/);assert.throws(()=>timeline(db,2,{...q,query:'???'}),/letters or digits/);assert.equal(timeline(db,2,{...q,query:'zzracnonexistenttokenzz'}).bins.length,24);assert.ok(timeline(db,2,{...q,query:'zzracnonexistenttokenzz'}).bins.every(b=>b.total===0));});

test('expanded timeline scope agrees with normal query and does not inherit METS in direct scope',()=>{for(const [query,scope,expected] of [['Kennedy Digitized','global',1],['Kennedy Digitized','direct',0],['Kennedy Restricted','direct',1]]){const f={query,search_scope:scope,include_resources:true};const r=timeline(db,2,{...q,...f});assert.equal(find(r).exact,expected);const s=querySpec({...f,date:'1963-11-22',date_match:'exact'},2);assert.equal(rows(db,s.countSql,s.countBind)[0].total,expected);}});

test('digital filter includes own METS or DIMES once, excludes other descriptions, transfers exact totals',()=>{
 const f={...q,digital_only:true},r=timeline(db,2,f),b=find(r);assert.deepEqual(b,{from:'1963-11-22',to:'1963-11-22',total:2,exact:1,contained:0,overlap_only:1});assert.equal(r.unknown,1);assert.equal(find(r,'1963-11-21').exact,1);
 for(const [mode,count] of [['overlap',2],['contained',1],['exact',1]]){const s=querySpec({...f,date:'1963-11-22',date_match:mode},2);assert.equal(rows(db,s.countSql,s.countBind)[0].total,count);}
 const scoped=timeline(db,2,{...f,range:{from:'1963-11-01',to:'1963-11-30'}});assert.equal(scoped.bins.length,30);assert.deepEqual(find(scoped),b);
});
