import sys
from pathlib import Path
import tempfile
import unittest
import subprocess
import json
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from timestamp_checkpoint import manifest, snapshot, sha


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'core.autocrlf', 'false')
        (self.repo / 'test.txt').write_bytes(b'one\r\ntwo\n')
        self.git('add', 'test.txt')
        self.git('commit', '-qm', 'fixture')
        self.commit = self.git('rev-parse', 'HEAD').decode().strip()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args])

    def test_exact_bytes(self):
        m = snapshot(self.repo, 'fixture', self.commit)
        self.assertEqual(m['files'][0]['sha256'], sha(b'one\r\ntwo\n'))
        self.assertEqual(m['commit'], self.commit)
        self.assertEqual(m['commitPayloadSha256'], sha(self.git('cat-file', 'commit', self.commit)))

    def test_deterministic_and_worktree_independent(self):
        first = manifest(self.repo, self.commit, self.repo, self.commit)
        (self.repo / 'test.txt').write_text('changed')
        (self.repo / 'untracked').write_text('not committed')
        second = manifest(self.repo, self.commit, self.repo, self.commit)
        self.assertEqual(first, second)
        self.assertEqual(len(json.loads(second)['repositories'][0]['files']), 1)

    def test_no_moving_refs(self):
        with self.assertRaises(ValueError):
            snapshot(self.repo, 'fixture', 'HEAD')

    def test_different_commit_changes_manifest(self):
        first = manifest(self.repo, self.commit, self.repo, self.commit)
        (self.repo / 'test.txt').write_text('new content')
        self.git('add', 'test.txt')
        self.git('commit', '-qm', 'changed')
        new = self.git('rev-parse', 'HEAD').decode().strip()
        self.assertNotEqual(first, manifest(self.repo, new, self.repo, self.commit))


if __name__ == '__main__':
    unittest.main()
