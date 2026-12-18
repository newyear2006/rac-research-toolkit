#!/usr/bin/env python3
"""Probe actual public Pages origin. CORS failure is evidence, not a workflow error."""
import argparse,json,time,re
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--expect-mirror',action='store_true');p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
u=urlparse(a.url);assert u.scheme=='https' and u.hostname=='newyear2006.github.io' and u.path.rstrip('/')=='/rac-research-toolkit','Unexpected Pages origin (custom domains need explicit review)'
result={'origin':u.scheme+'://'+u.netloc,'site':a.url,'status':'failed'}
messages=[]
def redact(s):return re.sub(r'(https?://[^\s\"\'<>?]+)\?[^\s\"\'<>]*',r'\1?[redacted]',str(s))
try:
 with sync_playwright() as pw:
  with pw.chromium.launch() as browser:
   page=browser.new_page();page.on('console',lambda msg:messages.append({'kind':'console','type':msg.type,'text':redact(msg.text)[:2000]}) if len(messages)<100 else None);page.on('requestfailed',lambda req:messages.append({'kind':'requestfailed','url':req.url.split('?')[0],'failure':req.failure}) if len(messages)<100 else None);response=page.goto(a.url,timeout=60000);assert response and response.ok
   page.wait_for_function("document.querySelector('#catalogue').textContent.startsWith('catalogue-')",timeout=60000)
   page.locator('#cors').click();page.wait_for_function("document.querySelector('#corsResult').textContent.includes('results')",timeout=120000)
   result={**result,'status':'completed','probes':json.loads(page.locator('#corsResult').inner_text()),'labStatus':page.locator('#status').inner_text()}
   if a.expect_mirror:
    mirrors=[x for x in result['probes']['results'] if x['label']=='Same-origin Pages ZIP Range GET']
    if len(mirrors)!=1 or not mirrors[0].get('ok') or not mirrors[0].get('zipMagic'):
     result['status']='mirror-probe-failed';raise RuntimeError('Expected Pages ZIP mirror did not return ZIP bytes')
finally:
 result['browserDiagnostics']=messages
 (a.out/'pages-cors.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
