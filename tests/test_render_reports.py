import sys,unittest,tempfile,json,math,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from render_reports import charts,publish,latest_page,visual_block
from report_hierarchy import hierarchy,partition,RF,sector,resource_url

def row(uri,title,n,total,online=False):return dict(uri=uri,title=title,online_descendants=n,total_descendants=total,self_online=online)

class ChartTests(unittest.TestCase):
    def fixture(self):
        return {'run_id':'2026-12-18_000000000_UTC','facets':{'format':{'documents':10,'photos':2},'creator':[{'key':'A & B <test>','doc_count':1}]},'extended':{'dates':[{'name':'start-1910-1919','count':10000,'status':'potentially_capped'}]}}
    def tree_fixture(self):
        s=self.fixture();s['global_inventory']=dict(assessment='numerically_reconciled',reconciliation=dict(count_match=True,multi_scope_uris=0,unique_records=12),scopes=[row(RF,'Rockefeller Foundation records',10,20),row('/collections/x','Other & scope',2,3)],rf_breakdown=dict(matched=True,descendant_totals_match=True,children=[row('/collections/a','A',7,11),row('/collections/b','B',3,6),row('/collections/c','C',0,0)]));return s
    def test_svg(self):
        s=self.fixture();a=charts(s,[s]);self.assertIn('historical-dates.svg',a);self.assertIn('≥'.encode(),a['historical-dates.svg']);self.assertNotIn('catalogue-history.svg',a)
        for b in a.values():self.assertEqual(ET.fromstring(b).attrib['width'],'1080')
    def test_hierarchy(self):
        s=self.tree_fixture();a=hierarchy(s);self.assertEqual(a.value,12);self.assertEqual(sum(n.value for n in a.children),12);self.assertEqual([x.value for x in a.children[0].children],[7,3]);self.assertEqual([x.value for x in hierarchy(s,True).children],[12,7,1]);c=charts(s,[s]);self.assertEqual(c,charts(s,[s]));self.assertTrue({'online-treemap.svg','online-sunburst.svg','rf-total-treemap.svg'}<=c.keys());[ET.fromstring(b) for b in c.values()]
    def test_refuse_overlap(self):
        s=self.tree_fixture();s['global_inventory']['reconciliation']['multi_scope_uris']=1;self.assertIsNone(hierarchy(s));self.assertNotIn('online-treemap.svg',charts(s,[s]))
    def test_refuse_mismatched_children(self):
        s=self.tree_fixture();s['global_inventory']['rf_breakdown']['children'][0]['online_descendants']=8;self.assertIsNone(hierarchy(s))
    def test_total_independent(self):
        s=self.tree_fixture();s['global_inventory']['rf_breakdown']['children'][0]['total_descendants']=12;self.assertIsNotNone(hierarchy(s));self.assertIsNone(hierarchy(s,True))
    def test_parent_online(self):
        s=self.tree_fixture();s['global_inventory']['scopes'][0]['self_online']=True;s['global_inventory']['reconciliation']['unique_records']=13;self.assertEqual(hierarchy(s).children[0].children[-1].value,1)
    def test_partition(self):
        root=hierarchy(self.tree_fixture());p=list(partition(root.children,0,0,100,50));self.assertAlmostEqual(sum(w*h for _,_,_,w,h in p),5000);[self.assertAlmostEqual(w*h/5000,n.value/root.value) for n,_,_,w,h in p]
    def test_full_circle(self):self.assertEqual(sector(0,0,2,4,0,2*math.pi).count('M '),2)
    def test_visual_layout(self):
        b=visual_block(self.fixture()['run_id'],['media-formats.svg','online-sunburst.svg']);self.assertIn('width="90%"',b);self.assertEqual(b.count('\n---\n'),2);self.assertLess(b.index('online-sunburst.svg'),b.index('media-formats.svg'))
    def test_frozen_and_latest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=self.fixture();rid=s['run_id'];p=root/'data/snapshots'/rid;p.mkdir(parents=True);(p/'summary.json').write_text(json.dumps(s));r=root/'reports/2026';r.mkdir(parents=True);report=r/(rid+'_RAC_Monitor.md');report.write_text('# Report\n\n<!-- RAC_VISUAL_REPORT_V1 -->\nold\n<!-- /RAC_VISUAL_REPORT_V1 -->\n\nTable\n');original=report.read_bytes();old_report=r/(rid+'_RAC_Monitor_v2.md');old_report.write_bytes(b'old v2');old_svg=r/'assets'/rid/'v2'/'online-treemap.svg';old_svg.parent.mkdir(parents=True);old_svg.write_bytes(b'old SVG');old_v3=r/'assets'/rid/'v3'/'online-treemap.svg';old_v3.parent.mkdir();old_v3.write_bytes(b'old v3 SVG');old_v3_report=r/(rid+'_RAC_Monitor_v3.md');old_v3_report.write_bytes(b'old v3 report');v4,names=publish(root,s,[s]);before=v4.read_bytes();folder=r/'assets'/rid/'v4';files={p.name:p.read_bytes() for p in folder.iterdir()};publish(root,s,[s]);self.assertEqual(before,v4.read_bytes());self.assertEqual(original,report.read_bytes());self.assertEqual(old_report.read_bytes(),b'old v2');self.assertEqual(old_svg.read_bytes(),b'old SVG');self.assertEqual(old_v3.read_bytes(),b'old v3 SVG');self.assertEqual(old_v3_report.read_bytes(),b'old v3 report');self.assertNotIn(b'RAC_VISUAL_REPORT_V1',before);self.assertIn(b'Table',before);self.assertEqual(files,{p.name:p.read_bytes() for p in folder.iterdir()});latest_page(root,rid,v4,names);latest=(root/'reports/latest.md').read_text();self.assertIn(f'2026/{v4.name}',latest);self.assertIn(f'2026/assets/{rid}/v4/media-formats.svg',latest);(folder/'media-formats.svg').write_text('changed')
            with self.assertRaises(ValueError):publish(root,s,[s])
    def test_native_node_metadata(self):
        s=self.tree_fixture()
        full='Rockefeller Foundation records, Long & <quoted> "name"'
        s['global_inventory']['rf_breakdown']['children'][0]['title']=full
        svgs=charts(s,[s]); ns='{http://www.w3.org/2000/svg}'
        for name in ('online-treemap.svg','online-sunburst.svg','rf-total-treemap.svg'):
            svg=ET.fromstring(svgs[name]); self.assertEqual(svg.get('role'),'group')
            nodes=[x for x in svg.findall('.//'+ns+'a') if x.get('class')=='archive-node']; self.assertTrue(nodes)
            self.assertTrue(all(x[0].tag==ns+'title' and x[1].tag==ns+'desc' for x in nodes))
            self.assertTrue(all(x.get('data-url')=='https://dimes.rockarch.org'+x.get('data-uri') for x in nodes))
            self.assertTrue(all(x.get('href')==(x.get('data-drill-href') or x.get('data-url')) for x in nodes))
            node=next(x for x in nodes if x.get('data-uri')=='/collections/a')
            self.assertEqual(node.get('data-full-name'),full)
            self.assertEqual(json.loads(node.get('data-path')),['Rockefeller Foundation records',full])
            total=name=='rf-total-treemap.svg'
            self.assertEqual(node.get('data-count'),'12' if total else '7')
            self.assertEqual(node.get('data-total'),'20' if total else '12')
            self.assertEqual(node.get('data-parent-count'),'20' if total else '10')
            self.assertEqual(node.get('data-unit'),'catalogued descriptions' if total else 'observed online records')
            self.assertIn('60.00%' if total else '58.33%',node[0].text)
            self.assertTrue(all(x.get('pointer-events')=='none' for x in svg.findall('.//'+ns+'text') if x.get('x','').endswith('.000')))
            self.assertFalse(svg.findall('.//'+ns+'script'))
    def test_unsafe_uri_not_linked(self):
        for uri in ('javascript:alert(1)','//example.org/collections/x','/collections/a?x=1','/collections/a/../b','/collections/a%2Fb','/objects/a','/collections/',''):
            self.assertEqual(resource_url(uri),'')
        s=self.tree_fixture();s['global_inventory']['scopes'][1]['uri']='javascript:alert(1)'
        svg=ET.fromstring(charts(s,[s])['online-sunburst.svg']);ns='{http://www.w3.org/2000/svg}'
        node=next(x for x in svg.findall('.//'+ns+'g') if x.get('data-uri')=='javascript:alert(1)')
        self.assertIsNone(node.get('href'));self.assertEqual(node.get('data-url'),'');self.assertTrue(node.find(ns+'title').text)
    def test_online_parent_link_distinguished(self):
        s=self.tree_fixture();s['global_inventory']['scopes'][0]['self_online']=True;s['global_inventory']['reconciliation']['unique_records']=13
        svg=ET.fromstring(charts(s,[s])['online-sunburst.svg']);ns='{http://www.w3.org/2000/svg}'
        nodes=[x for x in svg.findall('.//'+ns+'a') if x.get('data-uri')==RF]
        self.assertEqual({x.get('data-kind') for x in nodes},{'scope','self'})
        self.assertEqual(next(x for x in nodes if x.get('data-kind')=='self').get('data-count'),'1')
    def test_native_navigation_graph(self):
        s=self.tree_fixture(); images=charts(s,[s]); ns='{http://www.w3.org/2000/svg}'
        for name in ('online-treemap.svg','online-sunburst.svg'):
            detail=name.replace('.svg','-rf.svg')
            svg=ET.fromstring(images[name]); focus=ET.fromstring(images[detail])
            parent=next(x for x in svg.findall('.//'+ns+'a') if x.get('data-uri')==RF)
            self.assertEqual(parent.get('href'),detail)
            self.assertEqual(parent.get('data-action'),'drill')
            self.assertEqual(parent.get('data-url'),resource_url(RF))
            self.assertIn('Explore observed child scopes',parent.get('aria-label'))
            nav={x.get('aria-label'):x.get('href') for x in focus.findall('.//'+ns+'a') if x.get('class')=='chart-navigation'}
            self.assertEqual(nav['Back to overview'],name)
            self.assertEqual(nav['Open RF in DIMES'],resource_url(RF))
            self.assertIn(nav['Switch chart'],images)
            nodes=[x for x in focus.findall('.//'+ns+'a') if x.get('class')=='archive-node']
            self.assertEqual(sum(int(x.get('data-count')) for x in nodes),10)
            a=next(x for x in nodes if x.get('data-uri')=='/collections/a')
            self.assertEqual(a.get('data-total'),'10')
            self.assertEqual(a.get('data-global-total'),'12')
            self.assertEqual(a.get('data-unit'),'observed online records')
            self.assertEqual(json.loads(a.get('data-path')),['Rockefeller Foundation records','A'])
            self.assertIn('70.00%',a[0].text); self.assertIn('58.33%',a[0].text)
            self.assertEqual(a.get('href'),resource_url('/collections/a'))
        for data in images.values():
            svg=ET.fromstring(data)
            self.assertFalse(svg.findall('.//'+ns+'script'))
            for a in svg.findall('.//'+ns+'a'):
                href=a.get('href'); self.assertTrue(href in images or href.startswith('https://dimes.rockarch.org/collections/'))
                self.assertFalse(a.findall('.//'+ns+'a'))
        self.assertIn('online-treemap-rf.svg',visual_block(s['run_id'],images))
    def test_no_drill_when_only_self_online(self):
        s=self.tree_fixture(); g=s['global_inventory'];g['scopes'][0].update(online_descendants=0,self_online=True);g['reconciliation']['unique_records']=3
        for row in g['rf_breakdown']['children']: row['online_descendants']=0
        images=charts(s,[s]);self.assertNotIn('online-treemap-rf.svg',images);self.assertNotIn('online-sunburst-rf.svg',images)
        self.assertNotIn(b'data-action="drill"',images['online-treemap.svg'])
    def test_detail_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            s=self.tree_fixture();root=Path(d);rid=s['run_id'];p=root/'data/snapshots'/rid;p.mkdir(parents=True);(p/'summary.json').write_text(json.dumps(s));r=root/'reports/2026';r.mkdir(parents=True);(r/(rid+'_RAC_Monitor.md')).write_text('# Report\n')
            report,names=publish(root,s,[s]); folder=r/'assets'/rid/'v4';manifest=json.loads((folder/'manifest.json').read_text());import hashlib
            for name in ('online-treemap-rf.svg','online-sunburst-rf.svg'):
                self.assertIn(name,names);self.assertEqual(manifest['files'][name],hashlib.sha256((folder/name).read_bytes()).hexdigest());self.assertIn(name,report.read_text())
    def test_single_published_report_from_snapshot_source(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); s=self.fixture(); rid=s['run_id']
            snapshot=root/'data/snapshots'/rid; snapshot.mkdir(parents=True)
            (snapshot/'summary.json').write_text(json.dumps(s))
            source=snapshot/'report-source.md.txt'
            original=b'# Report\n\n## Measurements\n\n| Count | 12 |\n\n[Methodology](../../docs/methodology.md)\n'
            source.write_bytes(original)
            reports=root/'reports'/rid[:4]; reports.mkdir(parents=True)
            report,names=publish(root,s,[s]); before=report.read_bytes()
            self.assertEqual(list(reports.glob('*.md')),[report])
            self.assertIn(original.split(b'\n',1)[1],before)
            self.assertIn(f'../../data/snapshots/{rid}/report-source.md.txt'.encode(),before)
            manifest=json.loads((reports/'assets'/rid/'v4'/'manifest.json').read_text())
            self.assertEqual(manifest['source_report_sha256'],hashlib.sha256(original).hexdigest())
            publish(root,s,[s]); latest_page(root,rid,report,names)
            self.assertEqual(before,report.read_bytes()); self.assertEqual(original,source.read_bytes())
            self.assertIn(report.name,(root/'reports/latest.md').read_text())
            source.write_bytes(original.replace(b'12',b'13'))
            with self.assertRaisesRegex(ValueError,'Historical report text changed'):
                publish(root,s,[s])
            self.assertEqual(before,report.read_bytes())
    def test_ambiguous_report_sources_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); s=self.fixture(); rid=s['run_id']
            snapshot=root/'data/snapshots'/rid; snapshot.mkdir(parents=True)
            (snapshot/'report-source.md.txt').write_text('# Source')
            reports=root/'reports'/rid[:4]; reports.mkdir(parents=True)
            (reports/(rid+'_RAC_Monitor.md')).write_text('# Legacy')
            with self.assertRaisesRegex(ValueError,'Ambiguous report source'):
                publish(root,s,[s])
if __name__=='__main__':unittest.main()
