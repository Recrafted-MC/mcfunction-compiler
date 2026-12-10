import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7c2a as m
class TraversalTest(unittest.TestCase):
    def row(self):
        return {"queries":64,"predicates":64,"matched":64,"returned":64,"offered":0,"visited":0,
                "native_sections":64,"section_population_sum":4160,"storage_walks":64,
                "class_collections":64,"class_offered":4160,"native_visits":4160,
                "type_tests":4160,"type_passed":4160,"aabb_tests":4160,"aabb_passed":64,
                "consumer_calls":64,"abort_tests":64,"aborts":0,"class_cache_builds":0,
                "class_cache_visits":0,"native_early_stop_queries":0,"spatial":True,"route":"unindexed"}
    def test_exact_accounting(self):
        r=self.row();m.validate_row(r);m.oracle_expect("early","tiny_all",r)
        for k in ("type_tests","type_passed","consumer_calls","class_collections","native_visits","abort_tests"):
            with self.subTest(k=k):
                with self.assertRaises(AssertionError):m.validate_row({**r,k:r[k]+1})
        with self.assertRaises(AssertionError):m.validate_row({**r,"predicates":65})
    def test_actual_early_stop_and_final_abort(self):
        r={**self.row(),"native_visits":64,"type_tests":64,"type_passed":64,"aabb_tests":64,
           "aborts":64,"native_early_stop_queries":64}
        m.validate_row(r);m.oracle_expect("early","tiny_one",r)
        late={**self.row(),"aborts":64};m.validate_row(late);m.oracle_expect("late","tiny_one",late)
        with self.assertRaises(AssertionError):m.oracle_expect("early","tiny_all",r)
    def test_zero_match_and_mixed_type(self):
        r={**self.row(),"predicates":0,"matched":0,"returned":0,"aabb_passed":0,"consumer_calls":0,"abort_tests":0}
        m.validate_row(r);m.oracle_expect("late","absent",r)
        r={**self.row(),"section_population_sum":4672,"class_offered":4672,"native_visits":4672,"type_tests":4672}
        m.validate_row(r);m.oracle_expect("mixed","tiny_all",r)
        with self.assertRaises(AssertionError):m.oracle_expect("mixed","tiny_all",self.row())
    def test_oracle_functions(self):
        f=m.oracle_functions();self.assertEqual(len(f),12)
        self.assertEqual(len({m.selector(o,c) for o in m.ORDERS for c in m.CASES}),12)
        self.assertTrue(all(len(v)==4*m.holdout.DIAG_QUERIES for v in f.values()))
if __name__=="__main__":unittest.main()
