"""IR049 attribution contracts: no Minecraft installation required."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir049_attribution import nearest,distribution,options

QUEUE=("net.minecraft.commands.execution.ExecutionContext","runCommandQueue")
SCORE=("net.minecraft.world.scores.Scoreboard","getObjective")
NBT=("net.minecraft.nbt.CompoundTag","put")
COMPILER=("dev.functioncompiler.TypedScoreIRRuntime","begin")
UNKNOWN=("net.minecraft.util.Unknown","work")
RUNTIME=("java.util.HashMap","get")
def sample(*frames,tid=42,failed=False):
    return {"type":"jdk.CPUTimeSample","values":{
        "eventThread":{"javaName":"Server thread","osThreadId":tid},
        "failed":failed,"stackTrace":{"frames":[{"method":{"type":{"name":c.replace(".","/")},"name":m}} for c,m in frames]}}}

class AttributionTests(unittest.TestCase):
    def test_nearest_not_enclosing_scheduler(self):
        self.assertEqual(nearest([RUNTIME,SCORE,COMPILER,QUEUE]),"score-state")
        self.assertEqual(nearest([NBT,QUEUE]),"nbt-and-codec")
        self.assertEqual(nearest([UNKNOWN,QUEUE]),"other-minecraft")
        self.assertEqual(nearest([COMPILER,QUEUE]),"compiler")
    def test_partition_and_ancestor_overlap(self):
        r=distribution([sample(SCORE,COMPILER,QUEUE)]*100+[sample(NBT,QUEUE)]*60+[sample(QUEUE,tid=43)]*100,42)
        self.assertEqual(r["quality"]["valid_server_cpu_samples"],160)
        self.assertEqual(sum(v["samples"] for v in r["nearest_frame_categories"].values()),160)
        self.assertEqual(r["overlapping_ancestor_presence"]["function-queue"]["samples"],160)
        self.assertEqual(r["overlapping_ancestor_presence"]["compiler"]["samples"],100)
    def test_wrong_tid_or_wall_clock_rejected(self):
        with self.assertRaises(ValueError):distribution([sample(QUEUE,tid=43)]*200,42)
        with self.assertRaises(ValueError):distribution([{"type":"jdk.ExecutionSample","values":{}}]*200,42)
    def test_no_ir048_and_unrestricted_namespace(self):
        for arm in ("native","validated"):
            f=options(arm)
            self.assertEqual(f["FC_TYPED_IR_CONTEXT_DISPATCH"],"false")
            self.assertEqual(f["FC_TYPED_IR_FUNCTION_FILTER"],"")
            self.assertEqual(f["FC_TYPED_IR_DIAGNOSTICS"],"false")
        self.assertEqual(options("validated")["FC_TYPED_IR_NAMESPACE"],"erb")

if __name__=="__main__":unittest.main()
