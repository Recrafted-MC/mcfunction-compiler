import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir078b import arm_flags,compare,ORDERS
class Factorial(unittest.TestCase):
    def test_flags(self):
        for arm in "ABCD":
            f=arm_flags(arm)
            self.assertEqual(f["FC_SELECTIVE_MACRO_ARGUMENTS"],str(arm in "CD").lower())
            self.assertEqual(f["FC_TYPED_IR_TELEPORT_TERMINALS"],str(arm in "BD").lower())
            self.assertEqual(f["FC_SELECTIVE_MACRO_ARGUMENTS_METRICS"],"false")
    def test_interaction(self):
        rows=[{"arm":a,"x":v} for a,v in zip("ABCD",(100,90,80,72)) for _ in range(2)]
        r=compare(rows,"x")
        self.assertAlmostEqual(r["multiplicative_interaction"],0)
        self.assertAlmostEqual(r["reductions"]["typed_with_macro"],.1)
        self.assertAlmostEqual(r["reductions"]["combined"],.28)
    def test_orders(self):
        for i in range(4):self.assertEqual({o[i] for o in ORDERS},set("ABCD"))
if __name__=="__main__":unittest.main()
