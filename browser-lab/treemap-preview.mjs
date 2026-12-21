// SPDX-License-Identifier: AGPL-3.0-only
// Bundled demo or manually assigned local photo. No remote media URL is fetched.
export const DEMO_ASSETS=Object.freeze(['preview-demo-landscape.svg','preview-demo-portrait.svg','preview-demo-document.svg']);
const NS='http://www.w3.org/2000/svg';
const svg=(tag,attrs={})=>{const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));return el;};
export const demoAsset=id=>DEMO_ASSETS[((id%DEMO_ASSETS.length)+DEMO_ASSETS.length)%DEMO_ASSETS.length];

// Rank by actually visible CSS pixels, not catalogue weight or SVG units alone.
export function rankPreviewTiles(tiles,box,viewport,{minWidth=88,minHeight=64,max=12}={}){
 if(!(box.width>0&&box.height>0&&viewport.width>0&&viewport.height>0))return [];
 const scale=Math.min(box.width/800,box.height/420),left=box.left+(box.width-800*scale)/2,top=box.top+(box.height-420*scale)/2;
 return tiles.map(tile=>{
  const x=left+tile.x*scale,y=top+tile.y*scale,w=tile.w*scale,h=tile.h*scale;
  const vw=Math.max(0,Math.min(x+w,viewport.width)-Math.max(x,0)),vh=Math.max(0,Math.min(y+h,viewport.height)-Math.max(y,0));
  return {tile,vw,vh,area:vw*vh};
 }).filter(t=>t.vw>=minWidth&&t.vh>=minHeight).sort((a,b)=>b.area-a.area||a.tile.id-b.tile.id).slice(0,max).map(t=>t.tile);
}

// Replacing a batch cancels waiting work and aborts active work. A late result
// cannot paint an old view, even when the underlying loader ignores abort.
// Active slots remain occupied until the old promise actually settles.
export function createPreviewQueue({load,onResult=()=>{},onError=()=>{},onChange=()=>{},delay=300,limit=2}={}){
 let generation=0,timer=null,pending=[],active=new Set(),waiting=false;
 const stats={started:0,completed:0,failed:0,aborted:0,discarded:0};
 const state=()=>({...stats,active:active.size,queued:pending.length});
 const notify=()=>onChange(state());
 function pump(){
  if(waiting)return;
  while(active.size<limit&&pending.length){
   const job=pending.shift(),token=generation,controller=new AbortController(),slot={controller};active.add(slot);stats.started++;
   Promise.resolve().then(()=>{controller.signal.throwIfAborted();return load(job,controller.signal);}).then(value=>{
    if(token!==generation||controller.signal.aborted){stats.discarded++;return;}
    stats.completed++;onResult(job,value);
   },error=>{
    if(token!==generation||controller.signal.aborted){stats.discarded++;return;}
    stats.failed++;onError(job,error);
   }).finally(()=>{active.delete(slot);pump();notify();});
  }
  notify();
 }
 function replace(jobs){
  generation++;clearTimeout(timer);timer=null;pending=jobs.slice();waiting=!!pending.length;
  for(const slot of active)if(!slot.controller.signal.aborted){slot.controller.abort();stats.aborted++;}
  if(waiting)timer=setTimeout(()=>{timer=null;waiting=false;pump();},delay);
  notify();
 }
 return {replace,cancel:()=>replace([]),state};
}

// Only fixed, bundled same-origin assets can reach this loader. The app shell
// already caches these three tiny files; Web Locks serializes actual reads
// across same-origin tabs when available. No persistent media cache yet.
export async function loadDemoAsset(name,signal,{fetcher=globalThis.fetch,locks=globalThis.navigator?.locks}={}){
 if(!DEMO_ASSETS.includes(name))throw Error('Not a bundled demo asset');
 const url=new URL(name,import.meta.url);
 async function read(){
  signal.throwIfAborted();const response=await fetcher(url,{signal,credentials:'same-origin',redirect:'error'});
  if(!response.ok||!/^image\/svg\+xml(?:;|$)/i.test(response.headers.get('content-type')||''))throw Error('Demo image unavailable');
  const text=await response.text();signal.throwIfAborted();
  if(!text||text.length>32768)throw Error('Unexpected demo image size');
  const uri='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(text);
  if(typeof Image!=='undefined'){const img=new Image();img.src=uri;await img.decode();signal.throwIfAborted();}
  return uri;
 }
 return locks?locks.request('rac-demo-preview-v1:'+new URL('./',import.meta.url).href,{signal},read):read();
}

export function createTreemapPreview(chart,checkbox,status,pilot=null){
 const cache=new Map(),failed=new Set();let tiles=[],painted=new Map(),defs=null,signature='',frame=0,mode='treemap',revision=0,cacheHits=0;
 let eligible=[],screenScale=1;
 const local=()=>!!pilot?.enabled(),enabled=()=>local()||checkbox.checked;
 const assetFor=t=>local()?(pilot.photo(t)?`pilot:${pilot.photo(t).candidate.id}`:null):demoAsset(t.id);
 const queue=createPreviewQueue({load:(job,signal)=>{signal.throwIfAborted();return job.photo?job.photo.uri:loadDemoAsset(job.asset,signal);},onResult:(job,uri)=>{if(!job.photo)cache.set(job.asset,uri);for(const tile of eligible)if(assetFor(tile)===job.asset)paint(tile,uri,job.photo);},onError:job=>failed.add(job.asset),onChange:report});
 function report(s=queue.state()){
  const isEnabled=enabled()&&mode==='treemap';
  const missing=eligible.filter(t=>failed.has(assetFor(t))).length;
  Object.assign(status.dataset,{enabled:String(isEnabled),eligible:String(eligible.length),painted:String(painted.size),active:String(s.active),queued:String(s.queued),started:String(s.started),aborted:String(s.aborted),failed:String(s.failed),cacheHits:String(cacheHits)});
  status.textContent=isEnabled?`${local()?'LOKALE FOTOS – manuell zugeordnete Quellenbeispiele aus dem Teilbaum.':'TESTBILDER – keine historischen Originale.'} ${painted.size} Kacheln bebildert · ${s.active+s.queued} Ladeaufträge · ${missing} Vorschauen nicht verfügbar · ${cacheHits} lokale Wiederverwendungen.`:'Bildmodus aus – keine Vorschauabrufe.';
 }
 function paint(tile,uri,photo=null){
  if(painted.has(tile.id)||!tile.shape.isConnected||!enabled()||mode!=='treemap')return;
  if(!defs){defs=svg('defs',{'data-demo-defs':'','aria-hidden':'true'});chart.prepend(defs);}
  const id=`rac-demo-${revision}-${tile.id}`,pattern=svg('pattern',{id,patternUnits:'userSpaceOnUse',x:tile.x,y:tile.y,width:tile.w,height:tile.h,viewBox:`0 0 ${tile.w} ${tile.h}`,preserveAspectRatio:'none'});
  // All bundled fixtures have a 320:220 intrinsic ratio. Explicitly cover
  // the tile, including SVG images whose internal viewBox would letterbox.
  const iw=photo?.width??320,ih=photo?.height??220,scale=photo?Math.min(tile.w/iw,tile.h/ih):Math.max(tile.w/iw,tile.h/ih),w=iw*scale,h=ih*scale;
  const watermark=svg('text',{x:6,y:tile.h-8,class:'demo-preview-watermark','aria-hidden':'true'});watermark.textContent=photo?'LOKAL':'TESTBILD';
  pattern.append(svg('rect',{width:tile.w,height:tile.h,fill:tile.color}),svg('image',{x:(tile.w-w)/2,y:(tile.h-h)/2,width:w,height:h,href:uri,preserveAspectRatio:'none'}),svg('rect',{width:tile.w,height:tile.h,fill:'#07111c',opacity:'.32'}),watermark);
  defs.append(pattern);tile.shape.setAttribute('fill',`url(#${id}) ${tile.color}`);const nativeTitle=tile.shape.querySelector('title'),oldTitle=nativeTitle?.textContent;if(photo){tile.shape.dataset.pilotPreview=String(photo.candidate.id);if(nativeTitle)nativeTitle.textContent+=` · Bildbeispiel: ${photo.candidate.title} (${photo.candidate.url})`; }else tile.shape.dataset.demoPreview=demoAsset(tile.id);painted.set(tile.id,{tile,pattern,watermark,nativeTitle,oldTitle});resizeCaption(tile,watermark);
 }
 // Keep demo captions at about 12 CSS px even when the SVG shrinks on mobile.
 // The native full title and selector are unchanged. Restore original labels on off.
 function resizeCaption(tile,watermark){
  const scale=screenScale;if(!(scale>0))return;
  watermark.style.fontSize=`${10/scale}px`;watermark.style.strokeWidth=`${1.5/scale}px`;watermark.setAttribute('x',5/scale);watermark.setAttribute('y',tile.h-5/scale);
  const caption=tile.caption;if(!caption)return;
  caption.style.fontSize=`${12/scale}px`;caption.style.strokeWidth=`${2.5/scale}px`;caption.setAttribute('x',tile.x+5/scale);caption.setAttribute('y',tile.y+16/scale);
  const chars=Array.from(tile.title),capacity=Math.max(1,Math.floor((tile.w*scale-12)/7));caption.textContent=chars.length<=capacity?tile.title:chars.slice(0,capacity-1).join('')+'…';
  // Fit wide glyphs too without changing geometry or hit targets.
  while(caption.getComputedTextLength()>(tile.w-10/scale)&&caption.textContent.length>1)caption.textContent=Array.from(caption.textContent).slice(0,-2).join('')+'…';
 }
 function unpaint(id){const entry=painted.get(id);if(!entry)return;const {tile,pattern,nativeTitle,oldTitle}=entry;tile.shape.setAttribute('fill',tile.color);delete tile.shape.dataset.demoPreview;delete tile.shape.dataset.pilotPreview;if(nativeTitle)nativeTitle.textContent=oldTitle;pattern.remove();if(tile.caption){tile.caption.removeAttribute('style');tile.caption.setAttribute('x',tile.x+5);tile.caption.setAttribute('y',tile.y+18);tile.caption.textContent=tile.originalLabel;}painted.delete(id);}
 function clearPaint(){for(const id of painted.keys())unpaint(id);defs?.remove();defs=null;}
 function cancel(){signature='';eligible=[];queue.cancel();clearPaint();report();}
 function refresh(){
  frame=0;const box=chart.getBoundingClientRect();screenScale=Math.min(box.width/800,box.height/420);
  const next=enabled()&&mode==='treemap'&&!document.hidden&&!chart.hidden?rankPreviewTiles(tiles.filter(t=>assetFor(t)),box,{width:window.innerWidth,height:window.innerHeight}):[];
  const ids=new Set(next.map(t=>t.id));for(const [id,entry] of painted){if(ids.has(id))resizeCaption(entry.tile,entry.watermark);else unpaint(id);}
  const key=next.map(t=>`${t.id}:${assetFor(t)}`).join(',');if(key===signature)return;signature=key;eligible=next;
  const jobs=new Map();for(const t of next){if(painted.has(t.id))continue;const asset=assetFor(t),photo=local()?pilot.photo(t):null;if(!photo&&cache.has(asset)){cacheHits++;paint(t,cache.get(asset));}else if(!failed.has(asset))jobs.set(asset,{asset,photo});}
  queue.replace([...jobs.values()]);report();
 }
 function schedule(){if(!frame)frame=requestAnimationFrame(refresh);}
 checkbox.addEventListener('change',()=>{cancel();schedule();});
 window.addEventListener('scroll',schedule,{passive:true,capture:true});window.addEventListener('resize',schedule,{passive:true});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel();else schedule();});
 window.addEventListener('pagehide',cancel);window.addEventListener('pageshow',schedule);
 if(typeof ResizeObserver==='function')new ResizeObserver(schedule).observe(chart);
 report();
 return {refresh(){cancel();schedule();},setTiles(next,chartMode){cancel();tiles=next;mode=chartMode;revision++;checkbox.disabled=mode!=='treemap'||!tiles.length;report();schedule();},cancel(){cancel();tiles=[];}};
}
