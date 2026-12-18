import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('runtime', Path(__file__).resolve().parents[1] / 'tools/ci/check_action_runtime.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class RuntimeTest(unittest.TestCase):
    def test_old_artifact_actions(self):
        text = '\n'.join(f'  - uses: actions/{a}' for a in ('upload-artifact@v4', 'upload-artifact@v5', 'download-artifact@v5', 'download-artifact@v6'))
        self.assertEqual(len(list(runtime.issues(text))), 4)

    def test_old_pages_actions(self):
        self.assertEqual(len(list(runtime.issues('  uses: actions/upload-pages-artifact@v4\n  uses: actions/deploy-pages@v4'))), 2)

    def test_reviewed_actions(self):
        for name, majors in runtime.REVIEWED.items():
            for version in majors:
                self.assertEqual(list(runtime.issues(f'  - uses: "{name}@v{version}" # verified')), [])

    def test_comments_ignored_and_local_node20_flagged(self):
        self.assertEqual(list(runtime.issues('# uses: actions/upload-artifact@v4')), [])
        self.assertEqual(len(list(runtime.issues("  using: 'node20'"))), 1)

    def test_new_unreviewed_major_requires_review(self):
        self.assertEqual(len(list(runtime.issues('  uses: actions/upload-artifact@v999'))), 1)

    def test_audit_multiple_workflows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / '.github/workflows'; p.mkdir(parents=True)
            (p / 'a.yml').write_text('  uses: actions/upload-artifact@v6')
            self.assertEqual(runtime.audit(root), 0)
            (p / 'b.yaml').write_text('  uses: actions/download-artifact@v6')
            self.assertEqual(runtime.audit(root), 1)


if __name__ == '__main__':
    unittest.main()
