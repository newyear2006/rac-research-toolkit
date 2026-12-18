import hashlib, importlib.util, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('mirror',Path(__file__).resolve().parents[2]/'tools/browser-lab/mirror.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class MirrorTests(unittest.TestCase):
 def test_valid_and_invalid_mirror(self):
  for good in (True,False):
   with self.subTest(good=good), tempfile.TemporaryDirectory() as t:
    site=Path(t);data=b'PK test archive';expected={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()};tag='catalogue-test-v1';(site/'catalogue-manifest.json').write_text(json.dumps({'tag':tag,'assets':{'catalogue.sqlite.zip':expected}}));(site/'catalogue-mirror.json').write_text('null')
    with patch.object(m.urllib.request,'urlopen',return_value=io.BytesIO(data if good else b'x'*len(data))):
     if good:
      m.mirror(site);self.assertEqual((site/'catalogues'/tag/'catalogue.sqlite.zip').read_bytes(),data);self.assertEqual(json.loads((site/'catalogue-mirror.json').read_text()),{'tag':tag,**expected})
     else:
      with self.assertRaises(ValueError):m.mirror(site)
      self.assertEqual((site/'catalogue-mirror.json').read_text(),'null');self.assertFalse(any((site/'catalogues'/tag).iterdir()))
if __name__=='__main__':unittest.main()
