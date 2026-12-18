const $=id=>document.getElementById(id);
export async function setupPwa(){
 const status=$('pwaStatus'), update=$('pwaUpdate');
 const network=()=>{$('networkStatus').textContent=navigator.onLine?'Netzwerk laut Browser verfügbar':'Browser meldet offline';};
 addEventListener('online',network);addEventListener('offline',network);network();
 if(!isSecureContext||!('serviceWorker' in navigator)){status.textContent='Offline-App in diesem Browser nicht verfügbar.';return;}
 try{
  const reg=await navigator.serviceWorker.register('./sw.js',{scope:'./',updateViaCache:'none'});
  const show=()=>{const waiting=reg.waiting;status.textContent=waiting?'Update bereit – alle App-Fenster schließen und erneut öffnen.':navigator.serviceWorker.controller?'Offline-Anwendung bereit.':reg.installing?'Offline-Anwendung wird geprüft und gespeichert …':'Offline-Anwendung noch nicht aktiv.';};
  const track=()=>{const w=reg.installing;if(w)w.addEventListener('statechange',()=>{show();if(w.state==='redundant'&&!navigator.serviceWorker.controller)status.textContent='Offline-Installation fehlgeschlagen; online erneut versuchen.';});show();};
  reg.addEventListener('updatefound',track);navigator.serviceWorker.addEventListener('controllerchange',show);track();update.disabled=false;
  update.onclick=async()=>{update.disabled=true;try{await reg.update();show();}catch{status.textContent='Updateprüfung nicht möglich; lokale Anwendung bleibt erhalten.';}finally{update.disabled=false;}};
 }catch(e){status.textContent='Offline-App nicht verfügbar: '+String(e.message||e);}
}
