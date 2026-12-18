"""Offline unit tests for the public deployment preflight (no network calls)."""
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('live', Path(__file__).resolve().parents[2] / 'tools/browser-lab/check_live_build.py')
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)


class LiveBuildTests(unittest.TestCase):
    def setUp(self):
        self.sha = 'a' * 40
        self.manifest = {'tag': 'catalogue-test-v1', 'assets': {'catalogue.sqlite.zip': {'bytes': 42, 'sha256': 'b' * 64}}}
        self.data = {'build-info.json': {'toolkitCommit': self.sha}, 'catalogue-manifest.json': self.manifest, 'catalogue-mirror.json': {'tag': self.manifest['tag'], **self.manifest['assets']['catalogue.sqlite.zip']}}

    def check(self, expected=None):
        return live.check(expected, self.manifest, self.data.__getitem__)

    def test_discover_published_sha(self):
        self.assertEqual(self.check(), self.sha)

    def test_expected_sha(self):
        self.assertEqual(self.check(self.sha), self.sha)
        with self.assertRaisesRegex(ValueError, 'Expected deployed commit'):
            self.check('c' * 40)

    def test_bad_sha(self):
        self.data['build-info.json']['toolkitCommit'] = 'bad\nsha'
        with self.assertRaisesRegex(ValueError, 'Invalid deployed commit'):
            self.check()

    def test_manifest_mismatch(self):
        self.data['catalogue-manifest.json'] = {'tag': 'wrong'}
        with self.assertRaisesRegex(ValueError, 'Deployed catalogue differs'):
            self.check()

    def test_mirror_missing(self):
        self.data['catalogue-mirror.json'] = None
        with self.assertRaisesRegex(ValueError, 'Deployed mirror metadata differs'):
            self.check()

    def test_mirror_hash_mismatch(self):
        self.data['catalogue-mirror.json']['sha256'] = 'c' * 64
        with self.assertRaisesRegex(ValueError, 'Deployed mirror metadata differs'):
            self.check()

    def test_commit_changed_during_check(self):
        reads = iter([{'toolkitCommit': self.sha}, {'toolkitCommit': 'c' * 40}])
        def reader(name):
            return next(reads) if name == 'build-info.json' else self.data[name]
        with self.assertRaisesRegex(ValueError, 'changed during preflight'):
            live.check(None, self.manifest, reader)

    def test_read_json_rejects_redirect(self):
        stream = io.BytesIO(b'{}')
        stream.geturl = lambda: 'https://other.invalid/build-info.json'
        with patch.object(live, 'urlopen', return_value=stream), self.assertRaisesRegex(ValueError, 'redirect'):
            live.read_json('build-info.json')

    def test_read_json_size_limit(self):
        stream = io.BytesIO(b' ' * (live.MAX_BYTES + 1))
        stream.geturl = lambda: live.SITE + 'build-info.json'
        with patch.object(live, 'urlopen', return_value=stream), self.assertRaisesRegex(ValueError, 'large'):
            live.read_json('build-info.json')


if __name__ == '__main__':
    unittest.main()
