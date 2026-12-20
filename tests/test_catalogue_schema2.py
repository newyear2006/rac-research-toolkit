"""Schema 2 candidate, preserved legacy behavior, and explicit coverage boundaries."""
from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_catalogue_model_benchmark as fixture
import build_catalogue as builder
import catalogue_schema as model
import prepare_catalogue_schema2 as prepare
import research_selection as selection


class Schema2(unittest.TestCase):
    def source(self, path):
        db,node=fixture.ModelBenchmark().fixture(path)
        db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',('c.xml','blob','c','FA001.xml','a','FA001.xml','Endmarker','exact',node))
        db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',('d.xml','blob','d','FA001.xml','a','FA001.xml','Startmarker second','exact',node))
        db.commit()
        return db,node

    def ids(self,db,query,phrase=False):
        sql,args=model.global_probe(query,phrase)
        return [r[0] for r in db.execute(sql,args)]

    def test_phrase_boundary_and_cross_index_and(self):
        db,node=self.source(':memory:')
        with closing(db):
            before=prepare.legacy(db)
            model.add_schema2(db)
            self.assertEqual(self.ids(db,'Endmarker Startmarker',True),[])
            self.assertEqual(self.ids(db,'Endmarker Startmarker'),[node])
            self.assertEqual(self.ids(db,'Startmarker second',True),[node])
            self.assertEqual(self.ids(db,'Kennedy Startmarker'),[node])
            self.assertEqual(self.ids(db,'Unlinkedsecret'),[])
            self.assertEqual(db.execute("SELECT count(*) FROM catalogue_mets_fts WHERE catalogue_mets_fts MATCH 'Unlinkedsecret'").fetchone()[0],1)
            self.assertEqual(prepare.legacy(db),before)
            db.execute('VACUUM');model.check_indexes(db)
            self.assertEqual(self.ids(db,'Startmarker second',True),[node])

    def test_direct_and_global_scopes(self):
        db,node=self.source(':memory:')
        with closing(db):
            model.add_schema2(db)
            sql,args=model.global_probe('Startmarker',scope='direct')
            self.assertEqual(list(db.execute(sql,args)),[])
            sql,args=model.global_probe('Kennedy',scope='direct')
            self.assertIn(node,[r[0] for r in db.execute(sql,args)])
            self.assertEqual(self.ids(db,'Startmarker'),[node])
            db.execute("UPDATE nodes SET hierarchy='Hierarchyonly' WHERE id=?",(node,))
            db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
            self.assertEqual(self.ids(db,'Hierarchyonly'),[node])
            sql,args=model.global_probe('Hierarchyonly',scope='direct')
            self.assertEqual(list(db.execute(sql,args)),[])

    def test_prepare_pinned_source_and_legacy_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'source.sqlite'
            db,node=self.source(source);db.close()
            digest=builder.hashfile(source)
            manifest={'tag':'catalogue-2026-12-18-v1','schema_version':'1','source_commit':'a'*40,'status':'complete','node_rows':4,
                      'database':{'file':'catalogue.sqlite','bytes':source.stat().st_size,'sha256':digest},'assets':{'catalogue.sqlite.zip':{'bytes':123,'sha256':'b'*64}}}
            with selection.catalogue(source) as (db,i): old=selection.make_selection(db,i,[node])
            with redirect_stdout(io.StringIO()): r=prepare.prepare(source,manifest,root/'candidate',root/'evidence')
            self.assertEqual(builder.hashfile(source),digest)
            self.assertEqual(r['date_counts']['single_day_fields'],2)
            self.assertEqual(r['candidate']['schema_version'],'2')
            self.assertEqual(r['unlinked_mets_titles'],1)
            self.assertEqual(r['candidate']['checks']['core_rows_unchanged'],True)
            path=root/'candidate/catalogue.sqlite'
            with selection.catalogue(path) as (db,i):
                self.assertEqual(i['schema'],'2')
                with self.assertRaises(ValueError): selection.read_selection(db,i,old)
                new=selection.make_selection(db,i,[node]);self.assertEqual(selection.read_selection(db,i,new)[0]['id'],node)
            out=subprocess.check_output([sys.executable,str(Path(builder.__file__).with_name('search_catalogue.py')),'--db',str(path),'--aid','FA001','--json'])
            self.assertTrue(json.loads(out)['results'])
            with self.assertRaises(ValueError): prepare.prepare(source,{**manifest,'database':{**manifest['database'],'sha256':'0'*64}},root/'bad',root/'bad-evidence')
            self.assertFalse((root/'bad').exists())

    def test_missing_schema2_structures_rejected(self):
        db,node=self.source(':memory:')
        with closing(db):
            model.validate_readable(db,'1')
            with self.assertRaises(sqlite3.Error): model.validate_readable(db,'2')
            with self.assertRaises(ValueError): model.validate_readable(db,'3')

    def test_builder_direct_schema2_opt_in_and_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for version in ('1','2'):
                out=root/version;out.mkdir(); db=out/'catalogue.sqlite'
                kwargs={'schema_version':version} if version=='2' else {}
                with patch.object(builder.bulk,'verified',return_value=fixture.EAD):
                    result=builder.build(root,out,db,{'ead/FA001.xml':builder.cw.git_sha(fixture.EAD)},expected=None,**kwargs)
                with closing(prepare.readonly(db)) as conn:
                    meta=dict(conn.execute('SELECT key,value FROM meta'))
                    self.assertEqual(meta['schema'],version)
                    model.validate_readable(conn,version)
                    self.assertEqual(result['node_rows'],4)
                    if version=='1': self.assertFalse(conn.execute("SELECT name FROM sqlite_master WHERE name='archival_date_fields'").fetchone())
                    else: self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_global_probe_input_is_literal(self):
        db,node=self.source(':memory:')
        with closing(db):
            model.add_schema2(db)
            self.assertEqual(self.ids(db,'Kennedy OR Startmarker'),[])
            self.assertEqual(self.ids(db,'Kennedy" ; DROP TABLE nodes;'),[])
            with self.assertRaises(ValueError): model.global_probe('!!!')
            with self.assertRaises(ValueError): model.global_probe('x '*33)


if __name__=='__main__': unittest.main()
