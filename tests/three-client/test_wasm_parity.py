"""Local and ordinary CI: same synthetic DB bytes, Python vs shipped WASM."""
import json,subprocess,tempfile
from pathlib import Path
from test_selection import fixture
from compare import ROOT,QUERIES,python_queries,project,same
from research_selection import catalogue,make_selection,read_selection

with tempfile.TemporaryDirectory() as t:
    work=Path(t);path=work/'fixture.sqlite';fixture(path)
    with catalogue(path) as (db,i):
        py=python_queries(db,i);ids=[1,3];doc=make_selection(db,i,ids)
        inp=work/'input.json';out=work/'output.json';inp.write_text(json.dumps({'identity':i,'queries':QUERIES,'selection':doc,'ids':ids}),encoding='utf-8')
        subprocess.run(['node',str(Path(__file__).with_name('wasm-fixture.mjs')),str(path),str(inp),str(out)],cwd=ROOT,check=True)
        result=json.loads(out.read_text());
        for name,rows in py.items():same(project(result['results'][name]),project(rows),name)
        same(read_selection(db,i,result['selection']),read_selection(db,i,doc),'Selection identity round trip')
        print(f'{len(QUERIES)} query contracts and bidirectional research-list exchange passed (Python vs SQLite WASM {result["sqlite"]}).')
