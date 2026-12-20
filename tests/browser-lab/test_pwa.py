import hashlib, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/browser-lab'))
from pwa import FILES, generate
from build import install_license_assets

class ShellTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.site=Path(self.tmp.name)
        for name in (*FILES,'app.mjs','worker.mjs'):
            p=self.site/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(name)
    def test_exact_hashes_and_no_data(self):
        (self.site/'catalogue.sqlite.zip').write_bytes(b'zip');(self.site/'catalogue.sqlite').write_bytes(b'db')
        manifest=generate(self.site)
        self.assertEqual(set(manifest),set(FILES)|{'app.mjs','worker.mjs'})
        self.assertEqual(manifest['app.mjs'],hashlib.sha256(b'app.mjs').hexdigest())
    def test_reproducibility_and_mirror_change(self):
        generate(self.site);first=(self.site/'sw.js').read_bytes();generate(self.site);self.assertEqual(first,(self.site/'sw.js').read_bytes())
        (self.site/'catalogue-mirror.json').write_text('{}');generate(self.site);self.assertNotEqual(first,(self.site/'sw.js').read_bytes())
    def test_missing_asset_fails(self):
        (self.site/'index.html').unlink()
        with self.assertRaises(FileNotFoundError):generate(self.site)
    def test_size_cap(self):
        (self.site/'app.mjs').write_bytes(b'a'*(16*1024*1024+1))
        with self.assertRaises(ValueError):generate(self.site)
    def test_license_assets_exact_source_and_bytes(self):
        root=self.site/'root'; root.mkdir()
        names=('LICENSE','LICENSING.md','COPYRIGHT.md','THIRD-PARTY-NOTICES.md','CONTRIBUTING.md','LICENSES/CC0-1.0.txt')
        for name in names:
            path=root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b'fixture\r\n')
        (self.site/'index.html').write_text('https://github.com/newyear2006/rac-research-toolkit/tree/__RAC_SOURCE_COMMIT__')
        commit='a'*40
        install_license_assets(root,self.site,commit)
        self.assertIn('/tree/'+commit,(self.site/'index.html').read_text())
        self.assertNotIn('__RAC_SOURCE_COMMIT__',(self.site/'index.html').read_text())
        for name in names:
            self.assertIn(name,FILES)
            self.assertEqual((self.site/name).read_bytes(),b'fixture\r\n')
        with self.assertRaises(ValueError):install_license_assets(root,self.site,'main')
if __name__=='__main__':unittest.main()
