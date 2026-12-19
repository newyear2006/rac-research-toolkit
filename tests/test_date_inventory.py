from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import build_catalogue as b
import date_inventory as d
from test_catalogue import EAD


def descriptor(path):
    return {'bytes':path.stat().st_size, 'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


class DateInventory(unittest.TestCase):
    def test_partial_bounds(self):
        for value, lo, hi, precision in [('1963','1963-01-01','1963-12-31','year'),
                ('2000-02','2000-02-01','2000-02-29','month'),('1963-11-22','1963-11-22','1963-11-22','day')]:
            a,z,p=d.endpoint(value)
            self.assertEqual((a.isoformat(),z.isoformat(),p),(lo,hi,precision))

    def test_normal_classes(self):
        cases={None:'missing_normal','':'missing_normal','1963':'single_year','1963-11':'single_month',
               '1963-11-22':'single_day','1963/1964':'range_year_year','1963-11/1964':'range_month_year',
               '1963-11-22/1963-11-25':'range_day_day','1963-11-22/1963':'range_day_year',
               '1963/':'open_range','/1963':'open_range','1963?':'unsupported_normal',
               '1963-02-29':'invalid_calendar','0000':'invalid_calendar','1963-13':'invalid_calendar',
               '1964/1963':'reversed_range','1963-11-22/1963-11-21':'reversed_range'}
        for value,expected in cases.items():
            with self.subTest(value=value):self.assertEqual(d.classify(value)[0],expected)

    def test_real_builder_fixture(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(b.SCHEMA_SQL); b.insert_ead(db,EAD,'FA001.xml',b.cw.git_sha(EAD))
            r=d.scan(db)
        self.assertEqual(r['counts']['nodes'],4)
        self.assertEqual(r['node_classes'],{'no_unitdate':2,'month_precision':1,'text_without_valid_normal':1})
        self.assertEqual(r['unitdate_classes'],{'range_month_year':1,'missing_normal':1})
        self.assertEqual(r['counts']['nodes_with_existing_year_bounds'],1)

    def test_multiple_and_uncertain(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE nodes(id,aid,component_id,kind,raw_fields,year_start,year_end)')
            dates=[{'value':'22 Nov','attributes':{'normal':'1963-11-22','certainty':'approximate','type':'bulk'}},
                   {'value':'25 Nov','attributes':{'normal':'1963-11-25'}}, {'value':'unknown','attributes':{}}]
            for i in range(10):db.execute('INSERT INTO nodes VALUES (?,?,?,?,?,?,?)',(i,'FA001',str(i),'component',json.dumps({'dates':dates}),1963,1963))
            r=d.scan(db)
        self.assertEqual(r['counts']['nodes_with_disjoint_intervals'],10)
        self.assertEqual(r['counts']['nodes_with_multiple_unitdates'],10)
        self.assertEqual(r['counts']['nodes_with_single_day_normal'],10)
        self.assertEqual(r['counts']['nodes_with_valid_and_unresolved_dates'],10)
        self.assertEqual(r['unitdate_classes']['single_day'],20)
        self.assertEqual(r['certainty_values']['approximate'],10)
        self.assertEqual(len(r['examples']['single_day']),5)

    def test_fail_on_malformed_raw(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE nodes(id,aid,component_id,kind,raw_fields,year_start,year_end)')
            db.execute("INSERT INTO nodes VALUES (1,'A','B','component','{}',NULL,NULL)")
            with self.assertRaises(KeyError):d.scan(db)

    def test_verified_cli_and_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); db=root/'catalogue.sqlite'; archive=root/'catalogue.sqlite.zip'
            with closing(sqlite3.connect(db)) as conn:
                conn.executescript(b.SCHEMA_SQL); b.insert_ead(conn,EAD,'FA001.xml',b.cw.git_sha(EAD))
                conn.executemany('INSERT INTO meta VALUES (?,?)',[('schema','1'),('source_commit','a'*40),('status','complete')])
                conn.commit()
            with zipfile.ZipFile(archive,'w') as z:z.write(db,'catalogue.sqlite')
            m={'tag':'catalogue-2026-12-18-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':4,
               'database':{'file':'catalogue.sqlite',**descriptor(db)},'assets':{'catalogue.sqlite.zip':descriptor(archive)}}
            mp=root/'manifest.json'; mp.write_text(json.dumps(m)); out=root/'out'
            command=[sys.executable,str(Path(d.__file__)), '--manifest',str(mp),'--out',str(out)]
            subprocess.run(command+['--zip',str(archive)],check=True,capture_output=True)
            r=json.loads((out/'date-inventory.json').read_text()); self.assertEqual(r['counts']['nodes'],4)
            self.assertIn('schema `1`',(out/'date-inventory.md').read_text())
            subprocess.run(command+['--db',str(db)],check=True,capture_output=True)
            self.assertEqual(r,json.loads((out/'date-inventory.json').read_text()))
            self.assertEqual(descriptor(db),{k:m['database'][k] for k in ('bytes','sha256')})
            m['database']['sha256']='0'*64;mp.write_text(json.dumps(m))
            self.assertNotEqual(subprocess.run(command+['--db',str(db)],capture_output=True).returncode,0)

    def test_wrong_zip_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); archive=root/'wrong.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('../catalogue.sqlite',b'data')
            m={'assets':{'catalogue.sqlite.zip':descriptor(archive)},'database':{'bytes':4,'sha256':'0'*64}}
            with self.assertRaisesRegex(ValueError,'Unexpected catalogue ZIP'):d.unpack(archive,root/'db',m)

if __name__=='__main__':unittest.main()
