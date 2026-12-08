#!/usr/bin/env python3
"""IR075 native effect state, selection, merge and feedback differential."""
import json
import os
import sys
import time
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
import ci_typed_ir074_schedule as previous
from ci_typed_ir073_data import read
from ci_typed_ir065_coverage import parse,Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-075"
ARMS=previous.ARMS
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","success","errors","give","clear","clear_all","resolved","targets","single","multi","living","nonliving","changed","instances","elided","trackers","instant","infinite","default_duration","hidden")
STORE=previous.STORE
AFTER=previous.AFTER
A="@e[tag=fc075_1,limit=1]"
B="@e[tag=fc075_2,limit=1]"
C="@e[tag=fc075_3,limit=1]"
ALL="@e[tag=fc075_active,sort=nearest]"
MARKER="@e[tag=fc061_1,limit=1]"
G="effect give "
R="effect clear "
def give(target,effect="speed",suffix=""):
    return G+target+" minecraft:"+effect+(" "+suffix if suffix else "")
def clear(target,effect=None):
    return R+target+(" minecraft:"+effect if effect else "")
ROOTS={
 "default":[STORE+give(A)],
 "duration":[STORE+give(A,"invisibility","10 0 true")],
 "amp":[STORE+give(A,"speed","2 3 false")],
 "seconds":[STORE+give(A,"speed","2")],
 "infinite":[STORE+give(A,"speed","infinite")],
 "infinite_amp":[STORE+give(A,"speed","infinite 2")],
 "infinite_hidden":[STORE+give(A,"speed","infinite 2 true")],
 "max_amp":[STORE+give(A,"speed","1 255 true")],
 "max_duration":[STORE+give(A,"speed","1000000 0 false")],
 "instant_default":[STORE+give(A,"instant_health")],
 "instant_explicit":[STORE+give(A,"instant_health","3 0 true")],
 "instant_infinite":[STORE+give(A,"instant_health","infinite 0 true")],
 "same":[give(A,"speed","10 0 true"),STORE+give(A,"speed","10 0 true"),AFTER],
 "extend":[give(A,"speed","1 0 true"),STORE+give(A,"speed","10 0 true")],
 "shorter":[give(A,"speed","10 0 true"),STORE+give(A,"speed","1 0 true"),AFTER],
 "visibility":[give(A,"speed","10 0 true"),STORE+give(A,"speed","1 0 false")],
 "stronger":[give(A,"speed","10 0 true"),STORE+give(A,"speed","1 1 true")],
 "weaker":[give(A,"speed","1 1 true"),STORE+give(A,"speed","10 0 true")],
 "clear_one":[give(A,"speed","10"),give(A,"invisibility","10"),STORE+clear(A,"speed")],
 "clear_all":[give(A,"speed","10"),give(A,"invisibility","10"),STORE+clear(A)],
 "clear_missing":[STORE+clear(A,"speed"),AFTER],
 "clear_empty":[STORE+clear(A),AFTER],
 "clear_self":[give(A,"speed","10"),f"execute as {A} run "+STORE+"effect clear"],
 "clear_server":[STORE+"effect clear",AFTER],
 "nonliving":[STORE+give(MARKER),AFTER],
 "nonliving_clear":[STORE+clear(MARKER,"speed"),AFTER],
 "missing":[STORE+give("@e[tag=fc075_missing]"),AFTER],
 "immune":[STORE+give(C,"poison","10"),AFTER],
 "multi":[STORE+give(ALL,"speed","2 1 true")],
 "mixed":[STORE+give("@e[tag=fc075_mixed,sort=nearest]","poison","10")],
 "multi_one":[give(A,"speed","10"),give(B,"speed","10"),STORE+clear(ALL,"speed")],
 "multi_clear":[give(ALL,"speed","2"),give(ALL,"invisibility","2"),STORE+clear(ALL)],
 "fanout":[f"execute positioned 0 64 0 as {ALL} store result score @s fc_out run effect give @s minecraft:invisibility 2 0 true",AFTER],
 "guard":["execute if score #gate fc_ir matches 1 run "+give(A,"speed","2"),AFTER],
 "nested":["execute if score #gate fc_ir matches 1 run execute positioned 0 64 0 run "+give(A,"speed","2")],
 "summon":["execute positioned 2 64 2 summon minecraft:pig run effect give @s minecraft:invisibility 2 0 true"],
 "macro":["$"+give(A,"speed","$(seconds) $(amp) true")],
 "repeat_site":["function fc_ir:ir075_grant_child",clear(A,"speed"),"function fc_ir:ir075_grant_child"],
 "live_targets":[give(A,"speed","2"),f"tag {A} remove fc075_active",STORE+give(ALL,"invisibility","2")],
 "return_suffix":["return run "+give(A,"speed","2"),AFTER],
 "unknown_prefix":["execute if function fc_ir:ir075_yes run "+give(A,"speed","2"),AFTER],
 "census":[give(A,"speed","2"),"scoreboard players set #calls fc_ir 1"],
}
CHILDREN={"ir075_yes":["return 1"],"ir075_grant_child":[give(A,"speed","2 1 true")]}
EXCLUDED={"return_suffix","unknown_prefix"}
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return previous.options(arm)|{"FC_TYPED_IR_SCHEDULE_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_EFFECT_TERMINALS":str(active(arm)).lower()}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir075_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def setup(c):
    previous.setup(c)
    c.command("gamerule minecraft:do_mob_spawning false")
    # Prevent sunlight damage during the actual 200-tick expiry witness.
    c.command("setblock 8 68 2 minecraft:stone")
    assert "stone" in c.command("execute if block 8 68 2 minecraft:stone") or "Test passed" in c.command("execute if block 8 68 2 minecraft:stone")
    # No AI, no gravity and persistence isolate actual native effect state.
    for i,mob,x in ((1,"pig",2),(2,"pig",5),(3,"zombie",8)):
        c.command(f'summon minecraft:{mob} {x} 65 2 {{NoAI:1b,NoGravity:1b,PersistenceRequired:1b,Tags:["fc075_fixture","fc075_{i}","fc075_mixed"]}}')
    # Frozen ticks keep effect duration comparisons exact.
    for sel in (A,B,C):
        assert read(c,f"data get entity {sel} Health") is not None,sel
    c.command(f"tag {MARKER} add fc075_mixed")
def reset(c,n=3,gate=1):
    prior.reset(c,3,gate)
    c.command("kill @e[type=minecraft:pig,tag=!fc075_fixture]")
    c.command("effect clear @e[tag=fc075_fixture]")
    c.command("tag @e[tag=fc075_fixture] remove fc075_active")
    for i in range(1,4):
        sel=f"@e[tag=fc075_{i},limit=1]"
        c.command(f"scoreboard players set {sel} fc_out -1")
        c.command(f"data modify entity {sel} Health set value 5.0f")
        if i<=n:c.command(f"tag {sel} add fc075_active")
def effects(c,sel):
    # Native serialized active effects retain all hidden chains and flags.
    return read(c,f"data get entity {sel} active_effects")
def snap(c):
    r=prior.snapshot(c)
    for i,sel in enumerate((A,B,C),1):
        r[f"effect{i}"]=effects(c,sel)
        r[f"health{i}"]=read(c,f"data get entity {sel} Health")
        r[f"fxout{i}"]=prior.score(c,sel,"fc_out")
    r["summoned"]=effects(c,"@e[type=minecraft:pig,tag=!fc075_fixture,limit=1]")
    if r["summoned"] and "No entity was found" in r["summoned"]:r["summoned"]=None
    return r
def canonical_effects(raw):
    """Only outer active_effects order is unspecified (native HashMap.values).
    Preserve every compound byte, including nested hidden_effect and flags.
    Raw strings remain in the archived cases. Never sort nested lists."""
    if raw is None or raw=="[]":return raw
    assert raw.startswith("[{") and raw.endswith("}]"),raw
    parts=[];start=1;depth=0;quote=None;escaped=False
    for i,ch in enumerate(raw[1:-1],1):
        if quote is not None:
            if escaped:escaped=False
            elif ch=="\\":escaped=True
            elif ch==quote:quote=None
        elif ch in ("'",'"'):quote=ch
        elif ch in "{[":depth+=1
        elif ch in "}]":depth-=1
        elif ch=="," and depth==0:
            parts.append(raw[start:i].strip());start=i+1
        assert depth>=0,raw
    assert depth==0 and quote is None,raw
    parts.append(raw[start:-1].strip())
    assert all(p.startswith("{") and p.endswith("}") for p in parts),raw
    return tuple(sorted(parts))
def canonical_cases(cases):
    return {k:{f:canonical_effects(v) if f in ("effect1","effect2","effect3","summoned") else v
               for f,v in state.items()} for k,state in cases.items()}
def invoke(c,name,callback=False):
    target="function fc_ir:ir075_"+name+(" {seconds:2,amp:1}" if name=="macro" else "")
    if callback:target=STORE+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==m["give"]+m["clear"]+m["clear_all"],m
    assert m["leaf"]==m["success"]+m["errors"] and m["queued"]>=m["leaf"],m
    assert m["resolved"]==m["single"]+m["multi"]==m["elided"]+m["trackers"],m
    assert m["targets"]==m["living"]+m["nonliving"] and m["changed"]<=m["living"] and m["instances"]<=m["living"],m
    assert m["success"]<=m["changed"] and m["resolved"]<=m["leaf"],m
def witness(name,state):
    e=state["effect1"] or ""
    def contains(s,*parts):assert all(part in (s or "") for part in parts),(name,s,parts)
    def result(r,s):assert state["#result"]==r and state["#success"]==s,(name,state)
    if name=="default":contains(e,"speed","duration: 600");result(1,1)
    if name=="duration":contains(e,"invisibility","duration: 200","show_particles: 0b");result(1,1)
    if name=="seconds":contains(e,"duration: 40");result(1,1)
    if name=="amp":contains(e,"amplifier: 3","duration: 40");result(1,1)
    if name.startswith("infinite"):contains(e,"duration: -1");result(1,1)
    if name=="max_amp":contains(e,"amplifier: -1b");result(1,1) # unsigned 255 serialized as signed NBT byte
    if name=="max_duration":contains(e,"duration: 20000000");result(1,1)
    if name=="instant_default":contains(e,"instant_health","duration: 1");result(1,1)
    if name=="instant_explicit":contains(e,"instant_health","duration: 3");result(1,1)
    if name=="instant_infinite":contains(e,"instant_health","duration: -1");result(1,1)
    if name in ("same","shorter","clear_missing","clear_empty","clear_server","nonliving","nonliving_clear","missing","immune"):
        result(0,0);assert state["#after"]==1,(name,state)
    if name=="extend":contains(e,"duration: 200");result(1,1)
    if name=="visibility":contains(e,"duration: 200");result(1,1)
    if name=="stronger":contains(e,"amplifier: 1","hidden_effect","duration: 200");result(1,1)
    if name=="weaker":contains(e,"amplifier: 1","hidden_effect","duration: 200")
    if name=="clear_one":contains(e,"invisibility");assert "speed" not in e;result(1,1)
    if name in ("clear_all","clear_self"):assert state["effect1"] in (None,"[]"),(name,state);result(1,1)
    if name=="multi":
        for i in range(1,4):contains(state[f"effect{i}"],"speed","amplifier: 1","duration: 40")
        result(3,1)
    if name=="mixed":result(2,1);assert state["effect3"] in (None,"[]"),state
    if name=="multi_one":result(2,1)
    if name=="multi_clear":
        result(3,1);assert all(state[f"effect{i}"] in (None,"[]") for i in range(1,4)),state
    if name=="fanout":assert [state[f"fxout{i}"] for i in range(1,4)]==[1,1,1],state
    if name=="summon":contains(state["summoned"],"invisibility","duration: 40")
    if name in ("macro","repeat_site"):contains(e,"speed","amplifier: 1","duration: 40")
    if name=="live_targets":assert "invisibility" not in e and "invisibility" in state["effect2"],state;result(2,1)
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
            state=snap(c);r["cases"][name+"/full"]=state
            witness(name,state)
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout_name="grant_child" if name=="repeat_site" else name
                layout=c.command(f"functioncompiler coverage fc_ir:ir075_{layout_name} 0");r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "effect_terminal=-" not in layout,(name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name=="multi":assert m["instances"]==m["changed"]==3 and m["trackers"]==1,m
                    if name=="mixed":assert m["living"]==3 and m["nonliving"]==1 and m["changed"]==2,m
                    if name=="same":assert m["changed"]==1 and m["errors"]==1 and m["elided"]==2,m
                    if name=="missing":assert m["resolved"]==0 and m["errors"]==1,m
                else:
                    assert "effect_terminal=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
            ("same","stronger","clear_one","multi","mixed","fanout","guard","nested","repeat_site")
            for q in (1,2,3,4,5,6,8,12,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("multi","fanout","guard","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","guard","nested") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("default","multi","clear_one","missing") for q in (4,12,65536)]
        for name,n,g,q,limit,callback in scenarios:
            reset(c,n,g)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{g}/{q}/{limit}/{callback}"]=snap(c)
        # Actual ticks expose hidden-effect restoration and finite expiry.
        reset(c);invoke(c,"stronger")
        r["cases"]["expiry/0"]=snap(c)
        previous.step(c,20)
        state=snap(c);r["cases"]["expiry/20"]=state
        assert "duration: 180" in state["effect1"] and "amplifier: 1" not in state["effect1"],state
        previous.step(c,180)
        state=snap(c);r["cases"]["expiry/200"]=state
        assert state["effect1"] in (None,"[]"),state
        reset(c);invoke(c,"instant_explicit");previous.step(c,3)
        state=snap(c);r["cases"]["instant/3"]=state
        assert state["effect1"] in (None,"[]") and float(state["health1"].rstrip("f"))>5,state
        reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir075_default").lower()
        r["cases"]["trace"]=snap(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1 and "speed" in effects(c,A)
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
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir075_changed"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR075_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r
def listener_run(arm):
    roots={
      "ir075_trigger":[give(A,"speed","2"),"scoreboard players set #ir013_trigger fc_ir 1",STORE+give(A,"speed","2")],
      "ir075_cascade":[give(A,"speed","2"),"scoreboard players set #ir014_chain fc_ir 1",STORE+clear(A,"speed")],
      "ir075_drop":[give(A,"speed","2"),"scoreboard players set #ir014_drop fc_ir 1",STORE+give(A,"speed","2")],
      "ir075_recreate":[give(A,"speed","2"),"scoreboard players set #ir014_recreate fc_ir 1",STORE+give(ALL,"invisibility","2")],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append(give(A,"speed","10"))
    children["ir014_inject_second"].append(clear(A,"speed"))
    children["ir014_inject_drop"].append(clear(A,"speed"))
    children["ir014_inject_recreate"].append(f"tag {A} remove fc075_active")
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
                    if name=="ir075_trigger":assert "duration: 200" in state["effect1"] and state["#success"]==0,state
                    if name=="ir075_cascade":assert state["effect1"] in (None,"[]") and state["#success"]==0,state
                    if name=="ir075_drop":assert "duration: 40" in state["effect1"] and state["#success"]==1,state
                    if name=="ir075_recreate":assert "invisibility" not in state["effect1"] and "invisibility" in state["effect2"] and state["#result"]==2,state
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["changed"]>0 and r["metrics"]["errors"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR075_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    roots={"ir075_"+k:v for k,v in ROOTS.items()}
    assert not roots.keys() & CHILDREN.keys()
    base.FUNCTIONS=roots|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    result={"status":"started","arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            row=(listener_run if listener else run)(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            expected=canonical_cases(ref);actual=canonical_cases(row["cases"])
            assert actual==expected,(arm,[(k,v,actual.get(k)) for k,v in expected.items() if actual.get(k)!=v][:8])
            row["raw_order_only_differences"]=sum(row["cases"].get(k)!=v for k,v in ref.items())
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
