"""IR050 expanded census and shared traversal screen contracts."""
import base64, hashlib, sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ci_typed_ir050_expanded import parse,template_match,marker_selector,screen

def enc(s):return base64.b64encode(s.encode()).decode()
def row(key,line,selector,adapter="direct",predicates=100):
    return f"IR050_SITE key={key} calls=1 returns=1 outputs=1 max=1 predicates={predicates} passes=1 input64={enc(line)} selector64={enc(selector)} adapter64={enc(adapter)}\n"

class ExpandedTests(unittest.TestCase):
    def test_template_correspondence_not_literal_equality(self):
        self.assertTrue(template_match("$tag @s add $(name)","tag @s add sample"))
        self.assertTrue(template_match("tag @s add $(name)","tag @s add sample"))
        self.assertFalse(template_match("tag @s add $(name)","tag @s remove sample"))
        self.assertFalse(template_match("$tag @s add $(name)","tag @s remove sample"))
        self.assertFalse(template_match("tag @s add sample","tag @s add other"))
    def test_parse_conservation_and_macro_provenance(self):
        selector="@e[type=minecraft:marker,tag=a]"
        line="tag "+selector+" add x"
        template="tag @e[type=minecraft:marker,tag=$(name)] add x"
        pack=SimpleNamespace(functions={"erb:a":[line],"erb_generated:b":[template]})
        digest=hashlib.sha256(line.encode()).hexdigest()
        raw=("IR050_BEGIN registered=2 objects=2 outside=0\n"+
             row("erb:a:0:4",line,selector)+
             row("macro|erb_generated:b:0:4|"+digest,line,selector)+
             "IR050_EXPANDED overflow=0 unknownObjects=1\n"+
             row("unattributed","","","",5)+
             "IR050_UNKNOWN_ORIGIN predicates=5 firstStack64="+enc("native.path")+"\nIR050_END invalid=0\n")
        r=parse(raw,pack)
        self.assertEqual(r["total_predicates"],205)
        self.assertEqual(r["attributed_predicates"],200)
        self.assertEqual(r["macro_predicates_without_template_index_match"],0)
        for bad in (raw.replace("overflow=0","overflow=1"),raw.replace("invalid=0","invalid=1"),
                    raw.replace("predicates=5 firstStack64","predicates=4 firstStack64")):
            with self.assertRaises(AssertionError):parse(bad,pack)
    def test_distinct_tag_pairs_keep_first_effect(self):
        a="@e[type=minecraft:marker,tag=a]"
        b="@e[type=minecraft:marker,tag=b]"
        self.assertEqual(marker_selector(a),"a")
        self.assertIsNone(marker_selector("@e[type=minecraft:marker,tag=a,sort=nearest,limit=1]"))
        lines=["tag "+a+" remove a","execute as "+b+" run function erb:child"]
        pack=SimpleNamespace(functions={"erb:a":lines})
        rows=[{"origin":"static","function":"erb:a","index":i,"selector":s,"predicates":100,"calls":1}
              for i,s in enumerate((a,b))]
        pair=screen(rows,pack)["pairs"][0]
        self.assertEqual(pair["barriers"],["entity-world-or-context-effect"])
        self.assertFalse(pair["reuse_proven"])
        self.assertEqual(pair["source_interval"],lines)

if __name__=="__main__":unittest.main()
