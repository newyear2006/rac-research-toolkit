import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import measure_bulk_metadata as b

METS=b'''<mets xmlns="https://www.loc.gov/METS/" xmlns:m="https://www.loc.gov/mods/v3" xmlns:xlink="http://www.w3.org/1999/xlink"><dmdSec><mdWrap><xmlData><m:mods><m:titleInfo><m:title>Minutes</m:title></m:titleInfo><m:identifier type="local">digital-1</m:identifier><m:relatedItem displayLabel="resource"><m:identifier>FA1.xml</m:identifier></m:relatedItem><m:relatedItem displayLabel="component"><m:identifier>c1</m:identifier></m:relatedItem></m:mods></xmlData></mdWrap></dmdSec><amdSec><techMD ID="T1"><mdWrap MDTYPE="PREMIS:OBJECT"><xmlData><objectCharacteristics><size>123</size></objectCharacteristics></xmlData></mdWrap></techMD></amdSec><fileSec><fileGrp><file ID="F1"><FLocat xlink:href="https://example.invalid/file"/></file></fileGrp></fileSec><structMap><div><fptr FILEID="F1"/></div></structMap></mets>'''
EAD=b'''<ead xmlns="urn:isbn:1-931666-22-9"><eadheader><eadid>FA1.xml</eadid></eadheader><archdesc><did><unittitle>Test</unittitle></did><dsc><c id="s1" level="series"><did><unittitle>Series</unittitle></did><c id="c1" level="file"><did><unittitle>Minutes</unittitle><unitid type="aspace_uri">/repositories/2/archival_objects/1</unitid><container type="box">13</container></did></c></c></dsc></archdesc></ead>'''
class BulkTests(unittest.TestCase):
    def test_tree(self):
        sha='a'*40
        self.assertEqual(b.tree_entries(f'100644 blob {sha}\tmets/a.xml\0'.encode(),'mets'),{'mets/a.xml':sha})
    def test_unsafe_tree(self):
        with self.assertRaises(ValueError): b.tree_entries(f'120000 blob {"a"*40}\tmets/a.xml\0'.encode(),'mets')
    def test_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'a.xml').write_bytes(METS)
            self.assertEqual(b.verified(p,'a.xml',b.cw.git_sha(METS)),METS)
            with self.assertRaises(ValueError): b.verified(p,'a.xml','a'*40)
    def test_observation(self):
        r=b.observe(METS); self.assertEqual(r['identity']['component_id'],'c1'); self.assertEqual(r['observation']['premis_characteristics'][0]['values']['size'],['123'])
    def test_missing_identity(self):
        r=b.observe(METS.replace(b'displayLabel="resource"',b'displayLabel="other"')); self.assertIsNone(r['identity']); self.assertTrue(r['identity_error'])
    def test_pipeline_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); repo=p/'repo'; repo.mkdir(); entries={}; exp={}
            for scope,filename,raw in [('mets','a.xml',METS),('ead','FA1.xml',EAD)]:
                (repo/scope).mkdir(); path=scope+'/'+filename; (repo/path).write_bytes(raw); entries[path]=b.cw.git_sha(raw); exp[scope]=('x',1,len(raw))
            out=p/'out'; out.mkdir(); counts,totals,fp=b.analyze(repo,out,entries,exp)
            self.assertEqual(counts['crosswalk_exact'],1); self.assertEqual(counts['ead_components'],2); self.assertEqual(counts['ead_file_item_components'],1); self.assertEqual(counts['cache_misses'],1)
            out2=p/'out2'; out2.mkdir(); c2,_,_=b.analyze(repo,out2,entries,exp,out/'mets-parse-cache.sqlite'); self.assertEqual(c2['cache_hits'],1)
            self.assertEqual((out/'mets-observations.jsonl').read_bytes(),(out2/'mets-observations.jsonl').read_bytes())
            s={'counts':counts,'status':'complete','commit':'a'*40,'started_utc':'2026-12-18T12:00:00+00:00'}; b.render(out,s); ET.parse(out/s['svg']['path'])
    def test_wrong_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); repo=p/'repo'; repo.mkdir(); (repo/'mets').mkdir(); (repo/'mets/a.xml').write_bytes(METS); out=p/'out'; out.mkdir()
            with self.assertRaises(ValueError): b.analyze(repo,out,{'mets/a.xml':b.cw.git_sha(METS)},{'mets':('x',1,1)})
    def test_partial_git_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); src=p/'source'; src.mkdir()
            def g(*args): return subprocess.check_output(['git','-C',str(src),*args],stderr=subprocess.DEVNULL).decode().strip()
            g('init','-q'); g('config','user.name','Test');g('config','user.email','test@example.invalid');g('config','uploadpack.allowFilter','true');g('config','uploadpack.allowAnySHA1InWant','true')
            for scope,name,raw in [('mets','a.xml',METS),('ead','FA1.xml',EAD)]:
                (src/scope).mkdir(); (src/scope/name).write_bytes(raw)
            g('add','.');g('commit','-qm','fixture'); commit=g('rev-parse','HEAD'); tree=g('rev-parse','HEAD:mets'); out=p/'out';out.mkdir(); target=p/'target'
            rows=b.acquire(target,out,['mets'],src.as_uri(),commit,{'mets':(tree,1,len(METS))})
            self.assertEqual(rows,{'mets/a.xml':b.cw.git_sha(METS)}); self.assertEqual((target/'mets/a.xml').read_bytes(),METS); self.assertFalse((target/'ead/FA1.xml').exists())
    def test_normalize_mets(self):
        r=b.observe(METS.replace(b'FA1.xml',b'FA1,xml'))
        self.assertEqual(r['identity']['finding_aid'],'FA1.xml')
        self.assertEqual(r['identity']['finding_aid_raw'],'FA1,xml')
    def test_ead_header_variants(self):
        for header in (b'FA1',b'FA1,xml'):
            raw=EAD.replace(b'FA1.xml',header).replace(b'<unittitle>Test</unittitle>',b'<unittitle>Test</unittitle><unitid>FA1</unitid>')
            r=b.cw.ead_components(raw,'FA1.xml',{'c1'})
            self.assertEqual(r['eadid_status'],'normalized_with_root_unitid')
            self.assertEqual(r['eadid_raw'],header.decode())
            self.assertEqual(r['component_count'],2)
            self.assertEqual(len(r['matches']['c1']),1)
    def test_ead_reject_unproven_header(self):
        for raw in (EAD.replace(b'FA1.xml',b'FA1'), EAD.replace(b'FA1.xml',b'FA2').replace(b'<unittitle>Test</unittitle>',b'<unittitle>Test</unittitle><unitid>FA1</unitid>')):
            with self.assertRaises(ValueError): b.cw.ead_components(raw,'FA1.xml',set())
    def test_failed_ead_and_independent_local_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); repo=p/'repo'; repo.mkdir(); entries={}; exp={}
            bad=EAD.replace(b'</archdesc>',b'</wrong>')
            noid=METS.replace(b'displayLabel="resource"',b'displayLabel="other"')
            for scope,filename,raw in [('mets','a.xml',noid),('ead','FA1.xml',bad)]:
                (repo/scope).mkdir(); path=scope+'/'+filename; (repo/path).write_bytes(raw); entries[path]=b.cw.git_sha(raw); exp[scope]=('x',1,len(raw))
            out=p/'out'; out.mkdir(); c,_,_=b.analyze(repo,out,entries,exp)
            self.assertEqual(c['unique_digital_ids'],1); self.assertEqual(c['unique_crosswalk_digital_ids'],0)
            self.assertEqual(c['ead_parse_errors'],1); self.assertEqual((out/'failed-ead/FA1.xml').read_bytes(),bad)
            self.assertEqual(json.loads((out/'parse-errors.json').read_text())[0]['error_type'],'ParseError')
    def test_reviewed_header_is_blob_and_resource_bound(self):
        raw=EAD.replace(b'FA1.xml',b'wrong').replace(b'<unittitle>Test</unittitle>',b'<unittitle>Test</unittitle><unitid>FA1</unitid><unitid type="aspace_uri">/repositories/2/resources/4</unitid>')
        rule=(b.cw.git_sha(raw),'wrong',None,'/repositories/2/resources/4')
        with patch.dict(b.cw.EAD_HEADER_EXCEPTIONS,{'FA1.xml':rule}):
            self.assertEqual(b.cw.ead_components(raw,'FA1.xml',{'c1'})['eadid_status'],'reviewed_blob_exception')
            for changed in (raw+b' ',raw.replace(b'/resources/4',b'/resources/5')):
                with self.assertRaises(ValueError): b.cw.ead_components(changed,'FA1.xml',set())
    def test_reviewed_repair_is_blob_bound(self):
        raw=EAD.replace(b'</archdesc>',b'</wrong></archdesc>')
        rule=(b.cw.git_sha(raw),[(b'</wrong>',b'','Remove unmatched close')])
        with patch.dict(b.EAD_XML_REPAIRS,{'FA1.xml':rule}):
            fixed,log=b.prepare_ead(raw,'FA1.xml')
            self.assertEqual(fixed,EAD); self.assertEqual(log['source_sha256'],b.sha(raw)); self.assertEqual(log['derived_sha256'],b.sha(EAD))
            with self.assertRaises(ET.ParseError): b.prepare_ead(raw+b' ','FA1.xml')
    def test_repair_pipeline_provenance(self):
        raw=EAD.replace(b'</archdesc>',b'</wrong></archdesc>')
        with tempfile.TemporaryDirectory() as tmp, patch.dict(b.EAD_XML_REPAIRS,{'FA1.xml':(b.cw.git_sha(raw),[(b'</wrong>',b'','Remove unmatched close')])}):
            p=Path(tmp); repo=p/'repo'; repo.mkdir(); entries={}; exp={}
            for scope,filename,data in [('mets','a.xml',METS),('ead','FA1.xml',raw)]:
                (repo/scope).mkdir(); path=scope+'/'+filename; (repo/path).write_bytes(data); entries[path]=b.cw.git_sha(data); exp[scope]=('x',1,len(data))
            out=p/'out'; out.mkdir(); c,_,_=b.analyze(repo,out,entries,exp)
            self.assertEqual(c['ead_parse_errors'],0); self.assertEqual(c['ead_original_xml_parse_errors'],1); self.assertEqual(c['ead_repaired'],1); self.assertEqual(c['ead_components_from_repaired'],2)
            self.assertEqual((out/'repaired-ead/original/FA1.xml').read_bytes(),raw); self.assertEqual((out/'repaired-ead/derived/FA1.xml').read_bytes(),EAD)
            self.assertEqual((repo/'ead/FA1.xml').read_bytes(),raw)
            self.assertEqual(json.loads((out/'crosswalk-status.jsonl').read_text())['ead_xml_status'],'derived_repair')
if __name__=='__main__': unittest.main()
