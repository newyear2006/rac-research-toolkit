#!/usr/bin/env python3
"""Actual PWA DOM and OPFS date search, including offline restart (synthetic only)."""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import zipfile
import traceback
from playwright.sync_api import sync_playwright
from compare import ROOT, serve
from test_selection import fixture
from catalogue_schema import add_schema2
from research_selection import digest
sys.path.insert(0,str(ROOT/'tools/browser-lab'))
from pwa import generate


def run(site, work, evidence):
    path=work/'fixture.sqlite';fixture(path)
    with sqlite3.connect(path) as db:
        for node,values in [(1,['1963-11-22/1963-11-22','1963-11-25/1963-11-25']), (4,['1963-11/1963-11'])]:
            raw=json.loads(db.execute('SELECT raw_fields FROM nodes WHERE id=?',(node,)).fetchone()[0]);raw['dates']=[{'value':v,'attributes':{'normal':v,'certainty':'approximate'}} for v in values]
            db.execute('UPDATE nodes SET raw_fields=? WHERE id=?',(json.dumps(raw),node))
        add_schema2(db);db.execute("UPDATE meta SET value='2' WHERE key='schema'")
    archive=work/'fixture.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:z.write(path,'catalogue.sqlite')
    manifest={'tag':'catalogue-fixture-dates-v2','schema_version':'2','status':'complete','source_commit':'a'*40,'node_rows':6,'database':{'bytes':path.stat().st_size,'sha256':digest(path)},'assets':{'catalogue.sqlite.zip':{'bytes':archive.stat().st_size,'sha256':digest(archive)}}}
    for name,value in [('catalogue-manifest.json',manifest),('catalogue-history.json',[]),('catalogue-mirror.json',None)]: (site/name).write_text(json.dumps(value),encoding='utf-8')
    generate(site)
    with serve(site) as url,sync_playwright() as pw:
        with pw.chromium.launch_persistent_context(str(work/'profile'),headless=True) as ctx:
            page=ctx.pages[0] if ctx.pages else ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url)
            page.wait_for_function("!document.querySelector('#install').disabled",timeout=60000)
            assert page.locator('#dateFrom').is_disabled()
            page.locator('#manualInstall').evaluate('e=>e.open=true');page.locator('#file').set_input_files(str(archive));page.locator('#install').click()
            page.wait_for_function("document.querySelector('#catalogueReady').dataset.state==='ready'",timeout=60000)
            assert page.locator('#dateFrom').is_enabled()
            page.locator('#dateFrom').fill('1963-11-22');page.locator('#sameDate').click();assert page.locator('#dateTo').input_value()=='1963-11-22'
            def search(expected):
                page.locator('#search').click();page.wait_for_function("s=>document.querySelector('#searchStatus').textContent===s && !document.querySelector('#search').disabled",arg=expected,timeout=30000)
            page.locator('#advancedFilters').evaluate('e=>e.open=true');page.locator('#limit').fill('1')
            search('2 Treffer insgesamt · 1 geladen')
            page.locator('#dateMatch').select_option('exact');search('1 Treffer insgesamt · 1 geladen')
            page.locator('#results button').first.click();page.wait_for_function("document.querySelector('#detail').textContent.includes('1963-11-22/1963-11-22')")
            assert 'approximate' in page.locator('#detail').inner_text()
            page.locator('#dateFrom').fill('1963-11-23');page.locator('#sameDate').click();search('0 Treffer insgesamt · 0 geladen')
            page.locator('#dateMatch').select_option('contained');search('0 Treffer insgesamt · 0 geladen')
            page.locator('#dateMatch').select_option('overlap');search('1 Treffer insgesamt · 1 geladen')
            page.locator('#unknownDates').check();search('4 Treffer insgesamt · 1 geladen')
            evidence['online']={'overlap':2,'exact':1,'gapExact':0,'gapOverlap':1,'unknownIncluded':4,'limit':1,'originalDateAndCertainty':True}
            page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
            ctx.set_offline(True);page.reload();page.wait_for_function("document.querySelector('#catalogueReady').dataset.state==='ready'",timeout=60000)
            page.locator('#advancedFilters').evaluate('e=>e.open=true');page.locator('#unknownDates').uncheck()
            page.locator('#dateFrom').fill('1963-11-22');page.locator('#sameDate').click();page.locator('#dateMatch').select_option('exact');search('1 Treffer insgesamt · 1 geladen')
            assert not errors,errors
            evidence['offline']={'exact':1,'reopened':True,'pageErrors':errors}


def main():
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    evidence={'status':'failed','fixture':True}
    try:
        with tempfile.TemporaryDirectory() as t:
            work=Path(t);site=work/'site';shutil.copytree(a.site,site);run(site,work,evidence)
        evidence['status']='passed';print('Historical date PWA DOM/OPFS online and offline passed')
    except Exception as e:evidence.update(error=str(e),traceback=traceback.format_exc());raise
    finally:(a.out/'date-browser.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
if __name__=='__main__':main()
