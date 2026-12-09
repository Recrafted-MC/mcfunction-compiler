import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir078c0b3 import next_streak,stable,ready,PROBES
class ReadinessTest(unittest.TestCase):
    def test_tick_span_and_distinct_samples(self):
        s=[]
        for tick in (0,5,5,10,15):
            s=next_streak(s,{"ready":True,"end_tick":tick})
        self.assertFalse(stable(s))
        s=next_streak(s,{"ready":True,"end_tick":20})
        self.assertTrue(stable(s))
    def test_failure_resets_streak(self):
        self.assertEqual(next_streak([0,5,10,15,20],{"ready":False,"end_tick":21}),[])
    def test_force_load_and_identity_are_required(self):
        row={"before":{"forced":True,"loaded":True},"after":{"forced":True,"loaded":True},"cases":{n:{"matches":True} for n in PROBES}}
        self.assertTrue(ready(row))
        row["after"]["forced"]=False;self.assertFalse(ready(row))
        row["after"]["forced"]=True;row["cases"]["box_tag"]["matches"]=False
        self.assertFalse(ready(row))
if __name__=="__main__":unittest.main()
