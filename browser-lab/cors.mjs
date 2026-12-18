const base='https://api.github.com/repos/newyear2006/rac-research-data/releases';
export const directURL=(tag,file='catalogue.sqlite.zip')=>`https://github.com/newyear2006/rac-research-data/releases/download/${tag}/${file}`;
const publicURL=u=>{const x=new URL(u);return x.origin+x.pathname;};
// Never automatically consume a large response. Range may be ignored; abort after first chunk.
async function probe(label,url,{method='GET',headers={},range=false,small=false}={}){
 const t=performance.now(), controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);let reader;
 try{
  const r=await fetch(url,{method,headers:range?{...headers,Range:'bytes=0-63'}:headers,mode:'cors',credentials:'omit',cache:'no-store',signal:controller.signal});
  const out={label,method,url:publicURL(url),ok:r.ok,status:r.status,type:r.type,redirected:r.redirected,finalURL:publicURL(r.url),contentType:r.headers.get('content-type'),contentLength:r.headers.get('content-length'),contentRange:r.headers.get('content-range'),acceptRanges:r.headers.get('accept-ranges'),readBytes:0};
  if(method!=='HEAD'&&r.body){reader=r.body.getReader();const first=await reader.read();out.readBytes=first.value?.length||0;out.zipMagic=first.value?.[0]===80&&first.value?.[1]===75;out.rangeHonored=r.status===206;}
  out.ms=Math.round(performance.now()-t);return out;
 }catch(e){return {label,method,url:publicURL(url),ok:false,error:String(e.message||e),ms:Math.round(performance.now()-t),note:'Fetch failure alone cannot distinguish CORS, network, DNS or timeout'};}
 finally{controller.abort();if(reader)await reader.cancel().catch(()=>{});clearTimeout(timeout);}
}
export async function corsTests(tag,mirrorURL=null){
 const apiURL=`${base}/tags/${tag}`, result=[], direct=directURL(tag);let assetURL=null;
 try{const r=await fetch(apiURL,{credentials:'omit',cache:'no-store',signal:AbortSignal.timeout(15000),headers:{Accept:'application/vnd.github+json'}});if(!r.ok)throw Error('HTTP '+r.status);const j=await r.json();const a=j.assets?.find(a=>a.name==='catalogue.sqlite.zip');if(a&&Number.isSafeInteger(a.id))assetURL=`${base}/assets/${a.id}`;result.push({label:'REST release metadata',ok:true,status:r.status,immutable:j.immutable??null,assetId:a?.id??null,digest:a?.digest??null});}catch(e){result.push({label:'REST release metadata',ok:false,error:String(e.message||e)});}
 result.push(await probe('Direct manifest GET',directURL(tag,'catalogue-manifest.json'),{small:true}));
 result.push(await probe('Direct ZIP HEAD',direct,{method:'HEAD'}));
 result.push(await probe('Direct ZIP Range GET',direct,{range:true}));
 if(assetURL)result.push(await probe('REST asset octet-stream Range GET',assetURL,{range:true,headers:{Accept:'application/octet-stream'}}));
 if(mirrorURL)result.push(await probe('Same-origin Pages ZIP Range GET',mirrorURL,{range:true}));
 return {origin:location.origin,testedAt:new Date().toISOString(),results:result,assetURL,note:'Range probes stop after first chunk; actual transport bytes may exceed readBytes. No automatic full download. Null headers may be hidden by CORS.'};
}
