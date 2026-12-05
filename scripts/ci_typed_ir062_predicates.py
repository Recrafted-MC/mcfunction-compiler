#!/usr/bin/env python3
"""IR062: stage-level typed predicate activation, proofs, reuse and barriers.
Four production JVMs; compare exact native state and per-invocation witnesses.
"""
import json
import os
import ci_typed_ir061_compositional as prior
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-062-PREDICATES"
P="execute positioned 0 64 0 "
T=" run scoreboard players add #calls fc_ir 1"
SEL=prior.SEL
ROOTS={
    "ir062_scalar":[P+"if score #gate fc_ir matches 1..10 if score #gate fc_ir matches 0..20 if score #gate fc_ir matches 1..5"+T],
    "ir062_fail":[P+"if score #gate fc_ir matches 1..10 unless score #gate fc_ir matches 0..20"+T],
    "ir062_absent":[P+"unless score #absent fc_ir matches 0..10 unless score #absent fc_ir matches 1..2"+T],
    "ir062_compare":[P+f"as {SEL} if score @s fc_ir > #zero fc_ir if score @s fc_ir >= #zero fc_ir"+T],
    "ir062_filter":[P+f"as {SEL} if score @s fc_ir matches 2.. if score @s fc_ir matches 1..10"+T],
    "ir062_filter_proven":[P+f"as {SEL} if score @s fc_ir matches 2.. if score @s fc_ir matches 1.."+T],
    "ir062_context_barrier":[P+"if score #gate fc_ir matches 1..10 positioned ~ ~ ~ if score #gate fc_ir matches 0..20"+T],
    "ir062_entity_barrier":[P+f"if score #gate fc_ir matches 1..10 if entity {SEL} if score #gate fc_ir matches 0..20"+T],
    "ir062_source_barrier":[P+"as @e[tag=fc061_1,limit=1] if score @s fc_ir matches 1 as @e[tag=fc061_3,limit=1] if score @s fc_ir matches 1"+T],
    "ir062_store_barrier":[P+"if score #gate fc_ir matches 1..10 store result score #result fc_ir if score #gate fc_ir matches 0..20"+T],
    "ir062_missing":[P+"if score #gate fc_ir matches 1..10 unless score #bad fc_absent matches 0..20 if score #gate fc_ir matches 0..20"+T],
    "ir062_missing_self":[P+"unless score @s fc_ir matches 1.. if score #gate fc_ir matches 1.."+T],
    "ir062_split":[P+" ".join(["if score #gate fc_ir matches 1.."]*9)+T],
    "ir062_macro":["$"+P+"if score #gate fc_ir matches $(range) if score #gate fc_ir matches 0..20"+T],
    "ir062_between":[P+"if score #gate fc_ir matches 1..10 if score #gate fc_ir matches 0..20"+T,
                      "scoreboard players set #gate fc_ir -1",
                      P+"if score #gate fc_ir matches 1..10 if score #gate fc_ir matches 0..20"+T],
}
STAGES={"scalar":3,"fail":2,"absent":2,"compare":2,"filter":2,"filter_proven":2,"context_barrier":2,
        "entity_barrier":2,"source_barrier":2,"store_barrier":2,"missing":3,
        "missing_self":2,"split":9,"macro":2,"between":2}
KEYS=("evaluated","fallbacks","reads","reused","proof_pass","proof_fail","barriers","invalidations","multi")
# Exact high-quota per-invocation witness, independent of cumulative totals.
WITNESSES={
    "scalar":{"evaluated":3,"reads":1,"reused":1,"proof_pass":1,"proof_fail":0,"fallbacks":0},
    "fail":{"evaluated":2,"reads":1,"proof_fail":1,"fallbacks":0},
    "absent":{"evaluated":2,"reads":1,"proof_pass":1,"fallbacks":0},
    "compare":{"evaluated":6,"reads":6,"proof_pass":3,"multi":6,"fallbacks":0},
    # 2.. does not imply 1..10; retain this negative proof control.
    "filter":{"evaluated":5,"reads":5,"proof_pass":0,"multi":5,"fallbacks":0},
    "filter_proven":{"evaluated":5,"reads":3,"proof_pass":2,"multi":5,"fallbacks":0},
    "context_barrier":{"evaluated":2,"reads":2,"proof_pass":0,"reused":0,"barriers":1},
    "entity_barrier":{"evaluated":2,"reads":2,"proof_pass":0,"reused":0,"barriers":1},
    "source_barrier":{"evaluated":2,"reads":2,"proof_pass":0,"reused":0,"barriers":1},
    "store_barrier":{"evaluated":1,"fallbacks":1,"reads":1,"proof_pass":0,"barriers":1,"invalidations":1},
    "missing":{"evaluated":1,"fallbacks":1,"invalidations":1,"proof_pass":0},
    "missing_self":{"evaluated":0,"fallbacks":1,"invalidations":1,"proof_pass":0},
    "split":{"evaluated":9,"reads":2,"proof_pass":7},
    "macro":{"evaluated":2,"reads":1,"proof_pass":1},
    "between":{"evaluated":3,"reads":2,"proof_pass":1},
}
QUOTAS=(1,2,3,4,5,6,8,12,16,65536)
SCENARIOS=((0,1),(1,1),(3,1),(3,7),(3,-1))
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    baseline="native" if arm=="native" else "interpreter" if arm=="interpreter" else "bytecode"
    return prior.options(baseline)|{"FC_TYPED_IR_STAGE_PREDICATES":str(active(arm)).lower()}
def reset(c,n,gate):
    prior.reset(c,n,gate)
    c.command("scoreboard players reset #absent fc_ir")
    c.command("scoreboard players set #zero fc_ir 0")
def invoke(c,name):
    c.command("function fc_ir:"+name+(' {range:"1..10"}' if name=="ir062_macro" else ""))
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir062_"+k) for k in KEYS}
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"layouts":{},"witnesses":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        # Verify actual admission and execution before the quota matrix.
        for name in ROOTS:
            short=name.removeprefix("ir062_")
            reset(c,3,1)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=prior.snapshot(c)
            if arm!="native":
                after=metrics(c)
                delta={k:after[k]-before[k] for k in KEYS}
                layout=c.command("functioncompiler coverage fc_ir:"+name+" 0")
                r["layouts"][name]=layout;r["witnesses"][name]=delta
                assert "outcome=COMPOSITIONAL_PLAN" in layout,layout
                assert stat(layout,"typed_predicate_stages")== (STAGES[short] if active(arm) else 0),layout
                if active(arm):
                    expected=WITNESSES[short]
                    assert all(delta[k]==v for k,v in expected.items()),(name,expected,delta)
                else:assert not any(delta.values()),(name,delta)
            r["cases"][name+"/witness"]=state
        for name in ROOTS:
            for n,gate in SCENARIOS:
                for quota in QUOTAS:
                    reset(c,n,gate)
                    c.command(f"gamerule minecraft:max_command_sequence_length {quota}")
                    invoke(c,name)
                    c.command("gamerule minecraft:max_command_sequence_length 65536")
                    r["cases"][f"{name}/{n}/{gate}/{quota}"]=prior.snapshot(c)
        reset(c,3,1)
        before=metrics(c) if arm!="native" else None
        c.command("debug function fc_ir:ir062_scalar")
        r["cases"]["trace"]=prior.snapshot(c)
        if active(arm):assert metrics(c)==before,"trace should retain original entire chain"
        r["diagnostics"]=c.command("functioncompiler ir008") if arm!="native" else None
        r["status"]="accepted"
        print("IR062_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),
                  "witnesses":r["witnesses"],"diagnostics":r["diagnostics"]}),flush=True)
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e))
        raise
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").rename(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base.OUT=OUT;base.FUNCTIONS=ROOTS
    for k in list(os.environ):
        if k.startswith("FC_") or k=="ORG_GRADLE_PROJECT_fcIntegrationFixtures":del os.environ[k]
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for arm in ("native","composition_control","interpreter","bytecode"):
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            diff={k:(v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v}
            assert row["cases"]==ref,(arm,list(diff.items())[:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
