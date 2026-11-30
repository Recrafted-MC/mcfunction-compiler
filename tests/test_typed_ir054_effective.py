import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ci_typed_ir054_effective import REQUIRED, calls, select_server

class EffectiveTests(unittest.TestCase):
    def test_invocation_inventory(self):
        text = """  public void execute();
    descriptor: ()V
    Code:
       0: aload_0
       1: invokevirtual #8 // Method run:()V
       4: invokeinterface #9,  1 // InterfaceMethod x/Callback.run:()V
       9: invokedynamic #10,  0 // InvokeDynamic #0:run:()Ljava/lang/Runnable;
      14: return
"""
        rows = calls(text)
        self.assertEqual([r["opcode"] for r in rows], ["invokevirtual", "invokeinterface", "invokedynamic"])
        self.assertEqual(rows[1]["target"], "InterfaceMethod x/Callback.run:()V")
        self.assertEqual(rows[1]["method"], "public void execute();")

    def test_unique_server_even_with_separate_loaders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def make(pid, names):
                folder = root / pid
                folder.mkdir()
                (folder / "agent-ready").touch()
                for i, name in enumerate(names):
                    path = folder / ("loader-" + str(i % 2)) / (name + ".class")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
            make("123", REQUIRED[:2])
            make("456", REQUIRED)
            pid, defs = select_server(root)
            self.assertEqual(pid.name, "456")
            self.assertEqual(set(defs), set(REQUIRED))
            make("789", REQUIRED)
            with self.assertRaises(AssertionError):
                select_server(root)

if __name__ == "__main__":
    unittest.main()
