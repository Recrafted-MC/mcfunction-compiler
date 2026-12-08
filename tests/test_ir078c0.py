import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir078c0 import ARMS,ORDERS,flags_for,contrasts
class TestC0(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(ORDERS[0],ORDERS[1][::-1])
        for a,(stack,typed,macro) in ARMS.items():
            f=flags_for(a,"vm")
            self.assertEqual(f["FC_SELECTIVE_MACRO_ARGUMENTS"],str(macro).lower())
            self.assertEqual(f["FC_TYPED_IR_DATA_TERMINALS"],str(typed!="native").lower())
            self.assertEqual(f["FC_SELECTIVE_MACRO_ARGUMENTS_METRICS"],"false")
    def test_contrasts(self):
        r=contrasts([{"arm":a,"x":v} for a,v in zip("ABCDEF",(100,80,70,65,55,50))],"x")
        self.assertAlmostEqual(r["reductions"]["typed_bellows"],1-50/55)
        self.assertAlmostEqual(r["reductions"]["bellows_native"],.2)
if __name__=="__main__":unittest.main()
