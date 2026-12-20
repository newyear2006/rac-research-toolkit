import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import media_identity_preview as m
import measure_ead_crosswalk as cw

AS = '/repositories/2/archival_objects/123'
OTHER = '/repositories/2/archival_objects/124'
URI = '/objects/AbC'
URI2 = '/objects/DEF'

def sample(i=0, title='same'):
    return {'path': f'mets/{i}.xml', 'finding_aid':'FA057.xml', 'component_id':str(i),
            'digital_title':title, 'component_title':title}

def ead_for(rows, ids=None):
    return {'FA057.xml':{'matches':{r['component_id']:[{'title':r['component_title'],
              'aspace_uris':ids or [AS], 'explicit_dimes_links':[]}]
              for r in rows}}}

def detail(uri=URI, ids=(AS,), online=True, files=None):
    return json.dumps({'uri':uri,'type':'object','online':online,'title':'same',
                       'external_identifiers':[{'source':'archivesspace','identifier':v} for v in ids],
                       'files': files if files is not None else [{'download':'https://iiif.rockarch.org/pdfs/AbC',
                                                                   'manifest':'https://iiif.rockarch.org/manifests/AbC'}]}).encode()

class IdentityTests(unittest.TestCase):
    def plan(self):
        rows=[sample()]; return m.make_plan(rows,ead_for(rows),{}, {'same':[URI,URI2]})

    def test_real_reference_and_index(self):
        ref,rows=cw.load_reference(cw.REFERENCE)
        by,bt,meta=cw.load_index(cw.INDEX)
        self.assertEqual(meta['sha256'],m.INDEX_SHA)
        self.assertEqual(len(rows),16)
        self.assertEqual(len(by),23902)
        self.assertEqual(ref['commit'],'70e53b6748e7b206585fa25be6c5be265ff9cb5d')

    def test_existing_real_collection_detail(self):
        p=Path('data/snapshots/2026-12-18_090215328_UTC/global/group-collections-4gxg3ZKVyaPvRTdMKAvEMA-detail.json')
        row=m.detail_record(p.read_bytes(),'/collections/4gxg3ZKVyaPvRTdMKAvEMA')
        self.assertEqual(row['aspace_uris'],['/repositories/2/resources/12998']); self.assertFalse(row['online'])

    def test_deterministic_budget_and_ambiguity_control(self):
        rows=[sample(i,str(i)) for i in range(20)]
        titles={str(i):[f'/objects/X{i}'] for i in range(20)}
        titles['0']=[URI,URI2]
        a=m.make_plan(rows,ead_for(rows),{},titles)
        self.assertEqual(a,m.make_plan(rows,ead_for(rows),{},titles))
        self.assertEqual(len(m.validate_plan(a)),8)
        self.assertEqual([x['uri'] for x in a['requests'][:2]],[URI,URI2])

    def test_exact_identity_not_title(self):
        p=self.plan()
        rows=m.compare(p,{URI:m.detail_record(detail(),URI),URI2:m.detail_record(detail(URI2,(OTHER,)),URI2)})
        self.assertEqual(rows[0]['match_status'],'one_observed_exact_candidate')
        self.assertEqual([r['status'] for r in rows[0]['observations']],['exact_aspace_identity','different_aspace_identity'])
        self.assertEqual(len(rows[0]['observations'][0]['links']),2)
        self.assertEqual(rows[0]['observations'][1]['links'],[])

    def test_multiple_matches_and_missing_not_success(self):
        p=self.plan();d=m.detail_record(detail(),URI)
        rows=m.compare(p,{URI:d,URI2:m.detail_record(detail(URI2),URI2)})
        self.assertEqual(rows[0]['match_status'],'multiple_exact_candidates')
        for ids,status in [((),'api_identity_missing'),((AS,OTHER),'api_identity_ambiguous')]:
            row=m.compare(p,{URI:m.detail_record(detail(ids=ids),URI)})[0]
            self.assertEqual(row['observations'][0]['status'],status)
            self.assertEqual(row['untested_candidate_count'],1)

    def test_offline_record_no_links(self):
        row=m.compare(self.plan(),{URI:m.detail_record(detail(online=False),URI)})[0]
        self.assertEqual(row['observations'][0]['status'],'exact_aspace_identity')
        self.assertEqual(row['observations'][0]['links'],[])

    def test_safe_literal_links_and_response_identity(self):
        d=m.detail_record(detail(files=[{'download':'https://storage.rockarch.org/a.pdf'},
                                       {'download':'https://iiif.rockarch.org/pdfs/x?token=secret'},
                                       {'download':'https://iiif.rockarch.org/pdfs/x','manifest':'https://iiif.rockarch.org/manifests/y'}]),URI)
        self.assertEqual([l['url'] is not None for l in d['links']],[False,False,True,True])
        self.assertTrue(all(l['media_access']=='not_checked' for l in d['links']))
        with self.assertRaises(ValueError): m.detail_record(detail(),URI2)
        with self.assertRaises(ValueError): m.detail_record(detail(online='true'),URI)

    def test_unresolved_local_not_queried(self):
        rows=[sample()];p=m.make_plan(rows,ead_for(rows,[AS,OTHER]),{}, {'same':[URI]})
        self.assertEqual(p['requests'],[])
        self.assertEqual(m.compare(p,{URI:m.detail_record(detail(),URI)})[0]['observations'][0]['status'],'local_identity_unresolved')

    def test_invalid_plan(self):
        p=self.plan();p['requests'][0]['uri']='https://evil.example/objects/X'
        with self.assertRaises(ValueError):m.validate_plan(p)

    def test_partial_log_and_hash(self):
        p=self.plan();p.update(github_requests=5,source_commit='fixture',index={})
        with tempfile.TemporaryDirectory() as t:
            out=Path(t);cw.dump(out/'plan.json',p)
            self.assertEqual(m.analyze(out,False),0)
            raw=detail();(out/'detail-01.json').write_bytes(raw)
            events=[{'url':m.API+URI,'attempt':1,'http_status':200,'sha256':cw.sha(raw),'finished_utc':'fixture'},
                    {'url':m.API+URI2,'attempt':1,'http_status':403,'error':'HTTP 403'}]
            (out/'rac-requests.jsonl').write_text('\n'.join(map(json.dumps,events)))
            self.assertEqual(m.analyze(out,True),1)
            s=json.loads((out/'summary.json').read_bytes());self.assertEqual(s['valid_detail_responses'],1)
            self.assertEqual(s['media_requests'],0)
            (out/'detail-01.json').write_bytes(raw+b' ')
            with self.assertRaisesRegex(ValueError,'SHA-256'):m.analyze(out,True)

if __name__=='__main__':unittest.main()
