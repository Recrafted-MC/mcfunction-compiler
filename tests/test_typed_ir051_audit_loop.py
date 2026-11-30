import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir051_audit_loop import analyze

class LoopTraceTests(unittest.TestCase):
    def test_matching_uuid_is_not_legality(self):
        sites={"a":{"selector":"s"},"b":{"selector":"s"}}
        rows=[{"ordinal":i+1,"queue":q,"key":k,"index":idx,"predicates":n,"result":uid,"source":ctx}
              for i,(q,k,idx,n,uid,ctx) in enumerate([
                  (1,"a",0,2,"x","c"),(8,"b",1,4,"y","c"),
                  (12,"a",0,4,"y","c"),(19,"b",1,6,"z","c"),
                  (23,"a",0,8,"w","d"),(30,"b",1,8,"none","c")])]
        r=analyze(sites,rows)
        self.assertEqual(r["successful_guards"],2)
        self.assertEqual(r["matching_observed_pairs"],1)
        self.assertEqual(r["matching_selection_predicates"],4)
        self.assertEqual(r["queue_delta_histogram"],{4:2})
        self.assertEqual(r["sites"]["0"]["sum_predicates"],14)
        self.assertFalse(r["reuse_proven"])

if __name__=="__main__":unittest.main()
