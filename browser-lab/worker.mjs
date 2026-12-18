import {catalogueStream} from './zip.mjs';
import {querySpec} from './search.mjs';
import {rows,one} from './sql.mjs';
let sqlite,pool,root,db,manifest,hashFactory,record,lockReady;
let stage='worker-loaded';
function step(name){stage=name;postMessage({diagnostic:{stage:name}});}
step(stage);
const now=()=>performance.now();
const progress=(phase,bytes,total)=>postMessage({progress:{phase,bytes,total}});
const check=(condition,message)=>{if(!condition)throw Error(message);};
const pathKey=()=>`/catalogue-${manifest.tag}-${manifest.database.sha256}.sqlite`;
const markerKey=()=>`verified-${manifest.tag}-${manifest.database.sha256}.json`;
async function readRecord(){try{return JSON.parse(await (await (await root.getFileHandle(markerKey())).getFile()).text());}catch(e){if(e.name==='NotFoundError')return null;throw e;}}
async function writeRecord(r){const f=await root.getFileHandle(markerKey(),{create:true});const w=await f.createWritable();try{await w.write(JSON.stringify(r));await w.close();}catch(e){await w.abort().catch(()=>{});throw e;}}
function validateManifest(m){check(/^catalogue-[\w-]+$/.test(m.tag)&&m.schema_version==='1'&&/^[a-f0-9]{64}$/.test(m.database.sha256)&&Number.isSafeInteger(m.database.bytes)&&m.database.bytes>0&&/^[a-f0-9]{40}$/.test(m.source_commit),'Invalid pinned manifest');}
async function init(m){
  step('validate-manifest');validateManifest(m);manifest=m;
  step('web-lock');check(navigator.locks,'Web Locks API unavailable; refusing uncoordinated OPFS access');
  // Hold a single origin-wide lab lock for the worker lifetime. No concurrent SAH pool initialization.
  lockReady=new Promise((resolve,reject)=>{navigator.locks.request('rac-research-toolkit-browser-lab-v1',{ifAvailable:true},async lock=>{if(!lock){reject(Error('Another lab tab is open; close it first'));return;}resolve();await new Promise(()=>{});}).catch(reject);});await lockReady;
  step('opfs-directory');
  const capabilities={secureContext:globalThis.isSecureContext,storage:typeof navigator.storage,getDirectory:typeof navigator.storage?.getDirectory,estimate:typeof navigator.storage?.estimate,locks:typeof navigator.locks,userAgent:navigator.userAgent};
  postMessage({diagnostic:{stage:'opfs-capabilities',...capabilities}});
  check(typeof navigator.storage?.getDirectory==='function','OPFS unavailable in this worker/context (navigator.storage.getDirectory missing)');
  root=await (await navigator.storage.getDirectory()).getDirectoryHandle('rac-browser-lab-v1',{create:true});
  step('import-vendor-modules');const [{default:initSqlite},{createSHA256}]=await Promise.all([import('./vendor/sqlite/dist/index.mjs'),import('./vendor/hash/dist/index.esm.js')]);hashFactory=createSHA256;step('initialize-wasm');sqlite=await initSqlite();
  step('initialize-sah-pool');pool=await sqlite.installOpfsSAHPoolVfs({name:'rac-lab-v1',directory:'/rac-browser-lab-v1/sahpool',preserveOnInitFailure:true});
  step('fts5-smoke');const scratch=new sqlite.oo1.DB(':memory:','c');try{scratch.exec("CREATE VIRTUAL TABLE f USING fts5(t); INSERT INTO f VALUES('Nelson Rockefeller');");check(one(scratch,"SELECT count(*) FROM f WHERE f MATCH 'Nelson'")===1,'FTS5 failed');}finally{scratch.close();}
  step('read-verification-marker');record=await readRecord();
  step('storage-estimate');return {sqlite:sqlite.version.libVersion,fts5:true,crossOriginIsolated:globalThis.crossOriginIsolated,files:pool.getFileNames(),installed:!!record,quota:await navigator.storage.estimate()};
}
async function digest(blob,expected,phase){const h=await hashFactory(),reader=blob.stream().getReader();let size=0,last=0;try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.length;check(size<=expected.bytes,'File too large');h.update(value);if(size-last>=8*1024*1024||size===expected.bytes){progress(phase,size,expected.bytes);last=size;}}const sha=h.digest();check(size===expected.bytes&&sha===expected.sha256,'SHA-256 or size mismatch: '+phase);return sha;}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}}
function validateDb(candidate,full){
  const t=now();candidate.exec('PRAGMA query_only=ON');const meta=Object.fromEntries(rows(candidate,'SELECT key,value FROM meta').map(r=>[r.key,r.value]));
  check(meta.schema===manifest.schema_version&&meta.source_commit===manifest.source_commit&&meta.status===manifest.status,'Catalogue identity mismatch');
  const count=one(candidate,'SELECT count(*) FROM nodes');check(count===manifest.node_rows,'Node count mismatch');
  const integrity=one(candidate,full?'PRAGMA integrity_check':'PRAGMA quick_check');check(integrity==='ok','SQLite integrity check failed');
  check(rows(candidate,'PRAGMA foreign_key_check').length===0,'Foreign key check failed');
  const fts=rows(candidate,"SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ? LIMIT 1",['Nelson']);check(fts.length>0,'FTS5 catalogue probe found no match');
  check(one(candidate,'PRAGMA query_only')===1,'query_only not enabled');
  const nativeReadOnly=sqlite.capi.sqlite3_db_readonly(candidate.pointer,'main');check(nativeReadOnly===1,'SQLite did not open read-only');
  return {count,integrity,nativeReadOnly,foreignKeys:'ok',fts5:true,meta,validationMs:Math.round(now()-t),readOnly:true};
}
function openReadOnly(path){check(pool.getFileNames().includes(path),'Verified OPFS file missing');return new sqlite.oo1.DB({filename:path,flags:'r',vfs:pool.vfsName});}
async function reopen(){step('reopen');const t=now();record=await readRecord();check(record&&record.path===pathKey()&&record.sha256===manifest.database.sha256,'No matching verified installation');if(db){db.close();db=null;}const candidate=openReadOnly(record.path);try{const result=validateDb(candidate,false);db=candidate;return {...result,reopenMs:Math.round(now()-t),record,downloadedBytes:0,hashRecomputed:false};}catch(e){candidate.close();throw e;}}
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
    step('write-verification-marker');await writeRecord(r);record=r;db=candidate;candidate=null;return {...r,totalMs:Math.round(now()-t),reused:false,quota:await navigator.storage.estimate()};
  }catch(e){if(candidate)candidate.close();if(pool.getFileNames().includes(path))pool.unlink(path);throw e;}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}
}
async function download(url){
  check(pool,'Initialize first');if(await readRecord())return {...await reopen(),reused:true};
  const direct=`https://github.com/newyear2006/rac-research-data/releases/download/${manifest.tag}/catalogue.sqlite.zip`;
  check(url===direct||/^https:\/\/api\.github\.com\/repos\/newyear2006\/rac-research-data\/releases\/assets\/\d+$/.test(url),'Unexpected download URL');
  const expected=manifest.assets['catalogue.sqlite.zip'], q=await navigator.storage.estimate();if(Number.isFinite(q.quota)&&Number.isFinite(q.usage))check(q.quota-q.usage>=expected.bytes+manifest.database.bytes,'Estimated space insufficient for ZIP and SQLite');
  const name='download-'+crypto.randomUUID()+'.zip',file=await root.getFileHandle(name,{create:true});let writer,reader,bytes=0;const start=now();
  try{const res=await fetch(url,{headers:url===direct?{}:{Accept:'application/octet-stream'},credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(600000)});check(res.ok&&res.body&&!res.headers.get('content-type')?.includes('json'),'Download not a ZIP response: '+res.status);reader=res.body.getReader();writer=await file.createWritable();for(;;){const {done,value}=await reader.read();if(done)break;bytes+=value.length;check(bytes<=expected.bytes,'Download exceeds expected size');await writer.write(value);progress('Download',bytes,expected.bytes);}check(bytes===expected.bytes,'Incomplete download');await writer.close();writer=null;const downloadMs=Math.round(now()-start);return {...await install(await file.getFile(),bytes),downloadMs};}
  finally{if(reader)await reader.cancel().catch(()=>{});if(writer)await writer.abort().catch(()=>{});await root.removeEntry(name).catch(()=>{});}
}
function search(q){step('search');check(db,'Open verified catalogue first');const t=now(),s=querySpec(q),result=rows(db,s.sql,s.bind);return {query:q,returned:result.length,ms:Math.round(now()-t),results:result.map(r=>({...r,source_url:`https://github.com/RockefellerArchiveCenter/data/blob/${manifest.source_commit}/ead/${r.aid}`,online_status:'not_verified'}))};}
let chain=Promise.resolve();onmessage=({data:{id,op,args=[]}})=>{chain=chain.then(async()=>{try{const fn={init,install,reopen,download,search}[op];check(fn,'Unknown operation');postMessage({id,ok:true,result:await fn(...args)});}catch(e){postMessage({id,ok:false,error:`${stage}: ${String(e.message||e)}`,stack:String(e.stack||'')});}});};
