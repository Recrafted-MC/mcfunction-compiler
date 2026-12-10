import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ci_typed_ir078c0b7b2 as m
from ir078_spatial_policy import route,evaluate
class HeldoutTest(unittest.TestCase):
    def test_geometry_tags_and_order(self):
        self.assertEqual(m.condition_count(),140)
        shards=[m.shard_layouts(i,0) for i in range(m.SHARDS)]
        self.assertEqual(len(set().union(*(set(x) for x in shards))),20)
        self.assertEqual(sum(map(len,shards)),20)
        for layout,(n,local,d,dist,creation,extra) in m.LAYOUTS.items():
            pts=m.memberships(layout)
            self.assertEqual(len(pts),n+d)
            self.assertEqual(sum("fc7_target" in t for _,t in pts),n)
            self.assertEqual(sum("fc7_local" in t for _,t in pts),local)
            self.assertEqual(sum("fc7_second" in t for _,t in pts),m.second_count(layout) or 0)
            self.assertTrue(all("fc7_second" in t for _,t in pts if extra is not None and "fc7_local" in t))
            self.assertTrue(all((p[0]//16*16,p[2]//16*16) in m.CHUNKS for p,_ in pts))
            for shape,(radius,sort,limit) in m.SHAPES.items():
                selected=[]
                for p,t in pts:
                    if "fc7_target" not in t or extra is not None and "fc7_second" not in t:continue
                    x,y,z=p[0]-.5,p[1]-65,p[2]-.5
                    if shape in m.BOXES:
                        inside=m.inside_marker_box(p[:3],m.BOXES[shape])
                    else:inside=x*x+y*y+z*z<=radius*radius
                    if inside:selected.append(p)
                self.assertEqual(m.expected(layout,shape),len(selected) if limit is None else min(limit,len(selected)))
    def test_marker_aabb_strict_faces(self):
        from ci_typed_ir078c0b7b2a import boundary_points
        for shape,extents in m.BOXES.items():
            for name,point,expected in boundary_points(extents):
                self.assertEqual(m.inside_marker_box(point,extents),expected,(shape,name,point))
        self.assertTrue(m.inside_marker_box((.7,65.5,.75),(3,2,2)))
        self.assertFalse(m.inside_marker_box((.7,65,.5),(3,2,2)))
    def test_policy_bound_and_guards(self):
        self.assertEqual(m.index_bound("m6_large_other"),43)
        self.assertEqual(route("cap8",m.index_bound("m6_large_other"),12,False),"native")
        self.assertEqual(route("cap8",6,12,False),"indexed")
        self.assertEqual(route("extent_termination",24,40,False),"indexed")
        self.assertEqual(route("extent_termination",24,40,True),"native")
        self.assertEqual(route("cap8",None,12,False),"native")
    def test_cpu_weighted_regret(self):
        rows=[{"n":4,"extent":12,"early":False,"replicated_winner":"indexed","timing":[{"means":{"native":100,"indexed":25},"quality":True}]*2},
              {"n":12,"extent":12,"early":False,"replicated_winner":"native","timing":[{"means":{"native":10,"indexed":100},"quality":True}]*2}]
        r=evaluate(rows,"cap8");self.assertAlmostEqual(r["reduction_vs_native"],1-35/110)
        self.assertEqual(r["wrong"],0);self.assertEqual(r["max_oracle_regret"],0)
        r=evaluate(rows,"cap16");self.assertEqual(r["max_index_penalty_vs_native"],9)
    def test_calibration_and_batches(self):
        p=lambda ns:[{"cpu":{"server_thread_cpu_running_ns":ns},"calls":2}]*2
        self.assertEqual(m.calibrated_calls(p(10_000_000)),20)
        for shard in range(m.SHARDS):
            f=m.functions("timing",shard);d=m.functions("census",shard)
            for layout in m.shard_layouts(shard,0):
                for shape in m.shapes_for(layout):
                    key=layout+"_"+shape
                    self.assertEqual(len(f["fc7_inner_"+key]),m.INNER*4)
                    self.assertEqual(len(d["fc7_diag_"+key+"_indexed"]),m.DIAG_QUERIES*4)
if __name__=="__main__":unittest.main()
