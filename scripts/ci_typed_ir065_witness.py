#!/usr/bin/env python3
"""Known source-count witness before publisher interpretation; real MC server."""
import json
from ci_typed_ir065_coverage import flags,parse,qualify,Boundary
from ci_typed_ir013 import stop
import ci_typed_ir017 as base

OUT=base.ROOT/"build/reports/COMPILER-IR-065-WITNESS"
ROOTS={
    "ir065_root":[
        "scoreboard players set #x fc_ir 0",
        "scoreboard players add #x fc_ir 1",
        "execute positioned 0 64 0 if score #x fc_ir matches 1.. if score #x fc_ir matches 0.. run scoreboard players add #x fc_ir 1",
        "function fc_ir:ir065_macro {delta:3}",
        "execute positioned 0 64 0 if score #x fc_ir matches 1.. run scoreboard players add #x fc_absent 1",
        "scoreboard players add #x fc_ir 1"],
    "ir065_macro":["$scoreboard players add #x fc_ir $(delta)",
                   "scoreboard players add #x fc_ir 2"]
}
def main():
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT;base.FUNCTIONS=ROOTS
    result={"status":"started","arms":[]}
    try:
        for arm in ("native","validated","consolidated"):
            base.options=lambda _:flags(arm,"fc_ir")
            p,c,l=base.start("native")
            try:
                b=Boundary(c,arm)
                assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
                c.command("function fc_ir:ir065_root")
                assert "overflow=0" in b.command("functioncompiler exec-census-stop")
                assert base.nullable_score(c,"#x","fc_ir")==8
            finally:stop(p,c,l)
            path=OUT/(arm+".server.log")
            if arm!="native":(OUT/"native.server.log").replace(path)
            elif arm=="native":path=OUT/"reference-native.server.log";(OUT/"native.server.log").replace(path)
            r={"arm":arm,"census":parse(path.read_text(errors="replace"),"fc_ir")}
            qualify(r,arm)
            d=r["census"]["summary"]["dynamic"]
            assert d["visits"]==8 and d["native_ambiguous"]==0,(arm,d)
            if arm=="native":assert d["native"]==8,d
            if arm=="consolidated":
                assert d["region"]==4 and d["boundary"]==2 and d["native"]==2,d
                assert r["runtime_deltas"]["ir062_proof_pass"]>=1,r
                assert r["runtime_deltas"]["ir063_direct"]==1 and r["runtime_deltas"]["ir063_fallbacks"]==1,r
            result["arms"].append(r)
            print("IR065_WITNESS "+json.dumps({"arm":arm,"dynamic":d}),flush=True)
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
