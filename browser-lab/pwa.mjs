const $=id=>document.getElementById(id);
const commit=info=>/^[0-9a-f]{40}$/i.test(info?.toolkitCommit||'')?info.toolkitCommit.toLowerCase():null;
export async function setupPwa(buildInfo){
 const status=$('pwaStatus'), update=$('pwaUpdate'), versionStatus=$('appUpdateStatus');
 let reg,checking=false;
 const local=await buildInfo, localCommit=commit(local);
 $('appBuild').textContent=localCommit?'· Build '+localCommit.slice(0,7):'· Build unbekannt';
 if(localCommit)$('appBuild').title=localCommit;
 const network=()=>{$('networkStatus').textContent=navigator.onLine?'Netzwerk laut Browser verfügbar':'Browser meldet offline';if(!navigator.onLine)versionStatus.textContent='Offline – veröffentlichter Stand nicht überprüfbar.';};
 async function checkPublished(requestUpdate=false){
  if(checking)return;
  if(!navigator.onLine){network();return;}
  checking=true;update.disabled=true;versionStatus.textContent='Veröffentlichten Stand prüfen …';
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),10000);
  try{
   // The service worker allowlists exact shell URLs. A query URL bypasses its
   // cached build-info; no catalogue or private research data is transferred.
   const url=new URL('./build-info.json',location.href);url.searchParams.set('rac-update',String(Date.now()));
   const response=await fetch(url,{cache:'no-store',signal:controller.signal});if(!response.ok)throw Error('HTTP '+response.status);
   const remote=commit(await response.json());if(!remote||!localCommit)throw Error('Missing build identity');
   versionStatus.textContent=remote===localCommit?'App entspricht dem veröffentlichten Build.':`Anderer Build verfügbar (${remote.slice(0,7)}). Update prüfen; danach alle App-Fenster und Tabs schließen und erneut öffnen.`;
   if(requestUpdate&&reg)try{await reg.update();}catch{versionStatus.textContent+=' Update konnte nicht geladen werden.';}
  }catch{versionStatus.textContent='Veröffentlichter Stand nicht überprüfbar – lokale App bleibt erhalten.';}
  finally{clearTimeout(timeout);checking=false;update.disabled=false;if(reg?.waiting)versionStatus.textContent='Update bereit – alle App-Fenster und Tabs dieser App schließen, dann erneut öffnen.';else if(!navigator.onLine)network();}
 }
 addEventListener('online',()=>{network();checkPublished();});addEventListener('offline',network);network();
 update.onclick=()=>checkPublished(true);update.disabled=false;
 if(!isSecureContext||!('serviceWorker' in navigator)){status.textContent='Offline-App in diesem Browser nicht verfügbar.';void checkPublished();return;}
 try{
  reg=await navigator.serviceWorker.register('./sw.js',{scope:'./',updateViaCache:'none'});
  const show=()=>{const waiting=reg.waiting;status.textContent=waiting?'Update bereit – alle App-Fenster schließen und erneut öffnen.':navigator.serviceWorker.controller?'Offline-Anwendung bereit.':reg.installing?'Offline-Anwendung wird geprüft und gespeichert …':'Offline-Anwendung noch nicht aktiv.';if(waiting)versionStatus.textContent='Update bereit – alle App-Fenster und Tabs dieser App schließen, dann erneut öffnen.';};
  const track=()=>{const w=reg.installing;if(w)w.addEventListener('statechange',()=>{show();if(w.state==='redundant'&&!navigator.serviceWorker.controller)status.textContent='Offline-Installation fehlgeschlagen; online erneut versuchen.';});show();};
  reg.addEventListener('updatefound',track);navigator.serviceWorker.addEventListener('controllerchange',show);track();
 }catch(e){status.textContent='Offline-App nicht verfügbar: '+String(e.message||e);}
 await checkPublished();
 if(reg?.waiting)versionStatus.textContent='Update bereit – alle App-Fenster und Tabs dieser App schließen, dann erneut öffnen.';
}
