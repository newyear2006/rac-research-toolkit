import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from analyze_batch import analyze,NAMES
class BatchTests(unittest.TestCase):
    def fixture(self):
        rows=[{'uri':'/objects/'+str(i),'online':True,'files':[{'download':'https://example.invalid/'+str(i)}]} for i in range(8)]
        rows[0]['uri']='/objects/WXQSqEjuAcafiT7cmDXXhQ'
        def page(r,count=8,next=None):return {'results':r,'count':count,'next':next}
        mixed=[{'uri':'/collections/A','online':False,'files':[]}]
        return dict(zip(NAMES,[page(rows[:4],next='next'),page(rows[4:]),page(rows),page(rows),page(mixed,1),page(mixed,1),rows[0]]))
    def test_control(self):
        r=analyze(self.fixture());self.assertTrue(r['core_passed']);self.assertTrue(r['checks']['rg12_filtered_contains_offline'])
    def test_mismatch(self):
        d=copy.deepcopy(self.fixture());d['colton-control']={'uri':'/objects/WRONG','online':True,'files':[]};self.assertFalse(analyze(d)['core_passed'])
    def test_duplicate(self):
        d=self.fixture();d['colton-all']['results'][1]=d['colton-all']['results'][0]
        with self.assertRaises(ValueError):analyze(d)
if __name__=='__main__':unittest.main()
