#!/usr/bin/env python3
"""Actual browser smoke on synthetic SQLite (never deploy fixture), optional full immutable release."""
import argparse, hashlib, http.server, json, shutil, sqlite3, tempfile, threading, time, urllib.request, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright

def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fixture(site,tmp):
 db=tmp/'catalogue.sqlite';z=tmp/'catalogue.sqlite.zip'
 with sqlite3.connect(db) as c:
  c.executescript('''CREATE TABLE meta(key TEXT,value TEXT); CREATE TABLE nodes(id INTEGER PRIMARY KEY,kind TEXT,aid TEXT,title TEXT,level TEXT,date_text TEXT,signature TEXT,component_id TEXT,aspace_uri TEXT,year_start INT,year_end INT); CREATE TABLE containers(node_id INT,type TEXT,value TEXT);CREATE TABLE digital_objects(node_id INT); CREATE VIRTUAL TABLE catalogue_fts USING fts5(title, a,b,c,d,e);''')
  c.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')]);c.execute("INSERT INTO nodes VALUES (1,'component','FA057.xml','Nelson Rockefeller fixture','file','1947','Box 13 Folder 197','fixture','/repositories/2/archival_objects/66306',1947,1947)");c.executemany('INSERT INTO containers VALUES(1,?,?)',[('box','13'),('folder','197')]);c.execute("INSERT INTO catalogue_fts(rowid,title) VALUES(1,'Nelson Rockefeller fixture')")
 with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as zz:zz.write(db,'catalogue.sqlite')
 m={'tag':'catalogue-fixture-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':1,'database':{'bytes':db.stat().st_size,'sha256':digest(db)},'assets':{'catalogue.sqlite.zip':{'bytes':z.stat().st_size,'sha256':digest(z)}}};(site/'catalogue-manifest.json').write_text(json.dumps(m));bad=tmp/'bad.zip';shutil.copyfile(z,bad);f=bytearray(bad.read_bytes());f[len(f)//2]^=1;bad.write_bytes(f);return z,bad

def check(browser_type,site_url,file,bad,profile,full):
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page();page.goto(site_url);page.wait_for_function("document.querySelector('#status').textContent.includes('bereit')",timeout=60000)
  if bad:
   page.locator('#file').set_input_files(str(bad));page.locator('#install').click();page.wait_for_function("document.querySelector('#phase').textContent.includes('mismatch')",timeout=30000)
  page.locator('#file').set_input_files(str(file));page.locator('#install').click();page.wait_for_function("document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=600000)
  first=json.loads(page.locator('#installation').inner_text());assert first['nativeReadOnly']==1 and first['fts5'] and not first['reused'];page.locator('#signature').click();page.wait_for_function("document.querySelector('#results tr')!==null",timeout=60000)
  assert 'FA057' in page.locator('#results').inner_text();
  if full: assert 'Minutes' in page.locator('#results').inner_text() and '/repositories/2/archival_objects/66306' in page.locator('#results').inner_text()
  page.locator('#reopen').click();page.wait_for_function("document.querySelector('#installation').textContent.includes('reopenMs')",timeout=300000)
  # Verify another tab cannot acquire the same SAH pool; the first stays usable.
  second=ctx.new_page();second.goto(site_url);second.wait_for_function("document.querySelector('#status').textContent.includes('Another lab tab')",timeout=60000);second.close()
  page.close()
 # Real browser restart with same profile, not only page reload.
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url));page.goto(site_url);page.wait_for_function("document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=300000);second=json.loads(page.locator('#installation').inner_text());assert second['downloadedBytes']==0 and second['record']['sha256']==first['sha256'];assert not any('catalogue.sqlite.zip' in r for r in requests)
  page.locator('#signature').click();page.wait_for_function("document.querySelector('#results tr')!==null",timeout=60000)
  with page.expect_download() as dl:page.locator('#report').click()
  evidence=json.loads(Path(dl.value.path()).read_text())
  return {'status':'passed','fullCatalogue':full,'first':first,'restart':second,'restartEvidence':evidence,'networkRequestsOnRestart':requests}

def main():
 p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--full',action='store_true');p.add_argument('--browser',choices=['chromium','firefox','webkit'],default='chromium');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 try:
  with tempfile.TemporaryDirectory() as t:
   tmp=Path(t);site=tmp/'site';shutil.copytree(a.site,site)
   if a.full:
    m=json.loads((site/'catalogue-manifest.json').read_text());file=tmp/'catalogue.sqlite.zip';url=f"https://github.com/newyear2006/rac-research-data/releases/download/{m['tag']}/catalogue.sqlite.zip";t0=time.monotonic()
    with urllib.request.urlopen(url,timeout=120) as r,file.open('wb') as f:shutil.copyfileobj(r,f,1024*1024)
    assert file.stat().st_size==m['assets']['catalogue.sqlite.zip']['bytes'] and digest(file)==m['assets']['catalogue.sqlite.zip']['sha256'];bad=None
   else:file,bad=fixture(site,tmp)
   class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(site),**kwargs)
   server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
   try:
    with sync_playwright() as pw:r=check(getattr(pw,a.browser),f'http://127.0.0.1:{server.server_port}/',file,bad,tmp/'profile',a.full)
   finally:server.shutdown();server.server_close()
  r['browser']=a.browser
 except Exception as e:
  r={'status':'failed','browser':a.browser,'fullCatalogue':a.full,'error':str(e)};print(r);(a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));raise
 (a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));print(a.browser,r['status'])
if __name__=='__main__':main()
