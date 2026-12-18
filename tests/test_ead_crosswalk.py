import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import measure_ead_crosswalk as m

def xml(aid,body):
    return (f'<ead xmlns="{m.EAD_NS}" xmlns:xlink="https://www.w3.org/1999/xlink"><eadheader><eadid>{aid}</eadid></eadheader><archdesc level="collection"><did><unittitle>Resource</unittitle></did><dsc>{body}</dsc></archdesc></ead>').encode()
def component(id='abc',title='Minutes',extra='',tag='c',nested=''):
    return f'<{tag} id="{id}" level="file"><did><unittitle>{title}</unittitle><unitid type="aspace_uri">/repositories/2/archival_objects/66306</unitid><container type="box" id="box">13</container><container type="folder" parent="box">197</container>{extra}</did>{nested}</{tag}>'
def record(uri='/objects/X',title='Minutes'):
    return {'uri':uri,'title':title,'online':True,'collection_uris':[]}
class Tests(unittest.TestCase):
    def test_real_mets_samples(self):
        ref,rows=m.load_reference(m.REFERENCE); self.assertEqual(len(rows),16); self.assertEqual({r['finding_aid'] for r in rows},m.EXPECTED_AIDS)
        x=next(r for r in rows if r['finding_aid']=='FA057.xml'); self.assertEqual(x['component_id'],'5fd0bffdc2df4543a674388d8ac7baab')
    def test_reference_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r';p.write_bytes(m.REFERENCE.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'SHA-256'): m.load_reference(p)
    def test_exact_and_ancestry(self):
        data=xml('FA057.xml',component('parent',title='Series',nested=component('abc',tag='c02')))
        o=m.ead_components(data,'FA057.xml',{'abc'});r=o['matches']['abc'][0]
        self.assertEqual(o['component_count'],2);self.assertEqual(r['ancestors'][-1]['title'],'Series');self.assertEqual(r['aspace_uris'],['/repositories/2/archival_objects/66306']);self.assertEqual(r['containers'][1]['value'],'197')
    def test_no_descendant_leak(self):
        o=m.ead_components(xml('FA057.xml',component('abc',nested=component('child',extra='<dao xlink:href="https://dimes.rockarch.org/objects/X"/>'))),'FA057.xml',{'abc'})
        self.assertEqual(o['matches']['abc'][0]['explicit_dimes_links'],[])
    def test_duplicate_component(self):
        o=m.ead_components(xml('FA057.xml',component()+component()),'FA057.xml',{'abc'});self.assertEqual(len(o['matches']['abc']),2)
        r={'finding_aid':'FA057.xml','component_id':'abc','digital_title':'Minutes','component_title':'Minutes'}
        self.assertEqual(m.reconcile([r],{'FA057.xml':o},{},{})[0]['ead_status'],'ambiguous')
    def test_missing_and_title_not_identity(self):
        o=m.ead_components(xml('FA057.xml',component('ABC')),'FA057.xml',{'abc'});r={'finding_aid':'FA057.xml','component_id':'abc','digital_title':'Minutes','component_title':'Minutes'}
        a=m.reconcile([r],{'FA057.xml':o},{'/objects/X':record()},{'Minutes':['/objects/X']})[0];self.assertEqual(a['ead_status'],'missing');self.assertEqual(a['dimes_status'],'unique_title_candidate')
    def test_explicit_and_ambiguous_titles(self):
        r={'finding_aid':'FA057.xml','component_id':'abc','digital_title':'Minutes','component_title':'Minutes'}; by={'/objects/X':record(),'/objects/Y':record('/objects/Y')}; titles={'Minutes':list(by)}
        for extra,expected in [('<dao xlink:href="https://dimes.rockarch.org/objects/X"/>','explicit_link_evidence'),('<dao xlink:href="http://fedora.rockarch.org/objects/X"/>','ambiguous_title_candidates')]:
            o=m.ead_components(xml('FA057.xml',component(extra=extra)),'FA057.xml',{'abc'});self.assertEqual(m.reconcile([r],{'FA057.xml':o},by,titles)[0]['dimes_status'],expected)
    def test_wrong_aid_and_dtd(self):
        with self.assertRaises(ValueError): m.ead_components(xml('FA058.xml',component()),'FA057.xml',{'abc'})
        with self.assertRaises(ValueError): m.parse_xml(b'<!DOCTYPE ead><ead/>')
    def test_link_host(self):
        self.assertIsNone(m.dimes_uri('https://dimes.rockarch.org.evil.example/objects/X'));self.assertIsNone(m.dimes_uri('https://dimes.rockarch.org/objects/X?x=1'));self.assertEqual(m.dimes_uri('https://dimes.rockarch.org/objects/X'),'/objects/X')
    def test_index_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'index.json';o={'kind':'observed-online-inventory','complete':True,'assessment':'numerically_reconciled','records':[record()],'reconciliation':{'unique_records':1}};p.write_text(json.dumps(o));self.assertEqual(len(m.load_index(p)[0]),1);o['records']*=2;p.write_text(json.dumps(o));
            with self.assertRaises(ValueError):m.load_index(p)
    def test_full_simulated_fetch_and_report(self):
        ref,rows=m.load_reference(m.REFERENCE)
        blobs={};entries=[]
        for aid in sorted(m.EXPECTED_AIDS):
            raw=xml(aid,''.join(component(r['component_id']) for r in rows if r['finding_aid']==aid));h=m.git_sha(raw);entries.append({'path':aid,'type':'blob','mode':'100644','size':len(raw),'sha':h});blobs[h]={'sha':h,'size':len(raw),'encoding':'base64','content':base64.b64encode(raw).decode()}
        class Fake:
            count=0
            def get(self,suffix,name):
                self.count+=1;return {'sha':ref['ead_tree'],'truncated':False,'tree':entries} if '/trees/' in suffix else blobs[suffix.rsplit('/',1)[1]]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);api=Fake();ead=m.get_ead(api,ref,rows,out);self.assertEqual(api.count,5);r=m.reconcile(rows,ead,{},{});self.assertTrue(all(x['ead_status']=='exact' for x in r));s={'status':'complete','started_utc':m.utc(),'commit':ref['commit'],'requests':5};m.render(out,s,r);ET.parse(out/'crosswalk-evidence.svg');self.assertEqual(m.sha((out/'crosswalk-evidence.svg').read_bytes()),s['svg_sha256'])
            entries[0]['size']+=1
            with self.assertRaisesRegex(ValueError,'Blob integrity'):m.get_ead(Fake(),ref,rows,out)
if __name__=='__main__':unittest.main()
