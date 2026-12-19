"""Historical date filter semantics, including no synthetic precision or gap filling."""
import json
import sqlite3
import unittest
from types import SimpleNamespace
from contextlib import closing
import test_catalogue_schema2 as fixture
from catalogue_schema import add_schema2
from search_catalogue import search


class HistoricalSearch(unittest.TestCase):
    def setUp(self):
        self.db,self.node=fixture.Schema2().source(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        raw=json.loads(self.db.execute('SELECT raw_fields FROM nodes WHERE id=?',(self.node,)).fetchone()[0])
        raw['dates']=raw['dates'][:3]  # 22 and 25 November, invalid 29 Feb
        self.db.execute('UPDATE nodes SET raw_fields=? WHERE id=?',(json.dumps(raw),self.node))
        other=self.db.execute("SELECT id FROM nodes WHERE id<>? AND kind='component' ORDER BY id LIMIT 1",(self.node,)).fetchone()[0]
        raw['dates']=[{'value':'November 1963','attributes':{'normal':'1963-11/1963-11'}}]
        self.db.execute('UPDATE nodes SET raw_fields=? WHERE id=?',(json.dumps(raw),other))
        self.other=other
        add_schema2(self.db);self.db.execute("UPDATE meta SET value='2' WHERE key='schema'")

    def run_search(self,**kw):
        a=dict(query=None,phrase=False,aid=None,level=None,aspace_uri=None,year_from=None,year_to=None,include_unknown_dates=False,box=None,folder=None,mets='any',include_resources=True,limit=30,commit='a'*40)
        a.update(kw);return search(self.db,SimpleNamespace(**a))

    def ids(self,**kw):return {r['id'] for r in self.run_search(**kw)}

    def test_exact_overlap_contained_and_gap(self):
        self.assertEqual(self.ids(date='1963-11-22'),{self.node,self.other})
        self.assertEqual(self.ids(date='1963-11-23'),{self.other})
        self.assertEqual(self.ids(date='1963-11-22',date_match='exact'),{self.node})
        self.assertEqual(self.ids(date='1963-11-22',date_match='contained'),{self.node})
        self.assertEqual(self.ids(date_from='1963-11-01',date_to='1963-11-30',date_match='contained'),{self.node,self.other})
        self.assertEqual(self.ids(date_from='1963-11-24',date_match='exact'),{self.node})
        self.assertEqual(self.ids(date_to='1963-11-22',date_match='exact'),{self.node})

    def test_unknown_and_count(self):
        self.assertEqual(self.run_search(date='1963-11-23',limit=1,count_only=True),1)
        self.assertEqual(self.run_search(date='1963-11-22',limit=1,count_only=True),2)
        self.assertEqual(len(self.ids(date='1963-11-23',include_unknown_dates=True)),3)
        self.assertNotIn(self.node,self.ids(date='1963-11-23',include_unknown_dates=True)) # invalid field does not make known node unknown

    def test_original_fields_and_precision(self):
        row=self.run_search(date='1963-11-22',date_match='exact')[0]
        self.assertEqual(len(row['archival_dates']),3)
        self.assertEqual(row['archival_dates'][0]['original_attributes']['certainty'],'approximate')
        self.assertIsNone(row['archival_dates'][2]['lower_bound'])
        month=self.run_search(date='1963-11-23')[0]['archival_dates'][0]
        self.assertEqual((month['lower_bound'],month['upper_bound'],month['start_precision']),('1963-11-01','1963-11-30','month'))

    def test_rejected_dates(self):
        for kw in ({'date':'1963-02-29'},{'date':'1963-1-01'},{'date':'0000-01-01'},{'date_from':'1964-01-01','date_to':'1963-01-01'},{'date':'1963-11-22','date_from':'1963-11-21'},{'date':'1963-11-22','year_from':1963},{'date_match':'exact','query':'x'}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.run_search(**kw)
        self.db.execute("UPDATE meta SET value='1' WHERE key='schema'")
        with self.assertRaisesRegex(ValueError,'schema 2'):self.run_search(date='1963-11-22')

    def test_combined_text(self):
        self.assertEqual(self.ids(query='Foundation',date='1963-11-22',date_match='exact'),{self.node})
        self.assertEqual(self.ids(query='nonexistent',date='1963-11-22'),set())

if __name__=='__main__':unittest.main()
