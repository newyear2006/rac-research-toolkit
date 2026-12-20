import json
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import media_offline_crosswalk as m

A = '/repositories/2/archival_objects/431970'
B = '/repositories/2/archival_objects/430487'
U = '/objects/DjzRLg9zn6HqHRG2JuT29D'
V = '/objects/ckpxvhonmS4YGarxk8DNTj'
R = '/repositories/2/resources/13001'
C = '/collections/SFRdoaE5i8W4kksvS8TzuB'


def fixture():
    db = sqlite3.connect(':memory:')
    db.executescript('''CREATE TABLE nodes(id INTEGER,aid TEXT,component_id TEXT,kind TEXT,aspace_uri TEXT,title TEXT);
    CREATE TABLE digital_objects(path TEXT,blob TEXT,digital_id TEXT,node_id INTEGER,status TEXT);''')
    db.executemany('INSERT INTO nodes VALUES (?,?,?,?,?,?)', [
        (1,'FA426.xml','a','component',A,'same'), (2,'FA426.xml','b','component',B,'old title'),
        (3,'FA426.xml',None,'resource',R,'collection'), (4,'FA426.xml','c','component',None,'same'),
        (5,'FA426.xml','d','component','invalid','same')])
    db.execute("INSERT INTO digital_objects VALUES ('a','blob','old',1,'exact')")
    return db


def index():
    return {u:{'title':t} for u,t in [(U,'same'),(V,'new title'),(C,'collection'),('/objects/Unmatched','same')]}


class CrosswalkTests(unittest.TestCase):
    def test_seven_reviewed_vectors(self):
        for n, expected in [(431970,'DjzRLg9zn6HqHRG2JuT29D'),(430487,'ckpxvhonmS4YGarxk8DNTj'),
                            (434471,'gBKn79hiUjhrnhaErgsvY4'),(426843,'g6FHwVesM69yVo68QyUEJm'),
                            (432404,'JCsP2ZEmMtkcZVn5NkFk5K'),(74431,'6vrGwdyJDU8LYYmWsRhaUW'),
                            (779750,'kpHUChYHXsfoZJdomvyajf')]:
            self.assertEqual(m.short_id(f'/repositories/2/archival_objects/{n}'),expected)
        self.assertFalse(m.check_pair('/repositories/2/archival_objects/74422','/objects/6vrGwdyJDU8LYYmWsRhaUW'))

    def test_independent_27_actual_collection_responses(self):
        rows = m.holdout(m.cw.INDEX.parent)
        self.assertEqual(len(rows),27)
        self.assertTrue(all(r['match'] for r in rows))
        self.assertTrue(m.check_pair(R,C))

    def test_invalid_input_no_normalization(self):
        for a in (' '+A,A+'/',A+'?x=1',A.replace('431970','0431970'),A.replace('2','0',1),None):
            with self.assertRaises(ValueError): m.short_id(a)
        self.assertFalse(m.check_pair(R,C.replace('/collections/','/objects/')))
        self.assertFalse(m.check_pair(A,U.lower()))

    def test_observed_only_and_no_title_join(self):
        with closing(fixture()) as db:
            rows,c = m.crosswalk(db,index())
        self.assertEqual(c['matched_nodes'],3)
        self.assertEqual(c['matched_exact_mets_nodes'],1)
        self.assertEqual(c['matched_without_exact_mets_nodes'],2)
        self.assertEqual(c['observed_uris_unmatched'],1)
        self.assertEqual(c['matched_title_different'],1)
        self.assertEqual(c['missing_aspace_nodes'],1)
        self.assertEqual(c['invalid_aspace_nodes'],1)
        self.assertTrue(all(r['media_access']=='not_checked' for r in rows))
        self.assertNotIn('https://',json.dumps(rows))

    def test_duplicate_local_and_remote_rejected(self):
        with closing(fixture()) as db:
            db.execute('INSERT INTO nodes VALUES (6,?,?,?,?,?)',('FA426.xml','e','component',A,'same'))
            idx=index();idx[V.replace('/objects/','/collections/')]=idx[V]
            rows,c=m.crosswalk(db,idx)
        self.assertEqual(c['observed_uris_ambiguous'],3)
        self.assertEqual(c['matched_nodes'],1)
        self.assertEqual(c['matched_exact_mets_nodes'],0)

    def test_type_conflict(self):
        with closing(fixture()) as db:
            db.execute("UPDATE nodes SET kind='resource' WHERE id=1")
            rows,c=m.crosswalk(db,index())
        self.assertEqual(c['observed_uris_type_conflict'],1)
        self.assertEqual(c['matched_nodes'],2)

    def test_real_mets_blobs_and_no_url_invention(self):
        raw=Path('tests/fixtures/sample-16.xml').read_bytes()
        digital=m.cw.mets_metadata(raw)['digital_id']
        self.assertEqual(digital,'kpHUChYHXsfoZJdomvyajf')
        with closing(fixture()) as db, tempfile.TemporaryDirectory() as temp:
            repo=Path(temp); (repo/'mets').mkdir(); path='mets/'+digital+'.xml'; (repo/path).write_bytes(raw)
            oid=m.cw.git_sha(raw)
            db.execute('DELETE FROM digital_objects')
            db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?)',(path,oid,digital,1,'exact'))
            db.execute('UPDATE nodes SET aspace_uri=? WHERE id=1',('/repositories/2/archival_objects/779750',))
            rows,_=m.crosswalk(db,{'/objects/'+digital:{'title':'sample'}})
            c=m.inspect_xml(repo,{path:oid},db,rows,repo)
            self.assertEqual(c['mets_verified'],1)
            self.assertEqual(c['mets_local_id_agrees_with_rule'],1)
            self.assertEqual(c['mets_with_iiif_id_agreeing_with_rule'],1)
            (repo/path).write_bytes(b'changed')
            with self.assertRaises(ValueError):m.inspect_xml(repo,{path:oid},db,rows,repo)

    def test_child_links_from_saved_bytes_only(self):
        child=m.reg.read_json(m.reg.COLTON)['results'][0]
        rows=[{'status':'matched_by_rule','observed_uris':[child['uri']], 'local_candidates':[{'node_id':42}]}]
        result=m.child_links(rows)
        self.assertEqual(result[0]['node_id'],42)
        self.assertEqual({l['url'] for l in result[0]['links']},{child['files'][0]['download'],child['files'][0]['manifest']})
        self.assertEqual(result[0]['media_access'],'not_checked')
        self.assertEqual(m.child_links([]),[])


if __name__=='__main__':unittest.main()
