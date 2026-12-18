import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import build_catalogue as b
import search_catalogue as s

EAD=b'''<ead xmlns="urn:isbn:1-931666-22-9"><eadheader><eadid>FA001.xml</eadid></eadheader><archdesc level="collection"><did><unittitle>Foundation papers</unittitle><unitid>FA001</unitid></did><accessrestrict><p>Consult staff</p></accessrestrict><dsc><c level="series" id="s"><did><unittitle>Nelson Rockefeller</unittitle><container type="box">13</container></did><c level="file" id="a"><did><unittitle>Sam Murray</unittitle><unitid type="aspace_uri">/repositories/2/archival_objects/66306</unitid><unitdate normal="1947-11/1948">Nov 1947-1948</unitdate><container type="folder">197</container></did><scopecontent><p>Correspondence and travel</p></scopecontent></c><c level="file" id="b"><did><unittitle>Other notes</unittitle><unitdate>undated</unitdate></did></c></c></dsc></archdesc></ead>'''

class Catalogue(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:'); self.db.row_factory=sqlite3.Row; self.db.executescript(b.SCHEMA_SQL)
        self.levels,_=b.insert_ead(self.db,EAD,'FA001.xml',b.cw.git_sha(EAD)); self.db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
    def tearDown(self): self.db.close()
    def query(self,**kwargs):
        opts=dict(query=None,phrase=False,aid=None,level=None,aspace_uri=None,year_from=None,year_to=None,include_unknown_dates=False,box=None,folder=None,mets='any',include_resources=False,limit=20,commit=b.bulk.COMMIT); opts.update(kwargs)
        return s.search(self.db,argparse.Namespace(**opts))
    def test_counts(self):
        self.assertEqual(self.levels,{'series':1,'file':2}); self.assertEqual(b.counts(self.db)['components'],3); self.assertEqual(b.counts(self.db)['resources'],1)
    def test_search_context(self):
        r=self.query(query='Nelson Rockefeller Sam Murray',year_from=1947,year_to=1947)[0]; self.assertEqual(r['component_id'],'a'); self.assertEqual(r['ancestor_context'][0]['access_notes'],'Consult staff'); self.assertEqual(r['online_status'],'not_verified')
    def test_signature(self):
        r=self.query(aid='FA001',box='13',folder='197')[0]; self.assertEqual(r['aspace_uri'],'/repositories/2/archival_objects/66306'); self.assertEqual({x['type'] for x in r['effective_containers']},{'box','folder'})
    def test_phrase_and_literal(self):
        self.assertEqual(len(self.query(query='Sam Murray',phrase=True)),1); self.assertEqual(s.literal_query('Sam OR Murray'),'"Sam" AND "OR" AND "Murray"'); self.assertEqual(len(self.query(query='Sam OR Murray')),0)
    def test_unknown_dates(self):
        self.assertEqual(len(self.query(level='file',year_from=1947,year_to=1947)),1); self.assertEqual(len(self.query(level='file',year_from=1947,year_to=1947,include_unknown_dates=True)),2)
    def test_dates(self):
        for val in ('1947-99','1948/1947','1947/','c1947','0000'):
            self.assertEqual(b.year_bounds([{'attributes':{'normal':val}}]),(None,None))
    def test_mets_link(self):
        node=self.db.execute("SELECT id FROM nodes WHERE component_id='a'").fetchone()[0]; self.db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',('mets/x.xml','b','x','FA001.xml','a','FA001.xml','Sam','exact',node))
        r=self.query(mets='linked')[0]; self.assertEqual(r['mets_evidence'],'exact_export_link'); self.assertEqual(r['online_status'],'not_verified'); self.assertEqual(len(self.query(level='file',mets='unlinked')),1)
    def test_fts_integrity(self): self.db.execute("INSERT INTO catalogue_fts(catalogue_fts,rank) VALUES('integrity-check',1)"); self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_identity_fail_closed(self):
        with self.assertRaises(ValueError): b.insert_ead(self.db,EAD,'FA999.xml',b.cw.git_sha(EAD))
    def test_diff(self): self.assertEqual(b.compare_inventory({'a':'1','b':'3','c':'4'},{'a':'1','b':'2','d':'5'}),{'added':['c'],'removed':['d'],'changed':['b'],'unchanged':1})

if __name__=='__main__': unittest.main()
