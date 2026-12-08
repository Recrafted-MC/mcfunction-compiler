#!/usr/bin/env python3
"""Diagnose exact actor-tick mismatch; separate path exposure and repeatability."""
import json
import os
import re
import ci_typed_ir066_spawn_oracle as spawn
from ci_typed_ir065_coverage import source

OUT=spawn.sa.ROOT/"build/reports/COMPILER-IR-067-SPAWN-REPEAT"
FIELDS=("id","present","present_ticks","duplicates","active","active_ticks","passed")
ARMS=(("native-a","native",False),("control-a","consolidated",False),
      ("transfer-a","consolidated",True),("transfer-b","consolidated",True),
      ("control-b","consolidated",False),("native-b","native",False))

def counts(raw):
    return {k:int(v) for k,v in re.findall(r"\b(ir067_\w+)=(\d+)",raw or "")}
def main():
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    OUT.mkdir(parents=True,exist_ok=True)
    pack=source("spawn-animations")
    report={"status":"started","arms":[],"performance_claim":False}
    try:
        for label,arm,enabled in ARMS:
            os.environ["FC_TYPED_IR_RETURN_TRANSFER"]=str(enabled).lower()
            spawn.OUT=OUT/label;spawn.OUT.mkdir(parents=True,exist_ok=True)
            r=spawn.run(pack,arm,diagnostics=True)
            before,after=counts(r["diagnostics_before"]),counts(r["diagnostics_after"])
            if arm!="native":
                assert "ir067_entered" in before and "ir067_entered" in after
            r.update(label=label,return_enabled=enabled,return_counts_before=before,return_counts_after=after,
                return_deltas={k:after[k]-v for k,v in before.items() if k in after})
            report["arms"].append(r)
            print("IR067_SPAWN_REPEAT "+json.dumps({"label":label,"passed":r["passed"],"first_ticks":[a["first"] for a in r["actors"]],"before":before,"after":after}),flush=True)
            (OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
            assert r["passed"] and r["connected_players"]==4 and r["ticks"]==240 and len(r["actors"])==24,r
            for a in r["actors"]:
                assert a["active_ticks"]==60 and a["last"]-a["first"]+1==a["active_ticks"] and a["completion"]==a["last"]+1,a
        # The original exact-record check remains reported separately, never erased.
        arms=report["arms"];base=arms[0]["actors"]
        controls=[r for r in arms if not r["return_enabled"]]
        transfers=[r for r in arms if r["return_enabled"]]
        for r in arms:
            assert [{k:a[k] for k in FIELDS} for a in r["actors"]]==[{k:a[k] for k in FIELDS} for a in base],r["label"]
        control_range=[min(a["first"] for r in controls for a in r["actors"]),max(a["first"] for r in controls for a in r["actors"])]
        assert all(control_range[0]<=a["first"]<=control_range[1] for r in transfers for a in r["actors"]),control_range
        # Exposure is required to claim a feature-specific differential. The
        # only added feature is an opt-in admission in lower(); zero admissions
        # and entries establish that these publisher runs exercise no new plan.
        for r in transfers:
            for k in ("ir067_lowered","ir067_entered","ir067_run","ir067_value","ir067_fail"):
                assert r["return_counts_after"][k]==0,(r["label"],k,r["return_counts_after"])
        report.update(status="accepted_unexposed_actor_lifecycle",control_first_tick_range=control_range,
                      exact_all_records_equal=all(r["actors"]==base for r in arms),
                      control_exact_records_equal=all(r["actors"]==controls[0]["actors"] for r in controls),
                      scope="same lifecycle fields and native-control timing envelope; no admitted or executed IR067 transfer in this scenario")
        print("IR067_SPAWN_DISPOSITION "+json.dumps({k:v for k,v in report.items() if k!="arms"}),flush=True)
    except BaseException as e:
        report.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
