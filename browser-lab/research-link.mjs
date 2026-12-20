import {validDay,SCALES,drillBins} from './timeline.mjs';
const enums={view:['search','visual','timeline'],scope:['legacy','global','direct'],dateMatch:['overlap','contained','exact'],digital:['any','only','known','online','new','historical','direct'],mets:['any','linked','unlinked'],chart:['treemap','sunburst'],weight:['descriptions','mets','ratio'],zoom:SCALES};
const flags=new Set(['phrase','resources','unknown','autorun']);
const dates=new Set(['from','to','event','anchor','selected']);
const ints={yearFrom:[1,9999],yearTo:[1,9999],limit:[1,1000],before:[0,3660],after:[0,3660],node:[1,Number.MAX_SAFE_INTEGER]};
const strings=new Set(['q','aid','component','uri','box','folder','level','catalogue','path','discovery']);
export function parseResearchLink(input){
 const p=new URLSearchParams(input),out={};if(!p.has('view'))return null;
 for(const [k,v] of p){if(!(Object.hasOwn(enums,k)||flags.has(k)||dates.has(k)||Object.hasOwn(ints,k)||strings.has(k)||k==='v'))continue;
  if(Object.hasOwn(out,k))throw Error('Doppelter Linkparameter: '+k);
  if(v.length>1000||/[\u0000-\u001f]/.test(v))throw Error('Ungültiger Linkparameter: '+k);
  if(k==='v'&&v!=='1'||Object.hasOwn(enums,k)&&!enums[k].includes(v)||flags.has(k)&&!['true','false'].includes(v)||dates.has(k)&&!validDay(v)||Object.hasOwn(ints,k)&&(!/^\d+$/.test(v)||!Number.isSafeInteger(Number(v))||Number(v)<ints[k][0]||Number(v)>ints[k][1]))throw Error('Ungültiger Linkparameter: '+k);
  out[k]=v;
 }
 if(out.discovery&&!/^rac-online-discovery-[0-9]{4}-[0-9]{2}-[0-9]{2}-v[1-9][0-9]*$/.test(out.discovery))throw Error('Ungültige Registerversion');
 if(out.node&&!out.catalogue)throw Error('Numerische Archiv-ID benötigt eine Katalogversion');
 if(out.catalogue&&!/^catalogue-[A-Za-z0-9._-]+$/.test(out.catalogue))throw Error('Ungültige Katalogversion');
 if(out.from&&out.to&&out.from>out.to||out.yearFrom&&out.yearTo&&Number(out.yearFrom)>Number(out.yearTo)||(out.from||out.to)&&(out.yearFrom||out.yearTo))throw Error('Ungültige Datumsgrenzen');
 if(out.path){if(out.view!=='timeline')throw Error('Zeitpfad nur für Zeitleiste');decodeTimelinePath(out.path,out.zoom);}
 return out;
}
export function decodeTimelinePath(value,zoom){const parts=value.split(',');const start=SCALES.indexOf(zoom)-parts.length;if(parts.length<1||parts.length>3||start<0)throw Error('Ungültiger Zeitpfad');let previous=null;return parts.map((p,i)=>{const [from,to,...extra]=p.split('/');const range={from,to};if(extra.length||!from||!to)throw Error('Ungültiger Zeitpfad');drillBins(range,SCALES[start+i+1]);if(previous&&(from<previous.from||to>previous.to))throw Error('Zeitpfad außerhalb der Elternebene');previous=range;return {range,parentScale:SCALES[start+i],parentAnchor:from};});}
export function makeResearchLink(base,params){const url=new URL(base);url.search='';url.hash='';url.searchParams.set('v','1');for(const [k,v] of Object.entries(params))if(v!==null&&v!==undefined&&v!=='')url.searchParams.set(k,String(v));parseResearchLink(url.search);return url.href;}
