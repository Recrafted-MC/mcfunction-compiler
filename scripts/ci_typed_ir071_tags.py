#!/usr/bin/env python3
"""IR071: real tag mutation, native nonzero response semantics, queue parity."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
from ci_typed_ir065_coverage import flags, parse, Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-071"
ARMS=("native","control","interpreter","bytecode")
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","add","remove","single","multi","empty","selector_errors","attempted","changed","no_change","success","errors","self")
ALL="@e[type=minecraft:marker,tag=fc061_marker]"
ONE="@e[tag=fc061_1,limit=1]"
ACTIVE=prior.SEL
ADD="tag @s add fc071_hit"
REMOVE="tag @s remove fc071_hit"
AFTER="scoreboard players add #after fc_ir 1"
STORE="execute store result score #result fc_ir store success score #success fc_ir run "
ROOTS={
    "self_add":[ADD],
    "self_remove":[REMOVE],
    "self_duplicate":[ADD,ADD,AFTER],
    "self_absent":[REMOVE,AFTER],
    "no_source":[ADD,AFTER],
    "filtered_self":["tag @s[tag=fc061_1] add fc071_hit"],
    "filtered_empty":["tag @s[tag=fc071_absent] add fc071_hit",AFTER],
    "all_add":[f"tag {ALL} add fc071_hit"],
    "all_remove":[f"tag {ALL} remove fc071_hit"],
    "all_store":[STORE+f"tag {ALL} add fc071_hit"],
    "all_remove_store":[STORE+f"tag {ALL} remove fc071_hit"],
    "mixed_add":[STORE+f"tag {ALL} add fc071_hit"],
    "mixed_remove":[STORE+f"tag {ALL} remove fc071_hit"],
    "duplicate_store":[STORE+f"tag {ALL} add fc071_hit",AFTER],
    "absent_store":[STORE+f"tag {ALL} remove fc071_hit",AFTER],
    "empty_store":[STORE+"tag @e[tag=fc071_absent] add fc071_hit",AFTER],
    "self_store":[STORE+ADD],
    "nearest":["execute positioned 0 64 0 run tag @e[tag=fc061_marker,sort=nearest,limit=1] add fc071_hit"],
    "fanout":[f"execute positioned 0 64 0 as {ACTIVE} store result score @s fc_out run "+ADD,AFTER],
    "guard":["execute if score #gate fc_ir matches 1 if score #gate fc_ir matches 1.. run "+f"tag {ALL} add fc071_hit",AFTER],
    "live_filter":[f"tag {ONE} add fc071_aux",f"tag @e[tag=fc071_aux] add fc071_hit",f"tag @e[tag=fc071_hit] remove fc071_aux"],
    "live_remove":[f"tag {ONE} add fc071_hit","tag @e[tag=fc071_hit] remove fc071_hit","tag @e[tag=fc071_hit] add fc071_aux"],
    "summon":["execute positioned 1 64 1 summon minecraft:marker run "+ADD],
    "nested":["execute if score #gate fc_ir matches 1 run execute positioned 0 64 0 run "+f"tag {ALL} add fc071_hit"],
    "macro":["$tag @s add $(name)"],
    "list":[f"tag {ALL} list"],
    "return_suffix":[f"return run tag {ALL} add fc071_hit",AFTER],
    "unknown_prefix":[f"execute if function fc_ir:ir071_yes run tag {ALL} add fc071_hit",AFTER],
    "census":[f"tag {ALL} add fc071_hit","scoreboard players set #calls fc_ir 1"],
    "capacity":[STORE+"tag @e[tag=fc071_full,limit=1] add fc071_hit"],
    "capacity_release":["tag @e[tag=fc071_full,limit=1] remove t0",STORE+"tag @e[tag=fc071_full,limit=1] add fc071_hit"],
}
CHILDREN={
    "ir071_yes":["return 1"],
    "ir071_full_setup":["summon minecraft:marker 10 64 1 {Tags:"+json.dumps(["fc071_full"]+[f"t{i}" for i in range(1023)],separators=(",",":"))+"}"],
}
SELF_CASES={"self_add","self_remove","self_duplicate","self_absent","filtered_self","filtered_empty","self_store","macro"}
EXCLUDED={"list","return_suffix","unknown_prefix"}
EXPECTED={"self_add":(1,0),"self_remove":(2,0),"self_duplicate":(1,0),"self_absent":(0,0),
          "no_source":(0,0),"filtered_self":(1,0),"filtered_empty":(0,0),
          "all_add":(3,0),"all_remove":(0,0),"all_store":(3,0),"all_remove_store":(0,0),
          "mixed_add":(3,0),"mixed_remove":(0,0),"duplicate_store":(3,0),"absent_store":(0,0),"empty_store":(0,0),
          "self_store":(1,0),"nearest":(1,0),"fanout":(3,0),"guard":(3,0),
          "live_filter":(1,0),"live_remove":(0,0),"summon":(0,1),"nested":(3,0),
          "macro":(1,0),"list":(0,0),"return_suffix":(3,0),"unknown_prefix":(3,0),"census":(3,0),
          "capacity":(0,0),"capacity_release":(0,0)}
STORE_EXPECTED={"all_store":(3,1),"all_remove_store":(3,1),"mixed_add":(1,1),"mixed_remove":(1,1),
                "duplicate_store":(0,0),"absent_store":(0,0),"empty_store":(0,0),"self_store":(1,1),
                "capacity":(0,0),"capacity_release":(1,1)}
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return flags("native" if arm=="native" else "consolidated","fc_ir")|{
        "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if arm!="native" else "",
        "FC_TYPED_IR_RETURN_TRANSFER":str(arm!="native").lower(),
        "FC_TYPED_IR_STANDALONE_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_GENERAL_DISPATCH":str(arm!="native").lower(),
        "FC_TYPED_IR_CONTEXT_TRANSFER":str(arm!="native").lower(),
        "FC_TYPED_IR_TAG_MUTATIONS":str(active(arm)).lower(),
        "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true"}
def metrics(c):return {k:stat(c.command("functioncompiler ir008"),"ir071_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def count(c,selector):
    c.command(f"execute store result score #probe fc_ir run execute if entity {selector}")
    return prior.score(c,"#probe")
def clear(c):
    c.command(f"tag {ALL} remove fc071_hit")
    c.command(f"tag {ALL} remove fc071_aux")
    c.command("kill @e[type=minecraft:marker,tag=!fc061_marker]")
def reset(c,name,n=3,gate=1):
    prior.reset(c,n,gate);clear(c)
    if name in ("self_remove","all_remove","all_remove_store","duplicate_store"):
        c.command(f"tag {ALL} add fc071_hit")
    if name=="mixed_add":c.command("tag @e[tag=fc061_marker,tag=!fc061_3] add fc071_hit")
    if name=="mixed_remove":c.command(f"tag {ONE} add fc071_hit")
    if name.startswith("capacity"):
        c.command("function fc_ir:ir071_full_setup")
        assert count(c,"@e[tag=fc071_full]")==1
        # Check the last valid and first invalid list index without emitting
        # the full NBT list (large RCON replies can span packets).
        c.command("execute store success score #cap fc_ir run execute if data entity @e[tag=fc071_full,limit=1] Tags[1023]")
        assert prior.score(c,"#cap")==1
        c.command("execute store success score #cap fc_ir run execute if data entity @e[tag=fc071_full,limit=1] Tags[1024]")
        assert prior.score(c,"#cap")==0
def tag_snapshot(c):
    r={}
    for i in range(1,4):
        for tag in ("fc071_hit","fc071_aux"):
            r[f"{tag}{i}"]=count(c,f"@e[tag=fc061_{i},tag={tag}]")
    r["hit_count"]=sum(r[f"fc071_hit{i}"] for i in range(1,4))
    r["summoned"]=count(c,"@e[type=minecraft:marker,tag=!fc061_marker,tag=!fc071_full,tag=fc071_hit]")
    r["full_hit"]=count(c,"@e[tag=fc071_full,tag=fc071_hit]")
    r["full_t0"]=count(c,"@e[tag=fc071_full,tag=t0]")
    return r
def snap(c):return prior.snapshot(c)|tag_snapshot(c)
def invoke(c,name,callback=False):
    target="function fc_ir:ir071_"+name+(" {name:'fc071_hit'}" if name=="macro" else "")
    if name in SELF_CASES:target=f"execute as {ONE} run "+target
    if callback:target=STORE+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==m["add"]+m["remove"],m
    assert m["leaf"]==m["single"]+m["multi"]+m["empty"]+m["selector_errors"],m
    assert m["leaf"]==m["success"]+m["errors"],m
    assert m["errors"]==m["empty"]+m["selector_errors"]+m["no_change"],m
    assert m["attempted"]>=m["changed"]>=m["success"],m
    assert m["queued"]>=m["leaf"],m
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"status":"started","cases":{},"layouts":{},"witnesses":{}}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        for name in ROOTS:
            reset(c,name)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snap(c);r["cases"][name+"/full"]=state
            assert (state["hit_count"],state["summoned"])==EXPECTED[name],(name,state)
            if name in STORE_EXPECTED:assert (state["#result"],state["#success"])==STORE_EXPECTED[name],(name,state)
            if name=="capacity":assert state["full_t0"]==1 and state["full_hit"]==0,state
            if name=="capacity_release":assert state["full_t0"]==0 and state["full_hit"]==1,state
            if name=="fanout":assert all(state[f"out{i}"]==1 for i in (1,2,3)),state
            if name in ("self_add","filtered_self","nearest","macro"):assert state["fc071_hit1"]==1,state
            if name in ("live_filter","live_remove"):assert sum(state[f"fc071_aux{i}"] for i in (1,2,3))==0,state
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout=c.command(f"functioncompiler coverage fc_ir:ir071_{name} 0")
                r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "tag_mutation=-" not in layout, (name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name in ("self_add","self_remove","filtered_self","nearest","macro","self_store","summon"):
                        assert m["single"]==1 and m["changed"]==1,(name,m)
                    if name in ("no_source","filtered_empty","empty_store"):assert m["empty"]==m["errors"]==1,(name,m)
                    if name in ("duplicate_store","absent_store","self_absent","capacity"):assert m["no_change"]==m["errors"]==1,(name,m)
                    if name in ("mixed_add","mixed_remove"):assert m["multi"]==1 and m["attempted"]==3 and m["changed"]==1,(name,m)
                else:
                    assert "tag_mutation=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
                   ("self_duplicate","all_store","mixed_add","mixed_remove","live_filter","live_remove","fanout","guard","summon","nested")
                   for q in (1,2,3,4,5,6,8,10,16,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("fanout","guard","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","guard","summon") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("self_add","self_duplicate","mixed_add","empty_store","nested") for q in (4,12,65536)]
        for name,n,gate,q,limit,callback in scenarios:
            reset(c,name,n,gate)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{gate}/{q}/{limit}/{callback}"]=snap(c)
        reset(c,"all_add")
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir071_all_add").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c,"census")
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1 and count(c,"@e[tag=fc071_hit]")==3
        if arm!="native":
            m=metrics(c);r["metrics"]=m;conservation(m)
            if active(arm):
                for k in KEYS:
                    if k!="selector_errors":assert m[k]>0,(k,m)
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
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir071_changed"]==3,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR071_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r

def listener_run(arm):
    roots={
        "ir071_trigger":[f"tag {ONE} add fc071_hit","scoreboard players set #ir013_trigger fc_ir 1","tag @e[tag=fc071_hit] remove fc071_hit","scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
        "ir071_cascade":[f"tag {ALL} add fc071_hit","scoreboard players set #ir014_chain fc_ir 1","tag @e[tag=fc071_hit] remove fc071_hit","scoreboard players operation #seen fc_ir = #ir014_marker fc_ir"],
        "ir071_drop":[f"tag {ONE} add fc071_hit","scoreboard players set #ir014_drop fc_ir 1",f"tag {ALL} add fc071_aux","scoreboard players add #ir014_input fc_aux 3"],
        "ir071_replace":[f"tag {ALL} add fc071_hit","scoreboard players set #ir014_recreate fc_ir 1","tag @e[tag=fc071_hit] remove fc071_hit","scoreboard players operation #seen fc_ir = #ir014_input fc_aux"],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append("tag @e[tag=fc071_hit] add fc071_aux")
    children["ir014_inject_second"].append("tag @e[tag=fc071_hit] add fc071_aux")
    children["ir014_inject_recreate"].append("tag @e[tag=fc071_hit] add fc071_aux")
    base.FUNCTIONS=roots|children
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        prior.establish(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);clear(c)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)|tag_snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:
                    assert state["injections"]>0 and sum(state[f"fc071_aux{i}"] for i in (1,2,3))>0,(name,state)
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["changed"]>0 and r["metrics"]["multi"]>0 and r["metrics"]["single"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR071_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    roots={"ir071_"+k:v for k,v in ROOTS.items()}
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
