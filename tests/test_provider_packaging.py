import importlib.util, json, tempfile, unittest, zipfile
from unittest.mock import patch
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tools/sqlite-provider/package_provider.py'
spec=importlib.util.spec_from_file_location('package_provider',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
spec=importlib.util.spec_from_file_location('fetch_provider_notices',p.with_name('fetch_provider_notices.py')); fpn=importlib.util.module_from_spec(spec); spec.loader.exec_module(fpn)
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.src=self.root/'src'; self.src.mkdir(); self.cache=self.root/'cache'; self.out=self.root/'out'
        for n in ('SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll','e_sqlite3.dll','libe_sqlite3.so'):(self.src/n).write_bytes(n.encode())
        for pkg,v in m.PACKAGES.items():
            d=self.cache/pkg/v;d.mkdir(parents=True);(d/f'{pkg}.nuspec').write_text('<package/>');(d/'LICENSE.txt').write_text('fixture license')
        self.set_notices()
    def set_notices(self):
        self.notices=self.root/'notices'; self.notices.mkdir()
        for n in m.REQUIRED_NOTICES: (self.notices/n).write_text('fixture upstream text')
        (self.notices/'notice-upstream-provenance.json').write_text(json.dumps({'files':{n:m.metadata(self.notices/n) for n in m.REQUIRED_NOTICES}}))
    def test_exact_hashes_and_notices(self):
        r=m.package(self.src,self.out,self.cache,'win-x64','a'*40,self.notices)
        z=self.out/'provider-win-x64.zip'
        self.assertEqual(r['archive'],m.metadata(z))
        with zipfile.ZipFile(z) as f:
            self.assertEqual(set(f.namelist()),set(r['files'])); self.assertNotIn('libe_sqlite3.so',f.namelist()); self.assertEqual(len(f.namelist()),17)
            for n in f.namelist():
                import hashlib
                self.assertEqual(hashlib.sha256(f.read(n)).hexdigest(),r['files'][n]['sha256'])
    def test_linux_native(self):
        r=m.package(self.src,self.out,self.cache,'linux-x64','a'*40,self.notices); self.assertIn('libe_sqlite3.so',r['files']); self.assertNotIn('e_sqlite3.dll',r['files'])
    def test_bad_rid_or_commit(self):
        for rid,commit in [('bad','a'*40),('win-x64','main')]:
            with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,rid,commit,self.notices)
    def test_missing_binary(self):
        (self.src/'Microsoft.Data.Sqlite.dll').unlink()
        with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,'win-x64','a'*40,self.notices)
    def test_missing_metadata(self):
        (self.cache/'sqlitepclraw.core'/'2.1.14'/'sqlitepclraw.core.nuspec').unlink()
        with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,'win-x64','a'*40,self.notices)
    def test_existing_archive_not_overwritten(self):
        m.package(self.src,self.out,self.cache,'win-x64','a'*40,self.notices)
        z=self.out/'provider-win-x64.zip'; before=z.read_bytes()
        with self.assertRaises(FileExistsError):m.package(self.src,self.out,self.cache,'win-x64','b'*40,self.notices)
        self.assertEqual(z.read_bytes(),before)
    def test_missing_notice(self):
        (self.notices/m.REQUIRED_NOTICES[0]).unlink()
        with self.assertRaises(ValueError):m.package(self.src,self.out,self.cache,'win-x64','a'*40,self.notices)
        self.assertFalse((self.out/'provider-win-x64.zip').exists())
    def test_corrupt_notice(self):
        (self.notices/m.REQUIRED_NOTICES[0]).write_text('changed')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):m.package(self.src,self.out,self.cache,'linux-x64','a'*40,self.notices)
    def test_exact_source_preferred(self):
        with patch.object(fpn,'resolve',return_value='b'*40), patch.object(fpn,'fetch',return_value=b'Permission is hereby granted THE SOFTWARE IS PROVIDED Apache License Version 2.0 Redistribution SourceGear License for SQLite'):
            info=fpn.collect(self.root/'new-notices')
        self.assertTrue(info['sqlitepclraw_exact_tag_verified'])
        self.assertEqual(info['sqlitepclraw_legacy_commit'],'b'*40)
    def test_fallback_explicit(self):
        with patch.object(fpn,'resolve',side_effect=[None,None,'b'*40,'c'*40]), patch.object(fpn,'fetch',return_value=b'Permission is hereby granted THE SOFTWARE IS PROVIDED Apache License Version 2.0 Redistribution SourceGear License for SQLite'):
            info=fpn.collect(self.root/'new-notices')
        self.assertFalse(info['sqlitepclraw_exact_tag_verified'])
        self.assertEqual(info['sqlitepclraw_current_commit'],'c'*40)
    def test_invalid_notice_response(self):
        with patch.object(fpn,'resolve',return_value='b'*40), patch.object(fpn,'fetch',return_value=b'<html>error</html>'):
            with self.assertRaises(ValueError):fpn.collect(self.root/'new-notices')
if __name__=='__main__':unittest.main()
