import hashlib
import importlib.util
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('mets', Path(__file__).resolve().parents[1]/'scripts/measure_mets_metadata.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
XML = b'''<mets:mets xmlns:mets="http://www.loc.gov/METS/" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:mods="http://www.loc.gov/mods/v3" OBJID="test"><mets:dmdSec><mets:mdWrap><mets:xmlData><mods:mods><mods:identifier>WXQSqEjuAcafiT7cmDXXhQ</mods:identifier></mods:mods></mets:xmlData></mets:mdWrap></mets:dmdSec><mets:fileSec><mets:fileGrp USE="access"><mets:file ID="f1" SIZE="123" MIMETYPE="application/pdf"><mets:FLocat xlink:href="https://example.org/a.pdf"/></mets:file></mets:fileGrp></mets:fileSec><mets:structMap TYPE="physical"><mets:div><mets:fptr FILEID="f1"/></mets:div></mets:structMap></mets:mets>'''
TARGET = 'WXQSqEjuAcafiT7cmDXXhQ'
BLOB = hashlib.sha1(f'blob {len(XML)}\0'.encode()+XML).hexdigest()
ENTRY = {'path':TARGET+'.xml','type':'blob','mode':'100644','size':len(XML),'sha':BLOB}
OBJ = {'sha':BLOB,'encoding':'base64','size':len(XML),'content':base64.b64encode(XML).decode()}

class Fake:
    def __init__(self, truncated=False):
        self.calls=[]; self.truncated=truncated
    def get(self, suffix, name):
        self.calls.append(suffix)
        return {'/commits/base':{'sha':'a'*40,'commit':{'tree':{'sha':'b'*40}}}, '/git/trees/'+'b'*40:{'sha':'b'*40,'truncated':False,'tree':[{'path':'mets','type':'tree','sha':'c'*40}]}, '/git/trees/'+'c'*40+'?recursive=1':{'sha':'c'*40,'truncated':self.truncated,'tree':[ENTRY]}, '/git/blobs/'+BLOB:OBJ}[suffix]

class Tests(unittest.TestCase):
    def test_reference(self):
        self.assertIn(TARGET,m.reference())
    def test_reference_bad(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'ref';p.write_bytes(b'{}')
            with self.assertRaises(ValueError): m.reference(p)
    def test_xml(self):
        x=m.xml_observation(XML,{TARGET});self.assertEqual(x['files'][0]['attributes']['SIZE'],'123');self.assertEqual(x['files'][0]['group_use'],'access');self.assertEqual(x['struct_maps'][0]['fptr_count'],1);self.assertEqual(len(x['colton_literal_matches']),1);self.assertEqual(x['locations'],['https://example.org/a.pdf'])
    def test_rac_https_fixture(self):
        data = (Path(__file__).parent/'fixtures/sample-01.xml').read_bytes()
        x = m.xml_observation(data,set())
        self.assertEqual(x['namespace'],'https://www.loc.gov/METS/')
        self.assertEqual(len(x['files']),1)
        self.assertEqual(len(x['locations']),1)
        self.assertEqual(x['related_items'][0]['identifiers'],['FA426.xml'])
        self.assertEqual(x['premis_characteristics'][0]['values']['size'],[])
    def test_premis_size_fixture(self):
        data = (Path(__file__).parent/'fixtures/sample-09.xml').read_bytes()
        x = m.xml_observation(data,set())
        self.assertEqual(x['premis_characteristics'][0]['values']['size'],['16358636'])
        self.assertEqual(x['premis_characteristics'][0]['values']['formatName'],['pdf'])
        self.assertEqual(x['premis_characteristics'][0]['tech_md_id'],x['files'][0]['attributes']['AMDID'])
        self.assertNotIn('SIZE',x['files'][0]['attributes'])
    def test_https_pdf_reference(self):
        data = (Path(__file__).parent/'fixtures/sample-16.xml').read_bytes()
        x = m.xml_observation(data,{'kpHUChYHXsfoZJdomvyajf'})
        self.assertEqual(x['locations'],['https://iiif.rockarch.org/pdfs/kpHUChYHXsfoZJdomvyajf'])
        self.assertTrue(x['colton_literal_matches'])
    def test_dtd(self):
        with self.assertRaises(ValueError):m.xml_observation(b'<!DOCTYPE x><x/>',set())
    def test_wrong_namespace(self):
        with self.assertRaises(ValueError):m.xml_observation(b'<mets/>',set())
    def test_blob(self):
        self.assertEqual(m.verify_blob(OBJ,ENTRY),XML)
        with self.assertRaises(ValueError):m.verify_blob(dict(OBJ,content=base64.b64encode(b'x'*len(XML)).decode()),ENTRY)
    def test_sample(self):
        entries=[dict(ENTRY,path=f'{i:03}.xml') for i in range(100)]+[ENTRY,dict(ENTRY,path='huge.xml',size=m.MAX_BLOB+1)]
        chosen=m.select_samples(entries,{TARGET});self.assertEqual(len(chosen),16);self.assertIn(ENTRY,chosen);self.assertEqual(len({x['path'] for x in chosen}),16);self.assertNotIn('huge.xml',[x['path'] for x in chosen]);self.assertEqual(chosen,m.select_samples(entries[::-1],{TARGET}))
    def test_complete(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);s={'samples':[]};a=Fake();m.collect(a,out,{TARGET},s);self.assertEqual(s['status'],'complete');self.assertEqual(s['xml_paths'],1);self.assertEqual(len(a.calls),4);s.update(started_utc='start',finished_utc='end',requests=4);m.report(out,s);self.assertEqual(json.loads((out/'summary.json').read_text())['file_attribute_presence']['SIZE'],1)
    def test_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            s={'samples':[]};a=Fake(True)
            with self.assertRaises(ValueError):m.collect(a,Path(d),{TARGET},s)
            self.assertEqual(len(a.calls),3);self.assertNotIn('xml_paths',s)
    def test_redirect(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,'',{},'https://example.org'))
    def test_http403(self):
        import urllib.error
        from email.message import Message
        with tempfile.TemporaryDirectory() as d:
            a=m.GitHub(Path(d),'SECRET')
            with patch.object(a.opener,'open',side_effect=urllib.error.HTTPError(m.API+'/commits/base',403,'Forbidden',Message(),None)) as mock:
                with self.assertRaises(RuntimeError):a.get('/commits/base','commit.json')
                self.assertEqual(mock.call_count,1)
            log=(Path(d)/'requests.jsonl').read_text();self.assertNotIn('SECRET',log);self.assertEqual(json.loads(log)['status'],403)

if __name__=='__main__':unittest.main()
