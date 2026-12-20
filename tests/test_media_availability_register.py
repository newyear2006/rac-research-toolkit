import json
from contextlib import closing
import tempfile
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import media_availability_register as m
import media_identity_preview as preview
from test_media_identity_preview import detail, AS, URI, URI2, OTHER


def fixture(online=True):
    d = preview.detail_record(detail(online=online), URI)
    d['observed_utc'] = '2026-12-20T12:00:00Z'
    row = {'path':'one.xml','finding_aid':'FA057.xml','component_id':'abc','aspace_uris':[AS],
           'ead_status':'exact','candidate_uris':[URI], 'explicit_links':[], 'xml_sha256':'test', 'git_blob_sha':'blob'}
    return {'samples':preview.compare({'samples':[row]}, {URI:d}), 'details':[d]}


def db_fixture():
    db = sqlite3.connect(':memory:')
    db.executescript('''CREATE TABLE nodes(id INTEGER,aid TEXT,component_id TEXT,aspace_uri TEXT,dimes_links TEXT);
    CREATE TABLE digital_objects(path TEXT,blob TEXT,node_id INTEGER,status TEXT);''')
    db.execute('INSERT INTO nodes VALUES (1,?,?,?,?)', ('FA057.xml','abc',AS,json.dumps([URI])))
    db.execute("INSERT INTO digital_objects VALUES ('one.xml','blob',1,'exact')")
    return db


class RegisterTests(unittest.TestCase):
    def test_exact_pinned_mapping_and_unknown_processing(self):
        with closing(db_fixture()) as db:
            r = m.register(db, fixture())
            self.assertEqual(len(r['records']),1)
            self.assertEqual(r['records'][0]['node_id'],1)
            self.assertEqual(len(r['records'][0]['links']),2)
            self.assertEqual(r['records'][0]['links'][0]['document_processing']['text_layer'],'not_measured')
            self.assertIsNone(r['records'][0]['links'][0]['manual_access_observation'])

    def test_duplicate_aspace_and_wrong_blob_rejected(self):
        with closing(db_fixture()) as db:
            db.execute("INSERT INTO nodes VALUES (2,'FA057.xml','xyz',?,'[]')", (AS,))
            self.assertEqual(m.register(db,fixture())['records'],[])
            db.execute('DELETE FROM nodes WHERE id=2')
            db.execute("UPDATE digital_objects SET blob='different'")
            self.assertEqual(m.register(db,fixture())['records'],[])

    def test_untested_candidate_rejected(self):
        e=fixture();e['samples'][0]['untested_candidate_count']=1
        with closing(db_fixture()) as db:
            self.assertEqual(m.register(db,e)['records'],[])

    def test_offline_not_promoted(self):
        with closing(db_fixture()) as db:
            self.assertEqual(m.register(db,fixture(False))['records'][0]['links'],[])

    def test_manual_observation_not_automated_verification(self):
        with closing(db_fixture()) as db, patch.object(m,'MANUAL_PDFS',{'https://iiif.rockarch.org/pdfs/AbC'}):
            link=m.register(db,fixture())['records'][0]['links'][0]
            self.assertEqual(link['media_access'],'not_checked')
            self.assertEqual(link['manual_access_observation']['status'],'user_reported_pdf_opened')
            self.assertEqual(link['document_processing']['ocr_quality'],'not_measured')

    def test_bad_address_hash_rejected(self):
        e=fixture();e['details'][0]['links'][0]['address_sha256']='bad'
        with closing(db_fixture()) as db, self.assertRaises(ValueError):
            m.register(db,e)

    def test_manifest_and_raw_response_reproduction(self):
        e=fixture()
        plan={'source_commit':m.SOURCE,'samples':[dict(e['samples'][0])], 'requests':[]}
        # Reconstruct a synthetic full eight-request log; never access a server.
        for k in ('observations','match_status','untested_candidate_count'):
            plan['samples'][0].pop(k)
        details={}; events=[]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i, uri in enumerate([URI]+[f'/objects/X{j}' for j in range(7)],1):
                name=f'detail-{i:02d}.json'; raw=detail(uri)
                (root/name).write_bytes(raw)
                plan['requests'].append({'uri':uri,'file':name})
                events.append({'url':preview.API+uri,'http_status':200,'error':None,'attempt':1,
                               'sha256':m.cw.sha(raw),'finished_utc':'2026-12-20T12:00:00Z'})
                d=preview.detail_record(raw,uri);d['observed_utc']=events[-1]['finished_utc'];details[uri]=d
            m.cw.dump(root/'plan.json',plan)
            (root/'rac-requests.jsonl').write_text('\n'.join(json.dumps(x) for x in events))
            expected={'samples':preview.compare(plan,details),'details':list(details.values())}
            m.cw.dump(root/'identity-observations.json',expected)
            manifest=root/'artifact-sha256.json'
            m.cw.dump(manifest,{p.name:m.file_sha(p) for p in root.iterdir()})
            with patch.object(m,'MANIFEST_SHA',m.file_sha(manifest)):
                self.assertEqual(m.verify_evidence(root),expected)
                (root/'detail-01.json').write_bytes(b'changed')
                with self.assertRaises(ValueError): m.verify_evidence(root)

    def test_coverage_counts_unique_and_multiple_links(self):
        with closing(db_fixture()) as db:
            db.execute('INSERT INTO nodes VALUES (2,?,?,?,?)',('FA057.xml','other',OTHER,json.dumps([URI,URI2])))
            r=m.coverage(db,m.register(db,fixture()))
            self.assertEqual(r['nodes_with_explicit_dimes_links'],2)
            self.assertEqual(r['explicit_dimes_uris_multiple_nodes'],1)
            self.assertEqual(r['explicit_dimes_uris_unique_node'],1)
            self.assertEqual(r['mets_nodes_with_explicit_dimes_links'],1)
            self.assertEqual(r['saved_online_index_records'],23902)
            self.assertEqual(r['saved_children_with_external_identifiers'],0)


if __name__=='__main__': unittest.main()
