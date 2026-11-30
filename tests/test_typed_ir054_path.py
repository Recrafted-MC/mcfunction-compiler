import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir054_path import parse

ORIGINAL={"witnesses":[{"guard":2,"selection":3}],"queries":[{"ordinal":3,"predicates":500}]}
LINE=("IR054_PATH guard=2 selection=3 instantiate=1 miss=0 returns=1 providers=1 accessors=1 "
      "matchedCallee=true provider=Provider#1 accessor=net.minecraft.server.commands.data.StorageDataAccessor#2 "
      "profiler=Profiler#3 permission=Permission#4 callback=Callback#5 callee=Callee#6 "
      "arguments=CompoundTag tags=IntTag guardCallbacks=modifier:Guard#7 selectionCallbacks=modifier:Select#8")

class PathTests(unittest.TestCase):
    def test_hit_is_not_authority(self):
        rows,summary=parse(LINE,ORIGINAL)
        self.assertTrue(rows[0]["structural_candidate"])
        self.assertEqual(summary["structural_candidate_predicates"],500)
        self.assertFalse(summary["effect_authority"])
        self.assertEqual(summary["certified_pairs"],0)
    def test_miss_and_mismatch_decline(self):
        for line in (LINE.replace("miss=0","miss=1"),LINE.replace("matchedCallee=true","matchedCallee=false"),
                     LINE.replace("accessors=1","accessors=0"),LINE.replace("profiler=Profiler#3","profiler=missing")):
            self.assertFalse(parse(line,ORIGINAL)[0][0]["structural_candidate"])
    def test_incomplete_or_duplicate_rejected(self):
        for line in ("",LINE+"\n"+LINE,LINE.replace("selection=3","selection=4"),LINE.replace("miss=0","miss=2")):
            with self.assertRaises(AssertionError):parse(line,ORIGINAL)

if __name__=="__main__":unittest.main()
