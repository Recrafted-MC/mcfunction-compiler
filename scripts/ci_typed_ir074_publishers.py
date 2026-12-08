#!/usr/bin/env python3
"""IR074 paired publisher coverage with IR067..073 enabled in both arms."""
import json
import os
import sys
from collections import Counter
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn

ROOT=coverage.base.ROOT/"build/reports/COMPILER-IR-074-PUBLISHER"
def main(name):
    assert name in ("blastback","veinminer","spawn-animations")
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pack=coverage.source(name)
    ns={"blastback":"erb","veinminer":"vm","spawn-animations":"spawnanimations"}[name]
    report={"pack":name,"status":"started","arms":[],"performance_claim":False}
    dest=ROOT/name;dest.mkdir(parents=True,exist_ok=True)
    try:
        for arm in ("control","schedule"):
            os.environ["FC_TYPED_IR_RETURN_TRANSFER"]="true"
            os.environ["FC_TYPED_IR_STANDALONE_TERMINALS"]="true"
            os.environ["FC_TYPED_IR_GENERAL_DISPATCH"]="true"
            os.environ["FC_TYPED_IR_CONTEXT_TRANSFER"]="true"
            os.environ["FC_TYPED_IR_TAG_MUTATIONS"]="true"
            os.environ["FC_TYPED_IR_GENERAL_SCORE"]="true"
            os.environ["FC_TYPED_IR_DATA_TERMINALS"]="true"
            os.environ["FC_TYPED_IR_SCHEDULE_TERMINALS"]=str(arm=="schedule").lower()
            out=dest/arm;out.mkdir(parents=True,exist_ok=True)
            coverage.OUT=out
            if name=="spawn-animations":
                spawn.OUT=out
                event=spawn.run(pack,"consolidated",diagnostics=True,census=True)
                assert event["passed"] and event["ticks"]==240 and len(event["actors"])==24 and event["connected_players"]==4,event
                for actor in event["actors"]:
                    assert actor["active_ticks"]==60 and actor["last"]-actor["first"]+1==60
                    assert actor["completion"]==actor["last"]+1 and 3<=actor["first"]<=5,actor
                result={"event":event,"census":coverage.parse((out/"spawn-consolidated.server.log").read_text(errors="replace"),ns,pack)}
            else:
                result={"blastback":coverage.blastback,"veinminer":coverage.veinminer}[name](pack,"consolidated",ns)
            coverage.qualify(result,"consolidated")
            census=result["census"];summary=census["summary"];m=result["runtime_deltas"]
            assert summary["exact_entry_denominator"] and summary["plain_source_sites"]==summary["joined_plain_source_sites"]
            schedule={k.removeprefix("ir074_"):v for k,v in m.items() if k.startswith("ir074_")}
            if arm=="control":
                assert schedule and not any(schedule.values()),schedule
            elif name=="veinminer":
                assert schedule["entered"]==schedule["leaf"]==schedule["submitted"]==0,schedule
            else:
                assert schedule["entered"]>0 and schedule["leaf"]>0 and schedule["submitted"]>0,schedule
                assert schedule["leaf"]==schedule["replace"]+schedule["append"]+schedule["clear"],schedule
                assert schedule["leaf"]==schedule["success"]+schedule["errors"] and schedule["queued"]>=schedule["leaf"],schedule
                assert schedule["lookups"]==schedule["replace"]+schedule["append"],schedule
                assert schedule["submitted"]==schedule["ids"]+schedule["tags"] and schedule["submitted"]<=schedule["success"],schedule
                assert schedule["zero"]+schedule["macro"]+schedule["missing_clear"]<=schedule["errors"],schedule
                assert summary["remaining_native_by_terminal"].get("schedule",0)==0,summary
            assert m["ir070_summon_sources"]+m["ir070_summon_errors"]<=m["ir070_summon_attempts"],m
            assert m["ir069_invoked"]==sum(m["ir069_"+k] for k in ("none","inline","storage","entity","block")),m
            assert m["ir069_path"]+m["ir069_whole"]==sum(m["ir069_"+k] for k in ("storage","entity","block")),m
            assert m["ir068_leaf"]==m["ir068_direct"]+m["ir068_leaf_fallbacks"],m
            residual=Counter()
            for site in census["sites"]:
                residual[site["outcome"]]+=site["native"]
            row={"arm":arm,"event":result["event"],"census":census,"runtime_deltas":m,"remaining_by_outcome":dict(residual)}
            report["arms"].append(row)
            print("IR074_PUBLISHER "+json.dumps({"pack":name,"arm":arm,"dynamic":summary["dynamic"],
                "coverage":summary["lowered_entry_share_bounds"],"schedule":schedule,"context":{k:v for k,v in m.items() if k.startswith("ir070_")}, "dispatch":{k:v for k,v in m.items() if k.startswith("ir069_")}, "predicate_evaluated":m.get("ir062_evaluated",0),
                "residual":dict(residual),"remaining_native_by_terminal":summary["remaining_native_by_terminal"]}),flush=True)
            (dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
        if name=="spawn-animations":
            a,b=(r["event"]["actors"] for r in report["arms"])
            stable=("id","present","present_ticks","duplicates","active","active_ticks","passed")
            assert [{k:v[k] for k in stable} for v in a]==[{k:v[k] for k in stable} for v in b]
            report["actor_exact_records_equal"]=a==b
            report["actor_exact_record_count"]=sum(x==y for x,y in zip(a,b))
            print("IR074_ACTORS "+json.dumps({"actors":24,"ticks":240,"exact_records_equal":a==b,"exact_record_count":report["actor_exact_record_count"]}),flush=True)
        report["status"]="accepted"
    except BaseException as e:
        report.update(status="invalid",error=repr(e));raise
    finally:(dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main(sys.argv[1])
