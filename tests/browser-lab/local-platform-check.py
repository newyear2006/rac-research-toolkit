#!/usr/bin/env python3
"""No npm dependencies: verify real browser platform features on localhost without COOP/COEP."""
import base64, functools, http.server, io, json, os, threading, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]/'browser-lab'
class Handler(http.server.SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(root),**kwargs)
 def do_GET(self):
  if self.path=='/platform-test.html':
   self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b'<!doctype html><title>Platform test</title>')
  else:super().do_GET()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
buf=io.BytesIO();data=b'RAC sample'*300000
with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('catalogue.sqlite',data)
try:
 with sync_playwright() as pw:
  kwargs={'headless':True}
  if os.environ.get('CHROMIUM_PATH'):kwargs['executable_path']=os.environ['CHROMIUM_PATH']
  with pw.chromium.launch(**kwargs) as browser:
   page=browser.new_page();page.goto(f'http://127.0.0.1:{server.server_port}/platform-test.html')
   result=page.evaluate('''async ({zip,size})=>{
      const {catalogueStream}=await import('./zip.mjs'); const b=new Blob([Uint8Array.from(atob(zip),x=>x.charCodeAt(0))]);const bytes=new Uint8Array(await new Response(await catalogueStream(b,size)).arrayBuffer());
      const w=new Worker(URL.createObjectURL(new Blob([`onmessage=async()=>{try{const r=await navigator.storage.getDirectory(),f=await r.getFileHandle('platform-test',{create:true}),h=await f.createSyncAccessHandle();h.write(new Uint8Array([42]),{at:0});h.flush();h.close();const a=await f.createSyncAccessHandle(),b=new Uint8Array(1);a.read(b,{at:0});a.close();await r.removeEntry('platform-test');postMessage({ok:b[0]===42,locks:!!navigator.locks});}catch(e){postMessage({error:String(e)})}}`],{type:'text/javascript'})));const opfs=await new Promise(r=>{w.onmessage=e=>r(e.data);w.postMessage(null)});w.terminate();
      return {decompressedBytes:bytes.length,bytePatternOK:bytes.every((x,i)=>x==='RAC sample'.charCodeAt(i%10)),opfs,secure:isSecureContext,isolated:crossOriginIsolated,quota:await navigator.storage.estimate(),userAgent:navigator.userAgent};}''',{'zip':base64.b64encode(buf.getvalue()).decode(),'size':len(data)})
   print(json.dumps(result,indent=2));assert result['decompressedBytes']==len(data) and result['bytePatternOK'] and result['opfs']['ok'] and result['opfs']['locks'] and result['secure'] and not result['isolated']
finally:server.shutdown();server.server_close()
