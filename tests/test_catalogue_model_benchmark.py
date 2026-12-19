from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import subprocess
import sys
import zipfile
import unittest

from test_date_inventory import descriptor, EAD
import build_catalogue as b
import catalogue_model_benchmark as m


class ModelBenchmark(unittest.TestCase):
    def fixture(self, path):
        db = sqlite3.connect(path)
        db.executescript(b.SCHEMA_SQL)
        b.insert_ead(db,EAD,'FA001.xml',b.cw.git_sha(EAD))
        node = m.one(db,"SELECT id FROM nodes WHERE component_id='a'")
        raw = json.loads(m.one(db,'SELECT raw_fields FROM nodes WHERE id=?',(node,)))
        raw['dates'] = [{'value':v,'attributes':{'normal':v, 'certainty':'approximate'}} for v in
                        ('1963-11-22/1963-11-22','1963-11-25','1963-02-29','1963-11/1963-11')]
        db.execute('UPDATE nodes SET raw_fields=?,access_notes=?,use_notes=? WHERE id=?',
                   (json.dumps(raw),'Kennedy restricted','Kennedy',node))
        db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',
                   ('a.xml','blob','a','FA001.xml','a','FA001.xml','Kennedy','exact',node))
        db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',
                   ('b.xml','blob','b',None,None,None,'Unlinkedsecret','identity_unresolved',None))
        db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
        db.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')])
        db.commit()
        return db,node

    def test_date_rows_and_intervals(self):
        db,node=self.fixture(':memory:')
        with closing(db):
            c=m.build_dates(db)
            self.assertEqual(c['single_day_fields'],2)
            self.assertEqual(c['single_day_nodes'],1)
            self.assertEqual(c['unresolved_fields'],2)
            self.assertEqual(c['nodes_without_own_dates'],2)
            self.assertEqual(c['nodes_without_valid_dates'],3)
            self.assertEqual(db.execute('SELECT lower_bound,upper_bound,start_precision,certainty FROM archival_date_fields WHERE node_id=? AND ordinal=3',(node,)).fetchone(),('1963-11-01','1963-11-30','month','approximate'))
            self.assertEqual(m.date_queries(db)[0]['overlap']['count'],1)
            self.assertEqual(m.date_queries(db)[0]['single_day_field']['count'],1)
            self.assertEqual(m.one(db,"SELECT count(*) FROM archival_date_fields WHERE lower_bound IS NOT NULL AND ordinal=2"),0)

    def test_disjoint_intervals_do_not_fill_gap(self):
        db,node=self.fixture(':memory:')
        with closing(db):
            raw=json.loads(m.one(db,'SELECT raw_fields FROM nodes WHERE id=?',(node,)))
            raw['dates']=raw['dates'][:2]
            db.execute('UPDATE nodes SET raw_fields=? WHERE id=?',(json.dumps(raw),node))
            m.build_dates(db)
            self.assertEqual(m.one(db,'SELECT count(DISTINCT node_id) FROM archival_date_fields WHERE lower_bound<=? AND upper_bound>=?',('1963-11-23','1963-11-23')),0)

    def test_expanded_search_and_exact_link_only(self):
        db,node=self.fixture(':memory:')
        with closing(db):
            self.assertEqual(m.one(db,"SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH 'Kennedy'"),0)
            m.build_expanded_fts(db)
            for field in ('access_notes','use_notes','digital_titles'):
                self.assertEqual(m.one(db,'SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ?', (field+': Kennedy',)),node)
            self.assertEqual(m.one(db,"SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH 'Unlinkedsecret'"),0)
            self.assertEqual(m.one(db,"SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH 'Kennedy'"),1)
            self.assertEqual(m.one(db,"SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH 'Foundation'"),4)

    def test_verified_disposable_benchmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp); source=work/'source.sqlite'
            db,_=self.fixture(source); db.close()
            before=descriptor(source)
            manifest={'tag':'catalogue-2026-12-18-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':4,
                      'database':{'file':'catalogue.sqlite',**before},'assets':{'catalogue.sqlite.zip':{'bytes':123}}}
            r=m.benchmark(source,manifest,work)
            self.assertEqual(descriptor(source),before)
            self.assertEqual(r['date_counts']['single_day_fields'],2)
            self.assertEqual(r['expanded']['queries'][0]['nodes']['count'],1)
            self.assertEqual(r['combined_query']['count'],1)
            self.assertEqual(r['unlinked_mets'],1)
            self.assertIn('Dates + replacement FTS',m.report(r))
            self.assertGreater(r['expanded']['zip_bytes'],0)
            manifest['database']['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):m.benchmark(source,manifest,work)

    def test_verified_cli_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp); source=work/'catalogue.sqlite'; archive=work/'source.zip'
            db,_=self.fixture(source); db.close()
            with zipfile.ZipFile(archive,'w') as z:
                z.write(source,'catalogue.sqlite')
            manifest={'tag':'catalogue-2026-12-18-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':4,
                      'database':{'file':'catalogue.sqlite',**descriptor(source)},'assets':{'catalogue.sqlite.zip':descriptor(archive)}}
            mp=work/'manifest.json'; mp.write_text(json.dumps(manifest)); out=work/'out'
            cmd=[sys.executable,str(Path(m.__file__)), '--manifest',str(mp),'--out',str(out),'--zip',str(archive)]
            subprocess.run(cmd,check=True,capture_output=True)
            self.assertEqual({p.name for p in out.iterdir()},{'model-benchmark.json','model-benchmark.md'})
            self.assertEqual(json.loads((out/'model-benchmark.json').read_text())['date_counts']['fields'],5)
            manifest['assets']['catalogue.sqlite.zip']['sha256']='0'*64; mp.write_text(json.dumps(manifest))
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)


if __name__=='__main__': unittest.main()
