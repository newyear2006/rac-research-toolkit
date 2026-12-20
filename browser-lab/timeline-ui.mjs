import {SCALES,validDay,panAnchor,eventWindow} from './timeline.mjs';
const $=id=>document.getElementById(id), num=n=>n.toLocaleString('de-DE');
const tracks=[['exact','Einzeltage'],['contained','Enthaltene Intervalle'],['overlap_only','Nur überlappend']];
export function createTimeline(rpc,act,transfer){
 let anchor='1920-01-01', result=null, selected=null, applied=null, enabled=false;
 const chart=$('timelineChart'), status=$('timelineStatus');
 function clear(){result=null;selected=null;applied=null;chart.replaceChildren();$('timelineRange').textContent='';$('timelineDetail').textContent='';$('timelineUnknown').textContent='';$('timelineUseBin').disabled=true;$('timelineUseEvent').disabled=true;}
 function reset(available){enabled=available;clear();status.textContent=available?'Zeitachse wird vorbereitet …':'Benötigt einen geöffneten Schema-2-Katalog.';}
 function getWindow(){const day=$('timelineEvent').value;if(!day)return null;if(!$('timelineBefore').value||!$('timelineAfter').value)throw Error('Missing event window');return eventWindow(day,Number($('timelineBefore').value),Number($('timelineAfter').value));}
 function label(bin,scale){return scale==='day'?bin.from.slice(8)+'.'+bin.from.slice(5,7)+'.':scale==='month'?bin.from.slice(0,7):scale==='decade'?bin.from.slice(0,4)+'–'+bin.to.slice(0,4):bin.from.slice(0,4);}
 function draw(){chart.replaceChildren();if(!result)return;const w=applied.window;const maxima=tracks.map(([key])=>Math.max(0,...result.bins.map(b=>b[key])));
  const legend=$('timelineScales');legend.textContent=tracks.map(([key,name],i)=>`${name}: 0–${num(maxima[i])}`).join(' · ');
  $('timelineRange').textContent=`${result.bins[0].from} bis ${result.bins.at(-1).to} · ${num(result.bins.length)} Zeitabschnitte`;
  chart.style.setProperty('--bins',result.bins.length);
  result.bins.forEach((b,i)=>{const btn=document.createElement('button');btn.type='button';btn.className='timeline-bin';btn.dataset.index=i;btn.setAttribute('aria-pressed',String(selected===i));btn.classList.toggle('event-window',!!w&&b.from<=w.to&&b.to>=w.from);btn.classList.toggle('event-day',!!applied.event&&b.from<=applied.event&&b.to>=applied.event);btn.title=`${b.from} – ${b.to}: ${num(b.total)} insgesamt; ${tracks.map(([k,n])=>n+': '+num(b[k])).join(', ')}`;btn.setAttribute('aria-label',btn.title);
   tracks.forEach(([key],j)=>{const lane=document.createElement('span');lane.className='timeline-lane';const bar=document.createElement('span');bar.className='timeline-bar '+key;bar.style.height=`${100*b[key]/Math.max(1,maxima[j])}%`;if(b[key])bar.style.minHeight='2px';lane.append(bar);btn.append(lane);});const text=document.createElement('span');text.className='timeline-label';text.textContent=label(b,applied.scale);btn.append(text);btn.onclick=()=>{selected=i;drawSelection();};chart.append(btn);});
  $('timelineUnknown').textContent=`${num(result.unknown)} Archivbeschreibungen ohne gültige eigene Datierung im gewählten Suchumfang (gesamter Katalog, nicht nur Zeitfenster).`;drawSelection();
 }
 function drawSelection(){const b=selected===null?null:result?.bins[selected];for(const btn of chart.children)btn.setAttribute('aria-pressed',String(Number(btn.dataset.index)===selected));$('timelineDetail').textContent=b?`${b.from} – ${b.to}: ${num(b.total)} Treffer insgesamt · ${num(b.exact)} Einzeltage · ${num(b.contained)} weitere enthaltene Intervalle · ${num(b.overlap_only)} nur überlappend.`:'Zeitabschnitt auswählen.';$('timelineUseBin').disabled=!b;$('timelineUseEvent').disabled=!applied?.window;}
 async function refresh(){if(!enabled)return;clear();status.textContent='Zeitachse wird berechnet …';try{const scale=$('timelineScale').value, event=$('timelineEvent').value,window=getWindow();const query=$('timelineQuery').value, search_scope=query.trim()?$('timelineScope').value:'legacy', phrase=$('timelinePhrase').checked,include_resources=$('timelineResources').checked;const r=await rpc('timelineQuery',{anchor,scale,query,phrase,include_resources,search_scope});if(!enabled)return;result=r;applied={scale,event,window,query,phrase,include_resources,search_scope};selected=r.bins.findIndex(b=>b.from<=anchor&&b.to>=anchor);if(selected<0)selected=0;draw();status.textContent=`Zeitachse bereit · ${num(r.ms)} ms (SQLite-Abfragen)`;}catch(e){clear();status.textContent=enabled?'Zeitachse konnte nicht berechnet werden. Bitte Eingaben prüfen und erneut versuchen.':'Benötigt einen geöffneten Schema-2-Katalog.';}}
 const run=fn=>act('timeline',async()=>{fn?.();await refresh();});
 $('timelineScope').onchange=()=>{if($('timelineScope').value==='global')$('timelineResources').checked=true;clear();status.textContent='Eingaben geändert – Zeitachse neu berechnen.';};
 $('timelineForm').onsubmit=e=>{e.preventDefault();run(()=>{const event=$('timelineEvent').value;if(event&&validDay(event))anchor=event;});};
 $('timelineScale').onchange=()=>run(()=>{const b=result?.bins[selected];if(b)anchor=applied?.event&&b.from<=applied.event&&b.to>=applied.event?applied.event:b.from;});
 $('timelinePrev').onclick=()=>run(()=>{anchor=panAnchor(anchor,$('timelineScale').value,-1);});$('timelineNext').onclick=()=>run(()=>{anchor=panAnchor(anchor,$('timelineScale').value,1);});
 $('timelineZoom').onclick=()=>run(()=>{const b=result?.bins[selected];if(b)anchor=applied?.event&&b.from<=applied.event&&b.to>=applied.event?applied.event:b.from;const i=SCALES.indexOf($('timelineScale').value);$('timelineScale').value=SCALES[Math.min(i+1,SCALES.length-1)];});
 for(const id of ['timelineScope','timelineQuery','timelinePhrase','timelineResources','timelineEvent','timelineBefore','timelineAfter'])$(id).addEventListener('input',()=>{clear();status.textContent='Eingaben geändert – Zeitachse neu berechnen.';});
 function use(range){if(!applied||!range)return;transfer({...applied,...range,mode:$('timelineMatch').value});}
 $('timelineUseBin').onclick=()=>use(result?.bins[selected]);$('timelineUseEvent').onclick=()=>use(applied?.window);
 return {reset,refresh};
}
