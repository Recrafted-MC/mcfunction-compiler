#!/usr/bin/env python3
"""Compare prior consolidated vs IR067 on original pinned publisher workloads."""
import json
import os
import sys
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn

ROOT=coverage.base.ROOT/"build/reports/COMPILER-IR-067-PUBLISHER"
def main(name):
    assert name in ("blastback","veinminer","spawn-animations")
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pack=coverage.source(name)
    ns={"blastback":"erb","veinminer":"vm","spawn-animations":"spawnanimations"}[name]
    report={"pack":name,"status":"started","arms":[],"performance_claim":False}
    dest=ROOT/name
    dest.mkdir(parents=True,exist_ok=True)
    try:
        for arm in ("control","transfer"):
            os.environ["FC_TYPED_IR_RETURN_TRANSFER"]=str(arm=="transfer").lower()
            out=dest/arm;out.mkdir(parents=True,exist_ok=True)
            coverage.OUT=out
            if name=="spawn-animations":
                spawn.OUT=out
                result=spawn.run(pack,"consolidated")
                assert result["passed"],result
                row={"arm":arm,"actor_oracle":result}
            else:
                result={"blastback":coverage.blastback,"veinminer":coverage.veinminer}[name](pack,"consolidated",ns)
                coverage.qualify(result,"consolidated")
                census=result["census"];summary=census["summary"]
                assert summary["exact_entry_denominator"] and summary["plain_source_sites"]==summary["joined_plain_source_sites"]
                m=result["runtime_deltas"]
                assert (m.get("ir067_entered",0)>0)==(arm=="transfer"),m
                if arm=="transfer":
                    assert m.get("ir067_run",0)>0 and m.get("ir067_value",0)>0,m
                row={"arm":arm,"event":result["event"],"census":census,"runtime_deltas":m}
                print("IR067_PUBLISHER "+json.dumps({"pack":name,"arm":arm,"dynamic":summary["dynamic"],
                    "coverage":summary["lowered_entry_share_bounds"],"transfer":{k:v for k,v in m.items() if k.startswith("ir067_")}}),flush=True)
            report["arms"].append(row)
            (dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
        if name=="spawn-animations":
            assert report["arms"][0]["actor_oracle"]["actors"]==report["arms"][1]["actor_oracle"]["actors"],"actor record mismatch"
            print("IR067_ACTOR_EQUAL "+json.dumps({"actors":24,"ticks":240}),flush=True)
        report["status"]="accepted"
    except BaseException as e:
        report.update(status="invalid",error=repr(e));raise
    finally:(dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main(sys.argv[1])
