// Calendar-only UTC arithmetic; no timezone or invented historical day precision.
import {rows} from './sql.mjs';
import {literalMatch,expandedMatch,digitalIdsSql} from './search.mjs';
export const SCALES=['decade','year','month','day'];
export const BIN_COUNT=24;
const MIN='0001-01-01', MAX='9999-12-31';
export function validDay(value){return typeof value==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(value)&&value>=MIN&&value<=MAX&&Number.isFinite(Date.parse(value+'T00:00:00Z'))&&new Date(value+'T00:00:00Z').toISOString().slice(0,10)===value;}
const asDate=s=>new Date(s+'T00:00:00Z');
function clampDate(d){return d.getUTCFullYear()<1?MIN:d.getUTCFullYear()>9999?MAX:d.toISOString().slice(0,10);}
export function addDays(day,n){if(!validDay(day)||!Number.isInteger(n))throw Error('Invalid timeline day');const d=asDate(day);d.setUTCDate(d.getUTCDate()+n);return clampDate(d);}
const iso=(y,m=1,d=1)=>`${String(y).padStart(4,'0')}-${String(m).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
function period(day,scale){const y=Number(day.slice(0,4)),m=Number(day.slice(5,7));if(scale==='decade')return iso(Math.max(1,Math.floor(y/10)*10));if(scale==='year')return iso(y);if(scale==='month')return iso(y,m);return day;}
function shift(day,scale,n){if(scale==='day')return addDays(day,n);const y=Number(day.slice(0,4)),m=Number(day.slice(5,7));if(scale==='decade'){const target=Math.floor(y/10)*10+n*10;return iso(Math.max(1,Math.min(9990,target)));}if(scale==='year')return iso(Math.max(1,Math.min(9999,y+n)));const k=Math.max(12,Math.min(9999*12+11,y*12+m-1+n));return iso(Math.floor(k/12),k%12+1);}
export function timelineBins(anchor,scale){if(!validDay(anchor)||!SCALES.includes(scale))throw Error('Invalid timeline window');const middle=period(anchor,scale), result=[];for(let i=-Math.floor(BIN_COUNT/2);i<BIN_COUNT*2&&result.length<BIN_COUNT;i++){const low=shift(middle,scale,i);if(result.at(-1)?.from===low)continue;const next=shift(low,scale,1);const high=next===low||low===MAX?MAX:addDays(next,-1);result.push({from:low,to:high});if(high===MAX)break;}return result;}
// Exact calendar children, rather than a centered 24-bin window.
// This also validates the worker's requested range and bounds its cost.
export function drillBins(range,scale){
 if(!range||!validDay(range.from)||!validDay(range.to)||range.from>range.to||!SCALES.slice(1).includes(scale))throw Error('Invalid timeline drill range');
 const parent=SCALES[SCALES.indexOf(scale)-1],start=period(range.from,parent);
 const next=shift(start,parent,1),end=next===start?MAX:addDays(next,-1);
 if(start!==range.from||end!==range.to)throw Error('Invalid timeline parent period');
 const result=[];let low=start;
 while(low<=end){const next=shift(low,scale,1),high=next===low?MAX:addDays(next,-1);result.push({from:low,to:high<end?high:end});if(next===low||high>=end)break;low=next;if(result.length>31)throw Error('Too many timeline children');}
 return result;
}
export function panAnchor(anchor,scale,direction){if(!validDay(anchor)||!SCALES.includes(scale)||![-1,1].includes(direction))throw Error('Invalid timeline navigation');return shift(period(anchor,scale),scale,direction*BIN_COUNT);}
export function eventWindow(day,before,after){if(!validDay(day)||![before,after].every(n=>Number.isInteger(n)&&n>=0&&n<=3660))throw Error('Invalid event window');return {from:addDays(day,-before),to:addDays(day,after)};}
// Count each description once per bin, by its strongest matching own date field.
// A single-day field may be uncertain; "exact" refers to precision only.
export function timeline(db,schema,q,snapshotIds=null){if(String(schema)!=='2')throw Error('Timeline requires catalogue schema 2');const bins=q.range?drillBins(q.range,q.scale):timelineBins(q.anchor,q.scale), match=literalMatch(q.query,q.phrase);const filters=[],bind=[],started=performance.now();
 // Resolve the direct evidence once per timeline request, not once per bin.
 if(q.digital_mode){if(!Array.isArray(snapshotIds))throw Error('Online Discovery Register nicht verfügbar');filters.push('n.id IN (SELECT value FROM json_each(?))');bind.push(JSON.stringify(snapshotIds));}else if(q.digital_only){filters.push('n.id IN (SELECT value FROM json_each(?))');bind.push(JSON.stringify(rows(db,digitalIdsSql).map(r=>r.node_id)));}
 if(!q.include_resources)filters.push("n.kind='component'");
 const expanded=expandedMatch(q,schema);
 if(expanded){filters.push('n.id IN ('+expanded.sql+')');bind.push(...expanded.bind);}
 else if(match){filters.push('n.id IN (SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ?)');bind.push(match);}
 const scope=filters.length?' AND '+filters.join(' AND '):'';
 const join=filters.length?' JOIN nodes n ON n.id=d.node_id':'';
 const counts=bins.map(b=>{const r=rows(db,`SELECT count(*) AS total,coalesce(sum(quality=3),0) AS exact,coalesce(sum(quality=2),0) AS contained,coalesce(sum(quality=1),0) AS overlap_only FROM (SELECT d.node_id,max(CASE WHEN d.lower_bound=d.upper_bound AND d.start_precision='day' AND d.end_precision='day' THEN 3 WHEN d.lower_bound>=? AND d.upper_bound<=? THEN 2 ELSE 1 END) AS quality FROM archival_date_fields d${join} WHERE d.lower_bound IS NOT NULL AND d.lower_bound<=? AND d.upper_bound>=?${scope} GROUP BY d.node_id)`,[b.from,b.to,b.to,b.from,...bind])[0];return {...b,...r};});
 const unknown=rows(db,`SELECT count(*) AS total FROM nodes n WHERE NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id AND d.lower_bound IS NOT NULL)${scope}`,bind)[0].total;
 return {bins:counts,unknown,ms:Math.round(performance.now()-started)};
}
