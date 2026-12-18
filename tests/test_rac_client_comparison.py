import json
from pathlib import Path
import tempfile
import unittest
from compare_rac_clients import compare, main, CASES

class Comparison(unittest.TestCase):
    def test_exact_and_score_rounding(self):
        compare({'results':[{'id':1,'score':-1.000000000001,'raw_fields':{'empty':[]}}]},
                {'results':[{'id':1,'score':-1.0,'raw_fields':{'empty':[]}}]})
    def test_rank_change_rejected(self):
        with self.assertRaises(ValueError): compare([{'id':1},{'id':2}],[{'id':2},{'id':1}])
    def test_null_array_distinction(self):
        with self.assertRaises(ValueError): compare({'x':None},{'x':[]})
    def test_missing_case_fails(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for case in CASES[:-1]:
                for lang in ('ps','py'):
                    (p/f'{case}-{lang}.json').write_text(json.dumps({'returned':0,'results':[]}))
            self.assertEqual(main(p),1)
            self.assertEqual(json.loads((p/'comparison.json').read_text())['passed'],7)

if __name__=='__main__': unittest.main()
