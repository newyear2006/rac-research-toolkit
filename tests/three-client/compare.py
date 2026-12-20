#!/usr/bin/env python3
"""One pinned catalogue, actual Python CLI code, native PowerShell, browser worker/OPFS."""
import argparse
import contextlib
import http.server
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from search_catalogue import search
from research_selection import catalogue,entry,make_selection,read_selection,save,load,digest
QUERIES=json.loads(Path(__file__).with_name('queries.json').read_text(encoding='utf-8'))
DATE_QUERIES=json.loads(Path(__file__).with_name('date-queries.json').read_text(encoding='utf-8'))
GLOBAL_QUERIES=json.loads(Path(__file__).with_name('global-queries.json').read_text(encoding='utf-8'))
def queries_for(schema): return QUERIES + (DATE_QUERIES+GLOBAL_QUERIES if str(schema)=='2' else [])
KEYS=('id','aid','title','level','date_text','signature','component_id','aspace_uri','source_url','online_status')

def project(rows,keys=KEYS):
    return [{k:r[k] for k in keys} for r in rows]

def python_args(q,identity):
    args=dict(query=None,phrase=False,aid=None,level=None,aspace_uri=None,year_from=None,year_to=None,include_unknown_dates=False,box=None,folder=None,mets='any',include_resources=False,limit=30,commit=identity['source_commit'])
    args.update(q);return args

def python_queries(db,identity):
    result={}
    for q in queries_for(identity['schema']):
        result[q['name']]=search(db,SimpleNamespace(**python_args(q,identity)))
    return result

def same(a,b,label):
    if a!=b: raise AssertionError(f'{label}: mismatch: {str(a)[:700]} != {str(b)[:700]}')

def ps_run(mode,db,provider,work):
    subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',str(Path(__file__).with_name('powershell-client.ps1')),'-Database',str(db),'-Provider',str(provider),'-Work',str(work),'-Mode',mode],check=True,cwd=ROOT)

@contextlib.contextmanager
def serve(site):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self,*args,**kw): super().__init__(*args,directory=str(site),**kw)
        def log_message(self,*args): pass
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield f'http://127.0.0.1:{server.server_port}/'
    finally:server.shutdown();server.server_close();thread.join()

def browser_collect(site,db,manifest,work,ids):
    from playwright.sync_api import sync_playwright
    # Test-only entry point: use the shipped worker directly, avoiding DOM text
    # parsing and keeping production search/selection code unmodified.
    (site/'three-client-test.html').write_text('<!doctype html><meta charset="utf-8"><title>CI only</title><input type="file" id="database">',encoding='utf-8')
    with serve(site) as url,sync_playwright() as pw:
        with pw.chromium.launch_persistent_context(str(work/'profile'),headless=True) as ctx:
            page=ctx.pages[0] if ctx.pages else ctx.new_page();page.goto(url+'three-client-test.html')
            page.evaluate('''()=>{const worker=new Worker('./worker.mjs',{type:'module'});let id=0;const pending=new Map();window.callRac=(op,...args)=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});worker.postMessage({id:n,op,args});});worker.onmessage=({data:m})=>{const p=pending.get(m.id);if(!p)return;pending.delete(m.id);m.ok?p.resolve(m.result):p.reject(Error(m.error));};worker.onerror=e=>{for(const p of pending.values())p.reject(Error(e.message||'worker error'));pending.clear();};}''')
            def rpc(op,*args):
                # evaluate() has no default timeout for promises; the workflow has a hard timeout.
                return page.evaluate('([op,args])=>window.callRac(op,...args)',[op,args])
            env=rpc('init',manifest,[],None);assert not env['installed']
            page.locator('#database').set_input_files(str(db))
            installed=page.evaluate("()=>window.callRac('install',document.querySelector('#database').files[0])")
            same(installed['sha256'],manifest['database']['sha256'],'OPFS SHA-256');same(installed['nativeReadOnly'],1,'OPFS read-only')
            searches={q['name']:rpc('search',{k:v for k,v in q.items() if k!='name'}) for q in queries_for(manifest['schema_version'])}
            results={name:r['results'] for name,r in searches.items()}
            date_totals={q['name']:searches[q['name']]['total'] for q in DATE_QUERIES+GLOBAL_QUERIES} if str(manifest['schema_version'])=='2' else {}
            stats={q['name']:rpc('searchStatistics',{k:v for k,v in q.items() if k!='name'}) for q in queries_for(manifest['schema_version']) if q['name']=='signature' or q['name'].startswith('global-') or q['name']=='date-exact'}
            date_detail=rpc('explore','details',results['date-exact'][0]['id'])['archivalDates'] if results.get('date-exact') else []
            same([x['id'] for x in results['signature']],[ids[0]],'reference')
            detail=rpc('explore','details',ids[0]);children=rpc('explore','children',detail['node']['parent_id'],0,100)
            if children['more']:raise AssertionError('Reference children exceed page')
            exported=rpc('selection','export',ids,'Public CI reference selection');save(work/'browser-selection.json',exported)
            imports={name:rpc('selection','import',load(work/f'{name}-selection.json')) for name in ('python','powershell')}
            try:rpc('selection','import',load(work/'bad-selection.json'))
            except Exception as e:
                if 'identity mismatch' not in str(e): raise
            else:raise AssertionError('Browser accepted tampered identity')
            return {'queries':results,'statistics':stats,'dateTotals':date_totals,'dateDetail':date_detail,'detail':detail,'children':children['results'],'imports':imports,'installed':installed,'sqlite':env['sqlite'],'browser':pw.chromium.name}

def run(a,report):
    manifest=json.loads((a.site/'catalogue-manifest.json').read_text());same(digest(a.db),manifest['database']['sha256'],'input SHA-256')
    with tempfile.TemporaryDirectory() as t:
        work=Path(t);site=work/'site';shutil.copytree(a.site,site)
        with catalogue(a.db) as (db,identity):
            py=python_queries(db,identity);same(len(py['signature']),1,'Python reference count');ref=py['signature'][0]
            ids=[ref['id'],ref['ancestor_context'][0]['id']];expected=[entry(db,identity,i) for i in ids]
            doc=make_selection(db,identity,ids,'Public CI reference selection');save(work/'python-selection.json',doc)
            doc['entries'][0]['blob']='0'*40;save(work/'bad-selection.json',doc)
            try:read_selection(db,identity,doc)
            except ValueError:pass
            else:raise AssertionError('Python accepted tampered identity')
            report['stage']='powershell-collect';ps_run('collect',a.db,a.provider,work);ps=json.loads((work/'powershell.json').read_text())
            report['stage']='browser-collect';br=browser_collect(site,a.db,manifest,work,ids)
            report['stage']='compare-search';report['queries']={}
            for name,rows in py.items():
                same(project(ps['queries'][name]),project(rows),f'{name}: PowerShell vs Python')
                same(project(br['queries'][name]),project(rows),f'{name}: Browser vs Python')
                report['queries'][name]={'returned':len(rows),'ids':[r['id'] for r in rows]}
            stats={q['name']:search(db,SimpleNamespace(**python_args(q,identity),statistics=True)) for q in queries_for(identity['schema']) if q['name']=='signature' or q['name'].startswith('global-') or q['name']=='date-exact'}
            same(ps['statistics'],stats,'PowerShell statistics');same({k:v['rows'] for k,v in br['statistics'].items()},stats,'Browser statistics')
            report['statistics']={k:{'rows':v,'browserMs':br['statistics'][k]['ms']} for k,v in stats.items()}
            if identity['schema']=='2':
                totals={q['name']:search(db,SimpleNamespace(**python_args(q,identity),count_only=True)) for q in DATE_QUERIES+GLOBAL_QUERIES}
                same(ps['dateTotals'],totals,'PowerShell date/global counts');same(br['dateTotals'],totals,'Browser date/global counts')
                report['historicalDateTotals']={q['name']:totals[q['name']] for q in DATE_QUERIES}
                report['globalSearchTotals']={q['name']:totals[q['name']] for q in GLOBAL_QUERIES}
                if py['date-exact']:
                    dates=py['date-exact'][0]['archival_dates']
                    same(br['dateDetail'],dates,'Browser original date fields')
                    same(ps['dateDetail'],dates,'PowerShell original date fields and typed bounds')
                    report['historicalDateFields']=len(dates)
            same([x['id'] for x in ps['ancestors']],[x['id'] for x in ref['ancestor_context']],'PowerShell ancestors')
            same([x['id'] for x in br['detail']['ancestors']],[x['id'] for x in ref['ancestor_context']],'Browser ancestors')
            children=[r[0] for r in db.execute('SELECT id FROM nodes WHERE parent_id=? ORDER BY id',(ref['parent_id'],))]
            same([x['id'] for x in ps['children']],children,'PowerShell children');same([x['id'] for x in br['children']],children,'Browser children')
            same(project(ps['reference']['digital_objects'],('digital_id','path','blob')),project(ref['digital_objects'],('digital_id','path','blob')),'PowerShell METS')
            same(project(br['detail']['digital'],('digital_id','path','blob')),project(ref['digital_objects'],('digital_id','path','blob')),'Browser METS')
            same(project(ps['reference']['effective_containers'],('type','value','source_id')),project(ref['effective_containers'],('type','value','source_id')),'PowerShell containers')
            same(project(br['detail']['containers'],('type','value','source_id')),project(ref['effective_containers'],('type','value','source_id')),'Browser containers')
            report['hierarchy']={'ancestors':len(ref['ancestor_context']),'directChildren':len(children),'METS':len(ref['digital_objects'])}
            report['stage']='exchange';ps_run('verify',a.db,a.provider,work);ps_import=json.loads((work/'powershell-imports.json').read_text())
            from research_selection import FIELDS
            for name in ('powershell','browser'):
                same(read_selection(db,identity,load(work/f'{name}-selection.json')),expected,'Python imports '+name)
            for name in ('python','browser'):same(project(ps_import['imports'][name],FIELDS),expected,'PowerShell imports '+name)
            for name in ('python','powershell'):same(project(br['imports'][name],FIELDS),expected,'Browser imports '+name)
            report.update(exchange={'directions':6,'tamperedRejected':3,'entries':len(ids)},versions={'python':sys.version,'pythonSQLite':sqlite3.sqlite_version,'powershell':ps['version'],'powershellSQLite':ps['sqlite'],'browserSQLite':br['sqlite'],'browser':br['browser']},catalogue=identity,sourceCommit=manifest['source_commit'])
    same(digest(a.db),manifest['database']['sha256'],'final SHA-256');report['databaseUnchanged']=True

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--provider',type=Path,required=True);p.add_argument('--site',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    report={'status':'failed','stage':'prepare','toolkitCommit':os.environ.get('GITHUB_SHA')}
    try:run(a,report);report.update(status='passed',stage='complete')
    except Exception as e:report.update(error=str(e),traceback=traceback.format_exc());raise
    finally:(a.out/'three-client.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
