import json
from pathlib import Path
import sys
import tempfile
import unittest
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import online_discovery_register as m
import media_offline_crosswalk as cross

A = '/repositories/2/archival_objects/431970'
B = '/repositories/2/archival_objects/430487'
U = '/objects/DjzRLg9zn6HqHRG2JuT29D'
V = '/objects/ckpxvhonmS4YGarxk8DNTj'
PDF = 'https://iiif.rockarch.org/pdfs/DjzRLg9zn6HqHRG2JuT29D'
INFO = {'sha256': 'a'*64, 'started_utc': '2026-12-18T09:04:40Z', 'finished_utc': '2026-12-18T09:11:48Z'}


def row(node, aspace, uri, mets):
    return {'status': 'matched_by_rule', 'observed_uris': [uri], 'local_candidates': [
        {'node_id': node, 'aspace_uri': aspace, 'aid': 'FA426.xml', 'component_id': 'a', 'exact_mets': mets}]}


def link(url=PDF, field='download', manual=False):
    l = {'url': url, 'field': field, 'address_sha256': m.digest(url.encode()),
         'media_access': 'not_checked', 'policy': 'explicit_iiif_candidate'}
    if manual:
        l['manual_access_observation'] = {'date': '2026-12-20', 'status': 'user_reported_pdf_opened'}
    return l


def detail():
    return {'node_id': 1, 'dimes_uri': U, 'aspace_uri': A, 'aid': 'FA426.xml', 'component_id': 'a',
            'online_reported': True, 'identity': 'exact_aspace_and_pinned_catalogue_mets',
            'observed_utc': '2026-12-20T16:25:00Z', 'detail_sha256': 'b'*64, 'links': [link(manual=True)]}


def child():
    return {'node_id': 2, 'uri': V, 'source_sha256': m.reg.COLTON_SHA, 'media_access': 'not_checked',
            'identity': 'rule_match_not_independent_detail_confirmation',
            'links': [link('https://iiif.rockarch.org/manifests/ckpxvhonmS4YGarxk8DNTj', 'manifest')]}


class DiscoveryTests(unittest.TestCase):
    def build(self, rows=None, reviewed=None, children=None):
        return m.assemble(rows if rows is not None else [row(1, A, U, True), row(2, B, V, False)],
                          {1, 3}, reviewed if reviewed is not None else [detail()],
                          children if children is not None else [child()], INFO, '2026-12-18T10:14:22Z')

    def test_union_without_false_offline_or_invented_urls(self):
        out = self.build(reviewed=[], children=[])
        self.assertEqual(out['records'], [[1, U, True], [2, V, False], [3, None, True]])
        self.assertEqual(out['media'], {})
        self.assertEqual(out['counts']['union_nodes'], 3)
        self.assertEqual(out['counts']['mets_only'], 1)
        self.assertEqual(out['counts']['snapshot_only'], 1)
        self.assertEqual(out['catalogue']['sha256'], m.reg.DB_SHA)
        self.assertEqual(out['snapshot'], INFO)

    def test_provenance_and_manual_observation_are_per_link(self):
        out = self.build()
        pdf = out['media']['1'][0]
        manifest = out['media']['2'][0]
        self.assertEqual(pdf['source'], 'exact_detail')
        self.assertEqual(manifest['source'], 'saved_children_rule_match')
        self.assertEqual(pdf['manual_access_observation']['date'], '2026-12-20')
        self.assertIsNone(manifest['manual_access_observation'])
        self.assertEqual(pdf['media_access'], 'not_checked')
        self.assertEqual(out['counts']['explicit_media_links'], 2)
        self.assertEqual(out['counts']['manual_pdf_observations'], 1)

    def test_conflicting_node_and_uri_fail(self):
        for rows in ([row(1, A, U, True), row(1, B, V, True)],
                     [row(1, A, U, True), row(2, A, U, False)],
                     [row(1, A, V, True)], [row(1, A, U, False)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.build(rows, reviewed=[], children=[])

    def test_unmatched_and_ambiguous_fail(self):
        r = row(1, A, U, True)
        for status in ('ambiguous', 'unmatched', 'type_conflict'):
            r['status'] = status
            with self.assertRaises(ValueError):
                self.build([r], reviewed=[], children=[])

    def test_detail_identity_and_child_source_conflict(self):
        for key, value in [('dimes_uri', V), ('aspace_uri', B), ('component_id', 'wrong'), ('online_reported', False)]:
            d = detail(); d[key] = value
            with self.assertRaises(ValueError):
                self.build(reviewed=[d])
        c = child(); c['source_sha256'] = '0'*64
        with self.assertRaises(ValueError):
            self.build(children=[c])

    def test_unsafe_and_tampered_links_fail(self):
        for url in ('https://storage.rockarch.org/old.pdf', PDF+'?token=secret', PDF+'#x',
                    PDF.replace('iiif.rockarch.org', 'iiif.rockarch.org@other.org')):
            with self.assertRaises(ValueError):
                m.checked_link(link(url), 'exact_detail', 'a'*64, 'date')
        l = link(); l['address_sha256'] = '0'*64
        with self.assertRaises(ValueError):
            m.checked_link(l, 'exact_detail', 'a'*64, 'date')
        with self.assertRaises(ValueError):
            m.checked_link(link(manual=True), 'saved_children_rule_match', 'a'*64, 'date')

    def test_deterministic_serialization(self):
        first = self.build()
        second = self.build([row(2, B, V, False), row(1, A, U, True)])
        self.assertEqual(m.json_bytes(first), m.json_bytes(second))
        self.assertEqual(json.loads(m.json_bytes(first)), first)
        r = row(1, A, U, True)
        self.assertEqual(m.crosswalk_sha([r]), m.digest((json.dumps(r, ensure_ascii=False, sort_keys=True)+'\n').encode()))

    def test_manifest_detects_changes_and_missing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'summary.json').write_bytes(b'{}')
            manifest = {'summary.json': m.digest(b'{}'), 'full.jsonl': 'a'*64}
            p = root/'artifact-sha256.json'; p.write_bytes(m.json_bytes(manifest))
            sha = m.reg.file_sha(p)
            self.assertEqual(m.verify_compact(root, sha, {'summary.json'}), manifest)
            (root/'summary.json').write_bytes(b'{ }')
            with self.assertRaises(ValueError):
                m.verify_compact(root, sha, {'summary.json'})
            (root/'summary.json').unlink()
            with self.assertRaises(ValueError):
                m.verify_compact(root, sha, {'summary.json'})
            with self.assertRaises(ValueError):
                m.verify_compact(root, '0'*64, {'summary.json'})


if __name__ == '__main__':
    unittest.main()
