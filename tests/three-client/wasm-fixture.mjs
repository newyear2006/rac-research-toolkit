// Cross-runtime test of the actual browser SQL/selection modules on the same
// fixture bytes used by Python. The full browser/OPFS run is a separate workflow.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [database,input,output]=process.argv.slice(2);
const site=path.resolve('site');
const {default:init}=await import(pathToFileURL(path.join(site,'vendor/sqlite/dist/node.mjs')));
const {querySpec,statisticsSpec}=await import(pathToFileURL(path.join(site,'search.mjs')));
const {rows}=await import(pathToFileURL(path.join(site,'sql.mjs')));
const {makeSelection,readSelection}=await import(pathToFileURL(path.join(site,'explorer-data.mjs')));
const sqlite=await init();const db=new sqlite.oo1.DB(':memory:','c');
const bytes=new Uint8Array(fs.readFileSync(database));const ptr=sqlite.wasm.allocFromTypedArray(bytes);
// SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_READONLY
const rc=sqlite.capi.sqlite3_deserialize(db.pointer,'main',ptr,bytes.length,bytes.length,1|4);db.checkRc(rc);db.exec('PRAGMA query_only=ON');
const data=JSON.parse(fs.readFileSync(input,'utf8'));const m={schema_version:data.identity.schema,source_commit:data.identity.source_commit,database:{sha256:data.identity.database_sha256}};
try{
 const result={},totals={},statistics={};for(const q of data.queries){const s=querySpec(q,m.schema_version);result[q.name]=rows(db,s.sql,s.bind).map(r=>({...r,source_url:`https://github.com/RockefellerArchiveCenter/data/blob/${m.source_commit}/ead/${r.aid}`,online_status:'not_verified'}));if(q.name.startsWith('date-')||q.name.startsWith('global-'))totals[q.name]=rows(db,s.countSql,s.countBind)[0].total;}
 for(const q of data.queries){if(q.name==='signature'||q.name.startsWith('global-')||q.name==='date-exact'){const s=statisticsSpec(q,m.schema_version);statistics[q.name]=rows(db,s.sql,s.bind);}}
 const imported=readSelection(db,m,data.selection);assert.deepEqual(imported.map(r=>r.id),data.ids);
 const bad=structuredClone(data.selection);bad.entries[0].blob='bad';assert.throws(()=>readSelection(db,m,bad),/identity mismatch/);
 fs.writeFileSync(output,JSON.stringify({results:result,totals,statistics,probes:(data.probes||[]).map(p=>rows(db,p.sql,p.bind)),selection:makeSelection(db,m,data.ids,'Public CI reference selection'),sqlite:sqlite.version.libVersion}));
}finally{db.close();}
