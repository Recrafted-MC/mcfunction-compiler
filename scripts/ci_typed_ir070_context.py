#!/usr/bin/env python3
"""IR070: actual entity creation, nested redirects, native state and quota parity."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
from ci_typed_ir065_coverage import flags, parse, Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-070"
ARMS=("native","control","interpreter","bytecode")
KEYS=("lowered","entered","fallbacks","nested","summon_attempts","summon_sources","summon_errors","summon_empty","skipped","custom","ordinary")
SEL=prior.SEL
NEW="@e[type=minecraft:marker,tag=!fc061_marker]"
S="summon minecraft:marker"
POS="positioned 1 64 1"
CH="function fc_ir:ir070_child"
AFTER="scoreboard players add #after fc_ir 1"
ROOTS={
    "bare":[f"execute {S} run {CH}"],
    "position":[f"execute {POS} {S} run {CH}"],
    "ordinary":[f"execute {POS} {S} run scoreboard players set @s fc_ir 7"],
    "nested":[f"execute {POS} run execute {S} run {CH}"],
    "double_nested":[f"execute {POS} run execute run execute {S} run {CH}"],
    "nested_only":["execute if score #gate fc_ir matches 1 run execute if score #gate fc_ir matches 1.. run scoreboard players add #calls fc_ir 1"],
    "root_run":["execute run scoreboard players add #calls fc_ir 1"],
    "double_summon":[f"execute {POS} {S} run execute {S} run {CH}"],
    "guard_before":[f"execute if score #gate fc_ir matches 1 {POS} {S} run {CH}",AFTER],
    "guard_after":[f"execute {POS} {S} if score #gate fc_ir matches 1 run {CH}",AFTER],
    "nested_guard":[f"execute if score #gate fc_ir matches 1 run execute {POS} {S} if score #gate fc_ir matches 1.. run {CH}",AFTER],
    "fanout":[f"execute positioned 0 64 0 as {SEL} at @s {S} run {CH}",AFTER],
    "fanout_nested":[f"execute positioned 0 64 0 as {SEL} at @s run execute {S} run {CH}",AFTER],
    "self_barrier":[f"execute positioned 0 64 0 as {SEL} if score @s fc_ir matches 1.. at @s {S} unless score @s fc_ir matches 1.. run {CH}",AFTER],
    "empty_after":[f"execute {POS} {S} if entity @e[tag=fc070_absent] run {CH}",AFTER],
    "error":[f"execute positioned 30000001 64 1 {S} run {CH}",AFTER],
    "fork_error":[f"execute positioned 0 64 0 as {SEL} positioned 30000001 64 1 {S} run {CH}",AFTER],
    "store":[f"execute store result score #result fc_ir {POS} {S} run function fc_ir:ir070_return",AFTER],
    "store_after":[f"execute {POS} {S} store result score #result fc_ir run function fc_ir:ir070_return",AFTER],
    "store_ordinary":[f"execute {POS} {S} store result score #result fc_ir run scoreboard players set @s fc_ir 7",AFTER],
    "provider":[f"execute {POS} {S} run function fc_ir:ir070_provider_macro with storage fc_ir:args",AFTER],
    "provider_nested":[f"execute if score #gate fc_ir matches 1 run execute {POS} {S} run function fc_ir:ir070_provider_macro with storage fc_ir:args",AFTER],
    "macro":[f"$execute positioned $(x) 64 1 summon minecraft:marker run {CH}"],
    "return_suffix":[f"return run execute {POS} {S} run function fc_ir:ir070_return",AFTER],
    "unknown_prefix":[f"execute if function fc_ir:ir070_yes run execute {POS} {S} run {CH}",AFTER],
    "unsupported_return":[f"execute {POS} {S} run return 7",AFTER],
    "census":[f"execute {POS} {S} run function fc_ir:ir070_witness"],
}
CHILDREN={
    "ir070_child":["tag @s add fc070_hit","scoreboard players set @s fc_ir 7","scoreboard players add #calls fc_ir 1"],
    "ir070_return":["tag @s add fc070_hit","return 7"],
    "ir070_provider_macro":["tag @s add fc070_hit","$scoreboard players set @s fc_ir $(value)","$return $(value)"],
    "ir070_yes":["return 1"],
    "ir070_witness":["scoreboard players set #calls fc_ir 1"],
}
# Number of entities actually created; separately observe terminal completion.
FULL={"bare":(1,1),"position":(1,1),"ordinary":(1,0),"nested":(1,1),"double_nested":(1,1),
      "double_summon":(2,1),"guard_before":(1,1),"guard_after":(1,1),"nested_guard":(1,1),
      "fanout":(3,3),"fanout_nested":(3,3),"self_barrier":(3,3),"empty_after":(1,0),
      "error":(0,0),"fork_error":(0,0),"store":(1,1),"store_after":(1,1),"store_ordinary":(1,0),
      "provider":(1,1),"provider_nested":(1,1),"macro":(1,1),"return_suffix":(1,1),
      "unknown_prefix":(1,1),"unsupported_return":(1,0),"census":(1,0)}
EXCLUDED=("return_suffix","unknown_prefix","unsupported_return")
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return flags("native" if arm=="native" else "consolidated","fc_ir")|{
        "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if arm!="native" else "",
        "FC_TYPED_IR_RETURN_TRANSFER":str(arm!="native").lower(),
        "FC_TYPED_IR_STANDALONE_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_GENERAL_DISPATCH":str(arm!="native").lower(),
        "FC_TYPED_IR_CONTEXT_TRANSFER":str(active(arm)).lower(),
        "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true"}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir070_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def reset(c,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command(f"kill {NEW}")
def count(c,selector):
    c.command(f"execute store result score #probe fc_ir run execute if entity {selector}")
    return prior.score(c,"#probe")
def entity_snapshot(c):
    result={"spawned":count(c,NEW),"marked":count(c,"@e[type=minecraft:marker,tag=fc070_hit]")}
    c.command("scoreboard players set #sum fc_ir 0")
    c.command(f"execute as {NEW} run scoreboard players operation #sum fc_ir += @s fc_ir")
    result["sum"]=prior.score(c,"#sum")
    for x in (1,4,7):
        result[f"at{x}"]=count(c,f"@e[type=minecraft:marker,tag=!fc061_marker,x={x+0.5},y=64,z=1.5,distance=..0.2]")
    return result
def snap(c):return prior.snapshot(c)|entity_snapshot(c)
def invoke(c,name,callback=False):
    target="function fc_ir:ir070_"+name+(" {x:1}" if name=="macro" else "")
    if callback:target="execute store result score #result fc_ir store success score #success fc_ir run "+target
    return c.command(target)
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"status":"started","cases":{},"layouts":{},"witnesses":{}}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        for name in ROOTS:
            reset(c)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snap(c);r["cases"][name+"/full"]=state
            if name in FULL:assert (state["spawned"],state["marked"])==FULL[name],(name,state)
            if name in ("fanout","fanout_nested","self_barrier"):
                assert [state[f"at{x}"] for x in (1,4,7)]==[1,1,1],(name,state)
            if name in ("store","store_after","store_ordinary"):assert state["#result"]==7,(name,state)
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout=c.command(f"functioncompiler coverage fc_ir:ir070_{name} 0")
                r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout,(name,layout)
                    if name not in ("nested_only","root_run"):
                        expected=2 if name=="double_summon" else 1
                        assert f"summon_stages={expected}" in layout,(name,layout)
                    if name in ("nested","double_nested","nested_guard","fanout_nested","provider_nested","nested_only","root_run"):
                        assert "nested_runs=0" not in layout,(name,layout)
                    if name in ("bare","position","nested","double_nested","ordinary","provider","provider_nested","macro"):
                        assert m["entered"]==m["summon_attempts"]==m["summon_sources"]==1,(name,m)
                    if name in ("fanout","fanout_nested","self_barrier"):
                        assert m["entered"]==1 and m["summon_attempts"]==m["summon_sources"]==3,(name,m)
                    if name=="double_summon":assert m["summon_attempts"]==m["summon_sources"]==2,(name,m)
                else:
                    assert "summon_stages=0 nested_runs=0" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
                   ("position","ordinary","nested","double_summon","guard_before","guard_after","fanout","self_barrier","store_after","provider_nested","error")
                   for q in (1,2,3,4,5,6,7,8,10,12,16,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("guard_before","guard_after","nested_guard","fanout","fanout_nested","self_barrier") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("position","fanout","fanout_nested","double_summon") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("position","store","store_after","provider","return_suffix") for q in (4,12,65536)]
        for name,n,gate,q,limit,callback in scenarios:
            reset(c,n,gate)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{gate}/{q}/{limit}/{callback}"]=snap(c)
        reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir070_position").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["summon_attempts"]==0,m
        reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1 and count(c,NEW)==1
        if arm!="native":
            m=metrics(c);r["metrics"]=m
            if active(arm):assert all(m[k]>0 for k in KEYS),m
            else:assert not any(m.values()),m
            assert stat(c.command("functioncompiler ir008"),"direct_function_executed")==0
        r["status"]="accepted"
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        dest=OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log")
        (OUT/"native.server.log").replace(dest)
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
    census=parse(dest.read_text(errors="replace"),"fc_ir")
    d=census["summary"]["dynamic"];assert d["visits"]==2 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir070_summon_sources"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR070_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r

def listener_run(arm):
    roots={
        "ir070_trigger":[f"execute {POS} {S} run function fc_ir:ir070_trigger_child","scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
        "ir070_cascade":[f"execute {POS} run execute {S} run function fc_ir:ir070_chain_child","scoreboard players operation #seen fc_ir = #ir014_marker fc_ir"],
        "ir070_drop":[f"execute {POS} {S} run function fc_ir:ir070_drop_child","scoreboard players add #ir014_input fc_aux 3"],
        "ir070_replace":[f"execute {POS} {S} run function fc_ir:ir070_replace_child","scoreboard players operation #seen fc_ir = #ir014_input fc_aux"],
    }
    children={
        "ir070_trigger_child":["tag @s add fc070_hit","scoreboard players set #ir013_trigger fc_ir 1"],
        "ir070_chain_child":["tag @s add fc070_hit","scoreboard players set #ir014_chain fc_ir 1"],
        "ir070_drop_child":["tag @s add fc070_hit","scoreboard players set #ir014_drop fc_ir 1"],
        "ir070_replace_child":["tag @s add fc070_hit","scoreboard players set #ir014_recreate fc_ir 1"],
    }
    base.FUNCTIONS=roots|children|reentrant.CHILDREN
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        prior.establish(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);c.command(f"kill {NEW}")
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)|entity_snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:assert state["injections"]>0 and state["spawned"]==state["marked"]==1,(name,state)
        if arm!="native":
            r["metrics"]=metrics(c)
            if active(arm):assert r["metrics"]["summon_sources"]>0 and r["metrics"]["custom"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR070_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
        return r
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").replace(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")

def main():
    global OUT
    listener=len(sys.argv)>1 and sys.argv[1]=="reentrant"
    if listener:OUT=OUT.with_name(OUT.name+"-REENTRANT")
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT
    roots={"ir070_"+k:v for k,v in ROOTS.items()}
    assert not (roots.keys() & CHILDREN.keys()),"root/child fixture collision"
    base.FUNCTIONS=roots|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    result={"status":"started","arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            row=(listener_run if listener else run)(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
