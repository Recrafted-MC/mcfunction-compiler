#!/usr/bin/env python3
"""IR076: real native relocation, alias redirects, target/coordinate and result parity."""
import json
import math
import os
import sys
import time
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
import ci_typed_ir075_effects as previous
from ci_typed_ir073_data import read
from ci_typed_ir065_coverage import parse,Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-076"
ARMS=previous.ARMS
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","success","errors","position","entity","alias","implicit","resolved","targets","single","multi","attempted","completed","elided","trackers","local","relative","rotation","destinations")
STORE=previous.STORE
AFTER=previous.AFTER
A="@e[tag=fc061_1,limit=1]"
B="@e[tag=fc061_2,limit=1]"
C="@e[tag=fc061_3,limit=1]"
ALL=prior.SEL
MISSING="@e[tag=fc076_missing,limit=1]"
PIG="@e[tag=fc076_pig,limit=1]"
ROOTS={
 "bare_alias":[f"tp {A} 10 65 2"],
 "bare_canonical":[f"teleport {A} 10 65 2"],
 "store_alias":[STORE+f"tp {A} 10 65 2"],
 "store_canonical":[STORE+f"teleport {A} 10 65 2"],
 "relative_source":[f"execute as {A} positioned 10.25 65 2.25 run "+STORE+"tp @s ~ ~ ~"],
 "relative_self":[f"execute as {A} at @s run "+STORE+"tp @s ~ ~0.05 ~"],
 "relative_mixed":[f"execute positioned 3.25 65 2 run "+STORE+f"tp {A} ~1 67 ~-1"],
 "local":[f"execute positioned 0.5 64 0.5 rotated 0 0 run "+STORE+f"tp {A} ^ ^ ^2"],
 "rotation":[STORE+f"tp {A} 10 65 2 45 15"],
 "relative_rotation":[f"execute rotated 20 10 run "+STORE+f"tp {A} 10 65 2 ~10 ~5"],
 "wrap_rotation":[STORE+f"teleport {A} 10 65 2 405 -20"],
 "implicit_pos":[f"execute as {A} positioned 12.25 66 3.25 run "+STORE+"tp ~ ~ ~"],
 "implicit_entity":[f"execute as {A} run "+STORE+f"tp {B}"],
 "entity":[STORE+f"tp {A} {B}"],
 "entity_canonical":[STORE+f"teleport {A} {B}"],
 "entity_multi":[STORE+f"tp {ALL} {B}"],
 "multi":[STORE+f"tp {ALL} 10 65 2"],
 "missing":[STORE+f"tp {MISSING} 10 65 2",AFTER],
 "missing_dest":[STORE+f"tp {A} {MISSING}",AFTER],
 "implicit_server":[STORE+"tp 10 65 2",AFTER],
 "invalid_pos":[STORE+f"tp {A} 30000001 65 2",AFTER],
 "guard":[f"execute if score #gate fc_ir matches 1 run tp {A} 10 65 2",AFTER],
 "fanout":[f"execute positioned 0 64 0 as {ALL} at @s store result score @s fc_out run tp @s ~ ~1 ~",AFTER],
 "nested":[f"execute if score #gate fc_ir matches 1 run execute positioned 10.25 65 2.25 run tp {A} ~ ~ ~"],
 "summon":["execute positioned 12 65 2 summon minecraft:marker run tp @s ~ ~1 ~"],
 "macro":[f"$execute as @e[tag=fc061_$(index),limit=1] positioned 10.25 65 2.25 run tp @s ~ ~ ~"],
 "repeat":[f"execute positioned 10.25 65 2.25 run function fc_ir:ir076_child",f"execute positioned 12.25 67 4.25 run function fc_ir:ir076_child"],
 "live_targets":[f"tag {A} remove fc061_active",STORE+f"tp {ALL} 10 65 2"],
 "velocity":[f"execute as {PIG} at @s run "+STORE+"tp @s ~ ~ ~"],
 "cross_dimension":[f"execute in minecraft:the_nether positioned 4.25 70 4.25 run "+STORE+f"tp {A} ~ ~ ~"],
 "cross_destination":[STORE+f"tp {A} @e[tag=fc076_nether,limit=1]"],
 "facing_native":[STORE+f"tp {A} 10 65 2 facing 0 64 0"],
 "return_suffix":[f"return run tp {A} 10 65 2",AFTER],
 "unknown_prefix":[f"execute if function fc_ir:ir076_yes run tp {A} 10 65 2",AFTER],
 "census":[f"tp {A} 10 65 2","scoreboard players set #calls fc_ir 1"],
}
CHILDREN={"ir076_yes":["return 1"],"ir076_child":[f"tp {A} ~ ~ ~"]}
EXCLUDED={"facing_native","return_suffix","unknown_prefix"}
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return previous.options(arm)|{"FC_TYPED_IR_EFFECT_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_TELEPORT_TERMINALS":str(active(arm)).lower()}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir076_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def setup(c):
    previous.previous.setup(c)
    c.command("gamerule minecraft:do_mob_spawning false")
    c.command("execute in minecraft:the_nether run forceload add 0 0")
    deadline=time.monotonic()+20
    while True:
        c.command("execute in minecraft:the_nether run setblock 4 69 4 minecraft:stone")
        c.command("execute in minecraft:the_nether store success score #ready fc_ir run execute if block 4 69 4 minecraft:stone")
        if prior.score(c,"#ready")==1:break
        assert time.monotonic()<deadline,"nether chunk unavailable"
        time.sleep(.1)
    c.command('execute in minecraft:the_nether run summon minecraft:marker 4.25 70 4.25 {Tags:["fc076_nether"]}')
    c.command('summon minecraft:pig 10 65 1 {NoAI:1b,NoGravity:1b,PersistenceRequired:1b,Tags:["fc076_pig"]}')
    for sel in (A,B,C,PIG):
        assert read(c,f"data get entity {sel} Pos").startswith("["),sel
def await_visible(c,sel,dimension,position):
    # Native cross-level relocation has a short entity-index publication
    # window; wait for the real destination entry, not a game tick.
    start=previous.previous.clock(c)
    deadline=time.monotonic()+10
    query=f"execute in {dimension} positioned {position} store success score #ready fc_ir run execute if entity {sel[:-1]},distance=..1]"
    while time.monotonic()<deadline:
        c.command(query)
        if prior.score(c,"#ready")==1:
            raw=read(c,f"execute in {dimension} run data get entity {sel} Pos")
            if raw.startswith("["):
                assert previous.previous.clock(c)==start,"game time advanced during entity visibility wait"
                return
        time.sleep(.02)
    raise AssertionError(("destination not visible",sel,dimension,position))
def reset(c,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command("kill @e[type=minecraft:marker,tag=!fc061_marker,tag=!fc076_nether]")
    for i,x in enumerate((1,4,7),1):
        sel=f"@e[tag=fc061_{i},limit=1]"
        c.command(f"execute in minecraft:overworld run tp {sel} {x}.0 64.0 1.0 {i*10} {i*5}")
        await_visible(c,sel,"minecraft:overworld",f"{x}.0 64.0 1.0")
    c.command(f"execute in minecraft:overworld run tp {PIG} 10.0 65.0 1.0 0 0")
    c.command(f"data modify entity {PIG} Motion set value [0.2d,0.3d,0.4d]")
def vec(raw):
    assert isinstance(raw,str) and raw.startswith("[") and raw.endswith("]"),raw
    return [float(x.strip().rstrip("dDfF")) for x in raw[1:-1].split(",")]
def snap(c):
    r=prior.snapshot(c)
    for i,sel in enumerate((A,B,C,PIG),1):
        for label,field in (("pos","Pos"),("rot","Rotation"),("motion","Motion"),("ground","OnGround")):
            r[f"{label}{i}"]=read(c,f"data get entity {sel} {field}")
        c.command(f"execute in minecraft:the_nether positioned 0 70 0 store success score #probe fc_ir run execute if entity {sel[:-1]},distance=..100]")
        r[f"nether{i}"]=prior.score(c,"#probe")
    c.command("execute store result score #probe fc_ir run execute if entity @e[type=minecraft:marker,tag=!fc061_marker,tag=!fc076_nether]")
    r["summoned_count"]=prior.score(c,"#probe")
    r["summoned_pos"]=read(c,"data get entity @e[type=minecraft:marker,tag=!fc061_marker,tag=!fc076_nether,limit=1] Pos") if r["summoned_count"] else None
    return r
def invoke(c,name,callback=False):
    target="function fc_ir:ir076_"+name+(" {index:2}" if name=="macro" else "")
    if callback:target=STORE+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==m["position"]+m["entity"]==m["success"]+m["errors"],m
    assert m["queued"]>=m["leaf"] and m["resolved"]<=m["leaf"],m
    assert m["resolved"]==m["single"]+m["multi"]==m["elided"]+m["trackers"],m
    assert m["completed"]<=m["attempted"]<=m["targets"] and m["success"]<=m["completed"],m
    assert m["destinations"]<=m["entity"] and m["local"]<=m["position"],m
def near(raw,values):
    return all(math.isclose(a,b,abs_tol=1e-5,rel_tol=0) for a,b in zip(vec(raw),values)) and len(vec(raw))==len(values)
def witness(name,s):
    def pos(i,v):assert near(s[f"pos{i}"],v),(name,s,i,v)
    def rot(i,v):assert near(s[f"rot{i}"],v),(name,s,i,v)
    def result(r,success):assert (s["#result"],s["#success"])==(r,success),(name,s)
    if name in ("bare_alias","bare_canonical","store_alias","store_canonical","guard","facing_native","return_suffix","unknown_prefix","census"):
        pos(1,(10.5,65,2.5))
    if name in ("store_alias","store_canonical"):result(1,1)
    if name in ("relative_source","nested"):pos(1,(10.25,65,2.25));rot(1,(10,5))
    if name=="relative_self":pos(1,(1,64.05,1))
    if name=="relative_mixed":pos(1,(4.25,67,1.5))
    if name=="local":pos(1,(0.5,64,2.5))
    if name in ("rotation","relative_rotation","wrap_rotation"):
        pos(1,(10.5,65,2.5))
        rot(1,{"rotation":(45,15),"relative_rotation":(30,15),"wrap_rotation":(45,-20)}[name]);result(1,1)
    if name=="implicit_pos":pos(1,(12.25,66,3.25));result(1,1)
    if name in ("entity","entity_canonical","implicit_entity"):
        pos(1,(4,64,1));rot(1,(20,10));result(1,1)
    if name=="entity_multi":
        for i in range(1,4):pos(i,(4,64,1));rot(i,(20,10))
        result(3,1)
    if name=="multi":
        for i in range(1,4):pos(i,(10.5,65,2.5));rot(i,(i*10,i*5))
        result(3,1)
    if name in ("missing","missing_dest","implicit_server","invalid_pos"):
        pos(1,(1,64,1));result(0,0);assert s["#after"]==1,s
    if name=="fanout":
        for i,x in enumerate((1,4,7),1):pos(i,(x,65,1));assert s[f"out{i}"]==1,s
    if name=="summon":assert s["summoned_count"]==1 and near(s["summoned_pos"],(12.5,66,2.5)),s
    if name=="macro":pos(1,(1,64,1));pos(2,(10.25,65,2.25))
    if name=="repeat":pos(1,(12.25,67,4.25))
    if name=="live_targets":pos(1,(1,64,1));pos(2,(10.5,65,2.5));pos(3,(10.5,65,2.5));result(2,1)
    if name=="velocity":
        pos(4,(10,65,1));assert near(s["motion4"],(0.2,0,0.4)) and s["ground4"]=="1b",s;result(1,1)
    if name in ("cross_dimension","cross_destination"):
        pos(1,(4.25,70,4.25));assert s["nether1"]==1,s;result(1,1)
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"witnesses":{},"layouts":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        setup(c)
        for name in ROOTS:
            reset(c)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            if name in ("cross_dimension","cross_destination"):
                await_visible(c,A,"minecraft:the_nether","4.25 70 4.25")
            state=snap(c);r["cases"][name+"/full"]=state
            witness(name,state)
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout_name="child" if name=="repeat" else name
                layout_index=1 if name=="live_targets" else 0
                layout=c.command(f"functioncompiler coverage fc_ir:ir076_{layout_name} {layout_index}");r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "teleport_terminal=-" not in layout,(name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name=="multi":assert m["completed"]==3 and m["trackers"]==1,m
                    if name=="invalid_pos":assert m["attempted"]==1 and m["completed"]==0 and m["errors"]==1,m
                    if name in ("missing","missing_dest"):assert m["resolved"]==m["attempted"]==0 and m["errors"]==1,m
                    if name=="relative_source":assert m["alias"]==m["relative"]==m["completed"]==1,m
                else:
                    assert "teleport_terminal=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
            ("store_alias","relative_source","entity_multi","multi","missing","fanout","guard","nested","repeat")
            for q in (1,2,3,4,5,6,8,12,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("multi","fanout","guard","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","guard","nested") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("bare_alias","store_alias","multi","missing") for q in (4,12,65536)]
        for name,n,g,q,limit,callback in scenarios:
            reset(c,n,g)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{g}/{q}/{limit}/{callback}"]=snap(c)
        reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir076_bare_alias").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1 and near(read(c,f"data get entity {A} Pos"),(10.5,65,2.5))
        if arm!="native":
            m=metrics(c);r["metrics"]=m;conservation(m)
            if active(arm):
                for k in KEYS:assert m[k]>0,(k,m)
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
    census=parse(dest.read_text(errors="replace"),"fc_ir");d=census["summary"]["dynamic"]
    assert d["visits"]==2 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir076_completed"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR076_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r
def listener_run(arm):
    roots={
      "ir076_trigger":[f"tp {A} 10 65 2","scoreboard players set #ir013_trigger fc_ir 1",STORE+f"tp {A} {B}"],
      "ir076_cascade":[f"tp {A} 10 65 2","scoreboard players set #ir014_chain fc_ir 1",STORE+f"tp {A} {B}"],
      "ir076_drop":[f"tp {A} 10 65 2","scoreboard players set #ir014_drop fc_ir 1",STORE+f"tp {ALL} 12 65 2"],
      "ir076_recreate":[f"tp {A} 10 65 2","scoreboard players set #ir014_recreate fc_ir 1",STORE+f"tp {ALL} {B}"],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append(f"tp {B} 13 66 2 40 20")
    children["ir014_inject_second"].append(f"tp {B} 14 67 2 50 25")
    children["ir014_inject_drop"].append(f"tag {A} remove fc061_active")
    children["ir014_inject_recreate"].append(f"tag {C} remove fc061_active")
    base.FUNCTIONS=roots|children
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        setup(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);reset(c)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)|snap(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:
                    assert state["injections"]>0,(name,state)
                    if name=="ir076_trigger":assert near(state["pos1"],(13.5,66,2.5)) and near(state["rot1"],(40,20)),state
                    if name=="ir076_cascade":assert near(state["pos1"],(14.5,67,2.5)) and near(state["rot1"],(50,25)),state
                    if name=="ir076_drop":assert near(state["pos1"],(10.5,65,2.5)) and near(state["pos2"],(12.5,65,2.5)) and state["#result"]==2,state
                    if name=="ir076_recreate":assert near(state["pos1"],(4,64,1)) and near(state["pos3"],(7,64,1)) and state["#result"]==2,state
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["completed"]>0 and r["metrics"]["destinations"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR076_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    roots={"ir076_"+k:v for k,v in ROOTS.items()}
    assert not roots.keys() & CHILDREN.keys()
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
