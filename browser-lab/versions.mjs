import {rows,one} from './sql.mjs';
// The deployment is the trust root: append reviewed manifests, never replace a tag.
export function validateManifest(m){
 const entry=x=>x&&Number.isSafeInteger(x.bytes)&&x.bytes>0&&/^[a-f0-9]{64}$/.test(x.sha256);
 if(!m||!/^catalogue-[a-zA-Z0-9-]+$/.test(m.tag)||!['1','2'].includes(m.schema_version)||!entry(m.database)||!entry(m.assets?.['catalogue.sqlite.zip'])||!/^[a-f0-9]{40}$/.test(m.source_commit)||!Number.isSafeInteger(m.node_rows)||m.node_rows<1||typeof m.status!=='string')throw Error('Invalid pinned manifest');
 return m;
}
export const pathFor=m=>`/catalogue-${m.tag}-${m.database.sha256}.sqlite`;
export const markerFor=m=>`verified-${m.tag}-${m.database.sha256}.json`;
export function registry(defaultManifest,history=[]){
 const map=new Map();for(const m of [defaultManifest,...history]){validateManifest(m);if(map.has(m.tag))throw Error('Duplicate catalogue tag');map.set(m.tag,m);}return map;
}
export function matchingRecord(m,r,files){return !!r&&!r.invalid&&r.path===pathFor(m)&&r.tag===m.tag&&r.sha256===m.database.sha256&&r.bytes===m.database.bytes&&r.sourceCommit===m.source_commit&&files.includes(r.path);}
export const mirrorPath=m=>`catalogues/${m.tag}/catalogue.sqlite.zip`;
export function downloadRoutes(m,base,assetURL,mirror){
 const routes=[{kind:'release',url:`https://github.com/newyear2006/rac-research-data/releases/download/${m.tag}/catalogue.sqlite.zip`}];
 if(/^https:\/\/api\.github\.com\/repos\/newyear2006\/rac-research-data\/releases\/assets\/\d+$/.test(assetURL||''))routes.push({kind:'api',url:assetURL});
 if(mirror?.tag===m.tag&&mirror.sha256===m.assets['catalogue.sqlite.zip'].sha256&&mirror.bytes===m.assets['catalogue.sqlite.zip'].bytes)routes.push({kind:'pages',url:new URL(mirrorPath(m),base).href});
 return routes;
}

// Older installations already wrote these fields after a complete import check.
// A matching identity alone does not establish that the full check succeeded.
export function hasFullVerification(m,r){
 return !!r&&r.integrity==='ok'&&r.foreignKeys==='ok'&&r.nativeReadOnly===1&&r.readOnly===true&&r.fts5===true&&r.count===m.node_rows&&r.meta?.schema===m.schema_version&&r.meta?.source_commit===m.source_commit&&r.meta?.status===m.status;
}
export function validateCatalogueDb(candidate,manifest,nativeReadOnly,full,verifiedRecord=null){
  const check=(condition,message)=>{if(!condition)throw Error(message);};
  const t=performance.now();candidate.exec('PRAGMA query_only=ON');const meta=Object.fromEntries(rows(candidate,'SELECT key,value FROM meta').map(r=>[r.key,r.value]));
  check(meta.schema===manifest.schema_version&&meta.source_commit===manifest.source_commit&&meta.status===manifest.status,'Catalogue identity mismatch');
  const pageSize=one(candidate,'PRAGMA page_size'),pageCount=one(candidate,'PRAGMA page_count');
  check(Number.isSafeInteger(pageSize)&&Number.isSafeInteger(pageCount)&&pageSize*pageCount===manifest.database.bytes,'Stored database size mismatch');
  if(!full)check(hasFullVerification(manifest,verifiedRecord),'Full verification evidence missing');
  const count=full?one(candidate,'SELECT count(*) FROM nodes'):verifiedRecord.count;check(count===manifest.node_rows,'Node count mismatch');
  let integrity=null,foreignKeys=null;
  if(full){integrity=one(candidate,'PRAGMA integrity_check');check(integrity==='ok','SQLite integrity check failed');check(rows(candidate,'PRAGMA foreign_key_check').length===0,'Foreign key check failed');foreignKeys='ok';}
  else check(rows(candidate,'SELECT id FROM nodes LIMIT 1').length===1,'Catalogue nodes probe failed');
  const fts=rows(candidate,"SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ? LIMIT 1",['Nelson']);check(fts.length>0,'FTS5 catalogue probe found no match');
  if(meta.schema==='2'){
    rows(candidate,'SELECT node_id,ordinal,lower_bound,upper_bound,start_precision,end_precision,certainty,date_type,classification FROM archival_date_fields LIMIT 0');
    rows(candidate,'SELECT t.id,d.title,d.status,d.node_id FROM catalogue_mets_titles t JOIN digital_objects d ON d.path=t.path LIMIT 0');
    for(const table of ['catalogue_extra_fts','catalogue_mets_fts'])rows(candidate,`SELECT rowid FROM ${table} WHERE ${table} MATCH ? LIMIT 1`,['zzracnonexistenttokenzz']);
  }
  check(one(candidate,'PRAGMA query_only')===1,'query_only not enabled');
  check(nativeReadOnly===1,'SQLite did not open read-only');
  return {count,integrity,nativeReadOnly,foreignKeys,fts5:true,meta,validationMs:Math.round(performance.now()-t),readOnly:true,validationMode:full?'full':'fast',countSource:full?'query':'verified-marker'};
}
