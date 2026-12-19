import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_report_inputs import digest, verify


class HistoricalInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.rid = '2026-12-18_065628000_UTC'
        self.relative = f'data/snapshots/{self.rid}/summary.json'
        self.source = self.root / self.relative
        self.source.parent.mkdir(parents=True)
        self.original = b'{\n  "count": 1\n}\n'
        self.source.write_bytes(self.original)
        self.baseline = self.root / 'data/baseline/2026-12-17.json'
        self.baseline.parent.mkdir(parents=True)
        self.baseline.write_bytes(self.original)
        self.manifest = self.root / f'reports/2026/assets/{self.rid}/v4/manifest.json'
        self.manifest.parent.mkdir(parents=True)
        self.record = {'run_id': self.rid, 'summary_sha256': digest(self.original),
                       'history_inputs': [{'path': self.relative, 'sha256': digest(self.original)},
                                          {'path': 'data/baseline/2026-12-17.json', 'sha256': digest(self.original)}]}
        self.manifest.write_text(json.dumps(self.record), encoding='utf-8')

    def drift(self):
        self.source.write_bytes(self.original.replace(b'\n', b'\r\n'))

    def test_exact_bytes_unchanged(self):
        verify(self.root)
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_check_only_rejects_drift(self):
        self.drift()
        before = self.source.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Recoverable CRLF'):
            verify(self.root)
        self.assertEqual(self.source.read_bytes(), before)

    def test_repair_exact_hash_and_idempotence(self):
        self.drift()
        manifest = self.manifest.read_bytes()
        verify(self.root, repair=True)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(self.manifest.read_bytes(), manifest)
        verify(self.root, repair=True)

    def test_content_change_refuses_all_writes(self):
        self.drift()
        before = self.source.read_bytes()
        self.baseline.write_bytes(b'changed content')
        with self.assertRaisesRegex(ValueError, 'beyond CRLF'):
            verify(self.root, repair=True)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(self.baseline.read_bytes(), b'changed content')

    def test_conflicting_hashes_refused(self):
        self.drift()
        other = self.manifest.parent.parent / 'v3/manifest.json'
        other.parent.mkdir()
        record = dict(self.record, summary_sha256='0'*64)
        other.write_text(json.dumps(record), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            verify(self.root, repair=True)
        self.assertNotEqual(self.source.read_bytes(), self.original)

    def test_unexpected_path_refused(self):
        self.record['history_inputs'].append({'path': '../outside.json', 'sha256': '0'*64})
        self.manifest.write_text(json.dumps(self.record), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unexpected historical input path'):
            verify(self.root, repair=True)


if __name__ == '__main__':
    unittest.main()
