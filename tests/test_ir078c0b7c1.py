import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7c1 as m
class ArchitectureCensusTest(unittest.TestCase):
    def test_witness(self):
        q={"selector":"test","route":"native","expected":1,"global_bound":8}
        r={"selector":"test","spatial":True,"route":"unindexed","queries":64,"predicates":64,
           "offered":0,"visited":0,"returned":64,"native_sections":64,"section_population_sum":128,"storage_walks":64}
        self.assertEqual(m.verify_query_rows([r],[q])[0]["native_sections"],64)
        with self.assertRaises(AssertionError):m.verify_query_rows([{**r,"native_sections":0}],[q])
        indexed={**r,"route":"indexed-collection","native_sections":0,"section_population_sum":0,"storage_walks":0,"offered":512,"visited":64}
        self.assertEqual(m.verify_query_rows([indexed],[{**q,"route":"indexed"}])[0]["offered"],512)
        with self.assertRaises(AssertionError):m.verify_query_rows([{**indexed,"offered":513}],[{**q,"route":"indexed"}])
    def test_events_and_empty_phases(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"architecture-events.tsv").write_text("phase\tmethod\tentries\ncreate\tEntitySection.add\t16\nmove\tEntitySection.remove\t16\n")
            self.assertEqual(m.read_events(root),{"create":{"EntitySection.add":16},"move":{"EntitySection.remove":16}})
    def test_distinct_diagnostic_shapes(self):
        selectors=[]
        for layout in m.LAYOUTS:
            for shape in m.SHAPES:
                for route in ("native","indexed"):selectors.append(m.holdout.selector(layout,shape,route))
        self.assertEqual(len(selectors),32);self.assertEqual(len(set(selectors)),32)
    def test_publisher_acquires_pinned_source_before_launch(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def acquire(name):
                calls.append(("source",name));return SimpleNamespace(sha256="pinned")
            def launch(*args):
                calls.append(("launch",args[0]));raise RuntimeError("stop after launch")
            with patch.object(m.census.coverage,"source",side_effect=acquire),patch.object(m.census,"run_arm",side_effect=launch):
                with self.assertRaisesRegex(RuntimeError,"stop after launch"):m.publisher("N",Path(d),None,None,None)
            self.assertEqual(calls,[("source","blastback"),("launch","N")])
if __name__=="__main__":unittest.main()
