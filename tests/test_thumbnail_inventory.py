from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import thumbnail_inventory as t

A='/repositories/2/archival_objects/431970'
B='/repositories/2/archival_objects/430487'
U='/objects/DjzRLg9zn6HqHRG2JuT29D'
V='/objects/ckpxvhonmS4YGarxk8DNTj'
EAD=f'''<ead xmlns="urn:isbn:1-931666-22-9"><archdesc><dsc>
<c id="a"><did><unitid type="aspace_uri">{A}</unitid><unittitle>Album</unittitle></did><controlaccess><genreform>Photographs</genreform></controlaccess></c>
<c id="b"><did><unitid type="aspace_uri">{B}</unitid><unittitle>Other</unittitle></did></c>
</dsc></archdesc></ead>'''.encode()
METS=b'''<mets xmlns="http://www.loc.gov/METS/" xmlns:mods="http://www.loc.gov/mods/v3" xmlns:xlink="http://www.w3.org/1999/xlink"><dmdSec><mdWrap><xmlData><mods:mods><mods:genre>Photographic prints</mods:genre></mods:mods></xmlData></mdWrap></dmdSec><fileSec><fileGrp><file ID="a" MIMETYPE="image/jpeg"><FLocat xlink:href="https://storage.rockarch.org/old.jpg"/></file></fileGrp></fileSec></mets>'''

class ThumbnailTests(unittest.TestCase):
    def test_real_saved_photo_query_is_one_identity_not_364(self):
        self.assertEqual(t.photo_list(),(364,{'/objects/dQjdFHwXz5JPZZjhTiMGbq'}))
        idx,_,info=t.cw.load_index(t.cw.INDEX)
        self.assertEqual(info['sha256'],t.preview.INDEX_SHA)
        self.assertIn('/objects/dQjdFHwXz5JPZZjhTiMGbq',idx)
        self.assertEqual(sum(bool(t.TITLE_HINT.search(r['title'])) for u,r in idx.items() if u.startswith('/objects/')),42)

    def test_terms_are_not_free_text_or_photocopies(self):
        for v in ('Photographs','photographic prints','photos','Fotografien'):
            self.assertTrue(t.photo_term(v))
        for v in ('photocopies','no photographs','letters about photography','portrait','image'):
            self.assertFalse(t.photo_term(v))
        self.assertFalse(t.TITLE_HINT.search('Photocopies of letters'))

    def test_no_inheritance_of_structured_genre(self):
        root=t.cw.parse_xml(EAD)
        self.assertEqual(t.ead_photo_terms(root.find(t.Q+'archdesc')),[])
        self.assertEqual(t.ead_photo_terms(root.find('.//'+t.Q+'c')), [('ead_genreform','Photographs')])

    def test_structured_extent_does_not_infer_from_generic_scan(self):
        raw=b'<c xmlns="urn:isbn:1-931666-22-9"><did><physdesc><extent>2 photographs</extent><extent>1 box</extent><physfacet>Black and white</physfacet></physdesc></did></c>'
        self.assertEqual(t.ead_photo_terms(t.cw.parse_xml(raw)), [('ead_extent','2 photographs')])

    def test_mets_genre_and_historical_image_not_thumbnail(self):
        self.assertEqual(t.mets_photo_terms(METS),['Photographic prints'])
        l=t.media.inspect_mets(METS)['locations'][0]
        self.assertEqual((l['kind'],l['policy']),('image','historical_host_review'))

    def test_cycle_and_missing_parent(self):
        self.assertEqual(t.ancestors(2,{2:1,1:None}),[2,1])
        for mapping in ({2:1,1:2},{2:1}):
            with self.assertRaises(ValueError): t.ancestors(2,mapping)

    def test_bad_photo_evidence_and_sidecar_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fake.json'; p.write_text('{}')
            with self.assertRaises(ValueError): t.photo_list(p)
            with self.assertRaises(ValueError): t.verify_register(p,p,{})

    def test_full_fixture_join_and_separate_evidence(self):
        with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(':memory:')) as db:
            repo=Path(tmp); entries={}
            for path,raw in [('ead/FA1.xml',EAD),('mets/sample.xml',METS)]:
                f=repo/path; f.parent.mkdir(exist_ok=True); f.write_bytes(raw); entries[path]=t.cw.git_sha(raw)
            db.executescript('''CREATE TABLE nodes(id INTEGER, parent_id INTEGER, aid TEXT, component_id TEXT, aspace_uri TEXT,title TEXT,hierarchy TEXT,access_notes TEXT,use_notes TEXT); CREATE TABLE digital_objects(path TEXT,blob TEXT,node_id INTEGER,status TEXT);''')
            db.executemany('INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?)',[(1,None,'FA1.xml',None,None,'Photographs','','',''),(2,1,'FA1.xml','a',A,'Album','Photographs','',''),(3,1,'FA1.xml','b',B,'Other','Photographs','','')])
            db.execute('INSERT INTO digital_objects VALUES (?,?,?,?)',('mets/sample.xml',entries['mets/sample.xml'],2,'exact'))
            expected={'ead':('x',1,len(EAD)),'mets':('y',1,len(METS))}
            with patch.object(t.bulk,'EXPECTED',expected):
                rows, counts, aids, ancestor_count=t.candidates(db,{U:{'title':'Album'},V:{'title':'Other'}},{'media':{}},{2:U,3:V},set(),repo,entries,expected_nodes=3,expected_objects=2)
                self.assertEqual([r['tier'] for r in rows],['structured_photo_metadata','ancestor_hint'])
                self.assertIsNone(rows[0]['mets_image_locations'][0]['url'])
                self.assertEqual(rows[0]['thumbnail_status'],'not_resolved')
                self.assertEqual(rows[0]['rights_status'],'not_reviewed')
                self.assertEqual((counts['candidate_nodes'],ancestor_count,aids['FA1.xml']),(2,1,1))
                self.assertEqual(counts['nodes_with_explicit_iiif_image_location'],0)
                db.execute("UPDATE nodes SET component_id='wrong' WHERE id=2")
                with self.assertRaises(ValueError):
                    t.candidates(db,{U:{'title':'Album'},V:{'title':'Other'}},{'media':{}},{2:U,3:V},set(),repo,entries,expected_nodes=3,expected_objects=2)

if __name__=='__main__': unittest.main()
