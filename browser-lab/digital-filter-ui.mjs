import {MODES} from './online-discovery.mjs';
const $=id=>document.getElementById(id);
export function digitalMode(id){return $(id).checked?$(id+'Mode').value:'any';}
export function setDigitalMode(id,mode='any'){
 const select=$(id+'Mode');if(MODES.includes(mode)&&select.disabled)throw Error('Online Discovery Register nicht verfügbar – Filter nicht ausgeführt');
 $(id).checked=mode!=='any';select.value=MODES.includes(mode)?mode:'only';
}
export function digitalQuery(id){const mode=digitalMode(id);return {digital_only:mode==='only',...(MODES.includes(mode)?{digital_mode:mode}:{})};}
export function configureDiscovery(status){
 for(const id of ['archiveDigitalOnly','digitalOnly','timelineDigitalOnly']){
  const select=$(id+'Mode');if(select.value!=='only')$(id).checked=false;select.disabled=!status.available;select.parentElement.hidden=!status.available;select.value='only';
 }
 $('discoveryStatus').textContent=status.available?`Online Discovery Register · ${status.version} · Beobachtungsstand ${status.snapshot.finished_utc.slice(0,10)} · ${status.counts.snapshot_online_nodes.toLocaleString('de-DE')} Online-Nachweise. Keine Live-Verfügbarkeitsprüfung.`:status.error?'Online Discovery Register nicht verfügbar: '+status.error+'; bisherige METS-Recherche bleibt möglich.':'Kein passendes Online Discovery Register für diesen Katalog; bisherige METS-Recherche bleibt möglich.';
 $('discoveryStatus').dataset.available=String(status.available);
}
export function setupDigitalSelect(id,onChange){$(id+'Mode').onchange=()=>{$(id).checked=true;onChange?.();};}
