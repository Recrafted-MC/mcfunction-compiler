#!/usr/bin/env python3
"""Return-run uses the actual reentrant scoreboard listener (fixture JAR only)."""
import json
import os
import ci_typed_ir063_reentrant as prior
import ci_typed_ir067_return as ret
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-067-REENTRANT"
ROOTS={
    "ir067_reentrant_score":["return run scoreboard players set #ir013_trigger fc_ir 1","scoreboard players add #seen fc_ir 100"],
    "ir067_reentrant_nested":["execute if score #gate fc_ir matches 1 run return run function fc_ir:ir067_reentrant_score","scoreboard players add #seen fc_ir 100"],
    "ir067_reentrant_child":["execute store result score #result fc_ir run function fc_ir:ir067_reentrant_nested","scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
    "ir067_reentrant_drop":["return run scoreboard players set #ir014_drop fc_ir 1","scoreboard players add #seen fc_ir 100"],
    "ir067_reentrant_cascade":["return run scoreboard players set #ir014_chain fc_ir 1","scoreboard players add #seen fc_ir 100"],
}
def main():
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT;base.FUNCTIONS=ROOTS|prior.CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    assert os.environ.get("ORG_GRADLE_PROJECT_fcIntegrationFixtures")=="true"
    report={"status":"started","arms":[]}
    try:
        for arm in ("native","control","interpreter","bytecode"):
            base.options=lambda _:ret.options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
            p,c,l=base.start("native")
            row={"arm":arm,"cases":{}}
            try:
                assert "fixture_build=true" in c.command("functioncompiler status")
                prior.prior.establish(c)
                for name in ROOTS:
                    for q in (1,2,3,4,5,6,8,12,16,32,65536):
                        prior.reset(c)
                        before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                        c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                        c.command("function fc_ir:"+name)
                        c.command("gamerule minecraft:max_command_sequence_length 65536")
                        state=prior.snapshot(c)
                        state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                        row["cases"][f"{name}/{q}"]=state
                        if q==65536:
                            assert state["injections"]>0,(name,state)
                if arm!="native":
                    row["metrics"]=ret.metrics(c)
                    if arm in ("interpreter","bytecode"):assert row["metrics"]["run"]>0,row
                    else:assert not any(row["metrics"].values()),row
            finally:
                base.stop(p,c,l)
                (OUT/"native.server.log").replace(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
                (OUT/(arm+".json")).write_text(json.dumps(row,indent=2)+"\n")
            report["arms"].append(row)
            ref=report["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:5])
            print("IR067_REENTRANT "+json.dumps({"arm":arm,"cases":len(ref),"metrics":row.get("metrics")}),flush=True)
        report["status"]="accepted"
    except BaseException as e:
        report.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
