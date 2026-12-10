import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7a2 as m
class BoundaryCrossoverTest(unittest.TestCase):
    def test_grid_and_shards(self):
        self.assertEqual(len(m.LAYOUTS),42)
        self.assertEqual(m.condition_count(),186)
        shards=[m.shard_layouts(i,0) for i in range(m.SHARDS)]
        self.assertEqual(set().union(*(set(s) for s in shards)),set(m.LAYOUTS))
        self.assertEqual(sum(map(len,shards)),len(m.LAYOUTS))
        for i,s in enumerate(shards):self.assertEqual(m.shard_layouts(i,1),list(reversed(s)))
        for layout,(total,local,decoys,dist,creation) in m.LAYOUTS.items():
            pts=m.positions(layout)
            self.assertEqual(len(pts),total+decoys)
            self.assertEqual(sum(p[3] for p in pts),total)
            self.assertEqual(sum(p[3] and p[4] for p in pts),local)
            self.assertTrue(all((p[0]//16*16,p[2]//16*16) in m.CHUNKS for p in pts))
            for shape in m.shapes_for(layout):
                radius,sort,limit=m.SHAPES[shape]
                n=sum(p[3] and p[0]**2+(p[1]-65)**2+p[2]**2<=radius**2 for p in pts)
                self.assertEqual(m.expected(layout,shape),n if limit is None else min(n,limit))
    def test_early_late_absent_matched_layouts(self):
        for n in (16,64):
            for d in (64,512):
                a,b,z=(f"e{n}_d{d}_{k}" for k in ("early","late","absent"))
                self.assertCountEqual(m.positions(a),m.positions(b))
                self.assertTrue(m.positions(a)[0][3])
                self.assertFalse(m.positions(b)[0][3])
                self.assertEqual(m.expected(a,"near_one"),1)
                self.assertEqual(m.expected(b,"wide_one"),1)
                self.assertEqual(m.expected(z,"near_one"),0)
                self.assertEqual(m.expected(z,"wide_one"),0)
                self.assertEqual(sum(p[3] for p in m.positions(z)),n)
    def test_workload_and_zero_result_witness(self):
        for shard in range(m.SHARDS):
            f=m.functions("timing",shard);d=m.functions("census",shard)
            for layout in m.shard_layouts(shard,0):
                for shape in m.shapes_for(layout):
                    key=layout+"_"+shape
                    self.assertEqual(len(f["fc7_inner_"+key]),m.INNER*4)
                    self.assertEqual(len(f["fc7_batch_"+key]),m.OUTER)
                    self.assertEqual(len(d["fc7_diag_"+key+"_indexed"]),m.DIAG_QUERIES*4)
                    self.assertEqual(f["fc7_inner_"+key].count("scoreboard players add #done fc_ir 1"),m.INNER)
        self.assertEqual(m.query_pair("test")[0],"scoreboard players set #hits fc_ir 0")
    def test_calibration_and_qualification(self):
        p=lambda ns:[{"cpu":{"server_thread_cpu_running_ns":ns},"calls":2}]*2
        self.assertEqual(m.calibrated_calls(p(10_000_000)),20)
        self.assertEqual(m.calibrated_calls(p(1)),m.MAX_CALLS)
        self.assertEqual(m.calibrated_calls(p(1_000_000_000)),m.MIN_CALLS)
        rows=[{"route":r,"cpu_ns_per_query":v,"duration_pass":True,"host_pass":True,"calls":n} for r,v,n in (("native",100,4),("indexed",50,8),("indexed",51,8),("native",101,4))]
        self.assertEqual(m.compare(rows)["winner"],"indexed")
        rows[0]["duration_pass"]=False
        self.assertEqual(m.compare(rows)["winner"],"inconclusive")
        rows[0]["duration_pass"]=True
        rows[3]["calls"]=8
        with self.assertRaises(AssertionError):m.compare(rows)
if __name__=="__main__":unittest.main()
