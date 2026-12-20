import {discoveryOwn,discoveryRollup,discoveryIds,MODES} from './online-discovery.mjs';
import {rows,one} from './sql.mjs';
const requireThat=(ok,message)=>{if(!ok)throw Error(message);};
const validId=id=>{requireThat(Number.isSafeInteger(id)&&id>0,'Invalid node ID');return id;};
const source=(m,aid)=>`https://github.com/RockefellerArchiveCenter/data/blob/${m.source_commit}/ead/${aid}`;
// One read-only roll-up per immutable open DB. Each linked description contributes
// once to every ancestor, even when it has both METS and explicit DIMES evidence.
const digitalCache=new WeakMap();
const emptyDigital=Object.freeze({own_mets:0,own_dimes:0,linked_descriptions:0,mets_objects:0,dimes_descriptions:0});
function digitalIndex(db){
 if(digitalCache.has(db))return digitalCache.get(db);
 const started=performance.now();
 const result=rows(db,`WITH RECURSIVE evidence(id,mets,dimes) AS (
  SELECT node_id,count(*),0 FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL GROUP BY node_id
  UNION ALL SELECT id,0,json_array_length(dimes_links) FROM nodes WHERE dimes_links<>'[]' AND json_array_length(dimes_links)>0
 ), direct AS MATERIALIZED (SELECT id,sum(mets) AS mets,sum(dimes) AS dimes FROM evidence GROUP BY id),
 lineage(source,id) AS (SELECT id,id FROM direct UNION SELECT l.source,n.parent_id FROM lineage l JOIN nodes n ON n.id=l.id WHERE n.parent_id IS NOT NULL)
 SELECT l.id, max(CASE WHEN l.id=l.source THEN d.mets ELSE 0 END) AS own_mets,
 max(CASE WHEN l.id=l.source THEN d.dimes ELSE 0 END) AS own_dimes,
 count(*) AS linked_descriptions,sum(d.mets) AS mets_objects,sum(d.dimes>0) AS dimes_descriptions
 FROM lineage l JOIN direct d ON d.id=l.source GROUP BY l.id`);
 const index=new Map(result.map(({id,...counts})=>[id,counts]));index.buildMs=Math.round(performance.now()-started);digitalCache.set(db,index);return index;
}
export function digitalEvidence(db,id){return digitalIndex(db).get(id)??emptyDigital;}
export function explicitDigitalUrls(value){return JSON.parse(value||'[]').filter(p=>typeof p==='string'&&/^\/(objects|collections)\/[A-Za-z0-9]+$/.test(p)).map(p=>'https://dimes.rockarch.org'+p);}
export const decorate=(db,r,m)=>({...r,digital_evidence:digitalEvidence(db,r.id),source_url:source(m,r.aid),online_status:'not_verified',discovery:discoveryOwn(db,r.id)});
const columns='n.id,n.aid,n.kind,n.parent_id,n.title,n.level,n.date_text,n.signature,n.component_id,n.aspace_uri,f.blob';
const join='FROM nodes n JOIN findings f ON f.aid=n.aid';
export function node(db,m,id){const r=rows(db,`SELECT n.*,f.blob,f.xml_status,f.header_status ${join} WHERE n.id=?`,[validId(id)])[0];requireThat(r,'Node not found');return decorate(db,r,m);}
function exactDigital(db,m,id){return rows(db,`SELECT path,blob,digital_id,title,status,aid,component_id FROM digital_objects WHERE node_id=? AND status='exact' ORDER BY path`,[id]).map(d=>({...d,source_url:`https://github.com/RockefellerArchiveCenter/data/blob/${m.source_commit}/${d.path}`}));}
export function details(db,m,id){const r=node(db,m,id),ancestors=[],seen=new Set([id]);let parent=r.parent_id;
 while(parent!==null){requireThat(!seen.has(parent)&&seen.size<1000,'Invalid hierarchy');seen.add(parent);const p=node(db,m,parent);ancestors.unshift(p);parent=p.parent_id;}
 const digital=exactDigital(db,m,id);
 const archivalDates=String(m.schema_version)==='2'?rows(db,'SELECT * FROM archival_date_fields WHERE node_id=? ORDER BY ordinal',[id]).map(d=>{const original=JSON.parse(r.raw_fields).dates[d.ordinal];return {...d,original_text:original.value,original_attributes:original.attributes};}):null;
 return {node:r,ancestors,digital,digitalUrls:explicitDigitalUrls(r.dimes_links),archivalDates,containers:rows(db,'SELECT type,value,source_id FROM containers WHERE node_id=? ORDER BY type,value',[id]),childCount:one(db,'SELECT count(*) FROM nodes WHERE parent_id=?',[id])};}
// A numeric ID is valid only in the caller's pinned catalogue. Stable identities are resolved without title guesses.
export function resolveArchive(db,m,target){
 const clauses=[],args=[];for(const [key,column] of [['node','id'],['aid','aid'],['component','component_id'],['uri','aspace_uri']])if(target[key]){clauses.push(column+'=?');args.push(key==='node'?validId(Number(target[key])):target[key]);}
 if(!target.node&&!target.component&&!target.uri&&target.aid)clauses.push("kind='resource'");
 requireThat(clauses.length,'Missing archive identity');const found=rows(db,'SELECT id FROM nodes WHERE '+clauses.join(' AND ')+' LIMIT 2',args);requireThat(found.length===1,'Archive identity missing or ambiguous');const d=details(db,m,found[0].id);return [...d.ancestors,d.node].map(({id,aid,title,component_id,aspace_uri})=>({id,aid,title,component_id,aspace_uri}));
}
export function children(db,m,id,after=0,limit=100){node(db,m,id);requireThat(Number.isSafeInteger(after)&&after>=0&&Number.isSafeInteger(limit)&&limit>=1&&limit<=1000,'Invalid child page');const result=rows(db,`SELECT ${columns} ${join} WHERE n.parent_id=? AND n.id>? ORDER BY n.id LIMIT ?`,[id,after,limit+1]);return {results:result.slice(0,limit).map(r=>decorate(db,r,m)),more:result.length>limit,after:result.slice(0,limit).at(-1)?.id??after};}
export function findingAids(db,m,filter='',limit=100){requireThat(typeof filter==='string'&&filter.length<=200&&Number.isSafeInteger(limit)&&limit>=1&&limit<=1000,'Invalid finding aid filter');return rows(db,`SELECT ${columns} ${join} WHERE n.kind='resource' AND (instr(lower(n.aid),lower(?))>0 OR instr(lower(n.title),lower(?))>0) ORDER BY n.aid,n.id LIMIT ?`,[filter,filter,limit]).map(r=>decorate(db,r,m));}
// The synthetic archive root contains the resource nodes, not a new catalogue identity.
// A resource owns all nodes with its aid in the published schema. Below it, follow parent_id.
export function hierarchy(db,m,id=null,digitalOnly=false){
 requireThat(typeof digitalOnly==='boolean'||MODES.includes(digitalOnly),'Invalid discovery mode');
 const snapshotMode=typeof digitalOnly==='string'?digitalOnly:null;if(snapshotMode)discoveryIds(db,snapshotMode);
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
 const all=result.map(r=>({...r,digital_evidence:digitalEvidence(db,r.id),discovery_counts:discoveryRollup(db,r.id)}));
 const visible=snapshotMode?all.filter(r=>r.discovery_counts[snapshotMode]>0):digitalOnly?all.filter(r=>r.digital_evidence.linked_descriptions>0):all;
 const sum=(key)=>visible.reduce((n,r)=>n+r.digital_evidence[key],0);
 return {current:current&&{id:current.id,aid:current.aid,title:current.title,level:current.level,digital_evidence:current.digital_evidence,discovery:current.discovery,discovery_counts:discoveryRollup(db,current.id),digitalUrls:explicitDigitalUrls(current.dimes_links),digital:exactDigital(db,m,current.id)},children:visible,total:visible.reduce((n,r)=>n+r.value,0),allChildren:all.length,indexBuildMs:digitalIndex(db).buildMs,linkedDescriptions:sum('linked_descriptions'),discoveryMatches:snapshotMode?visible.reduce((n,r)=>n+r.discovery_counts[snapshotMode],0):null,metsObjects:sum('mets_objects')};
}
const identity=['id','aid','kind','component_id','aspace_uri','blob','source_url'];
const entry=(r)=>Object.fromEntries([...identity,'title','date_text','signature'].map(k=>[k,r[k]]));
function validateEntries(db,m,entries){requireThat(Array.isArray(entries)&&entries.length>0&&entries.length<=10000,'Selection must contain 1–10000 nodes');const seen=new Set();return entries.map(e=>{requireThat(e&&typeof e==='object','Invalid entry');const r=node(db,m,e.id);requireThat(!seen.has(r.id),'Duplicate entry');seen.add(r.id);for(const k of identity)requireThat(Object.hasOwn(e,k)&&e[k]===r[k],`Catalogue identity mismatch (${k})`);return r;});}
export function makeSelection(db,m,ids,label=''){requireThat(Array.isArray(ids)&&ids.length>0&&ids.length<=10000,'Selection must contain 1–10000 nodes');requireThat(typeof label==='string'&&label.length<=200,'Invalid label');const unique=[...new Set(ids)];return {format:'rac-research-selection',version:1,schema:m.schema_version,source_commit:m.source_commit,database_sha256:m.database.sha256,created_utc:new Date().toISOString(),label,entries:unique.map(id=>entry(node(db,m,id)))};}
export function readSelection(db,m,doc){requireThat(doc?.format==='rac-research-selection'&&doc.version===1&&doc.schema===m.schema_version&&doc.source_commit===m.source_commit&&doc.database_sha256===m.database.sha256,'Selection snapshot mismatch: open the original catalogue version');return validateEntries(db,m,doc.entries);}
