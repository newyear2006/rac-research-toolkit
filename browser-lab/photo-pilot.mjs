// SPDX-License-Identifier: AGPL-3.0-only
// Local, manually reviewed photo pilot. Never fetch or persist image bytes.
export const PILOT_TAG='catalogue-2026-12-19-v2';
export const PILOT_SHA='43885d2ef3f9711bf3b53a7835aa4b67ea4d8cfb043554e35e3dc102b21b21d7';
export const PILOT_AID='FA003.xml';
// Exact node and DIMES IDs from thumbnail inventory run 50683010359; titles are hints only.
export const PILOT_ROWS=Object.freeze([
 [2986,'P7yEgf5hPRYuxbNAB7DT8q','Crowell, F. Elisabeth'],
 [2994,'kdq6HYG6aqVRZ7497oQEmH','Devinney, Leland C.'],
 [2998,'ax2BVCM3FysSi7zAgoqhfG','Davis, Katharine Bement'],
 [3019,'5oYoULpfVQZXgUMWM57BUs','Eliot, Charles W.'],
 [3020,'XnDiXyD4fThBgmEdV45U5f','Ellison, Ralph']
].map(([id,dimes,title])=>Object.freeze({id,dimes,title,url:`https://dimes.rockarch.org/objects/${dimes}`})));
export const pilotAvailable=version=>version?.tag===PILOT_TAG&&version?.sha256===PILOT_SHA&&version?.active===true;
export function verifyPilotPath(candidate,detail){
 const n=detail?.node,d=n?.discovery;
 if(!PILOT_ROWS.includes(candidate)||n?.id!==candidate.id||n.aid!==PILOT_AID||!d?.observed||d.version!=='rac-online-discovery-2026-12-18-v1'||d.dimesUrl!==candidate.url)throw Error('Pilot-Identität stimmt nicht mit dem Register überein.');
 const path=[...(detail.ancestors??[]),n];
 if(path.some((a,i)=>a.aid!==PILOT_AID||!Number.isSafeInteger(a.id)||(i&&a.parent_id!==path[i-1].id))||path[0].parent_id!==null||new Set(path.map(a=>a.id)).size!==path.length)throw Error('Pilot-Archivpfad ungültig.');
 return path.map(a=>a.id);
}
export function pickPilotPhoto(photos,tile){
 if(tile.aid!==PILOT_AID)return null;
 return [...photos.values()].filter(p=>p.path.includes(tile.id)).sort((a,b)=>a.candidate.id-b.candidate.id)[0]??null;
}
export async function localThumbnail(file){
 if(!file||!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size<1||file.size>10*1024*1024)throw Error('Bitte JPEG, PNG oder WebP bis 10 MiB auswählen.');
 const bytes=new Uint8Array(await file.slice(0,12).arrayBuffer());
 const jpeg=bytes[0]===255&&bytes[1]===216&&bytes[2]===255;
 const png=[137,80,78,71,13,10,26,10].every((v,i)=>bytes[i]===v);
 const webp=String.fromCharCode(...bytes.slice(0,4))==='RIFF'&&String.fromCharCode(...bytes.slice(8,12))==='WEBP';
 if(!({'image/jpeg':jpeg,'image/png':png,'image/webp':webp}[file.type]))throw Error('Dateityp stimmt nicht mit Bildinhalt überein.');
 const bitmap=await createImageBitmap(file);
 try{
  if(!bitmap.width||!bitmap.height||bitmap.width*bitmap.height>40000000)throw Error('Bildabmessungen zu groß.');
  const scale=Math.min(1,512/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const ctx=canvas.getContext('2d');ctx.fillStyle='#eee';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
  return {uri:canvas.toDataURL('image/jpeg',.82),width:canvas.width,height:canvas.height};
 }finally{bitmap.close();}
}
export function createPhotoPilot({rpc,getVersion,onChange,onNavigate}){
 const $=id=>document.getElementById(id),panel=$('archivePhotoPilot'),picker=$('pilotPhoto'),file=$('pilotFile'),consent=$('pilotConsent'),toggle=$('pilotMode'),msg=$('pilotStatus'),sources=$('pilotSources');
 const photos=new Map();let generation=0,busy=false;
 for(const c of PILOT_ROWS)picker.add(new Option(c.title,String(c.id)));
 const selected=()=>PILOT_ROWS.find(c=>String(c.id)===picker.value);
 function report(){
  const c=selected(),available=pilotAvailable(getVersion());panel.hidden=!available;
  $('pilotOriginal').href=c.url+'/view';$('pilotOriginal').textContent='Original in DIMES ansehen ↗';
  $('pilotAdd').disabled=busy||!available;$('pilotGo').disabled=busy||!available;toggle.disabled=!available||!photos.size;
  sources.replaceChildren();for(const p of photos.values()){const li=document.createElement('li'),a=document.createElement('a');a.href=p.candidate.url+'/view';a.target='_blank';a.rel='noopener noreferrer';a.textContent=p.candidate.title;li.append(a,document.createTextNode(' – lokal zugeordnet, keine automatische Inhaltsprüfung'));sources.append(li);}
 }
 function reset(){generation++;busy=false;photos.clear();toggle.checked=false;consent.checked=false;file.value='';msg.textContent='Noch keine lokalen Bilder.';report();onChange();}
 picker.onchange=()=>{generation++;busy=false;file.value='';consent.checked=false;report();};
 $('pilotClear').onclick=reset;
 $('pilotGo').onclick=async()=>{
  if(busy||!pilotAvailable(getVersion()))return;
  const c=selected(),token=++generation;busy=true;report();
  try{const detail=await rpc('explore','details',c.id);verifyPilotPath(c,detail);if(token===generation&&pilotAvailable(getVersion()))onNavigate(detail.ancestors);}
  catch(e){if(token===generation)msg.textContent=String(e.message||e);}
  finally{if(token===generation){busy=false;report();}}
 };
 toggle.onchange=()=>{if(toggle.checked)$('archivePreview').checked=false;onChange();};
 $('archivePreview').addEventListener('change',()=>{if($('archivePreview').checked)toggle.checked=false;});
 $('pilotAdd').onclick=async()=>{
  if(busy||!pilotAvailable(getVersion()))return;
  const c=selected(),f=file.files[0];if(!consent.checked||!f){msg.textContent='Bitte Bilddatei und Bestätigung auswählen.';return;}
  const token=++generation;busy=true;report();
  try{
   const path=verifyPilotPath(c,await rpc('explore','details',c.id));const image=await localThumbnail(f);
   if(token!==generation||!pilotAvailable(getVersion()))return;
   photos.set(c.id,{candidate:c,path,...image});file.value='';consent.checked=false;toggle.checked=true;$('archivePreview').checked=false;msg.textContent=`${photos.size} lokale Foto-Zuordnungen · nur in diesem Tab bis zum Neuladen.`;onChange();
  }catch(e){if(token===generation)msg.textContent=String(e.message||e);}
  finally{if(token===generation){busy=false;report();}}
 };
 report();return {reset,report,enabled:()=>toggle.checked&&pilotAvailable(getVersion()),photo:tile=>pilotAvailable(getVersion())?pickPilotPhoto(photos,tile):null};
}
