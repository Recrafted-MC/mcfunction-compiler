import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7a as m
class CrossoverTest(unittest.TestCase):
    def test_fixture_counts_and_loaded_chunks(self):
        for layout,(total,local,decoys,_) in m.LAYOUTS.items():
            pts=m.positions(layout)
            self.assertEqual(len(pts),total+decoys)
            self.assertEqual(sum(p[3] for p in pts),total)
            self.assertEqual(sum(p[3] and p[4] for p in pts),local)
            self.assertTrue(all((p[0]//16*16,p[2]//16*16) in m.CHUNKS for p in pts))
            self.assertTrue(all(p[0]>=97 for p in pts if p[3] and not p[4]))
    def test_expected_limits(self):
        self.assertEqual(m.expected("local16","mid_random"),5)
        self.assertEqual(m.expected("small","near_one"),1)
        self.assertEqual(m.expected("small","wide_all"),4)
    def test_qualified_crossover(self):
        rows=[{"route":r,"cpu_ns_per_query":v,"quality":True} for r,v in (("native",100),("indexed",50),("indexed",51),("native",101))]
        self.assertEqual(m.compare(rows)["winner"],"indexed")
        rows[0]["quality"]=False;self.assertEqual(m.compare(rows)["winner"],"inconclusive")
    def test_command_counts(self):
        f=m.functions("timing")
        self.assertEqual(len(f["fc7_inner_small_near_all"]),m.INNER*2)
        self.assertEqual(len(f["fc7_batch_small_near_all"]),m.OUTER)
        self.assertEqual(len(m.functions("census")["fc7_diag_small_near_all_indexed"]),m.DIAG_QUERIES*2)
if __name__=="__main__":unittest.main()
