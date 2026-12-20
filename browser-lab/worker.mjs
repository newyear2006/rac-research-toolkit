import {ensureDiscovery,discoveryIds,discoveryStatus} from './online-discovery.mjs';
import {decorate,details,resolveArchive,children,findingAids,hierarchy,makeSelection,readSelection} from './explorer-data.mjs';
import {catalogueStream} from './zip.mjs';
import {timeline} from './timeline.mjs';
import {querySpec,statisticsSpec} from './search.mjs';
import {rows,one} from './sql.mjs';
import {validateManifest,pathFor,markerFor,registry,matchingRecord,hasFullVerification,validateCatalogueDb,downloadRoutes} from './versions.mjs';
import {hashStored} from './hash-pages.mjs';
let sqlite,pool,root,db,manifest,hashFactory,record,lockReady,versions,activeManifest,mirror;
const connections=new Map();
let initialized=false,configIdentity=null;
let stage='worker-loaded';
function step(name){stage=name;postMessage({diagnostic:{stage:name}});}
step(stage);
const now=()=>performance.now();
const progress=(phase,bytes,total)=>postMessage({progress:{phase,bytes,total}});
const check=(condition,message)=>{if(!condition)throw Error(message);};
const pathKey=()=>pathFor(manifest);
const markerKey=()=>markerFor(manifest);
async function readJson(name){try{return JSON.parse(await (await (await root.getFileHandle(name)).getFile()).text());}catch(e){if(e.name==='NotFoundError')return null;throw e;}}
async function writeJson(name,r){const f=await root.getFileHandle(name,{create:true});const w=await f.createWritable();try{await w.write(JSON.stringify(r));await w.close();}catch(e){await w.abort().catch(()=>{});throw e;}}
const readRecord=()=>readJson(markerKey());
const writeRecord=r=>writeJson(markerKey(),r);
async function list(){const files=pool.getFileNames(), result=[];for(const m of versions.values()){const r=await readJson(markerFor(m));result.push({tag:m.tag,schema_version:m.schema_version,bytes:m.database.bytes,sha256:m.database.sha256,installed:matchingRecord(m,r,files),active:activeManifest?.tag===m.tag,unverified:files.includes(pathFor(m))&&!matchingRecord(m,r,files)});}return result;}
async function select(tag){check(versions.has(tag),'Unknown version');manifest=versions.get(tag);record=await readRecord();return {manifest,installed:matchingRecord(manifest,record,pool.getFileNames()),versions:await list()};}
async function environment(){
 const active=await readJson('active-catalogue.json');
 if(active&&versions.get(active.tag)?.database.sha256===active.sha256)manifest=versions.get(active.tag);
 record=await readRecord();
 return {sqlite:sqlite.version.libVersion,fts5:true,crossOriginIsolated:globalThis.crossOriginIsolated,files:pool.getFileNames(),installed:matchingRecord(manifest,record,pool.getFileNames()),selected:manifest.tag,versions:await list(),quota:await navigator.storage.estimate()};
}
async function init(m,history=[],mirrorInfo=null){
  step('validate-manifest');versions=registry(m,history);manifest=m;mirror=mirrorInfo;
  step('web-lock');check(navigator.locks,'Web Locks API unavailable; refusing uncoordinated OPFS access');
  // Hold a single origin-wide lab lock for the worker lifetime. No concurrent SAH pool initialization.
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),8000);
  lockReady=new Promise((resolve,reject)=>{navigator.locks.request('rac-research-toolkit-browser-lab-v1',{signal:abort.signal},async()=>{clearTimeout(timer);resolve();await new Promise(()=>{});}).catch(()=>reject(Error('Another lab tab owns OPFS; close older app windows and reload.')));});try{await lockReady;}finally{clearTimeout(timer);}
  step('opfs-directory');
  const capabilities={secureContext:globalThis.isSecureContext,storage:typeof navigator.storage,getDirectory:typeof navigator.storage?.getDirectory,estimate:typeof navigator.storage?.estimate,locks:typeof navigator.locks,userAgent:navigator.userAgent};
  postMessage({diagnostic:{stage:'opfs-capabilities',...capabilities}});
  check(typeof navigator.storage?.getDirectory==='function','OPFS unavailable in this worker/context (navigator.storage.getDirectory missing)');
  root=await (await navigator.storage.getDirectory()).getDirectoryHandle('rac-browser-lab-v1',{create:true});
  step('import-vendor-modules');const [{default:initSqlite},{createSHA256}]=await Promise.all([import('./vendor/sqlite/dist/index.mjs'),import('./vendor/hash/dist/index.esm.js')]);hashFactory=createSHA256;step('initialize-wasm');sqlite=await initSqlite();
  step('initialize-sah-pool');pool=await sqlite.installOpfsSAHPoolVfs({name:'rac-lab-v1',directory:'/rac-browser-lab-v1/sahpool',preserveOnInitFailure:true});
  step('fts5-smoke');const scratch=new sqlite.oo1.DB(':memory:','c');try{scratch.exec("CREATE VIRTUAL TABLE f USING fts5(t); INSERT INTO f VALUES('Nelson Rockefeller');");check(one(scratch,"SELECT count(*) FROM f WHERE f MATCH 'Nelson'")===1,'FTS5 failed');}finally{scratch.close();}
  step('read-verification-marker');return environment();
}
async function digest(blob,expected,phase){const h=await hashFactory(),reader=blob.stream().getReader();let size=0,last=0;try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.length;check(size<=expected.bytes,'File too large');h.update(value);if(size-last>=8*1024*1024||size===expected.bytes){progress(phase,size,expected.bytes);last=size;}}const sha=h.digest();check(size===expected.bytes&&sha===expected.sha256,'SHA-256 or size mismatch: '+phase);return sha;}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}}
function validateDb(candidate,full,record=null){return validateCatalogueDb(candidate,manifest,sqlite.capi.sqlite3_db_readonly(candidate.pointer,'main'),full,record);}
function openReadOnly(path){check(pool.getFileNames().includes(path),'Verified OPFS file missing');return new sqlite.oo1.DB({filename:path,flags:'r',vfs:pool.vfsName});}
async function activate(candidate){await writeJson('active-catalogue.json',{tag:manifest.tag,sha256:manifest.database.sha256});connections.set(manifest.tag,candidate);db=candidate;activeManifest=manifest;}
async function reopen(){
 step('reopen');const t=now();record=await readRecord();check(matchingRecord(manifest,record,pool.getFileNames()),'No matching verified installation');
 const cached=connections.get(manifest.tag),same=!!cached,candidate=cached??openReadOnly(record.path);
 try{
  const full=!hasFullVerification(manifest,record);
  if(full){step('verify-stored-hash');await hashStored(candidate,hashFactory,manifest.database,(n,total)=>progress('OPFS SHA-256',n,total));step('validate-imported-database');}
  const result=validateDb(candidate,full,record);
  if(full){record={...record,...result,verifiedAt:new Date().toISOString()};await writeRecord(record);}
  if(!same||activeManifest?.tag!==manifest.tag)await activate(candidate);else db=candidate;
  return {...result,connectionReused:same,reopenMs:Math.round(now()-t),record,tag:manifest.tag,downloadedBytes:0,hashRecomputed:full};
 }catch(e){candidate.close();connections.delete(manifest.tag);if(db===candidate){db=null;activeManifest=null;}throw e;}
}
async function verifyStored(){
 step('verify-stored-hash');const r=await readRecord();check(matchingRecord(manifest,r,pool.getFileNames()),'No matching verified installation');
 const cached=connections.get(manifest.tag),same=!!cached,candidate=cached??openReadOnly(pathKey());let validating=false;
 try{
  const sha256=await hashStored(candidate,hashFactory,manifest.database,(n,total)=>progress('OPFS SHA-256',n,total));
  validating=true;step('validate-imported-database');const validation=validateDb(candidate,true);validating=false;await writeRecord({...r,...validation,verifiedAt:new Date().toISOString()});
  return {...validation,tag:manifest.tag,sha256,bytes:manifest.database.bytes,hashRecomputed:true};
 }catch(e){
  if(!validating&&!/Stored database (SHA-256|size) mismatch/.test(String(e.message)))throw e;
  const invalidatedActive=activeManifest?.tag===manifest.tag;
  if(same){candidate.close();connections.delete(manifest.tag);}
  if(invalidatedActive){db=null;activeManifest=null;}
  await writeRecord({...r,invalid:true,invalidAt:new Date().toISOString()});return {hashRecomputed:false,error:String(e.message),invalidatedActive,invalidatedTag:manifest.tag,versions:await list()};
 }finally{if(!same)candidate.close();}
}
async function install(file,downloadedBytes=0){
  step('check-existing-installation');check(pool,'Initialize first');if(await readRecord())return {...await reopen(),reused:true};
  const path=pathKey();check(!pool.getFileNames().includes(path),'Unverified prior import exists. No overwrite; use a different browser profile or contact maintainer.');
  const t=now(), isZip=file.size===manifest.assets['catalogue.sqlite.zip'].bytes;
  let zipMs=0,stream;
  step('verify-input');if(isZip){await digest(file,manifest.assets['catalogue.sqlite.zip'],'ZIP SHA-256');zipMs=Math.round(now()-t);stream=await catalogueStream(file,manifest.database.bytes);}else{check(file.size===manifest.database.bytes,'Unexpected file size');stream=file.stream();}
  const {usage,quota}=await navigator.storage.estimate();if(Number.isFinite(quota)&&Number.isFinite(usage))check(quota-usage>=manifest.database.bytes,'Estimated OPFS space insufficient');
  await pool.reserveMinimumCapacity(pool.getFileCount()+6);
  const h=await hashFactory(), reader=stream.getReader();let size=0, last=0, candidate;
  const start=now();
  try{
    step('import-sah-pool');const written=await pool.importDb(path,async()=>{
      let {done,value}=await reader.read();if(done)return undefined;
      // SAH validates the initial SQLite header; coalesce if the first chunk is tiny.
      if(size===0&&value.length<100){const parts=[value];let n=value.length;while(n<100){const r=await reader.read();check(!r.done,'Truncated SQLite header');parts.push(r.value);n+=r.value.length;}value=new Uint8Array(n);let p=0;for(const part of parts){value.set(part,p);p+=part.length;}}
      size+=value.length;check(size<=manifest.database.bytes,'Uncompressed file exceeds manifest');h.update(value);
      if(size-last>=8*1024*1024||size===manifest.database.bytes){progress('SQLite import',size,manifest.database.bytes);last=size;}return value;
    });
    const sha256=h.digest();check(written===size&&size===manifest.database.bytes&&sha256===manifest.database.sha256,'Database SHA-256 or size mismatch');
    step('validate-imported-database');const importMs=Math.round(now()-start);candidate=openReadOnly(path);const validation=validateDb(candidate,true);
    const r={path,tag:manifest.tag,sha256,bytes:size,sourceCommit:manifest.source_commit,installedAt:new Date().toISOString(),zipMs,importMs,downloadedBytes,...validation};
    const quotaAfter=await navigator.storage.estimate();step('write-verification-marker');await writeRecord(r);record=r;try{await activate(candidate);}catch(e){await root.removeEntry(markerKey()).catch(()=>{});throw e;}candidate=null;return {...r,totalMs:Math.round(now()-t),reused:false,quota:quotaAfter};
  }catch(e){if(candidate)candidate.close();if(pool.getFileNames().includes(path))pool.unlink(path);throw e;}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}
}
async function download(url){
  check(pool,'Initialize first');if(await readRecord())return {...await reopen(),reused:true};
  const route=downloadRoutes(manifest,new URL('./',self.location.href),url,mirror).find(r=>r.url===url);check(route,'Unexpected download URL');
  const expected=manifest.assets['catalogue.sqlite.zip'], q=await navigator.storage.estimate();if(Number.isFinite(q.quota)&&Number.isFinite(q.usage))check(q.quota-q.usage>=expected.bytes+manifest.database.bytes,'Estimated space insufficient for ZIP and SQLite');
  const name='download-'+crypto.randomUUID()+'.zip',file=await root.getFileHandle(name,{create:true});let writer,reader,bytes=0;const start=now();
  try{const res=await fetch(url,{headers:route.kind==='api'?{Accept:'application/octet-stream'}:{},credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(600000)});check(res.ok&&res.body&&!res.headers.get('content-type')?.includes('json'),'Download not a ZIP response: '+res.status);reader=res.body.getReader();writer=await file.createWritable();for(;;){const {done,value}=await reader.read();if(done)break;bytes+=value.length;check(bytes<=expected.bytes,'Download exceeds expected size');await writer.write(value);progress('Download',bytes,expected.bytes);}check(bytes===expected.bytes,'Incomplete download');await writer.close();writer=null;const downloadMs=Math.round(now()-start);return {...await install(await file.getFile(),bytes),downloadMs,transport:route.kind};}
  finally{if(reader)await reader.cancel().catch(()=>{});if(writer)await writer.abort().catch(()=>{});await root.removeEntry(name).catch(()=>{});}
}
async function autoDownload(assetURL){
 if(await readRecord())return {...await reopen(),reused:true};
 const failures=[];for(const route of downloadRoutes(manifest,new URL('./',self.location.href),assetURL,mirror)){
  step('download-'+route.kind);try{return {...await download(route.url),attemptFailures:failures};}catch(e){failures.push({kind:route.kind,error:String(e.message||e)});postMessage({diagnostic:{stage:'download-fallback',...failures.at(-1)}});}
 }throw Error('Kein Downloadweg erfolgreich. Lokale ZIP/SQLite-Datei auswählen. '+JSON.stringify(failures));
}
const snapshotIds=q=>q.digital_mode?discoveryIds(db,q.digital_mode):null;
function timelineQuery(q){step('timeline');check(db,'Open verified catalogue first');return timeline(db,activeManifest.schema_version,q,snapshotIds(q));}
function search(q){step('search');check(db,'Open verified catalogue first');const t=now(),s=querySpec(q,activeManifest.schema_version,snapshotIds(q)),result=q.count_only?[]:rows(db,s.sql,s.bind),total=(q.date||q.date_from||q.date_to||q.digital_only||q.digital_mode||q.count_only||(q.search_scope&&q.search_scope!=='legacy'))?rows(db,s.countSql,s.countBind)[0].total:null;return {query:q,total,returned:result.length,ms:Math.round(now()-t),results:result.map(r=>decorate(db,r,activeManifest))};}
function explore(op,...args){step('explorer-'+op);check(db&&activeManifest,'Open verified catalogue first');const fn={details,resolveArchive,children,findingAids,hierarchy}[op];check(fn,'Unknown explorer operation');return fn(db,activeManifest,...args);}
async function selection(op,input,label){step('selection-'+op);check(db&&activeManifest,'Open verified catalogue first');const result=op==='export'?makeSelection(db,activeManifest,input,label):op==='import'?readSelection(db,activeManifest,input):null;check(result,'Unknown selection operation');await hashStored(db,hashFactory,activeManifest.database,(n,total)=>progress('OPFS SHA-256',n,total));return result;}
function searchStatistics(q){step('search-statistics');check(db,'Open verified catalogue first');const t=now(),s=statisticsSpec(q,activeManifest.schema_version,snapshotIds(q));return {rows:rows(db,s.sql,s.bind),ms:Math.round(now()-t)};}
// Request context is supplied by the calling tab, never inherited from the previous request.
async function attachActive(tag){
 if(!tag)return;
 check(versions.has(tag),'Unknown active catalogue');
 const selected=manifest;manifest=versions.get(tag);
 try{
  let candidate=connections.get(tag);
  if(!candidate){
   const r=await readRecord();check(matchingRecord(manifest,r,pool.getFileNames()),'Catalogue no longer verified; reopen or reinstall');
   candidate=openReadOnly(r.path);
   try{const full=!hasFullVerification(manifest,r);if(full)await hashStored(candidate,hashFactory,manifest.database,(n,total)=>progress('OPFS SHA-256',n,total));const result=validateDb(candidate,full,r);if(full)await writeRecord({...r,...result,verifiedAt:new Date().toISOString()});connections.set(tag,candidate);}catch(e){candidate.close();throw e;}
  }
  db=candidate;activeManifest=manifest;
 }finally{manifest=selected;}
}
let chain=Promise.resolve();onmessage=({data:{id,op,args=[],context}})=>{chain=chain.then(async()=>{try{
 const fn={init,install,reopen,download,autoDownload,search,list,select,verifyStored,explore,selection,timelineQuery,searchStatistics,discoveryStatus:()=>discoveryStatus(db)}[op];check(fn,'Unknown operation');
 check(context&&Array.isArray(context.config),'Missing catalogue service context');
 const identity=JSON.stringify(context.config);let initialEnv;
 if(!initialized){initialEnv=await init(...context.config);initialized=true;configIdentity=identity;}
 check(identity===configIdentity,'Catalogue registry differs between app windows; close older windows and reload');
 db=null;activeManifest=null;manifest=versions.get(context.selected??context.config[0].tag);check(manifest,'Unknown selected catalogue');
 let result;
 if(op==='init'){result=initialEnv??await environment();}
 else{
  // Only operations which actually access the active database need to attach it.
  if(['search','explore','selection','timelineQuery','searchStatistics','discoveryStatus'].includes(op)){await attachActive(context.active);if(db)await ensureDiscovery(db,activeManifest);}
  else if(context.active&&connections.has(context.active)){db=connections.get(context.active);activeManifest=versions.get(context.active);}
  else if(context.active)activeManifest=versions.get(context.active); // list/select retain tab identity after failover
  result=await fn(...args);
 }
 postMessage({id,ok:true,result});
 }catch(e){postMessage({id,ok:false,error:`${stage}: ${String(e.message||e)}`,stack:String(e.stack||''),initializationFailed:!initialized});if(!initialized)self.close();}});};
