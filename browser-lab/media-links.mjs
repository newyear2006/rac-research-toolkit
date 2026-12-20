// Resolve only explicitly advertised FLocat URLs from an exact, pinned METS blob.
// This is an opt-in metadata request, never a media download or availability probe.
const MAX=1024*1024;
export function metsRawUrl(source){const u=new URL(source);if(u.origin!=='https://github.com'||u.username||u.password||u.search||u.hash||!/^\/RockefellerArchiveCenter\/data\/blob\/[0-9a-f]{40}\/mets\/[A-Za-z0-9._/-]+$/.test(u.pathname)||u.pathname.split('/').includes('..'))throw Error('Ungültiger METS-Quellpfad');return 'https://raw.githubusercontent.com'+u.pathname.replace('/blob/','/');}
export function mediaLink(value,mime=''){
 let u;try{u=new URL(value);}catch{return null;}
 if(u.protocol!=='https:'||u.username||u.password||u.port||u.search||u.hash||!['iiif.rockarch.org','storage.rockarch.org'].includes(u.hostname))return null;
 const path=u.pathname.toLowerCase(),type=mime.toLowerCase();let kind='Digitaldatei öffnen';
 if(u.hostname==='iiif.rockarch.org'&&/^\/manifests\/[a-z0-9]+$/i.test(u.pathname))kind='IIIF-Manifest öffnen (Metadaten)';
 else if(u.hostname==='iiif.rockarch.org'&&/^\/pdfs\/[a-z0-9]+$/i.test(u.pathname)||type==='application/pdf'||/\.pdf$/.test(path))kind='PDF öffnen';
 else if(type.startsWith('image/')||/\.(jpe?g|png|tiff?|gif|webp|jp2)$/.test(path))kind='Bild ansehen';
 else if(type.startsWith('audio/')||/\.(mp3|wav|flac|m4a|ogg|aac)$/.test(path))kind='Audio anhören';
 else if(type.startsWith('video/')||/\.(mp4|webm|mov|m4v)$/.test(path))kind='Video ansehen';
 else return null; // Do not call an unclassified service URL a media file.
 return {url:u.href,label:kind};
}
export async function verifyMetsBlob(bytes,expected){if(!/^[a-f0-9]{40}$/.test(expected)||bytes.length>MAX)throw Error('METS-Prüfnachweis fehlt oder Datei zu groß');const header=new TextEncoder().encode('blob '+bytes.length+'\0'),input=new Uint8Array(header.length+bytes.length);input.set(header);input.set(bytes,header.length);const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-1',input)),x=>x.toString(16).padStart(2,'0')).join('');if(hash!==expected)throw Error('METS-Prüfsumme stimmt nicht überein');}
export function parseMediaLinks(text){if(/<!DOCTYPE|<!ENTITY/i.test(text))throw Error('METS mit DTD wird nicht verarbeitet');const doc=new DOMParser().parseFromString(text,'application/xml');const ns=doc.documentElement.namespaceURI;if(doc.documentElement.localName!=='mets'||!['http://www.loc.gov/METS/','https://www.loc.gov/METS/'].includes(ns)||doc.getElementsByTagName('parsererror').length)throw Error('Ungültiges METS-XML');const found=new Map();for(const f of doc.getElementsByTagNameNS(ns,'file'))for(const loc of f.getElementsByTagNameNS(ns,'FLocat')){if(!f.parentElement||f.parentElement.localName!=='fileGrp'||f.parentElement.parentElement?.localName!=='fileSec')continue;const href=loc.getAttributeNS('http://www.w3.org/1999/xlink','href')||loc.getAttributeNS('https://www.w3.org/1999/xlink','href');const link=mediaLink(href,f.getAttribute('MIMETYPE')||'');if(link)found.set(link.url,link);}return [...found.values()];}
export async function fetchMediaLinks(item){const url=metsRawUrl(item.source_url);const response=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(20000)});if(!response.ok||!response.body)throw Error('METS HTTP '+response.status);const reader=response.body.getReader(),chunks=[];let total=0;try{for(;;){const {done,value}=await reader.read();if(done)break;total+=value.length;if(total>MAX)throw Error('METS-Datei zu groß');chunks.push(value);}}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}const data=new Uint8Array(total);let offset=0;for(const c of chunks){data.set(c,offset);offset+=c.length;}await verifyMetsBlob(data,item.blob);return parseMediaLinks(new TextDecoder('utf-8',{fatal:true}).decode(data));}
export function appendMediaActions(container,items){for(const item of items){const group=document.createElement('div'),b=document.createElement('button'),out=document.createElement('p');b.type='button';b.textContent='Medienlink ermitteln – '+(item.title||'Digitalobjekt');out.setAttribute('role','status');group.append(b,out);container.append(group);b.onclick=async()=>{if(!navigator.onLine){out.textContent='Offline: Medienlink-Ermittlung benötigt Internet.';return;}b.disabled=true;out.textContent='Öffentliche METS-Metadaten werden geprüft …';try{const links=await fetchMediaLinks(item);out.replaceChildren();if(!links.length)out.textContent='Kein unterstützter öffentlicher Medienlink in diesen METS-Metadaten.';for(const link of links){if(new URL(link.url).hostname==='storage.rockarch.org'){const legacy=document.createElement('details'),summary=document.createElement('summary');summary.textContent='Historische Storage-Adresse (nicht als aktueller Medienlink bestätigt)';legacy.append(summary,document.createTextNode(link.url));out.append(legacy);continue;}const a=document.createElement('a');a.className='source-action';a.href=link.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=link.label+' ↗';out.append(a,document.createTextNode(' '));}if(links.length)out.append(document.createTextNode('Adresse aus geprüften METS-Metadaten; Erreichbarkeit nicht geprüft.'));}catch(e){out.textContent='Medienlink konnte nicht ermittelt werden: '+String(e.message||e);b.disabled=false;}};}}

// Observed public DIMES paths are the only basis for viewer navigation. The
// PDF route is a hypothesis unless supported by explicit metadata or a manual
// access observation. No fetch, preflight or availability probe occurs here.
const manualPdf = new Map([
 ['PCPDtFVVkCFKq2zze7F6mr',{url:'https://iiif.rockarch.org/pdfs/PCPDtFVVkCFKq2zze7F6mr',date:'2026-12-20'}],
]);
export function discoveryActions(record){
 if(!record?.observed)return [];
 const path=typeof record.dimesUrl==='string'&&/^https:\/\/dimes\.rockarch\.org\/(objects|collections)\/([A-Za-z0-9]+)$/.exec(record.dimesUrl);
 const objectId=path&&path[1]==='objects'?path[2]:null,actions=[];
 if(objectId)actions.push({kind:'viewer',url:record.dimesUrl+'/view',label:'Original ansehen',note:'Direkter DIMES-Viewer; Zugriff nicht live geprüft.'});
 for(const l of record.media||[]){
  const prefix=l.kind==='pdf'?'pdfs':l.kind==='iiif_manifest'?'manifests':null;
  if(!prefix||!new RegExp('^https://iiif\\.rockarch\\.org/'+prefix+'/[A-Za-z0-9]+$').test(l.url))continue;
  const date=l.manual_access_observation?.date;
  actions.push({kind:l.kind,url:l.url,label:l.kind==='pdf'?'PDF öffnen':'IIIF-Manifest öffnen (Metadaten)',note:date?'Manueller Zugriff gemeldet am '+date+'.':'Adresse aus RAC-Metadaten; Zugriff ungeprüft.'});
 }
 if(objectId&&!actions.some(a=>a.kind==='pdf')){
  const manual=manualPdf.get(objectId);
  if(manual)actions.push({kind:'pdf',url:manual.url,label:'PDF öffnen',note:'Manueller Zugriff gemeldet am '+manual.date+' (separate Beobachtung).'});
  else actions.push({kind:'candidate',url:'https://iiif.rockarch.org/pdfs/'+objectId,label:'PDF-Adresse ausprobieren (unbestätigt)',note:'Aus dem Adressierungsmuster abgeleitet. Nicht jedes Online-Objekt hat ein PDF; die Adresse kann ins Leere führen.'});
 }
 if(path)actions.push({kind:'description',url:record.dimesUrl,label:'Archivbeschreibung in DIMES öffnen'});
 return actions;
}
export function appendDiscoveryActions(container,record){
 if(!record?.observed)return;
 const group=document.createElement('div');group.className='discovery-actions';
 const actions=discoveryActions(record);
 const add=(parent,action)=>{const a=document.createElement('a');a.className='source-action '+(action.kind==='viewer'?'source-primary':'source-secondary');a.href=action.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=action.label+' ↗';a.dataset.sourceKind=action.kind;parent.append(a);if(action.note){const note=document.createElement('small');note.textContent=action.note;parent.append(note);}};
 // Put the original first, and keep the unconfirmed PDF and technical manifest
 // out of the primary discovery path. A collection only gets its description.
 for(const a of actions.filter(a=>['viewer','pdf','description'].includes(a.kind)))add(group,a);
 const extra=actions.filter(a=>['candidate','iiif_manifest'].includes(a.kind));
 if(extra.length){const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent='Weitere Medien- und Quellenlinks';details.append(summary);for(const a of extra)add(details,a);group.append(details);}
 const p=document.createElement('p');p.className='discovery-observation';p.textContent='Online laut DIMES · Beobachtungsstand '+record.snapshot.slice(0,10)+' (keine Live-Prüfung). Externe Quellen benötigen Internet.';group.append(p);container.append(group);
}
