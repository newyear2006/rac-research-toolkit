import sys,unittest,tempfile,json,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from render_reports import charts,publish
class ChartTests(unittest.TestCase):
    def fixture(self):
        return {'run_id':'2026-12-18_000000000_UTC','facets':{'format':{'documents':10,'photos':2},'creator':[{'key':'A & B <test>','doc_count':1}]},'extended':{'dates':[{'name':'start-1910-1919','count':10000,'status':'potentially_capped'}]}}
    def test_svg(self):
        s=self.fixture();a=charts(s,[s]);self.assertIn('historical-dates.svg',a);self.assertIn('≥'.encode(),a['historical-dates.svg']);self.assertNotIn('catalogue-history.svg',a)
        for b in a.values():ET.fromstring(b)
    def test_frozen(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=self.fixture();rid=s['run_id'];p=root/'data/snapshots'/rid;p.mkdir(parents=True);(p/'summary.json').write_text(json.dumps(s));r=root/'reports/2026';r.mkdir(parents=True);report=r/(rid+'_RAC_Monitor.md');report.write_text('# Report\n\nTable\n');publish(root,s,[s]);before=report.read_bytes();folder=r/'assets'/rid/'v1';files={p.name:p.read_bytes() for p in folder.iterdir()};publish(root,s,[s]);self.assertEqual(before,report.read_bytes());self.assertEqual(files,{p.name:p.read_bytes() for p in folder.iterdir()});(folder/'media-formats.svg').write_text('changed')
            with self.assertRaises(ValueError):publish(root,s,[s])
if __name__=='__main__':unittest.main()
