import importlib.util
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir077_measurement import allocation_delta
from ci_typed_ir077_summary import compare

class Ir077Tests(unittest.TestCase):
    def test_allocation_delta(self):
        a=dict(java_thread_id=1,server_bytes=5,jvm_bytes=10,gc_collections=1,gc_collection_time_ms=5)
        b=dict(a,server_bytes=9,jvm_bytes=18,gc_collections=2,gc_collection_time_ms=7)
        self.assertEqual(allocation_delta(a,b),dict(server_bytes=4,jvm_bytes=8,gc_collections=1,gc_collection_time_ms=2))
        with self.assertRaises(AssertionError): allocation_delta(b,a)
        with self.assertRaises(AssertionError): allocation_delta(a,dict(b,java_thread_id=2))
    def test_gate(self):
        arms=("native","ir075","ir076","ir076","ir075","native")
        def campaign(i, values):
            return dict(order_id=i,status="complete",rows=[dict(arm=a,quality_pass=True,x=values[a]) for a in arms])
        cs=[campaign(i,dict(native=100,ir075=90,ir076=80)) for i in range(3)]
        self.assertEqual(compare(cs,"x","native","ir076")["decision"],"accepted_scoped_reduction")
        self.assertEqual(compare(cs,"x","ir076","native")["decision"],"detected_scoped_regression")
        self.assertEqual(compare(cs[:2],"x","native","ir076")["decision"],"unqualified")
        self.assertEqual(compare(cs,"x","native","native")["decision"],"inconclusive")
        cs[0]["rows"][0]["quality_pass"]=False
        self.assertEqual(compare(cs,"x","native","ir076")["decision"],"unqualified")

if __name__=="__main__":unittest.main()
