import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/browser-lab'))
import discovery
from pwa import FILES,generate

class DiscoveryTests(unittest.TestCase):
 def setUp(self):
    self.catalogue={'tag':'fixture','database':{'sha256':'a'*64},'source_commit':'b'*40,'schema_version':2}
    identity={'tag':'fixture','sha256':'a'*64,'source_commit':'b'*40,'schema':2}
    doc={'catalogue':identity,'version':discovery.VERSION,'counts':{'union_nodes':1}}
    raw=json.dumps(doc).encode();sha=hashlib.sha256(raw).hexdigest()
    manifest={**doc,'file':{'name':'online-discovery.json','bytes':len(raw),'sha256':sha}}
    self.files={'online-discovery.json':raw,'online-discovery-manifest.json':json.dumps(manifest).encode()}
    self.pins={name:(hashlib.sha256(data).hexdigest(),len(data)) for name,data in self.files.items()}
 def test_valid(self):
    with patch.object(discovery,'PINS',self.pins):self.assertEqual(discovery.verify(self.files,self.catalogue)['version'],discovery.VERSION)
 def test_reject_modified(self):
    with patch.object(discovery,'PINS',self.pins),self.assertRaises(ValueError):discovery.verify({**self.files,'online-discovery.json':b'{}'},self.catalogue)
 def test_reject_wrong_catalogue(self):
    with patch.object(discovery,'PINS',self.pins),self.assertRaises(ValueError):discovery.verify(self.files,{**self.catalogue,'tag':'wrong'})
 def test_offline_shell_contains_both_or_neither(self):
    with tempfile.TemporaryDirectory() as tmp:
     site=Path(tmp)
     for name in FILES:
      f=site/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(name)
     base=generate(site);self.assertNotIn('online-discovery.json',base)
     (site/'online-discovery.json').write_bytes(self.files['online-discovery.json'])
     with self.assertRaises(ValueError):generate(site)
     (site/'online-discovery-manifest.json').write_bytes(self.files['online-discovery-manifest.json'])
     shell=generate(site)
     for name,(sha,_) in self.pins.items():self.assertEqual(shell[name],sha)

if __name__=='__main__':unittest.main()
