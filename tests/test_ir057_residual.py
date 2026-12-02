import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from check_ir057_residual import classify

class ResidualTest(unittest.TestCase):
    def test_selector_ancestor_precedes_world_and_queue(self):
        self.assertEqual(classify([("net.minecraft.server.level.ServerLevel","getEntities"),
                                   ("net.minecraft.commands.arguments.selector.EntitySelector","findEntities"),
                                   ("net.minecraft.commands.execution.tasks.BuildContexts","execute")]),
                         "selector-descendant")
    def test_world_work_inside_queue_stays_state(self):
        self.assertEqual(classify([("net.minecraft.world.level.Level","setBlock"),
                                   ("net.minecraft.commands.execution.tasks.BuildContexts","execute")]),
                         "nonselector-state-nearest")
    def test_queue_and_unknown_minecraft(self):
        self.assertEqual(classify([("java.util.ArrayList","add"),
                                   ("net.minecraft.commands.execution.tasks.BuildContexts","execute")]),
                         "nonselector-orchestration-nearest")
        self.assertEqual(classify([("net.minecraft.Unknown","work"),
                                   ("net.minecraft.commands.execution.tasks.BuildContexts","execute")]),
                         "nonselector-other")
if __name__=="__main__":unittest.main()
