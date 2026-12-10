import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7a1 as m
class RareCrossoverTest(unittest.TestCase):
    def test_layout_geometry_and_shards(self):
        self.assertEqual(len(m.LAYOUTS)*len(m.SHAPES),84)
        self.assertEqual(set().union(*(set(m.shard_layouts(i,0)) for i in range(m.SHARDS))),set(m.LAYOUTS))
        self.assertEqual(sum(len(m.shard_layouts(i,0)) for i in range(m.SHARDS)),len(m.LAYOUTS))
        for i in range(m.SHARDS):
            self.assertEqual(m.shard_layouts(i,1),list(reversed(m.shard_layouts(i,0))))
        for layout,(total,local,decoys,dist) in m.LAYOUTS.items():
            pts=m.positions(layout)
            self.assertEqual(len(pts),total+decoys)
            self.assertEqual(sum(p[3] for p in pts),total)
            self.assertEqual(sum(p[3] and p[4] for p in pts),local)
            self.assertTrue(all((p[0]//16*16,p[2]//16*16) in m.CHUNKS for p in pts))
            self.assertTrue(all(p[0]>=97 for p in pts if p[3] and not p[4]))
            sections={(x//16,y//16,z//16) for x,y,z,target,_ in pts if not target}
            self.assertEqual(len(sections),0 if not decoys else 27 if dist=="spread" else 1)
            for shape,(radius,sort,limit) in m.SHAPES.items():
                count=sum(p[3] and p[0]**2+(p[1]-65)**2+p[2]**2<=radius**2 for p in pts)
                self.assertEqual(m.expected(layout,shape),count if limit is None else min(limit,count))
    def test_calibration_floor_ceiling_and_shared_fixed_counts(self):
        pilot=lambda n:[{"cpu":{"server_thread_cpu_running_ns":n},"calls":2}]*2
        self.assertEqual(m.calibrated_calls(pilot(10_000_000)),20)
        self.assertEqual(m.calibrated_calls(pilot(1)),m.MAX_CALLS)
        self.assertEqual(m.calibrated_calls(pilot(1_000_000_000)),m.MIN_CALLS)
        rows=[{"route":r,"cpu_ns_per_query":v,"duration_pass":True,"host_pass":True,"calls":n} for r,v,n in (("native",100,4),("indexed",50,8),("indexed",51,8),("native",101,4))]
        self.assertEqual(m.compare(rows)["winner"],"indexed")
        rows[0]["duration_pass"]=False
        self.assertEqual(m.compare(rows)["winner"],"inconclusive")
        rows[0]["duration_pass"]=True
        rows[3]["calls"]=8
        with self.assertRaises(AssertionError):m.compare(rows)
    def test_batch_and_diagnostic_counts(self):
        for shard in range(m.SHARDS):
            f=m.functions("timing",shard);d=m.functions("census",shard)
            for layout in m.shard_layouts(shard,0):
                key=layout+"_near_all"
                self.assertEqual(len(f["fc7_inner_"+key]),m.INNER*2)
                self.assertEqual(len(f["fc7_batch_"+key]),m.OUTER)
                self.assertEqual(len(d["fc7_diag_"+key+"_indexed"]),m.DIAG_QUERIES*2)
if __name__=="__main__":unittest.main()
