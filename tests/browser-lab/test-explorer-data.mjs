import {test} from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import init from '../../site/vendor/sqlite/dist/node.mjs';import {node,details,children,findingAids,hierarchy,digitalEvidence,explicitDigitalUrls,makeSelection,readSelection} from '../../browser-lab/explorer-data.mjs';
const sqlite=await init();const db=new sqlite.oo1.DB(':memory:','c');db.exec(readFileSync(new URL('./explorer-fixture.sql',import.meta.url),'utf8'));
const m={source_commit:'a'.repeat(40),database:{sha256:'b'.repeat(64)},schema_version:'1'};
db.exec("INSERT INTO findings VALUES('FA057.xml','blob','raw','parsed','original','exact','FA057',3)");
for(const [id,parent,kind,component,level,title,uri] of [[3,null,'resource',null,'collection','Root',null],[2,3,'component','parent','series','Parent',null],[1,2,'component','leaf','file','Leaf','/repositories/2/archival_objects/66306'],[4,2,'component','sibling','file','Sibling',null]]) db.exec({sql:'INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',bind:[id,'FA057.xml',parent,kind,component,level,title,'hierarchy','description','terms','access','use','1947',1947,1947,uri,'signature','','','{}','[]']});
db.exec("INSERT INTO containers VALUES(1,1,'box','13'); INSERT INTO digital_objects VALUES('mets/fixture.xml','blob','digital','FA057.xml','leaf','FA057','Title','exact',1); INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild'); PRAGMA query_only=ON");
test('detail includes ancestors, containers, exact METS, source',()=>{const r=details(db,m,1);assert.deepEqual(r.ancestors.map(a=>a.id),[3,2]);assert.equal(r.node.access_notes,'access');assert.equal(r.digital[0].digital_id,'digital');assert.equal(r.containers[0].value,'13');assert.ok(r.node.source_url.includes(m.source_commit));assert.equal(r.node.online_status,'not_verified');});
test('direct children and cursor',()=>{const r=children(db,m,2,0,1);assert.deepEqual(r.results.map(a=>a.id),[1]);assert.equal(r.more,true);assert.deepEqual(children(db,m,2,r.after,1).results.map(a=>a.id),[4]);assert.equal(children(db,m,2,r.after,1).more,false);assert.equal(details(db,m,2).childCount,2);});
test('finding aids use bound substring and return roots only',()=>{assert.deepEqual(findingAids(db,m,'FA057').map(r=>r.id),[3]);assert.deepEqual(findingAids(db,m,"' OR 1=1 --"),[]);});
test('selection round trip, dedup and source snapshot pin',()=>{const d=makeSelection(db,m,[1,1,3],'Test');assert.equal(d.entries.length,2);assert.equal(d.format,'rac-research-selection');assert.equal(d.schema,'1');assert.equal(d.database_sha256,m.database.sha256);assert.deepEqual(readSelection(db,m,d).map(r=>r.id),[1,3]);assert.equal(readSelection(db,m,d)[0].level,'file');});
test('selection checks entire identity and never trusts stored titles',()=>{const d=makeSelection(db,m,[1,4]);d.entries[0].title='fake';assert.equal(readSelection(db,m,d)[0].title,'Leaf');d.entries[1].blob='bad';assert.throws(()=>readSelection(db,m,d),/identity mismatch/);});
test('reject other snapshot, duplicate, malformed and missing node',()=>{const d=makeSelection(db,m,[1]);assert.throws(()=>readSelection(db,{...m,source_commit:'c'.repeat(40)},d),/snapshot mismatch/);d.entries.push(d.entries[0]);assert.throws(()=>readSelection(db,m,d),/Duplicate/);assert.throws(()=>node(db,m,'1 OR 1=1'),/Invalid/);assert.throws(()=>node(db,m,999),/not found/);});
test('archive root contains every resource and counts descriptions, not search rows',()=>{const r=hierarchy(db,m);assert.equal(r.current,null);assert.equal(r.total,4);assert.deepEqual(r.children.map(n=>[n.id,n.value,n.expandable]),[[3,4,1]]);});
test('archive drill-down counts exact subtrees, leaves have no children',()=>{const root=hierarchy(db,m,3);assert.equal(root.total,3);assert.deepEqual(root.children.map(n=>[n.id,n.value]),[[2,3]]);const series=hierarchy(db,m,2);assert.equal(series.total,2);assert.deepEqual(series.children.map(n=>[n.id,n.value,n.expandable]),[[1,1,0],[4,1,0]]);const leaf=hierarchy(db,m,1);assert.equal(leaf.current.id,1);assert.equal(leaf.total,0);assert.deepEqual(leaf.children,[]);assert.throws(()=>hierarchy(db,m,'1 OR 1=1'),/Invalid/);assert.throws(()=>hierarchy(db,m,999),/not found/);});

// A separate immutable fixture: two exact METS objects on one leaf, explicit
// DIMES on that leaf and a different leaf, plus an unlinked/ambiguous record.
test('digital discovery deduplicates own and descendant evidence and preserves unrestricted tree',()=>{
 const d=new sqlite.oo1.DB(':memory:','c');try{
 d.exec(readFileSync(new URL('./explorer-fixture.sql',import.meta.url),'utf8'));
 d.exec("INSERT INTO findings VALUES('FA1.xml','blob','raw','parsed','original','exact','FA1',5); INSERT INTO findings VALUES('FA2.xml','blob','raw','parsed','original','exact','FA2',0)");
 for(const [id,parent,aid,links] of [[10,null,'FA1.xml',[]],[11,10,'FA1.xml',[]],[12,11,'FA1.xml',['/objects/AbC123']],[13,11,'FA1.xml',['/objects/Other456']],[14,11,'FA1.xml',[]],[15,10,'FA1.xml',[]],[20,null,'FA2.xml',[]]])d.exec({sql:'INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',bind:[id,aid,parent,parent===null?'resource':'component',String(id),'file','Duplicate','hierarchy','','','','','',null,null,null,'','','','{}',JSON.stringify(links)]});
 for(const [path,status,id] of [['one','exact',12],['two','exact',12],['ambiguous','ambiguous',null]])d.exec({sql:'INSERT INTO digital_objects VALUES(?,?,?,?,?,?,?,?,?)',bind:[path,'blob',path,'FA1.xml','12','FA1','Title',status,id]});
 d.exec('PRAGMA query_only=ON');
 const root=hierarchy(d,m,null,true);assert.deepEqual(root.children.map(n=>n.id),[10]);assert.equal(root.allChildren,2);assert.equal(root.linkedDescriptions,2);assert.equal(root.metsObjects,2);assert.equal(hierarchy(d,m).total,7);
 assert.deepEqual(hierarchy(d,m,10,true).children.map(n=>n.id),[11]);assert.deepEqual(hierarchy(d,m,11,true).children.map(n=>n.id),[12,13]);assert.deepEqual(hierarchy(d,m,11).children.map(n=>n.id),[12,13,14]);
 assert.deepEqual(digitalEvidence(d,12),{own_mets:2,own_dimes:1,linked_descriptions:1,mets_objects:2,dimes_descriptions:1});
 assert.equal(digitalEvidence(d,11).own_mets,0);assert.equal(digitalEvidence(d,11).linked_descriptions,2);assert.equal(digitalEvidence(d,13).own_mets,0);assert.equal(digitalEvidence(d,13).linked_descriptions,1);assert.equal(digitalEvidence(d,14).linked_descriptions,0);
 const leaf=hierarchy(d,m,12,true);assert.equal(leaf.children.length,0);assert.equal(leaf.current.digital_evidence.own_mets,2);assert.deepEqual(leaf.current.digitalUrls,['https://dimes.rockarch.org/objects/AbC123']);assert.deepEqual(details(d,m,13).digitalUrls,['https://dimes.rockarch.org/objects/Other456']);
 assert.throws(()=>hierarchy(d,m,null,'true'),/Invalid discovery/);
 assert.equal(d.selectValue('PRAGMA query_only'),1);
 }finally{d.close();}
});
test('explicit links are limited to original validated DIMES object or collection paths',()=>{
 assert.deepEqual(explicitDigitalUrls(JSON.stringify(['/objects/AbC','/collections/X9','//evil.test','https://evil.test','/objects/a?x=1','/objects/../x','javascript:alert(1)'])),['https://dimes.rockarch.org/objects/AbC','https://dimes.rockarch.org/collections/X9']);
});
