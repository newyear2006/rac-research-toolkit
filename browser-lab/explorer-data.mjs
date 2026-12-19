import {rows,one} from './sql.mjs';
const requireThat=(ok,message)=>{if(!ok)throw Error(message);};
const validId=id=>{requireThat(Number.isSafeInteger(id)&&id>0,'Invalid node ID');return id;};
const source=(m,aid)=>`https://github.com/RockefellerArchiveCenter/data/blob/${m.source_commit}/ead/${aid}`;
const decorate=(r,m)=>({...r,source_url:source(m,r.aid),online_status:'not_verified'});
const columns='n.id,n.aid,n.kind,n.parent_id,n.title,n.level,n.date_text,n.signature,n.component_id,n.aspace_uri,f.blob';
const join='FROM nodes n JOIN findings f ON f.aid=n.aid';
export function node(db,m,id){const r=rows(db,`SELECT n.*,f.blob,f.xml_status,f.header_status ${join} WHERE n.id=?`,[validId(id)])[0];requireThat(r,'Node not found');return decorate(r,m);}
export function details(db,m,id){const r=node(db,m,id),ancestors=[],seen=new Set([id]);let parent=r.parent_id;
 while(parent!==null){requireThat(!seen.has(parent)&&seen.size<1000,'Invalid hierarchy');seen.add(parent);const p=node(db,m,parent);ancestors.unshift(p);parent=p.parent_id;}
 const digital=rows(db,'SELECT path,blob,digital_id,title,status,aid,component_id FROM digital_objects WHERE node_id=? ORDER BY path',[id]).map(d=>({...d,source_url:`https://github.com/RockefellerArchiveCenter/data/blob/${m.source_commit}/${d.path}`}));
 const archivalDates=String(m.schema_version)==='2'?rows(db,'SELECT * FROM archival_date_fields WHERE node_id=? ORDER BY ordinal',[id]).map(d=>{const original=JSON.parse(r.raw_fields).dates[d.ordinal];return {...d,original_text:original.value,original_attributes:original.attributes};}):null;
 return {node:r,ancestors,digital,archivalDates,containers:rows(db,'SELECT type,value,source_id FROM containers WHERE node_id=? ORDER BY type,value',[id]),childCount:one(db,'SELECT count(*) FROM nodes WHERE parent_id=?',[id])};}
export function children(db,m,id,after=0,limit=100){node(db,m,id);requireThat(Number.isSafeInteger(after)&&after>=0&&Number.isSafeInteger(limit)&&limit>=1&&limit<=1000,'Invalid child page');const result=rows(db,`SELECT ${columns} ${join} WHERE n.parent_id=? AND n.id>? ORDER BY n.id LIMIT ?`,[id,after,limit+1]);return {results:result.slice(0,limit).map(r=>decorate(r,m)),more:result.length>limit,after:result.slice(0,limit).at(-1)?.id??after};}
export function findingAids(db,m,filter='',limit=100){requireThat(typeof filter==='string'&&filter.length<=200&&Number.isSafeInteger(limit)&&limit>=1&&limit<=1000,'Invalid finding aid filter');return rows(db,`SELECT ${columns} ${join} WHERE n.kind='resource' AND (instr(lower(n.aid),lower(?))>0 OR instr(lower(n.title),lower(?))>0) ORDER BY n.aid,n.id LIMIT ?`,[filter,filter,limit]).map(r=>decorate(r,m));}
// The synthetic archive root contains the resource nodes, not a new catalogue identity.
// A resource owns all nodes with its aid in the published schema. Below it, follow parent_id.
export function hierarchy(db,m,id=null){
 const current=id===null?null:node(db,m,id);
 const result=id===null?rows(db,`SELECT n.id,n.aid,n.title,n.level,
   (SELECT count(*) FROM nodes d WHERE d.aid=n.aid) AS value,
   EXISTS(SELECT 1 FROM nodes c WHERE c.parent_id=n.id) AS expandable
   FROM nodes n WHERE n.parent_id IS NULL ORDER BY value DESC,n.id`):rows(db,`WITH RECURSIVE subtree(branch,id) AS (
   SELECT id,id FROM nodes WHERE parent_id=?
   UNION ALL SELECT s.branch,n.id FROM subtree s JOIN nodes n ON n.parent_id=s.id
 ), totals AS (SELECT branch,count(*) AS value FROM subtree GROUP BY branch)
 SELECT n.id,n.aid,n.title,n.level,t.value,
   EXISTS(SELECT 1 FROM nodes c WHERE c.parent_id=n.id) AS expandable
 FROM totals t JOIN nodes n ON n.id=t.branch ORDER BY t.value DESC,n.id`,[id]);
 return {current:current&&{id:current.id,aid:current.aid,title:current.title,level:current.level},children:result,total:result.reduce((sum,r)=>sum+r.value,0)};
}
const identity=['id','aid','kind','component_id','aspace_uri','blob','source_url'];
const entry=(r)=>Object.fromEntries([...identity,'title','date_text','signature'].map(k=>[k,r[k]]));
function validateEntries(db,m,entries){requireThat(Array.isArray(entries)&&entries.length>0&&entries.length<=10000,'Selection must contain 1–10000 nodes');const seen=new Set();return entries.map(e=>{requireThat(e&&typeof e==='object','Invalid entry');const r=node(db,m,e.id);requireThat(!seen.has(r.id),'Duplicate entry');seen.add(r.id);for(const k of identity)requireThat(Object.hasOwn(e,k)&&e[k]===r[k],`Catalogue identity mismatch (${k})`);return r;});}
export function makeSelection(db,m,ids,label=''){requireThat(Array.isArray(ids)&&ids.length>0&&ids.length<=10000,'Selection must contain 1–10000 nodes');requireThat(typeof label==='string'&&label.length<=200,'Invalid label');const unique=[...new Set(ids)];return {format:'rac-research-selection',version:1,schema:m.schema_version,source_commit:m.source_commit,database_sha256:m.database.sha256,created_utc:new Date().toISOString(),label,entries:unique.map(id=>entry(node(db,m,id)))};}
export function readSelection(db,m,doc){requireThat(doc?.format==='rac-research-selection'&&doc.version===1&&doc.schema===m.schema_version&&doc.source_commit===m.source_commit&&doc.database_sha256===m.database.sha256,'Selection snapshot mismatch: open the original catalogue version');return validateEntries(db,m,doc.entries);}
