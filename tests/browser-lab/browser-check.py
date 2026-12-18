#!/usr/bin/env python3
"""Actual browser smoke on synthetic SQLite (never deploy fixture), optional full immutable release."""
import argparse, contextlib, traceback, hashlib, http.server, json, shutil, sqlite3, tempfile, threading, time, urllib.request, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from wait_conditions import wait_expression

def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fixture(site,tmp):
 db=tmp/'catalogue.sqlite';z=tmp/'catalogue.sqlite.zip'
 with sqlite3.connect(db) as c:
  c.executescript('''CREATE TABLE meta(key TEXT,value TEXT); CREATE TABLE nodes(id INTEGER PRIMARY KEY,kind TEXT,aid TEXT,title TEXT,level TEXT,date_text TEXT,signature TEXT,component_id TEXT,aspace_uri TEXT,year_start INT,year_end INT); CREATE TABLE containers(node_id INT,type TEXT,value TEXT);CREATE TABLE digital_objects(node_id INT); CREATE VIRTUAL TABLE catalogue_fts USING fts5(title, a,b,c,d,e);''')
  c.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')]);c.execute("INSERT INTO nodes VALUES (1,'component','FA057.xml','Nelson Rockefeller fixture','file','1947','Box 13 Folder 197','fixture','/repositories/2/archival_objects/66306',1947,1947)");c.executemany('INSERT INTO containers VALUES(1,?,?)',[('box','13'),('folder','197')]);c.execute("INSERT INTO catalogue_fts(rowid,title) VALUES(1,'Nelson Rockefeller fixture')")
 with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as zz:zz.write(db,'catalogue.sqlite')
 m={'tag':'catalogue-fixture-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':1,'database':{'bytes':db.stat().st_size,'sha256':digest(db)},'assets':{'catalogue.sqlite.zip':{'bytes':z.stat().st_size,'sha256':digest(z)}}};(site/'catalogue-manifest.json').write_text(json.dumps(m));bad=tmp/'bad.zip';shutil.copyfile(z,bad);f=bytearray(bad.read_bytes());f[len(f)//2]^=1;bad.write_bytes(f);# Second version is synthetic and served on the same origin. Never publish it.
 db2=tmp/'second.sqlite';shutil.copyfile(db,db2)
 with sqlite3.connect(db2) as c:
  c.execute("UPDATE meta SET value=? WHERE key='source_commit'",('b'*40,));c.execute("UPDATE nodes SET title='Nelson Rockefeller fixture v2'");c.execute("UPDATE catalogue_fts SET title='Nelson Rockefeller fixture v2'")
 tag='catalogue-fixture-v2';z2=site/'catalogues'/tag/'catalogue.sqlite.zip';z2.parent.mkdir(parents=True)
 with zipfile.ZipFile(z2,'w',compression=zipfile.ZIP_DEFLATED) as zz:zz.write(db2,'catalogue.sqlite')
 m2={**m,'tag':tag,'source_commit':'b'*40,'database':{'bytes':db2.stat().st_size,'sha256':digest(db2)},'assets':{'catalogue.sqlite.zip':{'bytes':z2.stat().st_size,'sha256':digest(z2)}}}
 (site/'catalogue-history.json').write_text(json.dumps([m2]));(site/'catalogue-mirror.json').write_text(json.dumps({'tag':tag,**m2['assets']['catalogue.sqlite.zip']}));return z,bad

class Evidence:
 """Record failing stage before the browser context closes. Only public/synthetic tests."""
 def __init__(self,out):
  self.out=out;self.stage='launch';self.messages=[];self.last={};self.failure_captured=False
 def log(self,kind,**data):
  if len(self.messages)<1000:self.messages.append({'kind':kind,'stage':self.stage,**data})
 def attach(self,page):
  page.on('console',lambda msg:self.log('console',type=msg.type,text=msg.text[:4000],location=msg.location))
  page.on('pageerror',lambda err:self.log('pageerror',text=str(err)))
  page.on('requestfailed',lambda req:self.log('requestfailed',url=req.url.split('?')[0],failure=req.failure))
  page.on('response',lambda res:self.log('http-error',url=res.url.split('?')[0],status=res.status) if res.status>=400 else None)
  page.on('worker',lambda w:self.log('worker',url=w.url.split('?')[0]))
 def snapshot(self,page):
  try:
   self.last=page.evaluate("""()=>Object.fromEntries(['status','phase','environment','installation','searchStatus','events'].map(id=>[id,document.getElementById(id)?.textContent??null]))""")
  except Exception as e:self.log('snapshot-error',text=str(e))
  return self.last
 @contextlib.contextmanager
 def watch(self,page):
  self.attach(page)
  try:yield page
  except Exception:
   if not self.failure_captured:
    self.failure_captured=True;self.snapshot(page)
    try:page.screenshot(path=str(self.out/'failure.png'),timeout=5000,full_page=True)
    except Exception as e:self.log('screenshot-error',text=str(e))
   raise
 def wait(self,page,stage,success,*,since,timeout=60000,allow_error=False):
  self.stage=stage;self.log('wait-start',since=since)
  # A mandatory operation-specific baseline prevents historical expected errors
  # from failing subsequent operations. Do not evaluate success a second time.
  try:
   outcome=page.wait_for_function(wait_expression(success),arg={'since':since,'allowError':allow_error},timeout=timeout).json_value()
  except Exception:self.snapshot(page);raise
  if not outcome['ok']:
   self.snapshot(page);self.log('operation-error',event=outcome['error']);raise RuntimeError(f"{stage}: {outcome['error']}")
  self.log('wait-passed')
 def event_count(self,page):
  return page.evaluate("()=>JSON.parse(document.querySelector('#events').textContent||'[]').length")
 def reference(self,page,full):
  since=self.event_count(page);page.locator('#signature').click();self.wait(page,'reference-signature',"JSON.parse(document.querySelector('#events').textContent||'[]').slice("+str(since)+").some(x=>x.name==='reference-search')",since=since)
  event=[x for x in json.loads(page.locator('#events').inner_text()) if x['name']=='reference-search'][-1]
  assert event['returned']==1, f"Expected one reference result, got {event['returned']}"
  row=event['results'][0];assert row['aid']=='FA057.xml' and row['aspace_uri']=='/repositories/2/archival_objects/66306',row
  if full:assert 'Minutes' in row['title'],row
  assert 'FA057' in page.locator('#results').inner_text()
  return row
 def save(self):
  (self.out/'browser-diagnostics.json').write_text(json.dumps({'lastStage':self.stage,'lastPageState':self.last,'messages':self.messages},indent=2,ensure_ascii=False))

def check(browser_type,site_url,file,bad,profile,full,ev):
 ev.stage='launch-first-profile'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page()
  with ev.watch(page):
   ev.stage='navigate-first';page.goto(site_url);ev.log('page-capabilities',**page.evaluate('()=>({secureContext:isSecureContext,storage:typeof navigator.storage,getDirectory:typeof navigator.storage?.getDirectory,locks:typeof navigator.locks,userAgent:navigator.userAgent})'));ev.wait(page,'initialize',"document.querySelector('#status').textContent.includes('bereit')",since=0)
   if bad:
    since=ev.event_count(page);page.locator('#file').set_input_files(str(bad));page.locator('#install').click();ev.wait(page,'reject-mutated-zip',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='import-error'&&x.error.includes('mismatch')) && !document.querySelector('#install').disabled",timeout=30000,allow_error=True,since=since)
   since=ev.event_count(page);page.locator('#file').set_input_files(str(file));page.locator('#install').click();ev.wait(page,'import-catalogue',"document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=600000,since=since)
   first=json.loads(page.locator('#installation').inner_text());assert first['nativeReadOnly']==1 and first['fts5'] and not first['reused'];reference=ev.reference(page,full)
   since=ev.event_count(page);page.locator('#reopen').click();ev.wait(page,'reopen',"document.querySelector('#installation').textContent.includes('reopenMs')",timeout=300000,since=since)
   second=ctx.new_page()
   with ev.watch(second):
    ev.stage='navigate-second-tab';second.goto(site_url);ev.wait(second,'reject-second-tab',"document.querySelector('#status').textContent.includes('Another lab tab')",allow_error=True,since=0)
   second.close();ev.reference(page,full)
   if not full:
    # Simulate the old 0.3.0b profile: marker and SAH file exist but no active pointer.
    page.evaluate("async()=>{const r=await (await navigator.storage.getDirectory()).getDirectoryHandle('rac-browser-lab-v1');await r.removeEntry('active-catalogue.json')}")
   page.close()
 # Real browser restart with same profile, not only page reload.
 ev.stage='launch-restart-profile'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url))
  with ev.watch(page):
   ev.stage='navigate-restart';page.goto(site_url);ev.wait(page,'auto-reopen-after-restart',"document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=300000,since=0);second=json.loads(page.locator('#installation').inner_text());assert second['downloadedBytes']==0 and second['record']['sha256']==first['sha256'];assert not any('catalogue.sqlite.zip' in r for r in requests)
   assert ev.reference(page,full)==reference
   multi=None
   if full:
    since=ev.event_count(page);page.locator('#verify').click();ev.wait(page,'full-stored-hash',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='stored-hash')",timeout=600000,since=since)
   if not full:
    def select(tag):
     since=ev.event_count(page);page.locator('#version').select_option(tag);ev.wait(page,'select-version',f"document.querySelector('#catalogue').textContent.startsWith('{tag}') && !document.querySelector('#version').disabled",since=since)
    def verify(tag):
     since=ev.event_count(page);page.locator('#verify').click();ev.wait(page,'stored-hash',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='stored-hash'&&x.tag==='{tag}')",timeout=300000,since=since)
    verify('catalogue-fixture-v1');select('catalogue-fixture-v2')
    assert page.locator('#activeVersion').inner_text()=='catalogue-fixture-v1';assert ev.reference(page,False)==reference
    # Failure while selecting another version must leave the active version intact.
    since=ev.event_count(page);page.locator('#file').set_input_files(str(bad));page.locator('#install').click();ev.wait(page,'failed-second-import',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='import-error'&&(x.error.includes('mismatch')||x.error.includes('Unexpected file size'))) && !document.querySelector('#install').disabled",allow_error=True,since=since)
    assert page.locator('#activeVersion').inner_text()=='catalogue-fixture-v1';assert ev.reference(page,False)==reference
    since=ev.event_count(page);page.locator('#pages').click();ev.wait(page,'same-origin-import',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2' && !document.querySelector('#version').disabled",timeout=120000,since=since)
    imported=json.loads(page.locator('#installation').inner_text());assert imported['transport']=='pages' and imported['downloadedBytes']>0
    v2=ev.reference(page,False);assert v2['title'].endswith('v2') and '/'+('b'*40)+'/' in v2['source_url'];verify('catalogue-fixture-v2')
    before=len([r for r in requests if 'catalogue.sqlite.zip' in r]);select('catalogue-fixture-v1');since=ev.event_count(page);page.locator('#auto').click();ev.wait(page,'cached-version-switch',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v1' && !document.querySelector('#version').disabled",since=since)
    assert ev.reference(page,False)==reference;assert len([r for r in requests if 'catalogue.sqlite.zip' in r])==before;assert json.loads(page.locator('#installation').inner_text())['downloadedBytes']==0
    select('catalogue-fixture-v2');since=ev.event_count(page);page.locator('#reopen').click();ev.wait(page,'activate-second',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2' && !document.querySelector('#version').disabled",since=since)
    multi={'status':'passed','mirrorImport':imported,'firstReference':reference,'secondReference':v2,'cachedSwitchDownloadRequests':0}
   ev.stage='export-report'
   with page.expect_download() as dl:page.locator('#report').click()
   evidence=json.loads(Path(dl.value.path()).read_text());ev.snapshot(page)
 if not full:
  with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
   page=ctx.pages[0] if ctx.pages else ctx.new_page();req=[];page.on('request',lambda r:req.append(r.url))
   with ev.watch(page):
    page.goto(site_url);ev.wait(page,'restart-active-second',"document.querySelector('#status').textContent==='Katalog geöffnet' && document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2'",timeout=120000,since=0)
    assert ev.reference(page,False)==multi['secondReference'];assert not any('catalogue.sqlite.zip' in r for r in req);assert sum(v['installed'] for v in json.loads(page.locator('#localVersions').inner_text()))==2
    multi['restartActiveVersion']='catalogue-fixture-v2';multi['restartDownloadRequests']=0
 return {'multiVersion':multi,'status':'passed','fullCatalogue':full,'first':first,'restart':second,'restartEvidence':evidence,'networkRequestsOnRestart':requests}

def main():
 p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--full',action='store_true');p.add_argument('--browser',choices=['chromium','firefox','webkit'],default='chromium');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 diagnostics=a.out/('full' if a.full else 'fixture');diagnostics.mkdir(exist_ok=True);ev=Evidence(diagnostics);ev.stage='prepare-fixture'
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
    with sync_playwright() as pw:r=check(getattr(pw,a.browser),f'http://127.0.0.1:{server.server_port}/',file,bad,tmp/'profile',a.full,ev)
   finally:server.shutdown();server.server_close()
  r['browser']=a.browser
 except Exception as e:
  r={'status':'failed','browser':a.browser,'fullCatalogue':a.full,'error':str(e),'stage':ev.stage,'traceback':traceback.format_exc()};print(r);(a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));raise
 finally:ev.save()
 (a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));print(a.browser,r['status'])
if __name__=='__main__':main()
