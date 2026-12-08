#!/usr/bin/env python3
"""IR075 timing/exposure diagnostic after a flag-off control started at tick 6."""
import json
import os
from statistics import median
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn

OUT=coverage.base.ROOT/"build/reports/COMPILER-IR-075-SPAWN-REPEAT"
ARMS=(("native-a","native",False),("control-a","consolidated",False),
      ("effect-a","consolidated",True),("effect-b","consolidated",True),
      ("control-b","consolidated",False),("native-b","native",False))
FIELDS=("id","present","present_ticks","duplicates","active","active_ticks","passed")
# Established 3..5 historical control envelope plus independently observed
# tick 6 in the *flag-off* failed first run, not an enabled-arm observation.
PRIOR_CONTROL_RANGE=(3,6)
def main():
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    OUT.mkdir(parents=True,exist_ok=True)
    pack=coverage.source("spawn-animations")
    report={"status":"started","arms":[],"performance_claim":False,
            "prior_timing_diagnostic":48014197746,
            "prior_control_range":PRIOR_CONTROL_RANGE}
    try:
        for label,arm,enabled in ARMS:
            for flag in ("RETURN_TRANSFER","STANDALONE_TERMINALS","GENERAL_DISPATCH","CONTEXT_TRANSFER","TAG_MUTATIONS","GENERAL_SCORE","DATA_TERMINALS","SCHEDULE_TERMINALS"):
                os.environ["FC_TYPED_IR_"+flag]=str(arm!="native").lower()
            os.environ["FC_TYPED_IR_EFFECT_TERMINALS"]=str(enabled).lower()
            out=OUT/label;out.mkdir(parents=True,exist_ok=True);spawn.OUT=out
            event=spawn.run(pack,arm,diagnostics=True,census=True)
            # Persist observations before timing/lifecycle assertions.
            row={"label":label,"arm":arm,"effect_enabled":enabled,"event":event}
            report["arms"].append(row)
            (OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
            census=coverage.parse((out/("spawn-"+arm+".server.log")).read_text(errors="replace"),"spawnanimations",pack)
            result={"event":event,"census":census}
            coverage.qualify(result,arm)
            s=census["summary"];m=census["runtime_deltas"]
            assert s["exact_entry_denominator"] and s["joined_plain_source_sites"]==s["plain_source_sites"],s
            effect={k.removeprefix("ir075_"):v for k,v in m.items() if k.startswith("ir075_")}
            row.update(census=census,effect_deltas=effect)
            print("IR075_SPAWN_REPEAT "+json.dumps({"label":label,"first_ticks":[a["first"] for a in event["actors"]],
                    "dynamic":s["dynamic"],"coverage":s["lowered_entry_share_bounds"],"effect":effect,"residual":s["remaining_native_by_terminal"]}),flush=True)
            (OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
            assert event["passed"] and event["connected_players"]==4 and event["ticks"]==240 and len(event["actors"])==24,event
            for a in event["actors"]:
                assert a["active_ticks"]==60 and a["last"]-a["first"]+1==60 and a["completion"]==a["last"]+1,a
            if enabled:
                assert effect["entered"]>0 and effect["leaf"]>0 and effect["changed"]>0,effect
                assert effect["give"]>0 and effect["clear"]>0 and effect["elided"]>0,effect
                assert effect["leaf"]==effect["give"]+effect["clear"]+effect["clear_all"],effect
                assert effect["leaf"]==effect["success"]+effect["errors"] and effect["queued"]>=effect["leaf"],effect
                assert effect["resolved"]==effect["single"]+effect["multi"]==effect["elided"]+effect["trackers"],effect
                assert effect["targets"]==effect["living"]+effect["nonliving"] and effect["changed"]<=effect["living"],effect
                assert effect["instances"]<=effect["living"] and effect["success"]<=effect["changed"],effect
                assert s["remaining_native_by_terminal"].get("effect",0)==0,s
            else:assert not any(effect.values()),effect
        rows=report["arms"]
        controls=[r for r in rows if not r["effect_enabled"]]
        active=[r for r in rows if r["effect_enabled"]]
        base=rows[0]["event"]["actors"]
        stable=lambda row:[{k:a[k] for k in FIELDS} for a in row["event"]["actors"]]
        assert all(stable(row)==stable(rows[0]) for row in rows), "stable lifecycle divergence"
        def ticks(row):return [a["first"] for a in row["event"]["actors"]]
        actual_range=[min(t for r in controls for t in ticks(r)),max(t for r in controls for t in ticks(r))]
        control_medians=[median(ticks(r)) for r in controls]
        active_medians=[median(ticks(r)) for r in active]
        report.update(fresh_control_range=actual_range,control_medians=control_medians,active_medians=active_medians,
                      original_3_5_pass={r["label"]:all(3<=t<=5 for t in ticks(r)) for r in rows},
                      exact_all_records_equal=all(r["event"]["actors"]==base for r in rows),
                      paired_exact_records=[sum(a==b for a,b in zip(controls[i+1]["event"]["actors"],active[i]["event"]["actors"])) for i in range(2)])
        # A bounded, predeclared envelope based ONLY on prior control
        # observations, plus median check to reject systematic new delay.
        assert all(PRIOR_CONTROL_RANGE[0]<=t<=PRIOR_CONTROL_RANGE[1] for r in rows for t in ticks(r)),report["original_3_5_pass"]
        assert all(min(control_medians)-1<=m<=max(control_medians)+1 for m in active_medians),(control_medians,active_medians)
        report["status"]="accepted_exposed_actor_lifecycle"
        print("IR075_SPAWN_DISPOSITION "+json.dumps({k:v for k,v in report.items() if k!="arms"}),flush=True)
    except BaseException as exc:
        report.update(status="invalid",error=repr(exc));raise
    finally:(OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
