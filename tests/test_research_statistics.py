"""Independent expected counts for complete-result statistics."""
from contextlib import closing
import sqlite3
import unittest
from types import SimpleNamespace
import test_catalogue_schema2 as fixture
from catalogue_schema import add_schema2
from search_catalogue import search


def args(**kw):
    a=dict(query=None,phrase=False,aid=None,level=None,aspace_uri=None,year_from=None,year_to=None,include_unknown_dates=False,box=None,folder=None,mets='any',include_resources=True,limit=1,commit='a'*40,statistics=True)
    a.update(kw);return SimpleNamespace(**a)


class ResearchStatistics(unittest.TestCase):
    def test_limit_and_deduplication(self):
        db,node=fixture.Schema2().source(':memory:')
        with closing(db):
            add_schema2(db);db.execute("UPDATE meta SET value='2' WHERE key='schema'");db.row_factory=sqlite3.Row
            r=search(db,args(query='Foundation'))
            self.assertEqual(r,search(db,args(query='Foundation',limit=1000)))
            group=[x for x in r if x['kind']=='finding_aid']
            self.assertEqual(group,[dict(kind='finding_aid',key='FA001.xml',total=4,linked_descriptions=1,digital_objects=3)])
            self.assertEqual(sum(x['total'] for x in group),search(db,args(query='Foundation',statistics=False,count_only=True)))

    def test_scopes_and_field_meaning(self):
        db,node=fixture.Schema2().source(':memory:')
        with closing(db):
            add_schema2(db);db.execute("UPDATE meta SET value='2' WHERE key='schema'");db.row_factory=sqlite3.Row
            r=search(db,args(query='Kennedy Startmarker',search_scope='global'))
            fields={x['key']:x['total'] for x in r if x['kind']=='field'}
            self.assertEqual(fields['access_notes'],1);self.assertEqual(fields['use_notes'],1);self.assertEqual(fields['mets_title'],1)
            self.assertEqual(sum(x['total'] for x in r if x['kind']=='finding_aid'),1)
            direct=search(db,args(query='Kennedy',search_scope='direct'))
            self.assertFalse(any(x['key'] in ('hierarchy','mets_title') for x in direct))
            for q in ('Endmarker Startmarker','Unlinkedsecret'):
                zero=search(db,args(query=q,phrase=True,search_scope='global'))
                self.assertEqual(len(zero),10);self.assertTrue(all(x['kind']=='field' and x['total']==0 for x in zero))
            r=search(db,args(query='Kennedy',search_scope='global',date='1963-11-22',date_match='exact',mets='linked'))
            self.assertEqual(sum(x['total'] for x in r if x['kind']=='finding_aid'),1)
            r=search(db,args(aid='FA001'))
            self.assertTrue(all(x['kind']=='finding_aid' for x in r))
            with self.assertRaises(ValueError):search(db,args(aid='FA001',count_only=True))
