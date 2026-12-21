#!/usr/bin/env python3
"""Actual browser smoke on synthetic SQLite (never deploy fixture), optional full immutable release."""
import argparse, base64, contextlib, traceback, hashlib, http.server, json, re, shutil, sqlite3, tempfile, threading, time, urllib.request, urllib.parse, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from wait_conditions import wait_expression
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/browser-lab"))
from pwa import generate
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from catalogue_schema import add_schema2

def mets_fixture():
 return (Path(__file__).resolve().parents[1]/'fixtures'/'sample-16.xml').read_bytes()
def mets_blob():
 b=mets_fixture();return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()

def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fixture(site,tmp):
 db=tmp/'catalogue.sqlite';z=tmp/'catalogue.sqlite.zip'
 with sqlite3.connect(db) as c:
  c.executescript(Path(__file__).with_name('explorer-fixture.sql').read_text())
  c.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')])
  c.execute('INSERT INTO findings VALUES (?,?,?,?,?,?,?,?)',('FA057.xml','c'*40,'d'*64,'d'*64,'original','exact','FA057',3))
  def add(id,parent,kind,component,level,title,uri,signature):
   c.execute('INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(id,'FA057.xml',parent,kind,component,level,title,'Fixture hierarchy','Fixture description','Fixture terms','Fixture access','Fixture use','1947',1947,1947,uri,signature,'13' if id==1 else '', '197' if id==1 else '', '{}','[]'))
  add(3,None,'resource',None,'collection','Fixture finding aid',None,'')
  add(2,3,'component','parent','series','Fixture series',None,'')
  add(1,2,'component','fixture','file','Nelson Rockefeller fixture','/repositories/2/archival_objects/66306','Box 13 Folder 197')
  add(4,2,'component','sibling','file','Fixture neighbour',None,'')
  c.executemany('INSERT INTO containers VALUES(1,1,?,?)',[('box','13'),('folder','197')])
  c.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',('mets/fixture.xml',mets_blob(),'fixture-digital','FA057.xml','fixture','FA057','Fixture digital','exact',1))
  c.execute('UPDATE nodes SET dimes_links=? WHERE id=1',(json.dumps(['/objects/Fixture123']),))
  c.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
 with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as zz:zz.write(db,'catalogue.sqlite')
 m={'tag':'catalogue-fixture-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':4,'database':{'bytes':db.stat().st_size,'sha256':digest(db)},'assets':{'catalogue.sqlite.zip':{'bytes':z.stat().st_size,'sha256':digest(z)}}};(site/'catalogue-manifest.json').write_text(json.dumps(m));bad=tmp/'bad.zip';shutil.copyfile(z,bad);f=bytearray(bad.read_bytes());f[len(f)//2]^=1;bad.write_bytes(f);# Second version is synthetic and served on the same origin. Never publish it.
 db2=tmp/'second.sqlite';shutil.copyfile(db,db2)
 with sqlite3.connect(db2) as c:
  c.execute("UPDATE meta SET value=? WHERE key='source_commit'",('b'*40,));c.execute("UPDATE nodes SET title='Nelson Rockefeller fixture v2' WHERE id=1");c.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
  c.execute("UPDATE nodes SET raw_fields=?",(json.dumps({'dates':[]}),))
  c.execute("UPDATE nodes SET raw_fields=? WHERE id=1",(json.dumps({'dates':[{'value':'22 November 1963','attributes':{'normal':'1963-11-22/1963-11-22'}}]}),))
  add_schema2(c);c.execute("UPDATE meta SET value='2' WHERE key='schema'")
 tag='catalogue-fixture-v2';z2=site/'catalogues'/tag/'catalogue.sqlite.zip';z2.parent.mkdir(parents=True)
 with zipfile.ZipFile(z2,'w',compression=zipfile.ZIP_DEFLATED) as zz:zz.write(db2,'catalogue.sqlite')
 m2={**m,'tag':tag,'schema_version':'2','source_commit':'b'*40,'database':{'bytes':db2.stat().st_size,'sha256':digest(db2)},'assets':{'catalogue.sqlite.zip':{'bytes':z2.stat().st_size,'sha256':digest(z2)}}}
 (site/'catalogue-history.json').write_text(json.dumps([m2]));(site/'catalogue-mirror.json').write_text(json.dumps({'tag':tag,**m2['assets']['catalogue.sqlite.zip']}));return z,bad

def reveal(page, selector):
 # Open folded controls only for explicit technical actions in the test.
 target=page.locator(selector)
 target.evaluate("e=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;}")
 return target

def expected_app_version(source):
 # Read the checked-out source, never the served page: stale builds must still fail.
 versions=re.findall(r"^const APP_VERSION='([^'\r\n]+)';$",source.read_text(encoding='utf-8'),re.MULTILINE)
 if len(versions)!=1:raise AssertionError(f'Expected exactly one APP_VERSION in {source}, found {len(versions)}')
 return versions[0]

def assert_app_version(page,expected):
 actual=page.locator('#appVersion').inner_text()
 assert actual==expected,f'App version mismatch: expected {expected!r}, got {actual!r}'

def assert_research_first(page,expected_version):
 assert page.locator('#query').is_visible() and page.locator('#query').input_value()==''
 assert page.locator('#dateFrom').is_disabled() and page.locator('#dateTo').is_disabled()
 assert page.locator('#timelineApply').is_disabled() and page.locator('#timelineNav').get_attribute('href')=='#timeline'
 assert page.locator('#from').input_value()=='' and page.locator('#to').input_value()==''
 assert page.evaluate("document.querySelector('#research').compareDocumentPosition(document.querySelector('#catalogue-manager')) & Node.DOCUMENT_POSITION_FOLLOWING")
 for id in ('environment','localVersions','corsResult','events','installation'):
  assert not page.locator('#'+id).is_visible(),id
 assert not page.locator('#advancedFilters').evaluate('e=>e.open')
 assert_app_version(page,expected_version)
 assert page.locator('#catalogueReady').get_attribute('data-state')!='ready'
 assert page.locator('#visualNav').is_visible() and page.locator('#visualNav').get_attribute('href')=='#archive-visual'
 # Playwright's is_disabled() does not recognize fieldset itself.
 # Check its native state and the effective state of its child controls.
 assert page.locator('#archiveControls').evaluate('e=>e.disabled')
 for id in ('archiveTreemap','archiveSunburst','archiveRoot','archiveNode','archiveOpen'):
  assert page.locator('#'+id).is_disabled(),id
 assert page.locator('#pwaUpdate').is_visible()

def check_ready(page):
 assert page.locator('#catalogueReady').get_attribute('data-state')=='ready'
 assert 'Recherche möglich' in page.locator('#catalogueReady').inner_text()

def check_copy(page,selector):
 target=reveal(page,selector)
 # Stub only the browser permission boundary; assert exact text sent to clipboard.
 page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.__copiedText=text;}}});}")
 target.locator('..').locator('.copy-button').click()
 assert page.evaluate('window.__copiedText')==target.text_content()
 assert target.locator('..').locator('.copy-feedback').inner_text()=='Kopiert.'
 page.evaluate("()=>{delete navigator.clipboard; delete window.__copiedText;}")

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
   self.last=page.evaluate("""()=>Object.fromEntries(['status','phase','environment','installation','searchStatus','events','appVersion','appBuild','appUpdateStatus','pwaStatus','catalogueReady'].map(id=>[id,document.getElementById(id)?.textContent??null]))""")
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
  since=self.event_count(page);reveal(page,'#signature').click();self.wait(page,'reference-signature',"JSON.parse(document.querySelector('#events').textContent||'[]').slice("+str(since)+").some(x=>x.name==='reference-search')",since=since)
  event=[x for x in json.loads(page.locator('#events').text_content()) if x['name']=='reference-search'][-1]
  assert event['returned']==1, f"Expected one reference result, got {event['returned']}"
  row=event['results'][0];assert row['aid']=='FA057.xml' and row['aspace_uri']=='/repositories/2/archival_objects/66306',row
  if full:assert 'Minutes' in row['title'],row
  assert 'FA057' in page.locator('#results').inner_text()
  return row
 def save(self):
  (self.out/'browser-diagnostics.json').write_text(json.dumps({'lastStage':self.stage,'lastPageState':self.last,'messages':self.messages},indent=2,ensure_ascii=False))

def check_treemap_preview(page,ev):
 ev.stage='treemap-preview'
 page.locator('#archiveTreemap').click()
 checkbox=page.locator('#archivePreview');status=page.locator('#archivePreviewStatus');chart=page.locator('#archiveChart')
 assert not checkbox.is_checked() and status.get_attribute('data-started')=='0'
 geometry="es=>es.map(e=>['data-archive-id','x','y','width','height','data-archive-weight'].map(a=>e.getAttribute(a)))"
 original=chart.locator('[data-archive-id]').evaluate_all(geometry)
 assert len(original)==1  # synthetic fixture has a single finding aid at root
 requests=[]
 listener=lambda r:requests.append(r.url)
 page.on('request',listener)
 try:
  checkbox.check();chart.scroll_into_view_if_needed()
  page.wait_for_function("document.querySelector('#archivePreviewStatus').dataset.painted==='1' && document.querySelector('#archivePreviewStatus').dataset.active==='0'")
  assert 'TESTBILDER' in status.inner_text()
  assert chart.locator('[data-demo-preview]').count()==1 and chart.locator('defs pattern image').count()==1
  assert chart.locator('[data-archive-id]').evaluate_all(geometry)==original
  assert chart.locator('[data-demo-preview]').get_attribute('fill').startswith('url(#rac-demo-')
  started=status.get_attribute('data-started');assert int(started)>=1
  page.locator('#archiveSunburst').click();assert checkbox.is_disabled() and chart.locator('[data-demo-preview]').count()==0
  page.locator('#archiveTreemap').click();chart.scroll_into_view_if_needed()
  page.wait_for_function("document.querySelector('#archivePreviewStatus').dataset.painted==='1'")
  assert status.get_attribute('data-started')==started and int(status.get_attribute('data-cache-hits'))>0
  if page.evaluate('navigator.onLine'):
   folder=ev.out/'visual';folder.mkdir(exist_ok=True);old=page.viewport_size
   try:
    for width,height,label in [(1440,1000,'desktop'),(390,844,'mobile')]:
     page.set_viewport_size({'width':width,'height':height});chart.scroll_into_view_if_needed()
     page.wait_for_function("document.querySelector('#archivePreviewStatus').dataset.painted==='1'")
     chart.screenshot(path=str(folder/f'treemap-testbilder-{label}.png'),animations='disabled')
     ev.log('visual-evidence',scene='treemap-testbilder',width=width,height=height,file=f'visual/treemap-testbilder-{label}.png')
   finally:
    if old:page.set_viewport_size(old)
  checkbox.uncheck();assert chart.locator('[data-demo-preview]').count()==0 and chart.locator('defs[data-demo-defs]').count()==0
  assert chart.locator('[data-archive-id]').evaluate_all(geometry)==original
  assert not any('rockarch.org' in url for url in requests),requests
  ev.log('treemap-preview-passed',offline=page.evaluate('!navigator.onLine'),geometryUnchanged=True,cacheReuse=True,externalMediaRequests=0)
 finally:page.remove_listener('request',listener)

def check_photo_pilot(page,ev,full):
 ev.stage='local-photo-pilot'
 panel=page.locator('#archivePhotoPilot')
 if not full:
  assert panel.is_hidden(), 'Pilot must not accept fixture or other catalogue identities'
  return
 assert panel.is_visible()
 panel.locator('summary').click()
 # Artificial raster bytes, not a photograph; never request or persist original images.
 png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGNcfvw6AymAiSTVoxpGNQwpDQAjDwJlhKgEQwAAAABJRU5ErkJggg==')
 requests=[];listener=lambda r:requests.append(r.url);page.on('request',listener)
 try:
  for i,node in enumerate(['2986','2994','2998','3019','3020'],1):
   page.locator('#pilotPhoto').select_option(node)
   page.locator('#pilotFile').set_input_files({'name':'synthetic-test.png','mimeType':'image/png','buffer':png})
   page.locator('#pilotConsent').check();page.locator('#pilotAdd').click()
   page.wait_for_function("n=>document.querySelector('#pilotStatus').textContent.startsWith(n+' lokale Foto-Zuordnungen') && !document.querySelector('#pilotAdd').disabled",arg=i)
   assert page.locator('#pilotSources li').count()==i
  page.locator('#pilotClear').click();assert page.locator('#pilotSources li').count()==0
  assert page.locator('#archiveChart [data-pilot-preview]').count()==0 and not page.locator('#pilotMode').is_checked()
  assert not any('rockarch.org' in u for u in requests),requests
  ev.log('local-photo-pilot-passed',identities=5,syntheticRasterOnly=True,externalMediaRequests=0)
 finally:
  page.remove_listener('request',listener)
  if panel.evaluate('(e)=>e.open'):panel.locator('summary').click()

def check_archive_root(page,ev,full):
 ev.stage='archive-root'
 page.locator('#visualNav').click()
 page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archiveStatus').textContent.includes('Katalogbeschreibungen')",timeout=120000)
 assert page.locator('#query').input_value()=='' and page.locator('#results tr').count()==0
 expected=1250 if full else 1
 assert page.locator('#archiveChart [data-archive-id]').count()==expected
 assert ('683.644' if full else '4 Katalogbeschreibungen') in page.locator('#archiveStatus').inner_text()
 if not full:check_treemap_preview(page,ev)
 check_photo_pilot(page,ev,full)
 ev.stage='archive-root'
 # Use the known fixture resource or the largest complete-catalogue resource.
 first=page.locator('#archiveChart [data-archive-id]').first
 key=first.get_attribute('data-archive-id')
 first.hover();assert 'Beschreibungen' in page.locator('#archiveDetail').inner_text()
 if full:
  page.locator('#archiveNode').select_option(key);page.locator('#archiveOpen').click()
 else:first.click()
 page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===2",timeout=120000)
 assert page.locator('#archiveChart [data-archive-id]').count()>0
 path=page.locator('#archivePath').inner_text();page.locator('#archiveSunburst').click();assert page.locator('#archivePath').inner_text()==path
 if not full:
  assert '3 Beschreibungen' in page.locator('#archiveStatus').inner_text()
  page.locator('#archiveNode').select_option('2');page.locator('#archiveOpen').click()
  page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===3")
  assert page.locator('#archiveChart [data-archive-id]').count()==2
  page.locator('#archiveNode').select_option('1');page.locator('#archiveOpen').click()
  page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===4")
  assert 'Keine weiteren' in page.locator('#archiveStatus').inner_text()
  page.locator('#archivePath button').nth(1).click()
  page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===2")
 page.locator('#archiveRoot').click();page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===1",timeout=120000)
 assert page.locator('#archiveChart [data-archive-id]').count()==expected
 assert page.locator('#results tr').count()==0
 assert page.locator('#archivePath button[aria-current=location]').count()==1
 assert page.locator('#archivePath button[aria-current=location]').inner_text()=='Archiv-Root'
 sectors=page.locator('#archiveChart path[data-archive-id]')
 assert sectors.count()==expected
 if full:
  assert sectors.evaluate_all("es=>es.some(e=>parseFloat(getComputedStyle(e).strokeWidth)===0 && getComputedStyle(e).shapeRendering.toLowerCase()==='crispedges')")
 key=sectors.first.get_attribute('data-archive-id')
 page.locator('#archiveNode').select_option(key)
 assert page.locator('#archiveChart path[data-archive-id="'+key+'"]').get_attribute('aria-pressed')=='true'
 assert page.locator('#archiveChart .visual-selection-outline').count()==1
 assert page.locator('#archiveChart .visual-selection-outline').evaluate("e=>getComputedStyle(e).pointerEvents==='none'")
 page.locator('#archiveNode').select_option('')
 if full and page.evaluate('navigator.onLine'):
  visual_evidence(page,ev,'#archive-visual','archive-root-sunburst')
  page.locator('#archiveTreemap').click();visual_evidence(page,ev,'#archive-visual','archive-root-treemap');page.locator('#archiveSunburst').click()
  # Titles are not unique: resolve the pinned dense scenario by actual child count.
  def matching_ids(title):
   return page.locator('#archiveNode option').evaluate_all('(opts,title)=>opts.filter(o=>o.textContent.startsWith(title+" · ")).map(o=>o.value)',title)
  def open_id(key,depth):
   page.locator('#archiveNode').select_option(key);page.locator('#archiveOpen').click()
   page.wait_for_function("n=>!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===n",arg=depth,timeout=120000)
  parents=matching_ids('International Basic Economy Corporation (IBEC) records')
  assert len(parents)==1,parents
  open_id(parents[0],2)
  candidates=matching_ids('IBEC Microforms');assert candidates,'IBEC Microforms not found'
  counts={}
  for key in candidates:
   open_id(key,3)
   counts[key]=page.locator('#archiveChart path[data-archive-id]').count()
   page.locator('#archivePath button').nth(1).click()
   page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===2",timeout=120000)
  dense=[key for key,n in counts.items() if n==2937]
  ev.log('ibec-visual-candidates',childCounts=counts,matchingIds=dense)
  assert len(dense)==1,('Expected exactly one IBEC Microforms with 2937 direct children',counts)
  open_id(dense[0],3)
  assert page.locator('#archiveChart path[data-archive-id]').count()==2937
  visual_evidence(page,ev,'#archive-visual','ibec-2937-sunburst')
  page.locator('#archiveRoot').click();page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===1",timeout=120000)
 ev.log('archive-root-passed',rootCount=expected,withoutSearch=True,drillDown=True,chartSwitch=True)
 check_discovery(page,ev,full,expected)

def check_discovery(page,ev,full,expected):
 ev.stage='digital-discovery'
 toggle=page.locator('#archiveDigitalOnly');assert not toggle.is_checked()
 info=page.locator('#archiveCurrentDigital');shapes=page.locator('#archiveChart [data-archive-id]')
 def ready():page.wait_for_function("!document.querySelector('#archiveControls').disabled && !document.querySelector('#archiveStatus').textContent.includes('wird geladen')",timeout=120000)
 root_linked=int(info.get_attribute('data-linked'));root_mets=int(info.get_attribute('data-mets'));root_ms=int(info.get_attribute('data-ms'));index_ms=int(info.get_attribute('data-index-ms'))
 assert root_mets==(23083 if full else 1),(root_mets,full)
 assert root_linked>=(22809 if full else 1),root_linked
 toggle.check();ready();filtered=shapes.count();assert 0<filtered<=expected
 assert int(info.get_attribute('data-linked'))==root_linked and int(info.get_attribute('data-mets'))==root_mets
 assert shapes.evaluate_all('es=>es.every(e=>Number(e.dataset.archiveLinked)>0)')
 assert 'ausgeblendet' in page.locator('#archiveStatus').inner_text()
 warm_ms=int(info.get_attribute('data-ms'))
 if full:
  page.locator('#archiveTreemap').click();visual_evidence(page,ev,'#archive-visual','digital-discovery-treemap')
  page.locator('#archiveSunburst').click();visual_evidence(page,ev,'#archive-visual','digital-discovery-sunburst')
 # Follow actual filtered path to a leaf, rather than assuming a title is unique.
 depth=0
 while shapes.count():
  assert depth<40,'Discovery path unexpectedly deep'
  assert shapes.evaluate_all('es=>es.every(e=>Number(e.dataset.archiveLinked)>0)')
  key=shapes.first.get_attribute('data-archive-id');page.locator('#archiveNode').select_option(key);page.locator('#archiveOpen').click();ready();depth+=1
 assert 'eigener Digitalisat-Verweis' in info.inner_text() and page.locator('#archiveOpenDetail').is_enabled()
 assert not page.locator('#archiveDiagramControls').is_visible() and page.locator('#archiveRoot').is_visible()
 assert '0 Beschreibungen mit bekannten Digitalisat-Verweisen in den sichtbaren Teilbäumen' not in info.inner_text()
 if not full:
  assert depth==3 and '1 METS' in info.inner_text()
  assert info.locator('a').get_attribute('href')=='https://dimes.rockarch.org/objects/Fixture123'
  page.locator('#archiveOpenDetail').click();page.wait_for_function("document.querySelector('#explorerStatus').textContent==='Details geladen.' && !document.querySelector('#explorerControls').disabled")
  assert 'fixture-digital' in page.locator('#detail').text_content()
  assert page.locator('#detail a[href="https://dimes.rockarch.org/objects/Fixture123"]').count()==1
  media=page.locator('#detail .source-panel button');assert media.count()==1
  if page.evaluate('navigator.onLine'):
   # Serve only the pinned fixture bytes; never retrieve the actual media in CI.
   pattern='https://raw.githubusercontent.com/RockefellerArchiveCenter/data/*/mets/fixture.xml'
   page.route(pattern,lambda r:r.fulfill(status=200,content_type='application/xml',headers={'Access-Control-Allow-Origin':'*'},body=mets_fixture()))
   try:
    media.click();page.locator('#detail .source-panel a[href="https://iiif.rockarch.org/pdfs/kpHUChYHXsfoZJdomvyajf"]').wait_for(timeout=30000)
    assert 'PDF öffnen' in page.locator('#detail .source-panel').inner_text()
   finally:page.unroute(pattern)
  else:
   media.click();assert 'Offline:' in page.locator('#detail .source-panel').inner_text()
  ev.log('media-link-passed',offline=page.evaluate('!navigator.onLine'),fixture=True)
 if full:visual_evidence(page,ev,'#archive-visual','digital-discovery-leaf')
 page.locator('#archiveRoot').click();ready();assert page.locator('#archiveDiagramControls').is_visible();toggle.uncheck();ready()
 assert shapes.count()==expected and not toggle.is_checked()
 # Weighting changes geometry, not catalogue counts or available picker entries.
 weight=page.locator('#archiveWeight');options=page.locator('#archiveNode option');assert options.count()==expected+1
 weight.select_option('mets');assert shapes.count()>0 and options.count()==expected+1
 assert shapes.evaluate_all('es=>es.every(e=>Number(e.dataset.archiveWeight)>0)')
 assert sum(shapes.evaluate_all('es=>es.map(e=>Number(e.dataset.archiveWeight))'))==root_mets
 if full:visual_evidence(page,ev,'#archive-visual','archive-mets-weight')
 weight.select_option('ratio');assert shapes.count()==filtered and options.count()==expected+1
 assert shapes.evaluate_all('es=>es.every(e=>Number(e.dataset.archiveWeight)>0 && Number(e.dataset.archiveWeight)<=1)')
 if full:visual_evidence(page,ev,'#archive-visual','archive-ratio-weight')
 weight.select_option('descriptions');assert shapes.count()==expected

 if full:
  assert page.locator('#discoveryStatus').get_attribute('data-available')=='true'
  for mode,count in [('known',24180),('online',23902),('new',1371),('historical',278),('direct',15)]:
   page.locator('#archiveDigitalOnlyMode').select_option(mode);ready()
   assert int(info.get_attribute('data-discovery-matches'))==count,(mode,info.inner_text())
  page.locator('#archiveDigitalOnlyMode').select_option('only');ready();toggle.uncheck();ready()
  ev.log('discovery-register-filters-passed',counts=[24180,23902,1371,278,15],offline=page.evaluate('!navigator.onLine'))
 else:
  assert page.locator('#discoveryStatus').get_attribute('data-available')=='false'
  assert page.locator('#archiveDigitalOnlyMode').is_hidden()
 ev.log('archive-weighting-passed',fullCatalogue=full,offline=page.evaluate('!navigator.onLine'),rootMets=root_mets,ratioBranches=filtered)
 ev.log('digital-discovery-passed',fullCatalogue=full,offline=page.evaluate('!navigator.onLine'),rootLinkedDescriptions=root_linked,rootMetsObjects=root_mets,filteredRoots=filtered,indexBuildMs=index_ms,rootLoadMs=root_ms,filteredRootMs=warm_ms,leafDepth=depth)


def check_visual(page,ev,expected):
 ev.stage='visual-explorer'
 if not page.locator('#visualExplorer').evaluate('(e)=>e.open'):page.locator('#visualExplorer summary').click()
 page.locator('#visualTreemap').click()
 leaves=page.locator('#visualChart [data-node-key^="node:"]')
 assert leaves.count()==expected
 key=leaves.first.get_attribute('data-node-key');label=leaves.first.get_attribute('aria-label')
 leaves.first.hover();assert label.split(': ',1)[0] in page.locator('#visualDetail').text_content()
 leaves.first.click();assert page.locator('#visualNode').input_value()==key
 assert leaves.first.get_attribute('aria-pressed')=='true'
 page.locator('#visualSunburst').click();assert page.locator('#visualNode').input_value()==key
 assert page.locator('#visualChart [data-node-key="'+key+'"]').get_attribute('aria-pressed')=='true'
 assert page.locator('#visualChart .visual-selection-outline').count()==1
 group=page.locator('#visualChart [data-node-key^="aid:"]').first.get_attribute('data-node-key')
 page.locator('#visualNode').select_option(group);assert page.locator('#visualChart [data-node-key="'+group+'"]').get_attribute('aria-pressed')=='true'
 page.locator('#visualTreemap').click();assert page.locator('#visualNode').input_value()==group
 ev.log('visual-explorer-passed',visibleRows=expected,selectionSynchronized=True,hoverDetail=True)

def check_explorer(page,ev,tmp):
 # Reference result is one known leaf, already shown by the normal smoke test.
 ev.stage='explorer-detail';assert page.locator('#results [data-digital-state=own]').count()==1;page.locator('#results button').first.click();page.wait_for_function("document.querySelector('#explorerStatus').textContent==='Details geladen.' && !document.querySelector('#explorerControls').disabled")
 assert 'Fixture series' in page.locator('#detail').text_content() and 'fixture-digital' in page.locator('#detail').text_content()
 check_copy(page,'#detail .copy-panel:last-child pre')
 page.get_by_role('button',name='Benachbarte Archivalien',exact=True).click();page.wait_for_function("document.querySelector('#gridCount').textContent.startsWith('2 von 2') && !document.querySelector('#explorerControls').disabled")
 assert page.locator('#results [data-digital-state=own]').count()==1 and page.locator('#results [data-digital-state=none]').count()==1
 check_visual(page,ev,2)
 page.locator('#gridFilter').fill('neighbour');assert page.locator('#results tr').count()==1
 assert page.locator('#visualChart [data-node-key^="node:"]').count()==1
 page.locator('#gridFilter').fill('no-such-fixture-record');assert page.locator('#visualEmpty').is_visible() and page.locator('#visualChart').is_hidden()
 page.locator('#gridFilter').fill('neighbour')
 page.locator('#selectVisible').click();page.locator('#gridFilter').fill('');assert page.locator('#results tr').count()==2
 page.get_by_role('button',name='Titel',exact=True).click();assert 'Fixture neighbour' in page.locator('#results tr').first.inner_text()
 with page.expect_download() as dl:page.locator('#selectionExport').click()
 selection=tmp/'browser-selection.json';dl.value.save_as(selection);doc=json.loads(selection.read_text());assert doc['format']=='rac-research-selection' and doc['entries'][0]['id']==4 and doc['source_commit']=='a'*40
 page.wait_for_function("!document.querySelector('#explorerControls').disabled")
 page.locator('#clearSelection').click();page.locator('#selectionFile').set_input_files(str(selection));page.locator('#selectionImport').click();page.wait_for_function("document.querySelector('#explorerStatus').textContent.includes('Archividentitäten geprüft') && !document.querySelector('#explorerControls').disabled")
 assert 'Fixture neighbour' in page.locator('#results').inner_text()
 with page.expect_download() as dl:page.locator('#csvExport').click()
 assert 'Fixture neighbour' in Path(dl.value.path()).read_text(encoding='utf-8-sig')
 doc['entries'][0]['blob']='0'*40;bad=tmp/'bad-selection.json';bad.write_text(json.dumps(doc));page.locator('#selectionFile').set_input_files(str(bad));page.locator('#selectionImport').click();page.wait_for_function("document.querySelector('#explorerStatus').textContent.includes('identity mismatch') && !document.querySelector('#explorerControls').disabled")
 assert 'Fixture neighbour' in page.locator('#results').inner_text()
 page.locator('#clearSelection').click();page.locator('#visualExplorer summary').click();page.locator('#visualExplorer summary').click();assert page.locator('#visualExplorer').evaluate('e=>e.open');page.locator('#visualFindAids').click();page.wait_for_function("document.querySelector('#results').textContent.includes('Fixture finding aid') && !document.querySelector('#explorerControls').disabled")
 ev.log('explorer-passed',tests=['details','ancestors','digital','siblings','filter','sort','selection-export','selection-import','csv','bad-identity','finding-aids'])

def check_full_explorer(page,ev):
 ev.stage='full-explorer-detail';page.locator('#results button').first.click();page.wait_for_function("document.querySelector('#explorerStatus').textContent==='Details geladen.' && !document.querySelector('#explorerControls').disabled")
 assert 'Minutes and Reports' in page.locator('#detail').text_content() and '88e6a63b-c9b9-4165-94d3-d89c7e95bb40' in page.locator('#detail').text_content()
 page.get_by_role('button',name='Benachbarte Archivalien',exact=True).click();page.wait_for_function("document.querySelector('#gridCount').textContent.startsWith('13 von 13') && !document.querySelector('#explorerControls').disabled")
 ev.log('full-explorer-passed',expectedParent='Minutes and Reports',directChildren=13)

def wait_shell(page):
 page.wait_for_function("navigator.serviceWorker.controller && document.querySelector('#pwaStatus').textContent==='Offline-Anwendung bereit.'",timeout=120000)

def visual_evidence(page,ev,section,name,allow_offline=False):
 if not allow_offline and not page.evaluate('navigator.onLine'):return
 folder=ev.out/'visual';folder.mkdir(exist_ok=True)
 old=page.viewport_size
 try:
  for width,height,label in [(1440,1000,'desktop'),(390,844,'mobile')]:
   page.set_viewport_size({'width':width,'height':height})
   page.locator(section).scroll_into_view_if_needed()
   page.evaluate("id=>document.querySelector(id).scrollIntoView({block:'start'})",section)
   page.screenshot(path=str(folder/f'{name}-{label}.png'),animations='disabled',timeout=30000)
   ev.log('visual-evidence',scene=name,width=width,height=height,file=f'visual/{name}-{label}.png')
 finally:
  if old:page.set_viewport_size(old)

def check_global(page,ev,full):
 ev.stage='global-search'
 page.locator('#searchScope').select_option('global')
 # Match the full-catalogue three-client query contract explicitly.
 reveal(page,'#includeResources').check()
 query='Kennedy' if full else 'Nelson digital'
 page.locator('#query').fill(query);page.locator('#search').click()
 total=831 if full else 1
 expected=f'{total} Treffer insgesamt · {min(total,30)} geladen'
 page.wait_for_function("s=>document.querySelector('#searchStatus').textContent===s && !document.querySelector('#search').disabled",arg=expected,timeout=120000)
 page.locator('#researchStats > summary').click();page.locator('#calculateStats').click()
 page.wait_for_function("n=>document.querySelector('#statsStatus').textContent.startsWith(n+' Treffer ·') && !document.querySelector('#calculateStats').disabled",arg=str(total),timeout=120000)
 stats=page.locator('#statsStatus').inner_text();ev.log('research-statistics-passed',summary=stats,offline=page.evaluate('!navigator.onLine'))
 if full:
  visual_evidence(page,ev,'#researchStats','research-statistics')
  visual_evidence(page,ev,'#research','global-search')
  visual_evidence(page,ev,'#results','global-results')
 else:
  page.locator('#searchScope').select_option('direct');page.locator('#search').click()
  page.wait_for_function("document.querySelector('#searchStatus').textContent==='0 Treffer insgesamt · 0 geladen' && !document.querySelector('#search').disabled",timeout=120000)
  page.locator('#searchScope').select_option('global')
 page.locator('#query').fill('zzracnonexistenttokenzz');page.locator('#search').click()
 page.wait_for_function("document.querySelector('#searchStatus').textContent==='0 Treffer insgesamt · 0 geladen' && !document.querySelector('#search').disabled",timeout=120000)
 page.locator('#searchScope').select_option('legacy');page.locator('#query').fill('');reveal(page,'#includeResources').uncheck()
 ev.log('global-search-passed',total=total,offline=page.evaluate('!navigator.onLine'))

def check_dates(page,ev,full):
 ev.stage='historical-dates'
 assert page.locator('#dateFrom').is_enabled()
 page.locator('#query').fill('');reveal(page,'#includeResources').check();page.locator('#dateFrom').fill('1963-11-22');page.locator('#sameDate').click()
 for mode,total in [('overlap',31678 if full else 1),('exact',3 if full else 1)]:
  page.locator('#dateMatch').select_option(mode);page.locator('#search').click()
  expected=f"{total:,}".replace(',','.')+f" Treffer insgesamt · {min(total,30)} geladen"
  page.wait_for_function("s=>document.querySelector('#searchStatus').textContent===s && !document.querySelector('#search').disabled",arg=expected,timeout=120000)
  assert page.locator('#results tr').count()==min(total,30)
 page.locator('#dateFrom').fill('');page.locator('#dateTo').fill('');page.locator('#dateMatch').select_option('overlap');reveal(page,'#includeResources').uncheck()
 ev.log('historical-dates-passed',fullCatalogue=full,overlap=31678 if full else 1,exact=3 if full else 1)

def check_timeline(page,ev,full):
 ev.stage='historical-timeline'
 assert page.locator('#timelineApply').is_enabled()
 def ready():
  page.wait_for_function("document.querySelector('#timelineStatus').textContent.startsWith('Zeitachse bereit') && !document.querySelector('#timelineApply').disabled",timeout=120000)
 ready();assert page.locator('#timelineChart button').count()==24
 assert ('137.092' if full else '3') in page.locator('#timelineUnknown').inner_text()
 page.locator('#timelineEvent').fill('1963-11-22');page.locator('#timelineApply').click();ready()
 page.locator('#timelineScale').select_option('day');ready()
 event=page.locator('#timelineChart .event-day');assert event.count()==1;event.click()
 detail=page.locator('#timelineDetail').inner_text();assert ('31.678 Treffer insgesamt · 3 Einzeltage' if full else '1 Treffer insgesamt · 1 Einzeltage') in detail,detail
 assert page.locator('#timelineChart .event-window').count()==15
 if full:visual_evidence(page,ev,'#timeline','timeline-day')
 page.locator('#timelineMatch').select_option('exact');page.locator('#timelineUseBin').click()
 expected=3 if full else 1
 page.wait_for_function("s=>document.querySelector('#searchStatus').textContent===s && !document.querySelector('#search').disabled",arg=f'{expected} Treffer insgesamt · {expected} geladen',timeout=120000)
 assert page.locator('#results tr').count()==expected
 page.locator('#timelineScope').select_option('global');page.locator('#timelineQuery').fill('zzracnonexistenttokenzz');page.locator('#timelineApply').click();ready()
 assert page.locator('#timelineChart button').count()==24 and '0 Treffer insgesamt' in page.locator('#timelineDetail').inner_text()
 page.locator('#timelineUseBin').click();page.wait_for_function("document.querySelector('#searchStatus').textContent==='0 Treffer insgesamt · 0 geladen' && !document.querySelector('#search').disabled",timeout=120000)
 assert page.locator('#searchScope').input_value()=='global'
 page.locator('#searchScope').select_option('legacy')
 page.locator('#timelineNext').click();ready();assert page.locator('#timelineChart .event-day').count()==0
 # Drill into exact calendar children; a double click and the explicit button
 # are both exercised. The active event is cleared for exploratory navigation.
 page.locator('#timelineScope').select_option('legacy');page.locator('#timelineQuery').fill('');page.locator('#timelineEvent').fill('');page.locator('#timelineRoot').click();ready()
 def bin_at(day):return page.locator(f'#timelineChart button[data-from="{day}"]')
 bin_at('1960-01-01').dblclick();ready();assert page.locator('#timelineChart button').count()==10
 bin_at('1963-01-01').click();page.locator('#timelineZoom').click();ready();assert page.locator('#timelineChart button').count()==12
 bin_at('1963-11-01').dblclick();ready();assert page.locator('#timelineChart button').count()==30
 assert page.locator('#timelinePath button').count()==4 and page.locator('#timelinePath button').last.inner_text()=='1963-11'
 bin_at('1963-11-22').click();assert page.locator('#timelineZoom').is_disabled()
 assert ('31.678 Treffer insgesamt · 3 Einzeltage' if full else '1 Treffer insgesamt · 1 Einzeltage') in page.locator('#timelineDetail').inner_text()
 if full:visual_evidence(page,ev,'#timeline','timeline-drill-day')
 page.locator('#timelineUp').click();ready();assert page.locator('#timelineChart button').count()==12
 bin_at('1963-11-01').dblclick();ready();page.locator('#timelineDigitalOnly').check();page.locator('#timelineApply').click();ready()
 assert page.locator('#timelineChart button').count()==30
 bin_at('1963-11-22').click();digital_detail=page.locator('#timelineDetail').inner_text();match=re.search(r'([\d.]+) Einzeltage',digital_detail);assert match,digital_detail
 exact_digital=int(match.group(1).replace('.',''));assert 0<=exact_digital<=expected
 if not full:assert exact_digital==1
 page.locator('#timelineMatch').select_option('exact');page.locator('#timelineUseBin').click()
 page.wait_for_function("s=>document.querySelector('#searchStatus').textContent===s && !document.querySelector('#search').disabled",arg=f'{exact_digital} Treffer insgesamt · {exact_digital} geladen',timeout=120000)
 assert page.locator('#digitalOnly').is_checked()
 if full:visual_evidence(page,ev,'#timeline','timeline-digital-day')
 page.locator('#timelinePath button').nth(1).click();ready();assert page.locator('#timelineChart button').count()==10
 page.locator('#timelineDigitalOnly').uncheck();page.locator('#timelineRoot').click();ready();assert page.locator('#timelineChart button').count()==24
 reveal(page,'#digitalOnly').uncheck()
 ev.log('timeline-drill-passed',fullCatalogue=full,offline=page.evaluate('!navigator.onLine'),exactDigital=exact_digital,digitalTransfer=True,calendarChildren=True,breadcrumbs=True)
 # Restore ordinary search filters and the initial timeline query for subsequent tests.
 page.locator('#timelineScope').select_option('legacy');page.locator('#timelineQuery').fill('');page.locator('#timelineEvent').fill('');page.locator('#timelineScale').select_option('decade');ready()
 page.locator('#query').fill('');page.locator('#dateFrom').fill('');page.locator('#dateTo').fill('');page.locator('#dateMatch').select_option('overlap');reveal(page,'#includeResources').uncheck()
 ev.log('historical-timeline-passed',fullCatalogue=full,exact=expected,zeroBins=True,transfer=True,offline=page.evaluate('!navigator.onLine'))

def offline_restart(browser_type,profile,site_url,ev,reference,full,expected_version):
 ev.stage='offline-restart'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  ctx.set_offline(True)
  page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url.split('?')[0]))
  with ev.watch(page):
   response=page.goto(site_url,timeout=60000);assert response and response.from_service_worker, 'Offline navigation was not served by service worker';ev.wait(page,'offline-catalogue-open',"document.querySelector('#status').textContent==='Katalog geöffnet' && !document.querySelector('#auto').disabled",since=0,timeout=300000)
   assert page.evaluate('!navigator.onLine && !!navigator.serviceWorker.controller')
   check_ready(page);assert_app_version(page,expected_version)
   page.wait_for_function("document.querySelector('#appUpdateStatus').textContent.includes('Offline')")
   check_archive_root(page,ev,full)
   check_dates(page,ev,full)
   check_timeline(page,ev,full)
   check_global(page,ev,full)
   assert ev.reference(page,full)==reference
   page.locator('#selectionLoadLocal').click();page.wait_for_function("document.querySelector('#explorerStatus').textContent.includes('Archividentitäten geprüft und lokal geladen') && !document.querySelector('#explorerControls').disabled",timeout=300000)
   assert page.locator('#selectionLabel').input_value()=='Offline fixture test'
   assert page.locator('#results tr').count()==1
   check_visual(page,ev,1)
   keys=page.evaluate("async()=>{const p='rac-shell-v1:'+new URL('./',location.href).href+':';const a=(await caches.keys()).filter(k=>k.startsWith(p));return (await Promise.all(a.map(async k=>(await (await caches.open(k)).keys()).map(r=>r.url)))).flat()}")
   assert any(k.endswith('/visual-layout.mjs') for k in keys) and any(k.endswith('/visual-ui.mjs') for k in keys) and any(k.endswith('/archive-visual.mjs') for k in keys)
   assert any(k.endswith('/timeline.mjs') for k in keys) and any(k.endswith('/timeline-ui.mjs') for k in keys) and any(k.endswith('/catalogue-service.mjs') for k in keys)
   assert all(any(k.endswith('/'+name) for k in keys) for name in ('treemap-preview.mjs','preview-demo-landscape.svg','preview-demo-portrait.svg','preview-demo-document.svg'))
   assert keys and not any('catalogues/' in k or k.endswith('.zip') or k.endswith('.sqlite') for k in keys)
   assert not any('catalogue.sqlite.zip' in r or '/releases/assets/' in r for r in requests)
   assert json.loads(page.locator('#installation').text_content())['downloadedBytes']==0
   return {'status':'passed','offline':True,'cachedShellAssets':len(keys),'catalogueDownloadRequests':0,'reference':reference,'localSelectionRestored':True,'visualExplorerOffline':True,'archiveRootOffline':True}

def save_offline_selection(page):
 wait_shell(page)
 assert page.locator('#results tr').count()==1, 'Expected one visible reference row before saving offline selection'
 page.locator('#clearSelection').click();page.locator('#selectVisible').click()
 assert page.locator('#results tr input[type=checkbox]:checked').count()==1, 'Expected one selected reference row'
 page.locator('#selectionLabel').fill('Offline fixture test');page.locator('#selectionSaveLocal').click()
 page.wait_for_function("document.querySelector('#explorerStatus').textContent==='1 Archivalien lokal gesichert.' && !document.querySelector('#explorerControls').disabled",timeout=300000)

def check_deep_links(browser_type,profile,site_url,ev,full):
 tag='catalogue-2026-12-19-v2' if full else 'catalogue-fixture-v2'
 cases=[('visual',{'node':71133,'aid':'FA084.xml','chart':'sunburst','weight':'descriptions'} if full else {'aid':'FA057.xml','component':'fixture','digital':'only'}),('search',{'q':'Kennedy' if full else 'Nelson Rockefeller','scope':'global','resources':'true','autorun':'true'}),('timeline',{'zoom':'day','anchor':'1963-11-22','selected':'1963-11-22','event':'1963-11-22','path':'1960-01-01/1969-12-31,1963-01-01/1963-12-31,1963-11-01/1963-11-30'})]
 for view,params in cases:
  ev.stage='deep-link-'+view
  with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
   ctx.set_offline(True)
   page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url))
   with ev.watch(page):
    url=site_url+'?'+urllib.parse.urlencode({'v':'1','view':view,'catalogue':tag,**params})
    response=page.goto(url,timeout=60000);assert response and response.from_service_worker
    page.wait_for_function("document.querySelector('#researchLinkStatus').textContent.startsWith('Recherchelink angewendet') && document.querySelector('#catalogueReady').dataset.state==='ready'",timeout=300000)
    assert page.locator('#activeVersion').inner_text()==tag
    reopened=json.loads(page.locator('#installation').text_content());assert reopened['validationMode']=='fast' and not reopened['hashRecomputed']
    if view!='visual':assert page.locator('#archiveChart [data-archive-id]').count()==0
    if view!='timeline':assert page.locator('#timelineChart button').count()==0
    if view=='visual':
     assert page.locator('#archivePath button').count()==(3 if full else 4)
     if full:assert page.locator('#archiveChart path[data-archive-id]').count()==2937
     else:assert page.locator('#archiveDigitalOnly').is_checked()
    elif view=='search':
     assert page.locator('#searchScope').input_value()=='global'
     assert page.locator('#searchStatus').inner_text()==('831 Treffer insgesamt · 30 geladen' if full else '1 Treffer insgesamt · 1 geladen')
    else:
     assert page.locator('#timelineChart button').count()==30 and page.locator('#timelinePath button').count()==4
     assert page.locator('#timelineChart button[aria-pressed=true]').get_attribute('data-from')=='1963-11-22'
    page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.__copiedLink=text;}}})")
    page.locator('#share-'+view).click();page.wait_for_function("!!window.__copiedLink")
    copied=urllib.parse.parse_qs(urllib.parse.urlsplit(page.evaluate('window.__copiedLink')).query)
    assert copied['view']==[view] and copied['catalogue']==[tag]
    if view=='visual':
     if full:assert copied['node']==['71133']
     page.locator('#linkPin').uncheck();page.evaluate("window.__copiedLink=''");page.locator('#share-visual').click();page.wait_for_function("!!window.__copiedLink")
     moving=urllib.parse.parse_qs(urllib.parse.urlsplit(page.evaluate('window.__copiedLink')).query)
     assert 'catalogue' not in moving and 'node' not in moving and (moving.get('component') or moving.get('uri'))
    if view=='timeline':assert copied['path']==[params['path']] and copied['selected']==['1963-11-22']
    if view=='search':
     page.locator('#visualNav').click();page.wait_for_function("document.querySelector('#archiveChart [data-archive-id]') && !document.querySelector('#archiveControls').disabled",timeout=120000)
     page.locator('#timelineNav').click();page.wait_for_function("document.querySelector('#timelineChart button') && !document.querySelector('#timelineApply').disabled",timeout=120000)
     ev.log('deferred-views-passed',offline=True,fullCatalogue=full)
    assert not any('catalogue.sqlite.zip' in x for x in requests)
    ev.log('deep-link-passed',view=view,offline=True,fullCatalogue=full)


def check_discovery_links(browser_type,profile,site_url,ev,full):
 ev.stage='discovery-register-deep-links'
 tag='catalogue-2026-12-19-v2' if full else 'catalogue-fixture-v2'
 version='rac-online-discovery-2026-12-18-v1'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  ctx.set_offline(True)
  page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url))
  def open_link(p,view,mode,**extra):
   response=p.goto(site_url+'?'+urllib.parse.urlencode({'v':'1','view':view,'catalogue':tag,'digital':mode,'discovery':version,**extra}),timeout=60000)
   assert response and response.from_service_worker
   p.wait_for_function("document.querySelector('#catalogueReady').dataset.state==='ready' && /Recherchelink (angewendet|konnte nicht)/.test(document.querySelector('#researchLinkStatus').textContent)",timeout=300000)
   return p.locator('#researchLinkStatus').inner_text()
  with ev.watch(page):
   msg=open_link(page,'search','online',resources='true',autorun='true')
   if not full:
    assert 'konnte nicht' in msg and 'Register' in msg
    assert page.locator('#searchStatus').inner_text()==''
    ev.log('discovery-register-incompatible-catalogue-passed',offline=True)
    return
   assert msg.startswith('Recherchelink angewendet')
   assert page.locator('#searchStatus').inner_text()=='23.902 Treffer insgesamt · 30 geladen'
   assert page.locator('#digitalOnlyMode').input_value()=='online'
   page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.__copiedLink=text;}}})")
   page.locator('#linkPin').uncheck();page.locator('#share-search').click();page.wait_for_function("!!window.__copiedLink")
   link=urllib.parse.parse_qs(urllib.parse.urlsplit(page.evaluate('window.__copiedLink')).query)
   assert link['digital']==['online'] and link['discovery']==[version] and link['catalogue']==[tag]
   second=ctx.new_page();second.on('request',lambda r:requests.append(r.url))
   with ev.watch(second):
    assert open_link(second,'visual','direct',node='445385',aid='FA426.xml').startswith('Recherchelink angewendet')
    info=second.locator('#archiveCurrentDigital');assert info.locator('a[href="https://iiif.rockarch.org/pdfs/DjzRLg9zn6HqHRG2JuT29D"]').count()==1
    assert 'Manueller Zugriff gemeldet am 2026-12-20' in info.inner_text()
    assert info.locator('a[href="https://dimes.rockarch.org/objects/DjzRLg9zn6HqHRG2JuT29D"]').count()==1
    assert info.locator('a[data-source-kind="viewer"]').get_attribute('href')=='https://dimes.rockarch.org/objects/DjzRLg9zn6HqHRG2JuT29D/view'
    assert info.locator('a').first.get_attribute('data-source-kind')=='viewer'
    assert info.locator('a[data-source-kind="candidate"]').count()==0
    assert not second.locator('#archiveDiagramControls').is_visible()
    second.locator('#archiveOpenDetail').click();second.wait_for_function("document.querySelector('#explorerStatus').textContent==='Details geladen.' && !document.querySelector('#explorerControls').disabled")
    assert second.locator('#detail .source-panel a[data-source-kind="viewer"]').get_attribute('href')=='https://dimes.rockarch.org/objects/DjzRLg9zn6HqHRG2JuT29D/view'
    # Resolve reference identities from the exact cached sidecar, not titles or guessed node IDs.
    konig,candidate=second.evaluate("""async()=>{const d=await (await fetch('./online-discovery.json')).json();return [d.records.find(r=>r[1]==='/objects/PCPDtFVVkCFKq2zze7F6mr')?.[0],d.records.find(r=>r[1]?.startsWith('/objects/')&&r[1]!=='/objects/PCPDtFVVkCFKq2zze7F6mr'&&!d.media[String(r[0])])?.[0]];}""")
    assert konig and candidate
    assert open_link(second,'visual','online',node=str(konig)).startswith('Recherchelink angewendet')
    info=second.locator('#archiveCurrentDigital');assert info.locator('a[data-source-kind="viewer"]').get_attribute('href')=='https://dimes.rockarch.org/objects/PCPDtFVVkCFKq2zze7F6mr/view'
    assert info.locator('a[data-source-kind="pdf"]').get_attribute('href')=='https://iiif.rockarch.org/pdfs/PCPDtFVVkCFKq2zze7F6mr'
    assert 'separate Beobachtung' in info.inner_text()
    visual_evidence(second,ev,'#archive-visual','direct-media-endpoint',allow_offline=True)
    assert open_link(second,'visual','online',node=str(candidate)).startswith('Recherchelink angewendet')
    info=second.locator('#archiveCurrentDigital');assert info.locator('a[data-source-kind="viewer"]').is_visible()
    assert info.locator('a[data-source-kind="candidate"]').count()==1 and not info.locator('a[data-source-kind="candidate"]').is_visible()
    info.locator('.discovery-actions details summary').click();assert info.locator('a[data-source-kind="candidate"]').is_visible()
    assert 'unbestätigt' in info.locator('a[data-source-kind="candidate"]').inner_text()
    assert page.locator('#searchStatus').inner_text()=='23.902 Treffer insgesamt · 30 geladen'
   second.close()
   assert open_link(page,'timeline','online',zoom='day',anchor='1963-11-22',event='1963-11-22',resources='true').startswith('Recherchelink angewendet')
   assert page.locator('#timelineDigitalOnlyMode').input_value()=='online'
   page.locator('#timelineUseBin').click();page.wait_for_function("document.querySelector('#searchStatus').textContent.includes('Treffer insgesamt') && !document.querySelector('#search').disabled",timeout=120000)
   assert page.locator('#digitalOnlyMode').input_value()=='online'
   assert not any('catalogue.sqlite.zip' in r or 'api.rockarch.org' in r or 'iiif.rockarch.org' in r or 'dimes.rockarch.org' in r for r in requests)
   ev.log('discovery-register-deep-links-passed',offline=True,fullCatalogue=True,searchTotal=23902,sharedTabs=True,explicitPdf=True,timelineTransfer=True)

def check_shared_offline(browser_type,profile,site_url,ev,full,reference,second_reference):
 """Two independent versions, one owner, no network, automatic owner transfer."""
 primary='catalogue-2026-12-19-v2' if full else 'catalogue-fixture-v1'
 secondary=primary if full else 'catalogue-fixture-v2'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  ctx.set_offline(True)
  owner=ctx.pages[0] if ctx.pages else ctx.new_page();follower=ctx.new_page();third=ctx.new_page()
  requests=[];workers=[]
  for p in (owner,follower,third):
   p.on('request',lambda r:requests.append(r.url));p.on('worker',lambda w:workers.append(w.url))
  def open_link(p,tag,q):
   response=p.goto(site_url+'?'+urllib.parse.urlencode({'view':'search','q':q,'catalogue':tag,'autorun':'true'}),timeout=60000)
   assert response and response.from_service_worker
   ev.wait(p,'shared-offline-open',"document.querySelector('#researchLinkStatus').textContent.startsWith('Recherchelink angewendet') && document.querySelector('#catalogueReady').dataset.state==='ready'",since=0,timeout=120000)
   assert p.locator('#activeVersion').inner_text()==tag
  with ev.watch(owner),ev.watch(follower),ev.watch(third):
   open_link(owner,primary,'Nelson Rockefeller');open_link(follower,secondary,'Nelson Rockefeller');open_link(third,secondary,'zzracnonexistenttokenzz')
   assert len([w for w in workers if w.endswith('/worker.mjs')])==1,workers
   assert ev.reference(owner,full)==reference
   assert ev.reference(follower,full)==second_reference
   assert third.locator('#searchStatus').inner_text().startswith('Keine Treffer')
   # Selecting another catalogue does not change the active database in this tab or other tabs.
   if not full:
    reveal(follower,'#version').select_option(primary)
    follower.wait_for_function("!document.querySelector('#version').disabled")
    assert follower.locator('#activeVersion').inner_text()==secondary
    assert ev.reference(follower,False)==second_reference
   owner.close()
   # Do not reload or reapply the deep link. The next query must reconnect automatically.
   assert ev.reference(follower,full)==second_reference
   assert ev.reference(third,full)==second_reference
   assert follower.locator('#activeVersion').inner_text()==secondary
   assert len([w for w in workers if w.endswith('/worker.mjs')])==2,workers
   assert not any('catalogue.sqlite.zip' in r or '/releases/assets/' in r for r in requests)
   ev.log('shared-owner-transfer-passed',offline=True,fullCatalogue=full,independentVersions=not full,workers=len(workers),catalogueDownloadRequests=0)

def check(browser_type,site_url,file,bad,profile,full,ev,expected_version):
 ev.stage='launch-first-profile'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page()
  first_requests=[];page.on('request',lambda r:first_requests.append(r.url))
  with ev.watch(page):
   ev.stage='navigate-first';page.goto(site_url if full else site_url+'?view=visual&catalogue=catalogue-fixture-v1&node=1&aid=FA057.xml&component=fixture&chart=sunburst&digital=only');assert_research_first(page,expected_version);ev.log('page-capabilities',**page.evaluate('()=>({secureContext:isSecureContext,storage:typeof navigator.storage,getDirectory:typeof navigator.storage?.getDirectory,locks:typeof navigator.locks,userAgent:navigator.userAgent})'));ev.wait(page,'initialize',"document.querySelector('#status').textContent.includes('bereit')",since=0)
   if not full:assert not any('catalogue.sqlite.zip' in x for x in first_requests)
   if bad:
    since=ev.event_count(page);reveal(page,'#file').set_input_files(str(bad));reveal(page,'#install').click();ev.wait(page,'reject-mutated-zip',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='import-error'&&x.error.includes('mismatch')) && !document.querySelector('#install').disabled",timeout=30000,allow_error=True,since=since)
   since=ev.event_count(page);reveal(page,'#file').set_input_files(str(file));reveal(page,'#install').click();ev.wait(page,'import-catalogue',"document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=600000,since=since)
   if not full:
    page.wait_for_function("document.querySelector('#researchLinkStatus').textContent.startsWith('Recherchelink angewendet') && !document.querySelector('#archiveControls').disabled",timeout=120000)
    assert page.locator('#archivePath button').count()==4 and page.locator('#archiveDigitalOnly').is_checked()
    assert page.locator('#archiveCurrentDigital a[href="https://dimes.rockarch.org/objects/Fixture123"]').count()==1
    page.locator('#archiveRoot').click();page.wait_for_function("!document.querySelector('#archiveControls').disabled && document.querySelector('#archivePath').children.length===1",timeout=120000)
    page.locator('#archiveDigitalOnly').uncheck();page.wait_for_function("!document.querySelector('#archiveControls').disabled",timeout=120000)
    page.locator('#archiveTreemap').click();ev.log('deep-link-first-install-passed')
   check_ready(page);ev.stage='published-build-status'
   page.wait_for_function("document.querySelector('#appUpdateStatus').textContent.includes('entspricht dem veröffentlichten Build')")
   check_archive_root(page,ev,full)
   ev.stage='copy-installation';check_copy(page,'#installation')
   page.locator('#query').fill('Nelson Rockefeller');page.locator('#search').click();page.wait_for_function("document.querySelector('#searchStatus').textContent.includes('Treffer') && !document.querySelector('#search').disabled");assert page.locator('#results tr').count()>0;page.locator('#query').fill('');first=json.loads(page.locator('#installation').text_content());assert first['nativeReadOnly']==1 and first['fts5'] and not first['reused'];assert first['validationMode']=='full' and first['integrity']=='ok' and first['foreignKeys']=='ok';reference=ev.reference(page,full)
   if not full:check_explorer(page,ev,profile.parent)
   else:
    check_full_explorer(page,ev);check_dates(page,ev,True);check_timeline(page,ev,True);check_global(page,ev,True)
   since=ev.event_count(page);page.locator('#reopen').click();ev.wait(page,'reopen',"document.querySelector('#installation').textContent.includes('reopenMs')",timeout=300000,since=since)
   warm=json.loads(page.locator('#installation').text_content());assert warm['validationMode']=='fast' and warm['connectionReused'] and not warm['hashRecomputed'];assert warm['integrity'] is None and warm['foreignKeys'] is None;ev.log('fast-reopen-passed',sameConnection=True,validationMs=warm['validationMs'],reopenMs=warm['reopenMs'])
   second=ctx.new_page()
   with ev.watch(second):
    ev.stage='navigate-second-tab';second.goto(site_url+'?view=search&q=zzracnonexistenttokenzz&autorun=true&catalogue='+first['tag']);ev.wait(second,'shared-second-tab',"document.querySelector('#researchLinkStatus').textContent.startsWith('Recherchelink angewendet') && document.querySelector('#catalogueReady').dataset.state==='ready'",since=0,timeout=120000)
    shared=json.loads(second.locator('#installation').text_content());assert shared['connectionReused'] and shared['validationMode']=='fast' and not shared['hashRecomputed'] and shared['downloadedBytes']==0
    assert second.locator('#searchStatus').inner_text().startswith('Keine Treffer')
    assert ev.reference(page,full)==reference
    assert second.locator('#searchStatus').inner_text().startswith('Keine Treffer')
    ev.log('shared-second-tab-passed',fullCatalogue=full,reused=True,independentResults=True,reopenMs=shared['reopenMs'])
   second.close();ev.reference(page,full)
   if not full:
    # Simulate the old 0.3.0b profile: marker and SAH file exist but no active pointer.
    page.evaluate("async()=>{const r=await (await navigator.storage.getDirectory()).getDirectoryHandle('rac-browser-lab-v1');await r.removeEntry('active-catalogue.json')}")
   if browser_type.name in ('chromium','firefox'):wait_shell(page)
   page.close()
 # Real browser restart with same profile, not only page reload.
 ev.stage='launch-restart-profile'
 with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
  page=ctx.pages[0] if ctx.pages else ctx.new_page();requests=[];page.on('request',lambda r:requests.append(r.url))
  with ev.watch(page):
   ev.stage='navigate-restart';page.goto(site_url);ev.wait(page,'auto-reopen-after-restart',"document.querySelector('#status').textContent==='Katalog geöffnet'",timeout=300000,since=0);second=json.loads(page.locator('#installation').text_content());assert second['downloadedBytes']==0 and second['record']['sha256']==first['sha256'];assert not any('catalogue.sqlite.zip' in r for r in requests)
   assert second['validationMode']=='fast' and not second['connectionReused'] and not second['hashRecomputed'];assert second['countSource']=='verified-marker' and second['integrity'] is None and second['foreignKeys'] is None;ev.log('fast-reopen-passed',sameConnection=False,validationMs=second['validationMs'],reopenMs=second['reopenMs'])
   assert ev.reference(page,full)==reference
   multi=None
   if not full:
    # A legacy marker with no proof of completed full checks must never take the fast path.
    page.evaluate("async()=>{const r=await (await navigator.storage.getDirectory()).getDirectoryHandle('rac-browser-lab-v1');const files=JSON.parse(document.querySelector('#localVersions').textContent);const v=files.find(v=>v.active);const h=await r.getFileHandle('verified-'+v.tag+'-'+v.sha256+'.json');const marker=JSON.parse(await (await h.getFile()).text());delete marker.integrity;const w=await h.createWritable();await w.write(JSON.stringify(marker));await w.close();}")
    since=ev.event_count(page);page.locator('#reopen').click();ev.wait(page,'legacy-marker-full-recheck',"JSON.parse(document.querySelector('#installation').textContent).validationMode==='full' && !document.querySelector('#reopen').disabled",timeout=300000,since=since)
    repaired=json.loads(page.locator('#installation').text_content());assert repaired['hashRecomputed'] and repaired['record']['integrity']=='ok' and repaired['record']['foreignKeys']=='ok';ev.log('legacy-marker-full-recheck-passed')
    # Reopening resets the visible result list, including when the same catalogue is verified again.
    # Restore the reference search before saving a nonempty selection; verify its identity again.
    assert ev.reference(page,False)==reference
    ev.log('reference-after-full-recheck-passed')
   if full:
    since=ev.event_count(page);reveal(page,'#verify').click();ev.wait(page,'full-stored-hash',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='stored-hash')",timeout=600000,since=since)
   if not full:
    def select(tag):
     since=ev.event_count(page);page.locator('#version').select_option(tag);ev.wait(page,'select-version',f"document.querySelector('#catalogue').textContent.startsWith('{tag}') && !document.querySelector('#version').disabled",since=since)
    def verify(tag):
     since=ev.event_count(page);reveal(page,'#verify').click();ev.wait(page,'stored-hash',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='stored-hash'&&x.tag==='{tag}')",timeout=300000,since=since)
    if browser_type.name in ('chromium','firefox'):save_offline_selection(page)
    verify('catalogue-fixture-v1');select('catalogue-fixture-v2')
    assert page.locator('#dateFrom').is_disabled() and page.locator('#timelineApply').is_disabled() and page.locator('#searchScope').is_disabled()
    assert page.locator('#activeVersion').inner_text()=='catalogue-fixture-v1';assert ev.reference(page,False)==reference
    # Failure while selecting another version must leave the active version intact.
    since=ev.event_count(page);reveal(page,'#file').set_input_files(str(bad));reveal(page,'#install').click();ev.wait(page,'failed-second-import',f"JSON.parse(document.querySelector('#events').textContent||'[]').slice({since}).some(x=>x.name==='import-error'&&(x.error.includes('mismatch')||x.error.includes('Unexpected file size'))) && !document.querySelector('#install').disabled",allow_error=True,since=since)
    assert page.locator('#activeVersion').inner_text()=='catalogue-fixture-v1';assert ev.reference(page,False)==reference
    since=ev.event_count(page);reveal(page,'#pages').click();ev.wait(page,'same-origin-import',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2' && !document.querySelector('#version').disabled",timeout=120000,since=since)
    imported=json.loads(page.locator('#installation').text_content());assert imported['transport']=='pages' and imported['downloadedBytes']>0
    check_dates(page,ev,False);check_timeline(page,ev,False);check_global(page,ev,False);v2=ev.reference(page,False);assert v2['title'].endswith('v2') and '/'+('b'*40)+'/' in v2['source_url'];verify('catalogue-fixture-v2')
    before=len([r for r in requests if 'catalogue.sqlite.zip' in r]);select('catalogue-fixture-v1');since=ev.event_count(page);page.locator('#auto').click();ev.wait(page,'cached-version-switch',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v1' && !document.querySelector('#version').disabled",since=since)
    assert ev.reference(page,False)==reference;assert len([r for r in requests if 'catalogue.sqlite.zip' in r])==before;assert json.loads(page.locator('#installation').text_content())['downloadedBytes']==0
    assert page.locator('#dateFrom').is_disabled() and page.locator('#timelineApply').is_disabled() and page.locator('#searchScope').is_disabled()
    if browser_type.name in ('chromium','firefox'):
     page.locator('#selectionLoadLocal').click();page.wait_for_function("document.querySelector('#explorerStatus').textContent.includes('Archividentitäten geprüft und lokal geladen') && !document.querySelector('#explorerControls').disabled",timeout=120000);assert page.locator('#selectionLabel').input_value()=='Offline fixture test'
     ev.log('schema1-selection-preserved')
    select('catalogue-fixture-v2');since=ev.event_count(page);page.locator('#reopen').click();ev.wait(page,'activate-second',"document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2' && !document.querySelector('#version').disabled",since=since)
    multi={'status':'passed','mirrorImport':imported,'firstReference':reference,'secondReference':v2,'cachedSwitchDownloadRequests':0}
   if full and browser_type.name in ('chromium','firefox'):
    ev.reference(page,True);save_offline_selection(page)
   ev.stage='export-report'
   with page.expect_download() as dl:reveal(page,'#report').click()
   evidence=json.loads(Path(dl.value.path()).read_text());ev.snapshot(page)
 if not full:
  with browser_type.launch_persistent_context(str(profile),headless=True,accept_downloads=True) as ctx:
   page=ctx.pages[0] if ctx.pages else ctx.new_page();req=[];page.on('request',lambda r:req.append(r.url))
   with ev.watch(page):
    page.goto(site_url);ev.wait(page,'restart-active-second',"document.querySelector('#status').textContent==='Katalog geöffnet' && document.querySelector('#activeVersion').textContent==='catalogue-fixture-v2'",timeout=120000,since=0)
    assert ev.reference(page,False)==multi['secondReference'];assert not any('catalogue.sqlite.zip' in r for r in req);assert sum(v['installed'] for v in json.loads(page.locator('#localVersions').text_content()))==2
    multi['restartActiveVersion']='catalogue-fixture-v2';multi['restartDownloadRequests']=0
    if browser_type.name in ('chromium','firefox'):save_offline_selection(page)
 offline=offline_restart(browser_type,profile,site_url,ev,reference if full else multi['secondReference'],full,expected_version) if browser_type.name in ('chromium','firefox') else {'status':'not-tested','reason':'Diagnostic WebKit; offline emulation not required'}
 if browser_type.name in ('chromium','firefox'):
  check_deep_links(browser_type,profile,site_url,ev,full)
  check_discovery_links(browser_type,profile,site_url,ev,full)
  check_shared_offline(browser_type,profile,site_url,ev,full,reference,reference if full else multi['secondReference'])
 return {'offline':offline,'multiVersion':multi,'status':'passed','fullCatalogue':full,'first':first,'restart':second,'restartEvidence':evidence,'networkRequestsOnRestart':requests}

def main():
 p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--full',action='store_true');p.add_argument('--browser',choices=['chromium','firefox','webkit'],default='chromium');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 diagnostics=a.out/('full' if a.full else 'fixture');diagnostics.mkdir(exist_ok=True);ev=Evidence(diagnostics);ev.stage='prepare-fixture'
 try:
  expected_version=expected_app_version(Path(__file__).resolve().parents[2]/'browser-lab'/'app.mjs')
  ev.log('expected-app-version',version=expected_version)
  with tempfile.TemporaryDirectory() as t:
   tmp=Path(t);site=tmp/'site';shutil.copytree(a.site,site)
   if a.full:
    m=json.loads((site/'catalogue-manifest.json').read_text());file=tmp/'catalogue.sqlite.zip';url=f"https://github.com/newyear2006/rac-research-data/releases/download/{m['tag']}/catalogue.sqlite.zip";t0=time.monotonic()
    with urllib.request.urlopen(url.rsplit('/',1)[0]+'/catalogue-manifest.json',timeout=120) as r:assert json.load(r)==m,'Published manifest does not match reviewed pin'
    with urllib.request.urlopen(url,timeout=120) as r,file.open('wb') as f:shutil.copyfileobj(r,f,1024*1024)
    assert file.stat().st_size==m['assets']['catalogue.sqlite.zip']['bytes'] and digest(file)==m['assets']['catalogue.sqlite.zip']['sha256'];bad=None
   else:file,bad=fixture(site,tmp)
   generate(site)  # Fixture manifests differ from the actual release; reseal the offline shell.
   class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(site),**kwargs)
   server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
   try:
    with sync_playwright() as pw:r=check(getattr(pw,a.browser),f'http://127.0.0.1:{server.server_port}/',file,bad,tmp/'profile',a.full,ev,expected_version)
   finally:server.shutdown();server.server_close()
  r['browser']=a.browser
 except Exception as e:
  r={'status':'failed','browser':a.browser,'fullCatalogue':a.full,'error':str(e),'stage':ev.stage,'traceback':traceback.format_exc()};print(r);(a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));raise
 finally:ev.save()
 (a.out/f'{a.browser}-{a.full}.json').write_text(json.dumps(r,indent=2));print(a.browser,r['status'])
if __name__=='__main__':main()
