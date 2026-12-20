// A separately versioned observation, not a live availability check. The exact
// release hashes bind numeric IDs to the immutable catalogue. No RAC requests.
import {rows} from './sql.mjs';
export const DISCOVERY_VERSION='rac-online-discovery-2026-12-18-v1';
export const MODES=['known','online','new','historical','direct'];
const PIN={tag:'catalogue-2026-12-19-v2',sha256:'43885d2ef3f9711bf3b53a7835aa4b67ea4d8cfb043554e35e3dc102b21b21d7',source_commit:'70e53b6748e7b206585fa25be6c5be265ff9cb5d',schema:2};
const MANIFEST_SHA='660c78a0b3dbba06588d48f617fd3495c784b80b7106a34cc4d45a73289d62c5',DATA_SHA='ce55b73b39478fe5f8e3a19ffd2e79e727d741e5652110735b428921255d0562';
const fail=(ok,msg)=>{if(!ok)throw Error(msg);};
const equal=(a,b)=>a&&b&&Object.keys(b).every(k=>a[k]===b[k]);
const uriOk=u=>typeof u==='string'&&/^\/(objects|collections)\/[A-Za-z0-9]+$/.test(u);
const matches=(r,mode,media)=>mode==='known'||mode==='online'&&r[1]!==null||mode==='new'&&r[1]!==null&&!r[2]||mode==='historical'&&r[1]===null&&r[2]||mode==='direct'&&media.has(r[0]);
const stores=new WeakMap();
const byMode=()=>Object.fromEntries(MODES.map(m=>[m,0]));
export function parseDiscovery(doc,catalogue){
 fail(doc?.schema_version===1&&doc.kind==='rac_online_discovery_register'&&doc.version===DISCOVERY_VERSION&&equal(doc.catalogue,catalogue),'Discovery catalogue/schema mismatch');
 fail(Array.isArray(doc.records)&&doc.columns?.join(',')==='node_id,observed_dimes_uri,historical_exact_mets'&&doc.media&&typeof doc.media==='object'&&typeof doc.snapshot?.finished_utc==='string','Invalid discovery structure');
 const index=new Map(),media=new Map(),ids=Object.fromEntries(MODES.map(m=>[m,[]]));let last=0;
 for(const r of doc.records){fail(Array.isArray(r)&&r.length===3&&Number.isSafeInteger(r[0])&&r[0]>last&&(r[1]===null||uriOk(r[1]))&&typeof r[2]==='boolean'&&(r[1]!==null||r[2]),'Invalid discovery row');index.set(r[0],r);last=r[0];}
 for(const [key,links] of Object.entries(doc.media)){const id=Number(key);fail(String(id)===key&&index.has(id)&&index.get(id)[1]!==null&&Array.isArray(links)&&links.length>0,'Invalid discovery media row');for(const l of links){const prefix=l.kind==='pdf'?'pdfs':l.kind==='iiif_manifest'?'manifests':null;fail(prefix&&new RegExp('^https://iiif\\.rockarch\\.org/'+prefix+'/[A-Za-z0-9]+$').test(l.url)&&['exact_detail','saved_children_rule_match'].includes(l.source)&&l.media_access==='not_checked','Invalid discovery media link');}media.set(id,links);}
 for(const r of index.values())for(const mode of MODES)if(matches(r,mode,media))ids[mode].push(r[0]);
 const counts=doc.counts;fail(counts&&ids.known.length===counts.union_nodes&&ids.online.length===counts.snapshot_online_nodes&&ids.new.length===counts.snapshot_only&&ids.historical.length===counts.mets_only&&ids.direct.length===counts.nodes_with_explicit_media_links,'Discovery counts mismatch');
 return {version:doc.version,snapshot:doc.snapshot,index,media,ids,counts,rollup:null};
}
let loading;
async function bytes(name,sha,cap){const r=await fetch(new URL('./'+name,import.meta.url),{credentials:'same-origin',signal:AbortSignal.timeout(15000)});fail(r.ok,'Discovery HTTP '+r.status);const a=await r.arrayBuffer();fail(a.byteLength<=cap,'Discovery too large');const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a)),x=>x.toString(16).padStart(2,'0')).join('');fail(h===sha,'Discovery hash mismatch');return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(a));}
export async function ensureDiscovery(db,m){if(stores.has(db))return;const c={tag:m.tag,sha256:m.database.sha256,source_commit:m.source_commit,schema:Number(m.schema_version)};if(!equal(c,PIN))return;
 if(!loading)loading=(async()=>{const [manifest,doc]=await Promise.all([bytes('online-discovery-manifest.json',MANIFEST_SHA,16384),bytes('online-discovery.json',DATA_SHA,1161951)]);fail(manifest.version===DISCOVERY_VERSION&&equal(manifest.catalogue,PIN)&&manifest.file.sha256===DATA_SHA&&manifest.file.bytes===1161951,'Discovery manifest mismatch');return parseDiscovery(doc,PIN);})().catch(e=>({error:String(e.message||e)}));
 const data=await loading;stores.set(db,data.error?data:{...data,rollup:null});
}
// Unit tests inject a synthetic, already verified register without network.
export function attachDiscovery(db,doc,catalogue){stores.set(db,parseDiscovery(doc,catalogue));}
export function discoveryStatus(db){const s=stores.get(db);return s&&!s.error?{available:true,version:s.version,snapshot:s.snapshot,counts:s.counts}:{available:false,error:s?.error??null};}
export function discoveryIds(db,mode){fail(MODES.includes(mode),'Invalid discovery mode');const s=stores.get(db);fail(s&&!s.error,'Online Discovery Register nicht verfügbar – Filter nicht ausgeführt');return s.ids[mode];}
export function discoveryOwn(db,id){const s=stores.get(db),r=s?.index?.get(id);if(!s||s.error)return null;return {observed:!!r?.[1],historical:!!r?.[2],dimesUrl:r?.[1]?'https://dimes.rockarch.org'+r[1]:null,media:s.media.get(id)??[],snapshot:s.snapshot.finished_utc,version:s.version};}
export function discoveryRollup(db,id){const s=stores.get(db);if(!s||s.error)return null;
 if(!s.rollup){const records=[...s.index.values()].map(r=>[r[0],r[1]!==null?1:0,r[2]?1:0,s.media.has(r[0])?1:0]);
  const result=rows(db,`WITH RECURSIVE direct(id,online,mets,media) AS MATERIALIZED (SELECT json_extract(value,'$[0]'),json_extract(value,'$[1]'),json_extract(value,'$[2]'),json_extract(value,'$[3]') FROM json_each(?)), lineage(source,id) AS (SELECT id,id FROM direct UNION SELECT l.source,n.parent_id FROM lineage l JOIN nodes n ON n.id=l.id WHERE n.parent_id IS NOT NULL) SELECT l.id,count(*) AS known,sum(online) AS online,sum(online AND NOT mets) AS new,sum(mets AND NOT online) AS historical,sum(media) AS direct FROM lineage l JOIN direct d ON d.id=l.source GROUP BY l.id`,[JSON.stringify(records)]);s.rollup=new Map(result.map(({id,...counts})=>[id,counts]));}
 return s.rollup.get(id)??byMode();
}
