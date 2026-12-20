"""Local and ordinary CI: same synthetic DB bytes, Python vs shipped WASM."""
import json,sqlite3,subprocess,tempfile
from types import SimpleNamespace
from pathlib import Path
from test_selection import fixture
from compare import ROOT,DATE_QUERIES,GLOBAL_QUERIES,queries_for,python_args,python_queries,project,same
from search_catalogue import search
from research_selection import catalogue,make_selection,read_selection
from catalogue_schema import add_schema2,global_probe

with tempfile.TemporaryDirectory() as t:
    work=Path(t)
    for schema in ('1','2'):
        path=work/f'fixture-{schema}.sqlite';fixture(path)
        if schema=='2':
            with sqlite3.connect(path) as db:
                db.execute('PRAGMA foreign_keys=ON')
                db.execute('UPDATE nodes SET raw_fields=? WHERE id=1',(json.dumps({'ids':[],'containers':[],'dates':[{'value':'22 Nov 1963','attributes':{'normal':'1963-11-22/1963-11-22'}}]}),))
                add_schema2(db);db.execute("UPDATE meta SET value='2' WHERE key='schema'")
        with catalogue(path) as (db,i):
            py=python_queries(db,i);ids=[1,3];doc=make_selection(db,i,ids)
            probes=[]
            if schema=='2':
                sql,bind=global_probe('Nelson digital')
                probes=[{'sql':sql,'bind':bind}, {'sql':"SELECT node_id,lower_bound,upper_bound FROM archival_date_fields WHERE lower_bound<=? AND upper_bound>=? ORDER BY node_id",'bind':['1963-11-22','1963-11-22']}]
            expected=[[dict(r) for r in db.execute(p['sql'],p['bind'])] for p in probes]
            if schema=='2':
                same(expected[0],[{'node_id':1}],'fixture global match')
                same(expected[1],[{'node_id':1,'lower_bound':'1963-11-22','upper_bound':'1963-11-22'}],'fixture day match')
            inp=work/'input.json';out=work/'output.json';inp.write_text(json.dumps({'identity':i,'queries':queries_for(schema),'selection':doc,'ids':ids,'probes':probes}),encoding='utf-8')
            subprocess.run(['node',str(Path(__file__).with_name('wasm-fixture.mjs')),str(path),str(inp),str(out)],cwd=ROOT,check=True)
            result=json.loads(out.read_text());
            for name,rows in py.items():same(project(result['results'][name]),project(rows),name)
            if schema=='2': same(result['totals'],{q['name']:search(db,SimpleNamespace(**python_args(q,i),count_only=True)) for q in DATE_QUERIES+GLOBAL_QUERIES},'full date counts')
            same(result['statistics'],{q['name']:search(db,SimpleNamespace(**python_args(q,i),statistics=True)) for q in queries_for(schema) if q['name']=='signature' or q['name'].startswith('global-') or q['name']=='date-exact'},'statistics parity')
            same(read_selection(db,i,result['selection']),read_selection(db,i,doc),'Selection identity round trip')
            same(result['probes'],expected,'schema2 date/global query parity')
            print(f'Schema {schema}: {len(queries_for(schema))} query contracts, {len(probes)} new model probes and bidirectional research-list exchange passed (Python vs SQLite WASM {result["sqlite"]}).')
