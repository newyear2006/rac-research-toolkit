import importlib.util, json, tempfile, unittest, zipfile
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tools/sqlite-provider/package_provider.py'
spec=importlib.util.spec_from_file_location('package_provider',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.src=self.root/'src'; self.src.mkdir(); self.cache=self.root/'cache'; self.out=self.root/'out'
        for n in ('SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll','e_sqlite3.dll','libe_sqlite3.so'):(self.src/n).write_bytes(n.encode())
        for pkg,v in m.PACKAGES.items():
            d=self.cache/pkg/v;d.mkdir(parents=True);(d/f'{pkg}.nuspec').write_text('<package/>');(d/'LICENSE.txt').write_text('fixture license')
    def test_exact_hashes_and_notices(self):
        r=m.package(self.src,self.out,self.cache,'win-x64','a'*40)
        z=self.out/'provider-win-x64.zip'
        self.assertEqual(r['archive'],m.metadata(z))
        with zipfile.ZipFile(z) as f:
            self.assertEqual(set(f.namelist()),set(r['files'])); self.assertNotIn('libe_sqlite3.so',f.namelist()); self.assertEqual(len(f.namelist()),12)
            for n in f.namelist():
                import hashlib
                self.assertEqual(hashlib.sha256(f.read(n)).hexdigest(),r['files'][n]['sha256'])
    def test_linux_native(self):
        r=m.package(self.src,self.out,self.cache,'linux-x64','a'*40); self.assertIn('libe_sqlite3.so',r['files']); self.assertNotIn('e_sqlite3.dll',r['files'])
    def test_bad_rid_or_commit(self):
        for rid,commit in [('bad','a'*40),('win-x64','main')]:
            with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,rid,commit)
    def test_missing_binary(self):
        (self.src/'Microsoft.Data.Sqlite.dll').unlink()
        with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,'win-x64','a'*40)
    def test_missing_metadata(self):
        (self.cache/'sqlitepclraw.core'/'2.1.14'/'sqlitepclraw.core.nuspec').unlink()
        with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,'win-x64','a'*40)
    def test_existing_archive_not_overwritten(self):
        m.package(self.src,self.out,self.cache,'win-x64','a'*40)
        z=self.out/'provider-win-x64.zip'; before=z.read_bytes()
        with self.assertRaises(FileExistsError):m.package(self.src,self.out,self.cache,'win-x64','b'*40)
        self.assertEqual(z.read_bytes(),before)
if __name__=='__main__':unittest.main()
