import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir078a_profile import category,distribution,window_events
from datetime import datetime,timezone
class Attribution(unittest.TestCase):
    def test_nearest(self):
        self.assertEqual(category([("java.util.ArrayList","add"),("net.minecraft.nbt.CompoundTag","copy"),("dev.functioncompiler.DataTerminal","run")]),"nbt-codec")
        self.assertEqual(category([("net.minecraft.Unknown","tick"),("dev.functioncompiler.DataTerminal","run")]),"other-minecraft")
        self.assertEqual(category([("dev.functioncompiler.TypedScoreIR$Generated$1","execute")]),"compiler-generated")
    def test_weight(self):
        def event(c,w,tid=7):
            return {"type":"jdk.ObjectAllocationSample","values":{"eventThread":{"javaName":"Server thread","osThreadId":tid},"weight":w,"stackTrace":{"frames":[{"method":{"type":{"name":c},"name":"run"}}]}}}
        r=distribution([event("net.minecraft.nbt.CompoundTag",100),event("dev.functioncompiler.DataTerminal",300),event("net.minecraft.nbt.CompoundTag",999,8)],7,"profile-allocation",min_samples=2)
        self.assertEqual(r["total_weight"],400)
        self.assertEqual(r["categories"]["nbt-codec"]["fraction"],.25)
        self.assertEqual(r["categories"]["compiler-runtime"]["fraction"],.75)
    def test_window(self):
        def ev(second,weight):
            return {"type":"jdk.ObjectAllocationSample","values":{"startTime":f"2026-01-01T00:00:{second:02d}Z","eventThread":{"osThreadId":7},"weight":weight}}
        start=datetime(2026,1,1,0,0,5,tzinfo=timezone.utc)
        end=datetime(2026,1,1,0,0,9,tzinfo=timezone.utc)
        selected,meta=window_events([ev(1,100000),ev(6,200000),ev(7,100),ev(10,999)],7,"profile-allocation",start,end)
        self.assertEqual([e["values"]["weight"] for e in selected],[100])
        self.assertEqual(meta["first_in_window_allocation_excluded"]["weight"],200000)
if __name__=="__main__":unittest.main()
