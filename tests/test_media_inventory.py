import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import media_inventory as media
import measure_ead_crosswalk as cw

FIXTURES = Path(__file__).parent / 'fixtures'


def xml(locations, ns='http://www.loc.gov/METS/'):
    return (f'<mets xmlns="{ns}" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<fileSec><fileGrp USE="access">' + locations + '</fileGrp></fileSec></mets>').encode()


class MediaInventoryTests(unittest.TestCase):
    def test_original_mets(self):
        expected = {'sample-01.xml': ('fedora.rockarch.org', 'historical_host_review'),
                    'sample-09.xml': ('storage.rockarch.org', 'historical_host_review'),
                    'sample-16.xml': ('iiif.rockarch.org', 'explicit_iiif_candidate')}
        for name, pair in expected.items():
            with self.subTest(name=name):
                row = media.inspect_mets((FIXTURES / name).read_bytes())
                self.assertIn(pair, [(x['host'], x['policy']) for x in row['locations']])
                self.assertIsNotNone(row['identity'])
                self.assertTrue(all(x['availability']=='not_checked' for x in row['locations']))

    def test_formats(self):
        for path, mime, kind in [('pdfs/abc','', 'pdf'), ('manifests/abc','application/json','iiif_manifest'),
                                 ('a.jpg','','image'), ('a','audio/mpeg','audio'), ('a.mp4','','video'), ('a','','unknown')]:
            with self.subTest(path=path):
                self.assertEqual(media.classify('https://iiif.rockarch.org/'+path,mime)['kind'],kind)

    def test_unsafe_and_unknown_addresses(self):
        for url in ('https://iiif.rockarch.org/a.pdf?token=secret','https://user:secret@iiif.rockarch.org/a.pdf',
                    'https://iiif.rockarch.org/a.pdf#frag','https://iiif.rockarch.org.evil.test/a.pdf','javascript:alert(1)',
                    'https://iiif.rockarch.org:bad/a.pdf','https://iiif.rockarch.org/a\n.pdf','relative.pdf'):
            with self.subTest(url=url):
                row = media.classify(url)
                self.assertIsNone(row['url'])
                self.assertNotEqual(row['policy'], 'explicit_iiif_candidate')
        self.assertEqual(media.classify('http://iiif.rockarch.org/a.pdf')['policy'],'nonstandard_transport_review')
        self.assertEqual(media.classify('https://iiif.rockarch.org:444/a.pdf')['policy'],'nonstandard_transport_review')

    def test_scope_and_namespaces(self):
        data = xml('<file ID="one" MIMETYPE="audio/mpeg"><FLocat xlink:href="https://iiif.rockarch.org/a"/></file>'
                   '<fileGrp><file ID="two"><FLocat xlink:href="https://iiif.rockarch.org/b.pdf"/></file></fileGrp>',
                   'https://www.loc.gov/METS/')
        row = media.inspect_mets(data)
        self.assertEqual([x['direct_file_location'] for x in row['locations']],[True,False])
        self.assertEqual([x['kind'] for x in row['locations']],['audio','pdf'])
        self.assertIsNone(row['identity'])

    def test_missing_and_conflicting_href(self):
        data = xml('<file><FLocat/><FLocat xlink:href="https://iiif.rockarch.org/a.pdf" '
                   'xmlns:x="https://www.w3.org/1999/xlink" x:href="https://iiif.rockarch.org/b.pdf"/></file>')
        self.assertEqual([x['policy'] for x in media.inspect_mets(data)['locations']],['missing','conflicting_href'])

    def test_reject_dtd_and_wrong_root(self):
        for data in (b'<!DOCTYPE x [<!ENTITY a "x">]><x/>', b'<x/>'):
            with self.assertRaises(ValueError):
                media.inspect_mets(data)

    def test_inventory_dedup_and_partial(self):
        data = xml('<file><FLocat xlink:href="https://iiif.rockarch.org/a.pdf"/>'
                   '<FLocat xlink:href="https://iiif.rockarch.org/a.pdf"/></file>')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root/'mets').mkdir(); out = root/'out'; out.mkdir()
            (root/'mets/a.xml').write_bytes(data); (root/'mets/b.xml').write_bytes(data)
            entries = {'mets/a.xml':cw.git_sha(data),'mets/b.xml':cw.git_sha(data)}
            with patch('urllib.request.urlopen', side_effect=AssertionError('network not allowed')):
                r = media.inventory(root, entries, out, len(data)*2)
            self.assertEqual(r['status'],'complete')
            self.assertEqual(r['location_counts']['kind']['pdf'],4)
            self.assertEqual(r['file_counts']['kind']['pdf'],2)
            self.assertEqual(r['distinct_address_counts']['all'],1)
            self.assertEqual(len((out/'media-records.jsonl').read_text().splitlines()),2)
            r = media.inventory(root, entries, out, 0)
            self.assertEqual(r['status'],'partial')
            malformed = b'<mets'
            (root/'mets/b.xml').write_bytes(malformed); entries['mets/b.xml']=cw.git_sha(malformed)
            r = media.inventory(root, entries, out, len(data)+len(malformed))
            self.assertEqual(r['status'],'partial'); self.assertEqual(r['counts']['parse_errors'],1)

    def test_blob_mismatch_is_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root/'mets').mkdir(); (root/'out').mkdir()
            (root/'mets/a.xml').write_bytes(b'<x/>')
            with self.assertRaisesRegex(ValueError,'Git blob mismatch'):
                media.inventory(root, {'mets/a.xml':'0'*40}, root/'out', 4)


if __name__ == '__main__':
    unittest.main()
