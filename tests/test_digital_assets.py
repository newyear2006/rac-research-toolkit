import json
import io
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from xml.etree import ElementTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import measure_digital_assets as m
REF=Path(__file__).resolve().parents[1]/'data/reference'


def manifest(url):
    return json.dumps({'@context':'http://iiif.io/api/presentation/3/context.json','id':url,'type':'Manifest','items':[{'id':url+'/canvas/1','type':'Canvas','width':2711,'height':3452}]}).encode()


class Tests(unittest.TestCase):
    def test_seed(self):
        rows,raw,p=m.load_seed(REF)
        self.assertEqual(len(rows),8)
        self.assertEqual(m.sha(raw),p['request']['sha256'])
    def test_seed_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for f in REF.iterdir(): (p/f.name).write_bytes(f.read_bytes())
            target=p/(m.SEED+'.json'); target.write_bytes(target.read_bytes()+b' ')
            with self.assertRaises(ValueError): m.load_seed(p)
    def test_manifest(self):
        url='https://iiif.rockarch.org/manifests/abc'
        self.assertEqual(m.manifest_metadata(manifest(url),url)['width_range'],[2711,2711])
        with self.assertRaises(ValueError): m.manifest_metadata(manifest(url),url+'x')
        doc=json.loads(manifest(url)); doc['items']*=2
        with self.assertRaises(ValueError): m.manifest_metadata(json.dumps(doc),url)
    def test_v2(self):
        url='https://iiif.rockarch.org/manifests/abc'; doc={'@context':'http://iiif.io/api/presentation/2/context.json','@id':url,'@type':'sc:Manifest','sequences':[{'canvases':[{'@id':url+'/c','@type':'sc:Canvas'}]}]}
        self.assertEqual(m.manifest_metadata(json.dumps(doc),url)['canvas_count'],1)
    def test_head_never_reads_body(self):
        with tempfile.TemporaryDirectory() as d, patch.object(m.http.client,'HTTPSConnection') as factory:
            res=factory.return_value.getresponse.return_value; res.status=200; res.getheaders.return_value=[('Content-Type','application/pdf'),('Content-Length','123')]
            e,b=m.fetch('HEAD','https://iiif.rockarch.org/pdfs/abc',Path(d),'p')
            self.assertIsNone(e['error']); self.assertIsNone(b); res.read.assert_not_called()
            with self.assertRaises(ValueError): m.fetch('GET','https://iiif.rockarch.org/pdfs/abc',Path(d),'x')
    def test_stop_on_429(self):
        with tempfile.TemporaryDirectory() as d, patch.object(m.http.client,'HTTPSConnection') as factory:
            res=factory.return_value.getresponse.return_value; res.status=429; res.getheaders.return_value=[('Retry-After','60')]
            p=Path(d)/'out'; self.assertFalse(m.run(p,REF,pause=lambda _:None)); self.assertEqual(factory.call_count,1)
            self.assertEqual(json.loads((p/'summary.json').read_bytes())['assessment'],'partial')
            self.assertEqual(json.loads((p/'requests.jsonl').read_text())['headers']['retry-after'],'60'); res.read.assert_not_called()
    def test_stop_on_403_and_log(self):
        with tempfile.TemporaryDirectory() as d, patch.object(m.http.client,'HTTPSConnection') as factory:
            res=factory.return_value.getresponse.return_value
            res.status=403
            res.getheaders.return_value=[('Server','CloudFront'),('Content-Type','text/html'),('Content-Length','919')]
            p=Path(d)/'out'; stdout=io.StringIO(); stderr=io.StringIO(); sleeps=[]
            with redirect_stdout(stdout), redirect_stderr(stderr):
                self.assertFalse(m.run(p,REF,pause=sleeps.append))
            self.assertEqual(factory.call_count,1)
            self.assertEqual(sleeps,[])
            res.read.assert_not_called()
            self.assertIn('HEAD https://iiif.rockarch.org/pdfs/',stderr.getvalue())
            self.assertIn('HTTP 403',stderr.getvalue())
            self.assertIn('requests: 1/16',stdout.getvalue())
            summary=json.loads((p/'summary.json').read_bytes())
            self.assertEqual(summary['assessment'],'partial')
            self.assertEqual(summary['pdf_sizes_known'],0)
            self.assertEqual(summary['manifests_parsed'],0)
            self.assertFalse((p/'assets').exists())
            self.assertIn('Canvas total: unknown',(p/'report.md').read_text())

    def test_complete_run(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'out'; calls=[]; sleeps=[]
            def fake(method,url,out,stem):
                calls.append((method,url)); return {'error':None,'status':200,'headers':{'content-length':'1048576','etag':'"opaque"'}},manifest(url) if method=='GET' else None
            self.assertTrue(m.run(p,REF,requester=fake,pause=sleeps.append)); self.assertEqual(len(calls),16); self.assertEqual(sleeps,[10]*15)
            s=json.loads((p/'summary.json').read_bytes()); self.assertEqual(s['observed_pdf_bytes'],8*1048576); self.assertEqual(s['observed_canvases'],8)
            folder=p/'assets'/s['run_id']/'v1'; index=json.loads((folder/'manifest.json').read_bytes())
            for name,digest in index['files'].items():
                b=(folder/name).read_bytes(); self.assertEqual(m.sha(b),digest); ElementTree.fromstring(b)
            self.assertEqual(index['summary_sha256'],m.sha((p/'summary.json').read_bytes()))
            with self.assertRaises(FileExistsError): m.run(p,REF,requester=fake,pause=sleeps.append)
    def test_unknown_size(self):
        self.assertIsNone(m.pdf_metadata({})['content_length_bytes'])
        self.assertIsNone(m.pdf_metadata({'content-length':'0'})['content_length_bytes'])
    def test_manifest_transport_evidence(self):
        url='https://iiif.rockarch.org/manifests/abc'; raw=manifest(url)
        with tempfile.TemporaryDirectory() as d, patch.object(m.http.client,'HTTPSConnection') as factory:
            res=factory.return_value.getresponse.return_value; res.status=200
            res.getheaders.return_value=[('Content-Type','application/json'),('Content-Length',str(len(raw)))]; res.read.return_value=raw
            p=Path(d); e,b=m.fetch('GET',url,p,'m'); self.assertIsNone(e['error']); self.assertEqual(b,raw)
            res.read.assert_called_once_with(m.MAX_MANIFEST+1)
            for name,digest in e['files'].items(): self.assertEqual(m.sha((p/name).read_bytes()),digest)
            self.assertEqual((p/'m.json').read_bytes(),raw)
    def test_get_rejects_non_json(self):
        with tempfile.TemporaryDirectory() as d, patch.object(m.http.client,'HTTPSConnection') as factory:
            res=factory.return_value.getresponse.return_value; res.status=200; res.getheaders.return_value=[('Content-Type','application/pdf')]
            e,_=m.fetch('GET','https://iiif.rockarch.org/manifests/abc',Path(d),'x'); self.assertIsNotNone(e['error']); res.read.assert_not_called()

if __name__=='__main__': unittest.main()
