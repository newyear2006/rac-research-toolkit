#!/usr/bin/env python3
"""Probe actual public Pages origin. CORS failure is evidence, not a workflow error."""
import argparse,json,time
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
u=urlparse(a.url);assert u.scheme=='https' and u.hostname=='newyear2006.github.io' and u.path.rstrip('/')=='/rac-research-toolkit','Unexpected Pages origin (custom domains need explicit review)'
result={'origin':u.scheme+'://'+u.netloc,'site':a.url,'status':'failed'}
try:
 with sync_playwright() as pw:
  with pw.chromium.launch() as browser:
   page=browser.new_page();response=page.goto(a.url,timeout=60000);assert response and response.ok
   page.wait_for_function("document.querySelector('#catalogue').textContent.includes('catalogue-2026-12-18-v1')",timeout=60000)
   page.locator('#cors').click();page.wait_for_function("document.querySelector('#corsResult').textContent.includes('results')",timeout=120000)
   result={'status':'completed','probes':json.loads(page.locator('#corsResult').inner_text()),'labStatus':page.locator('#status').inner_text()}
finally:
 (a.out/'pages-cors.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
