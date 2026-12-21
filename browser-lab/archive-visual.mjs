import {createPhotoPilot} from './photo-pilot.mjs';
import {createTreemapPreview} from './treemap-preview.mjs';
import {digitalMode,setDigitalMode,setupDigitalSelect} from './digital-filter-ui.mjs';
import {appendDiscoveryActions} from './media-links.mjs';
import {appendMediaActions} from './media-links.mjs';
import {partition,annulus,sectorStyle,treemapLabel,archiveWeights} from './visual-layout.mjs';
const $=id=>document.getElementById(id);
const colors=['#267568','#426f9d','#9a602b','#82568c','#587a40','#a04f57','#517987','#77663d'];
const count=n=>n.toLocaleString('de-DE');
const svg=(tag,attrs)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;};
export function createArchiveVisual(rpc,act,showDetail,getVersion=()=>null){
 const chart=$('archiveChart'),picker=$('archiveNode'),status=$('archiveStatus'),detail=$('archiveDetail');
 let path=[],rows=[],byId=new Map(),colorById=new Map(),total=0,mode='treemap',selected=null,loaded=false,generation=0,digitalOnly='any',current=null;
 const weight=$('archiveWeight'),weightInfo=$('archiveWeightInfo');
 let preview;const pilot=createPhotoPilot({rpc,getVersion,onChange:()=>preview?.refresh(),onNavigate:next=>{mode='treemap';return act('archive-visual',()=>load(next,'online'));}});
 preview=createTreemapPreview(chart,$('archivePreview'),$('archivePreviewStatus'),pilot);
 const toggle=$('archiveDigitalOnly'),openDetail=$('archiveOpenDetail'),currentInfo=$('archiveCurrentDigital');
 const disabled=()=>$('archiveControls').disabled;
 const evidence=n=>{const d=n.digital_evidence;const snapshot=n.discovery_counts?` · ${count(n.discovery_counts.online)} Online-Nachweise` : '';return ( d?.linked_descriptions?`${count(d.linked_descriptions)} mit Digitalisat-Verweis · ${count(d.mets_objects)} METS-Objekte${d.own_mets||d.own_dimes?' · eigener Verweis':''}`:'Keine historischen Katalogverweise')+snapshot;};
 const measureLabel=n=>weight.value==='mets'?`${count(n.digital_evidence.mets_objects)} METS-Objekte`:weight.value==='ratio'?`${(100*n.digital_evidence.linked_descriptions/n.value).toLocaleString('de-DE',{maximumFractionDigits:2})} % mit Verweis`:`${count(n.value)} Beschreibungen`;
 const label=n=>`${n.title||'(Ohne Titel)'} · ${n.aid} · ${count(n.value)} Beschreibungen${n.expandable?' · Untereinträge vorhanden':''} · ${evidence(n)} · Gewicht: ${measureLabel(n)}`;
 function describe(n){detail.textContent=n?label(n):'';}
 function select(id){
  selected=rows.find(n=>n.id===id)??null;picker.value=selected?String(selected.id):'';$('archiveOpen').disabled=!selected;
  chart.querySelector('.visual-selection-outline')?.remove();
  for(const e of chart.querySelectorAll('[data-archive-id]')){
   const active=selected!==null&&Number(e.dataset.archiveId)===selected.id;
   e.classList.toggle('is-selected',active);e.setAttribute('aria-pressed',String(active));
   if(active&&e.localName==='path')chart.append(svg('path',{d:e.getAttribute('d'),class:'visual-selection-outline','aria-hidden':'true'}));
  }
  describe(selected);
 }
 function shape(n,tag,attrs,index){
  const e=svg(tag,{...attrs,fill:colorById.get(n.id)??colors[index%colors.length],'data-archive-id':n.id,'data-archive-linked':n.digital_evidence.linked_descriptions,role:'button','aria-label':label(byId.get(n.id)),'data-archive-weight':n.value,tabindex:-1});
  const title=svg('title',{});title.textContent=label(byId.get(n.id));e.append(title);chart.append(e);
  e.onpointerenter=()=>{if(!disabled())describe(byId.get(n.id));};e.onpointerleave=()=>describe(selected);
  e.onclick=()=>{if(!disabled()){select(n.id);openSelected();}};
  e.onkeydown=ev=>{if(!disabled()&&['Enter',' '].includes(ev.key)){ev.preventDefault();select(n.id);openSelected();}};
  return e;
 }
 function draw(){
  const weighted=archiveWeights(rows,weight.value),sum=weighted.reduce((s,n)=>s+n.value,0);
  preview.cancel();chart.replaceChildren();chart.toggleAttribute('hidden',!weighted.length);const previewTiles=[];
  weightInfo.textContent=rows.length===weighted.length?'':`${count(rows.length-weighted.length)} Einträge ohne positives Gewicht sind weiterhin über das Auswahlfeld erreichbar.${!weighted.length&&rows.length?' Für ein Diagramm eine andere Gewichtung wählen.':''}`;$('archiveTreemap').setAttribute('aria-pressed',String(mode==='treemap'));$('archiveSunburst').setAttribute('aria-pressed',String(mode==='sunburst'));
  $('archiveTreemap').disabled=!rows.length;$('archiveSunburst').disabled=!rows.length;
  if(mode==='treemap')partition(weighted,0,0,800,420).forEach(({node:n,x,y,w,h},i)=>{const tile=shape(n,'rect',{x,y,width:w,height:h},i);const text=treemapLabel(n.title||n.aid,w,h);let caption=null;if(text){caption=svg('text',{x:x+5,y:y+18});caption.textContent=text;chart.append(caption);}previewTiles.push({id:n.id,aid:n.aid,x,y,w,h,shape:tile,color:tile.getAttribute('fill'),caption,originalLabel:text,title:n.title||n.aid});});
  else{let a=-Math.PI/2;weighted.forEach((n,i)=>{const b=i===weighted.length-1?3*Math.PI/2:a+2*Math.PI*n.value/sum;shape(n,'path',{d:annulus(a,b,52,196),style:sectorStyle(a,b,52)},i);a=b;});}
  select(selected?.id);preview.setTiles(previewTiles,mode);
 }
 function breadcrumbs(){const out=$('archivePath');out.replaceChildren();for(const [i,n] of [{title:'Archiv-Root'},...path].entries()){const b=document.createElement('button');b.type='button';b.textContent=n.title||n.aid;b.disabled=i===path.length;if(b.disabled)b.setAttribute('aria-current','location');b.onclick=()=>navigate(path.slice(0,i));out.append(b);}}
 function reset(){pilot.reset();$('archivePreview').checked=false;$('archiveDiagramControls').hidden=false;generation++;digitalOnly='any';weight.value='descriptions';toggle.checked=false;current=null;openDetail.disabled=true;currentInfo.replaceChildren();delete currentInfo.dataset.linked;delete currentInfo.dataset.discoveryMatches;delete currentInfo.dataset.mets;delete currentInfo.dataset.ms;delete currentInfo.dataset.indexMs;path=[];rows=[];byId=new Map();colorById=new Map();total=0;selected=null;loaded=false;picker.replaceChildren(new Option('Eintrag wählen …',''));status.textContent='Katalog öffnen, um das Archiv zu erkunden.';breadcrumbs();draw();$('archiveRoot').disabled=true;picker.disabled=true;}
 async function load(next,requested=digitalOnly){const token=++generation;preview.cancel();status.textContent='Archivhierarchie wird geladen …';try{
  const started=performance.now();let r=await rpc('explore','hierarchy',next.at(-1)?.id??null,requested==='any'?false:requested==='only'?true:requested);let relocated=false;
  if(requested!=='any'&&r.current&&!(requested==='only'?r.current.digital_evidence.linked_descriptions:r.current.discovery_counts?.[requested])){next=[];r=await rpc('explore','hierarchy',null,requested==='only'?true:requested);relocated=true;}
  if(token!==generation)return;path=next;rows=r.children;byId=new Map(rows.map(n=>[n.id,n]));colorById=new Map(rows.map((n,i)=>[n.id,colors[i%colors.length]]));total=r.total;selected=null;loaded=true;digitalOnly=requested;setDigitalMode('archiveDigitalOnly',requested);current=r.current;
  picker.replaceChildren(new Option('Eintrag wählen …',''));for(const n of rows)picker.add(new Option(label(n),String(n.id)));picker.disabled=!rows.length;$('archiveRoot').disabled=!path.length;openDetail.disabled=!current;breadcrumbs();draw();
  status.textContent=path.length?(rows.length?`${count(rows.length)} direkte Untereinträge · ${count(total)} Beschreibungen in ihren Teilbäumen`:'Keine weiteren Untereinträge mit dieser Auswahl.'): `${count(rows.length)} Findbücher · ${count(total)} Katalogbeschreibungen`;
  if(requested!=='any')status.textContent+=` · ${count(r.allChildren-rows.length)} Bereiche ohne passende Verweise ausgeblendet`;
  if(relocated)status.textContent+=' · Vorheriger Bereich ohne passende Verweise; zurück zum Archiv-Root.';
  currentInfo.replaceChildren();currentInfo.dataset.linked=String(r.linkedDescriptions);currentInfo.dataset.discoveryMatches=String(r.discoveryMatches??'');currentInfo.dataset.mets=String(r.metsObjects);currentInfo.dataset.ms=String(Math.round(performance.now()-started));currentInfo.dataset.indexMs=String(r.indexBuildMs);
  $('archiveDiagramControls').hidden=!!current&&!rows.length;
  if(current){if(!rows.length){const heading=document.createElement('h3');heading.textContent=current.title||current.aid;currentInfo.append(heading);}appendDiscoveryActions(currentInfo,current.discovery);const p=document.createElement('p');p.textContent=current.digital_evidence.own_mets||current.digital_evidence.own_dimes?`Aktueller Eintrag: eigener Digitalisat-Verweis (${count(current.digital_evidence.own_mets)} METS, ${count(current.digital_evidence.own_dimes)} DIMES).`:current.discovery?.observed?'Aktueller Eintrag: eigener Online-Nachweis im Register.':'Aktueller Eintrag: kein eigener bekannter Digitalisat-Verweis.';currentInfo.append(p);for(const url of current.digitalUrls){const a=document.createElement('a');a.href=url;a.textContent='Historische Quelle in DIMES öffnen ↗';a.className='source-action';a.target='_blank';a.rel='noopener noreferrer';currentInfo.append(a,document.createTextNode(' '));}if(current.digital_evidence.own_mets&&!current.digitalUrls.length&&!current.discovery?.observed){const hint=document.createElement('p');hint.textContent='Digitalisat im Katalog nachgewiesen, aber kein direkter öffentlicher Medienlink gespeichert. Beschreibung und Quellenmetadaten öffnen.';currentInfo.append(hint);}if(!current.discovery?.observed)appendMediaActions(currentInfo,current.digital||[]);}
  if(rows.length||!current){
  currentInfo.append(document.createTextNode(`${count(r.linkedDescriptions)} Beschreibungen mit bekannten Digitalisat-Verweisen in den sichtbaren Teilbäumen · ${count(r.metsObjects)} METS-Objekte. Online-Verfügbarkeit nicht geprüft.`));
  if(r.discoveryMatches!==null)currentInfo.append(document.createElement('br'),document.createTextNode(`${count(r.discoveryMatches)} passende Register-Einträge in den sichtbaren Teilbäumen (Beobachtungsstand, keine Live-Prüfung).`));
  }else if(r.allChildren){const hint=document.createElement('p');hint.textContent='Untereinträge vorhanden, aber nicht im aktuellen Filter. Filter ändern, um sie anzuzeigen.';currentInfo.append(hint);}
  if(!rows.length&&current)detail.textContent=`${current.title} · ${current.aid} · ${current.level}`;
 }catch(e){if(token===generation){setDigitalMode('archiveDigitalOnly',digitalOnly);status.textContent='Archivhierarchie konnte nicht geladen werden: '+String(e.message||e);}return false;}return true;}
 function navigate(next){return act('archive-visual',()=>load(next));}
 function openSelected(){if(selected&&!disabled())navigate([...path,selected]);}
 weight.onchange=()=>{const id=selected?.id;for(const option of picker.options){const n=byId.get(Number(option.value));if(n)option.textContent=label(n);}draw();select(id);};
 toggle.onchange=()=>act('archive-visual',()=>load(path,digitalMode('archiveDigitalOnly')));setupDigitalSelect('archiveDigitalOnly',toggle.onchange);openDetail.onclick=()=>{if(current&&!disabled())showDetail(current.id);};
 $('archiveTreemap').onclick=()=>{mode='treemap';draw();};$('archiveSunburst').onclick=()=>{mode='sunburst';draw();};$('archiveRoot').onclick=()=>navigate([]);picker.onchange=()=>select(Number(picker.value));$('archiveOpen').onclick=openSelected;
 // A failed automatic load can be retried through the navigation link.
 $('visualNav').addEventListener('click',()=>{if(!loaded&&!disabled())navigate([]);});
 reset();return {refreshPilot:pilot.report,reset,defer(){status.textContent='Archivhierarchie bei Bedarf laden.';$('archiveRoot').disabled=false;},start:()=>{reset();return load([]);},
 async restore(p){mode=p.chart||'treemap';weight.value=p.weight||'descriptions';const next=p.node||p.aid||p.component||p.uri?await rpc('explore','resolveArchive',p):[];if(!await load(next,p.digital||'any'))throw Error('Archivpfad nicht verfügbar');if(next.length&&path.at(-1)?.id!==next.at(-1).id)throw Error('Archivpfad hat keine bekannten Digitalisat-Verweise');},
 state(){const n=path.at(-1);return {view:'visual',chart:mode,weight:weight.value,digital:digitalOnly,...(n?{node:n.id,aid:n.aid,component:n.component_id,uri:n.aspace_uri}: {})};}};
}
