import json,sqlite3,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'scripts'))
from research_selection import catalogue,make_selection,read_selection,save,load,digest
from compare import python_queries,project

def fixture(path):
    with sqlite3.connect(path) as db:
        db.executescript((ROOT/'tests/browser-lab/explorer-fixture.sql').read_text())
        db.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')])
        db.execute('INSERT INTO findings VALUES (?,?,?,?,?,?,?,?)',('FA057.xml','c'*40,'d'*64,'d'*64,'original','exact','FA057',5))
        raw=json.dumps({'ids':[],'containers':[],'dates':[]})
        for id,parent,kind,component,level,title,start,end,uri in [(3,None,'resource',None,'collection','Fixture finding aid',None,None,None),(2,3,'component','parent','series','Fixture series',1909,1948,None),(1,2,'component','leaf','file','Nelson Rockefeller fixture',1947,1947,'/repositories/2/archival_objects/66306'),(4,2,'component','sibling','file','México neighbour',1910,1914,None),(5,2,'component','unknown','file','Nelson A. Rockefeller',None,None,None),(6,2,'component','phrase','file','Nelson Rockefeller',1948,1948,None)]:
            db.execute('INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(id,'FA057.xml',parent,kind,component,level,title,'Fixture hierarchy','Fixture description','Fixture terms','Fixture access','Fixture use',str(start or ''),start,end,uri,'Box 13 Folder 197' if id==1 else '', '13' if id==1 else '', '197' if id==1 else '',raw,'[]'))
        db.executemany('INSERT INTO containers VALUES(1,1,?,?)',[('box','13'),('folder','197')]);db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',('mets/fixture.xml','e'*40,'fixture-digital','FA057.xml','leaf','FA057','Fixture digital','exact',1));db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")

class TestSelection(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name);self.db=self.path/'catalogue.sqlite';fixture(self.db)
    def test_roundtrip(self):
        with catalogue(self.db) as (db,i):
            doc=make_selection(db,i,[1,3,1],'México');path=self.path/'list.json';save(path,doc);self.assertEqual(load(path),doc);self.assertEqual([x['id'] for x in read_selection(db,i,doc)],[1,3]);self.assertEqual(doc['database_sha256'],digest(self.db))
    def test_no_overwrite_and_git(self):
        path=self.path/'list.json';save(path,{});self.assertRaises(FileExistsError,save,path,{'new':True});self.assertEqual(load(path),{});(self.path/'.git').mkdir();self.assertRaises(ValueError,save,self.path/'nested'/'private.json',{})
    def test_tampering(self):
        with catalogue(self.db) as (db,i):
            doc=make_selection(db,i,[1]);doc['entries'][0]['title']='fake';self.assertNotEqual(read_selection(db,i,doc)[0]['title'],'fake');doc['entries'][0]['blob']='fake';self.assertRaises(ValueError,read_selection,db,i,doc)
    def test_wrong_snapshot_duplicate_bool(self):
        with catalogue(self.db) as (db,i):
            doc=make_selection(db,i,[1]);self.assertRaises(ValueError,read_selection,db,{**i,'database_sha256':'0'*64},doc);doc['entries']*=2;self.assertRaises(ValueError,read_selection,db,i,doc);self.assertRaises(ValueError,make_selection,db,i,[True]);self.assertRaises(ValueError,make_selection,db,i,[999])
    def test_query_contract(self):
        with catalogue(self.db) as (db,i):
            q=python_queries(db,i);self.assertEqual([r['id'] for r in q['signature']],[1]);self.assertEqual([r['id'] for r in q['unicode']],[4]);self.assertEqual([r['id'] for r in q['resources']],[1,2,3,4,5,6]);self.assertEqual(q['no-match'],[]);self.assertEqual([r['id'] for r in q['unknown-dates']],[2,4,5]);self.assertEqual([r['id'] for r in q['phrase-dates']],[6,1])
if __name__=='__main__':unittest.main()
