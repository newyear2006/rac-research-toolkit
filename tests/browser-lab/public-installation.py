#!/usr/bin/env python3
"""Opt-in end-to-end installation from actual public Pages; one full catalogue download."""
import argparse,json,os,tempfile,time,traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
# Reuse evidence and operation-scoped wait logic from existing test script.
import importlib.util
spec=importlib.util.spec_from_file_location('browser_check',Path(__file__).with_name('browser-check.py'));mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
URL='https://newyear2006.github.io/rac-research-toolkit/'
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--commit',required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
manifest=json.loads((Path(__file__).resolve().parents[2]/'browser-lab/catalogue-manifest.json').read_text());ev=mod.Evidence(a.out);result={'status':'failed','site':URL,'expectedCommit':a.commit,'testToolkitCommit':os.environ.get('GITHUB_SHA')}
try:
 with tempfile.TemporaryDirectory() as t,sync_playwright() as pw:
  profile=Path(t)/'profile';t0=time.monotonic()
  with pw.chromium.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
   page=ctx.pages[0] if ctx.pages else ctx.new_page()
   with ev.watch(page):
    page.goto(URL,timeout=60000);ev.wait(page,'fresh-profile',"!document.querySelector('#auto').disabled",since=0)
    versions=json.loads(page.locator('#localVersions').text_content());assert not any(v['installed'] for v in versions)
    with page.expect_download() as dl:mod.reveal(page,'#report').click()
    initial=json.loads(Path(dl.value.path()).read_text());assert initial['build']['toolkitCommit']==a.commit,'Deployment commit mismatch';assert initial['catalogue']==manifest,'Published catalogue manifest changed'
    since=ev.event_count(page);t1=time.monotonic();page.locator('#auto').click();ev.wait(page,'public-full-download',"document.querySelector('#status').textContent==='Katalog geöffnet' && !document.querySelector('#auto').disabled",since=since,timeout=900000)
    first=json.loads(page.locator('#installation').text_content());assert first['downloadedBytes']==manifest['assets']['catalogue.sqlite.zip']['bytes'];assert first['sha256']==manifest['database']['sha256'] and first['count']==manifest['node_rows'] and first['nativeReadOnly']==1 and first['fts5'];assert first['transport'] in ('pages','release','api')
    result.update(first=first,installWallSeconds=round(time.monotonic()-t1,3));ref=ev.reference(page,True)
    has_pwa=page.locator('#pwaStatus').count()==1
    if has_pwa:mod.wait_shell(page)
  with pw.chromium.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
   page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url.split('?')[0]))
   with ev.watch(page):
    page.goto(URL,timeout=60000);ev.wait(page,'restart-public',"document.querySelector('#status').textContent==='Katalog geöffnet' && !document.querySelector('#auto').disabled",since=0,timeout=300000)
    with page.expect_download() as dl:mod.reveal(page,'#report').click()
    restarted_report=json.loads(Path(dl.value.path()).read_text());assert restarted_report['build']['toolkitCommit']==a.commit,'Deployment commit changed during test';assert restarted_report['catalogue']==manifest,'Published catalogue manifest changed during test'
    restart=json.loads(page.locator('#installation').text_content());assert restart['downloadedBytes']==0 and restart['record']['sha256']==manifest['database']['sha256'];assert not any('catalogue.sqlite.zip' in r or '/releases/assets/' in r for r in requests);assert ev.reference(page,True)==ref
    since=ev.event_count(page);mod.reveal(page,'#verify').click();ev.wait(page,'public-stored-hash',f"JSON.parse(document.querySelector('#events').textContent).slice({since}).some(x=>x.name==='stored-hash')",since=since,timeout=600000)
    h=[x for x in json.loads(page.locator('#events').text_content()) if x['name']=='stored-hash'][-1];assert h['sha256']==manifest['database']['sha256'];result.update(status='passed',restart=restart,storedHash=h,reference=ref,restartRequests=requests,wallSeconds=round(time.monotonic()-t0,3))
    if has_pwa:mod.save_offline_selection(page)
  if has_pwa:result['offline']=mod.offline_restart(pw.chromium,profile,URL,ev,ref,True)
  else:result['offline']={'status':'not-tested','reason':'Deployed application predates PWA'}
except Exception as e:
 result['status']='failed'
 result.update(error=str(e),stage=ev.stage,traceback=traceback.format_exc());raise
finally:
 ev.save();(a.out/'public-installation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
