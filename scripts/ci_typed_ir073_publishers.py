#!/usr/bin/env python3
"""IR073 paired publisher coverage with IR067..072 enabled in both arms."""
import json
import os
import sys
from collections import Counter
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn

ROOT=coverage.base.ROOT/"build/reports/COMPILER-IR-073-PUBLISHER"
def main(name):
    assert name in ("blastback","veinminer","spawn-animations")
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pack=coverage.source(name)
    ns={"blastback":"erb","veinminer":"vm","spawn-animations":"spawnanimations"}[name]
    report={"pack":name,"status":"started","arms":[],"performance_claim":False}
    dest=ROOT/name;dest.mkdir(parents=True,exist_ok=True)
    try:
        for arm in ("control","data"):
            os.environ["FC_TYPED_IR_RETURN_TRANSFER"]="true"
            os.environ["FC_TYPED_IR_STANDALONE_TERMINALS"]="true"
            os.environ["FC_TYPED_IR_GENERAL_DISPATCH"]="true"
            os.environ["FC_TYPED_IR_CONTEXT_TRANSFER"]="true"
            os.environ["FC_TYPED_IR_TAG_MUTATIONS"]="true"
            os.environ["FC_TYPED_IR_GENERAL_SCORE"]="true"
            os.environ["FC_TYPED_IR_DATA_TERMINALS"]=str(arm=="data").lower()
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
            data={k.removeprefix("ir073_"):v for k,v in m.items() if k.startswith("ir073_")}
            if arm=="control":
                assert data and not any(data.values()),data
            else:
                assert data["entered"]>0 and data["leaf"]>0 and data["writes"]>0,data
                assert data["set"]>0 and data["from"]>0,data
                assert data["leaf"]==sum(data[k] for k in ("set","insert","remove","merge","get")),data
                assert data["leaf"]==data["success"]+data["errors"] and data["queued"]>=data["leaf"],data
                assert data["writes"]+data["queries"]==data["success"] and data["changes"]>=data["writes"],data
                assert data["targets"]<=data["leaf"] and data["sources"]==data["from"] and data["no_change"]<=data["errors"],data
                assert summary["remaining_native_by_terminal"].get("data",0)==0,summary
            assert m["ir070_summon_sources"]+m["ir070_summon_errors"]<=m["ir070_summon_attempts"],m
            assert m["ir069_invoked"]==sum(m["ir069_"+k] for k in ("none","inline","storage","entity","block")),m
            assert m["ir069_path"]+m["ir069_whole"]==sum(m["ir069_"+k] for k in ("storage","entity","block")),m
            assert m["ir068_leaf"]==m["ir068_direct"]+m["ir068_leaf_fallbacks"],m
            residual=Counter()
            for site in census["sites"]:
                residual[site["outcome"]]+=site["native"]
            row={"arm":arm,"event":result["event"],"census":census,"runtime_deltas":m,"remaining_by_outcome":dict(residual)}
            report["arms"].append(row)
            print("IR073_PUBLISHER "+json.dumps({"pack":name,"arm":arm,"dynamic":summary["dynamic"],
                "coverage":summary["lowered_entry_share_bounds"],"data":data,"context":{k:v for k,v in m.items() if k.startswith("ir070_")}, "dispatch":{k:v for k,v in m.items() if k.startswith("ir069_")}, "predicate_evaluated":m.get("ir062_evaluated",0),
                "residual":dict(residual),"remaining_native_by_terminal":summary["remaining_native_by_terminal"]}),flush=True)
            (dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
        if name=="spawn-animations":
            a,b=(r["event"]["actors"] for r in report["arms"])
            stable=("id","present","present_ticks","duplicates","active","active_ticks","passed")
            assert [{k:v[k] for k in stable} for v in a]==[{k:v[k] for k in stable} for v in b]
            report["actor_exact_records_equal"]=a==b
            report["actor_exact_record_count"]=sum(x==y for x,y in zip(a,b))
            print("IR073_ACTORS "+json.dumps({"actors":24,"ticks":240,"exact_records_equal":a==b,"exact_record_count":report["actor_exact_record_count"]}),flush=True)
        report["status"]="accepted"
    except BaseException as e:
        report.update(status="invalid",error=repr(e));raise
    finally:(dest/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main(sys.argv[1])
