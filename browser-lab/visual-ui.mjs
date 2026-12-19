import {visualModel,treemap,sunburst,annulus,sectorStyle} from './visual-layout.mjs';
const $=id=>document.getElementById(id);
const colors=['#267568','#426f9d','#9a602b','#82568c','#587a40','#a04f57','#517987','#77663d'];
const svg=(tag,attrs={})=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;};
const count=n=>n.toLocaleString('de-DE');
export function createVisual(){
 const chart=$('visualChart'),picker=$('visualNode'),detail=$('visualDetail'),summary=$('visualCount');
 let model=visualModel([]),nodes=new Map(),shapes=new Map(),selected='',mode='treemap',previous=[];
 const disabled=()=>$('explorerControls').disabled;
 function describe(key){const n=nodes.get(key);detail.textContent=n?`${n.name} · ${n.id!==undefined?`Findbuch ${n.aid} · Ebene ${n.level||'unbekannt'} · `:''}${count(n.value)} von ${count(model.value)} sichtbaren Archivbeschreibungen (${(100*n.value/model.value).toLocaleString('de-DE',{maximumFractionDigits:2})} %).`:'Keine Auswahl.';}
 function select(key){if(!nodes.has(key))key='';selected=key;picker.value=key;chart.querySelector('.visual-selection-outline')?.remove();for(const [k,shape] of shapes){shape.setAttribute('aria-pressed',String(k===key));shape.classList.toggle('is-selected',k===key);if(k===key&&shape.localName==='path')chart.append(svg('path',{d:shape.getAttribute('d'),class:'visual-selection-outline','aria-hidden':'true'}));}describe(key);}
 function shape(node,tag,attrs,color){
  const e=svg(tag,{...attrs,fill:color,'data-node-key':node.key,role:'button','aria-label':`${node.name}: ${count(node.value)} Archivbeschreibungen`,tabindex:-1});
  // Retain native titles alongside the readable panel and native keyboard selector.
  const title=svg('title');title.textContent=`${node.name} · ${node.aid} · ${count(node.value)}`;e.append(title);
  e.addEventListener('pointerenter',()=>{if(!disabled())describe(node.key);});e.addEventListener('pointerleave',()=>describe(selected));
  e.addEventListener('focus',()=>{if(!disabled())describe(node.key);});e.addEventListener('blur',()=>describe(selected));
  e.addEventListener('click',()=>{if(!disabled())select(node.key);});
  e.addEventListener('keydown',event=>{if(!disabled()&&['Enter',' '].includes(event.key)){event.preventDefault();select(node.key);}});
  shapes.set(node.key,e);chart.append(e);return e;
 }
 function draw(){
  chart.replaceChildren();shapes=new Map();
  $('visualTreemap').setAttribute('aria-pressed',String(mode==='treemap'));$('visualSunburst').setAttribute('aria-pressed',String(mode==='sunburst'));
  chart.setAttribute('aria-label',mode==='treemap'?'Treemap der sichtbaren Zeilen':'Sunburst der sichtbaren Zeilen');
  if(mode==='treemap')treemap(model).forEach((g,i)=>{
   const color=colors[i%colors.length];
   for(const c of g.children)shape(c.node,'rect',{x:c.x,y:c.y,width:c.w,height:c.h},color);
   // A group outline is an independent target; the native selector also exposes all groups.
   shape(g.node,'rect',{x:g.x,y:g.y,width:g.w,height:g.h,'pointer-events':'stroke'},'none').classList.add('visual-group');
   if(g.w>=85&&g.h>=26){const label=svg('text',{x:g.x+6,y:g.y+18,'pointer-events':'none',class:'visual-label'});label.textContent=g.node.aid;chart.append(label);}
  });
  else sunburst(model).forEach((g,i)=>{
   const color=colors[i%colors.length];shape(g.node,'path',{d:annulus(g.start,g.end,45,104),style:sectorStyle(g.start,g.end,45)},color);
   for(const c of g.children)shape(c.node,'path',{d:annulus(c.start,c.end,106,196),style:sectorStyle(c.start,c.end,106)},color);
  });
  select(selected);
 }
 function setRows(rows,force=false){
  if(!force&&previous.length===rows.length&&previous.every((r,i)=>r===rows[i]))return;
  previous=rows.slice();model=visualModel(rows);nodes=new Map();picker.replaceChildren(new Option('Eintrag wählen …',''));
  for(const g of model.children){nodes.set(g.key,g);picker.add(new Option(`${g.name} (${count(g.value)})`,g.key));for(const n of g.children){nodes.set(n.key,n);picker.add(new Option(`↳ ${n.name} · ${n.aid} · ${n.id}`,n.key));}}
  summary.textContent=`${count(model.value)} sichtbare Archivbeschreibungen · ${count(model.children.length)} Findbücher in dieser Ansicht`;
  $('visualEmpty').hidden=model.value>0;chart.toggleAttribute("hidden",!model.value);picker.disabled=!model.value;$('visualTreemap').disabled=!model.value;$('visualSunburst').disabled=!model.value;
  if(force)selected='';draw();
 }
 picker.onchange=()=>select(picker.value);
 $('visualTreemap').onclick=()=>{mode='treemap';draw();};$('visualSunburst').onclick=()=>{mode='sunburst';draw();};
 setRows([],true);return {setRows,reset:()=>setRows([],true)};
}
