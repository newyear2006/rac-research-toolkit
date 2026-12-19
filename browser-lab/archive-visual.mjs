import {partition,annulus,sectorStyle,treemapLabel} from './visual-layout.mjs';
const $=id=>document.getElementById(id);
const colors=['#267568','#426f9d','#9a602b','#82568c','#587a40','#a04f57','#517987','#77663d'];
const count=n=>n.toLocaleString('de-DE');
const svg=(tag,attrs)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;};
export function createArchiveVisual(rpc,act){
 const chart=$('archiveChart'),picker=$('archiveNode'),status=$('archiveStatus'),detail=$('archiveDetail');
 let path=[],rows=[],total=0,mode='treemap',selected=null,loaded=false,generation=0;
 const disabled=()=>$('archiveControls').disabled;
 const label=n=>`${n.title||'(Ohne Titel)'} · ${n.aid} · ${count(n.value)} Beschreibungen${n.expandable?' · Untereinträge vorhanden':''}`;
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
  const e=svg(tag,{...attrs,fill:colors[index%colors.length],'data-archive-id':n.id,role:'button','aria-label':label(n),tabindex:-1});
  const title=svg('title',{});title.textContent=label(n);e.append(title);chart.append(e);
  e.onpointerenter=()=>{if(!disabled())describe(n);};e.onpointerleave=()=>describe(selected);
  e.onclick=()=>{if(!disabled()){select(n.id);openSelected();}};
  e.onkeydown=ev=>{if(!disabled()&&['Enter',' '].includes(ev.key)){ev.preventDefault();select(n.id);openSelected();}};
 }
 function draw(){
  chart.replaceChildren();chart.toggleAttribute('hidden',!rows.length);$('archiveTreemap').setAttribute('aria-pressed',String(mode==='treemap'));$('archiveSunburst').setAttribute('aria-pressed',String(mode==='sunburst'));
  $('archiveTreemap').disabled=!rows.length;$('archiveSunburst').disabled=!rows.length;
  if(mode==='treemap')partition(rows,0,0,800,420).forEach(({node:n,x,y,w,h},i)=>{shape(n,'rect',{x,y,width:w,height:h},i);const text=treemapLabel(n.title||n.aid,w,h);if(text){const t=svg('text',{x:x+5,y:y+18});t.textContent=text;chart.append(t);}});
  else{let a=-Math.PI/2;rows.forEach((n,i)=>{const b=i===rows.length-1?3*Math.PI/2:a+2*Math.PI*n.value/total;shape(n,'path',{d:annulus(a,b,52,196),style:sectorStyle(a,b,52)},i);a=b;});}
  select(selected?.id);
 }
 function breadcrumbs(){const out=$('archivePath');out.replaceChildren();for(const [i,n] of [{title:'Archiv-Root'},...path].entries()){const b=document.createElement('button');b.type='button';b.textContent=n.title||n.aid;b.disabled=i===path.length;if(b.disabled)b.setAttribute('aria-current','location');b.onclick=()=>navigate(path.slice(0,i));out.append(b);}}
 function reset(){generation++;path=[];rows=[];total=0;selected=null;loaded=false;picker.replaceChildren(new Option('Eintrag wählen …',''));status.textContent='Katalog öffnen, um das Archiv zu erkunden.';breadcrumbs();draw();$('archiveRoot').disabled=true;picker.disabled=true;}
 async function load(next){const token=++generation;status.textContent='Archivhierarchie wird geladen …';try{const r=await rpc('explore','hierarchy',next.at(-1)?.id??null);if(token!==generation)return;path=next;rows=r.children;total=r.total;selected=null;loaded=true;picker.replaceChildren(new Option('Eintrag wählen …',''));for(const n of rows)picker.add(new Option(label(n),String(n.id)));picker.disabled=!rows.length;$('archiveRoot').disabled=!path.length;breadcrumbs();draw();status.textContent=path.length?(rows.length?`${count(rows.length)} direkte Untereinträge · ${count(total)} Beschreibungen in ihren Teilbäumen`:'Keine weiteren Untereinträge.'): `${count(rows.length)} Findbücher · ${count(total)} Katalogbeschreibungen`;if(!rows.length&&r.current)detail.textContent=`${r.current.title} · ${r.current.aid} · ${r.current.level}`;}catch(e){if(token===generation)status.textContent='Archivhierarchie konnte nicht geladen werden: '+String(e.message||e);}}
 function navigate(next){return act('archive-visual',()=>load(next));}
 function openSelected(){if(selected&&!disabled())navigate([...path,selected]);}
 $('archiveTreemap').onclick=()=>{mode='treemap';draw();};$('archiveSunburst').onclick=()=>{mode='sunburst';draw();};$('archiveRoot').onclick=()=>navigate([]);picker.onchange=()=>select(Number(picker.value));$('archiveOpen').onclick=openSelected;
 // A failed automatic load can be retried through the navigation link.
 $('visualNav').addEventListener('click',()=>{if(!loaded&&!disabled())navigate([]);});
 reset();return {reset,start:()=>{reset();return load([]);}};
}
