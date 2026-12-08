#!/usr/bin/env python3
"""IR074: frozen-clock actual timer execution, queue ordering and live lookup."""
import json
import os
import sys
import time
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
import ci_typed_ir073_data as previous
from ci_typed_ir065_coverage import parse,Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-074"
ARMS=previous.ARMS
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","success","errors","replace","append","clear","lookups","ids","tags","submitted","replaced","cleared","zero","macro","missing_clear")
S="schedule function fc_ir:ir074_"
T="schedule function #fc_ir:ir074_"
C="schedule clear fc_ir:ir074_"
STORE=previous.STORE
DUE="execute store result score #due fc_ir store success score #success fc_ir run "
AFTER=previous.AFTER
ROOTS={
 "default":[DUE+S+"a 2t"],
 "replace":[S+"a 1t append",S+"a 3t append",DUE+S+"a 2t replace"],
 "append":[S+"a 1t append",DUE+S+"a 3t append"],
 "dedup":[S+"a 2t append",DUE+S+"a 2t append"],
 "order_same_tick":[S+"b 2t append",S+"a 2t append",S+"c 2t append"],
 "replace_order":[S+"a 2t append",S+"b 2t append",S+"a 2t replace"],
 "clear":[S+"a 1t append",S+"a 3t append",STORE+C+"a"],
 "clear_missing":[STORE+C+"a",AFTER],
 "clear_after_fire":[S+"a 1t",AFTER],
 "zero":[DUE+S+"a 0t",AFTER],
 "macro_reject":[DUE+S+"macro_body 1t",AFTER],
 "missing":[DUE+S+"absent_target 1t",AFTER],
 "missing_zero":[DUE+S+"absent_target 0t",AFTER],
 "tag":[DUE+T+"order 2t"],
 "tag_append":[T+"order 1t append",T+"order 3t append"],
 "id_tag":[S+"order 2t append",T+"order 2t append"],
 "clear_id_only":[S+"order 2t",T+"order 2t",STORE+C+"order"],
 "seconds":[DUE+S+"a 0.1s"],
 "rounded":[DUE+S+"a 1.6t"],
 "day":[DUE+S+"a 1d"],
 "large":[DUE+S+"a 2147483647t"],
 "guard":["execute if score #gate fc_ir matches 1 run "+S+"a 2t",AFTER],
 "fanout":[f"execute positioned 0 64 0 as {prior.SEL} run "+S+"a 2t append",AFTER],
 "sender":[f"execute as @e[tag=fc061_1,limit=1] at @s run "+S+"sender_child 2t"],
 "nested":["execute if score #gate fc_ir matches 1 run execute positioned 0 64 0 run "+S+"a 2t"],
 "summon":["execute positioned 1 64 1 summon minecraft:marker run "+S+"sender_child 2t"],
 "macro":["$"+S+"a $(delay)t append"],
 "reschedule":[S+"repeat_child 1t"],
 "census":[S+"a 2t","scoreboard players set #calls fc_ir 1"],
 "return_suffix":["return run "+S+"a 2t",AFTER],
 "unknown_prefix":["execute if function fc_ir:ir074_yes run "+S+"a 2t",AFTER],
 "reload":[S+"reload_body 3t",T+"reload_tag 3t"],
}
EXCLUDED={"return_suffix","unknown_prefix"}
CHILDREN={
 "ir074_a":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 1","scoreboard players add #fires fc_ir 1","execute store result score #last fc_ir run time query gametime"],
 "ir074_b":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 2","scoreboard players add #fires fc_ir 1","execute store result score #last fc_ir run time query gametime"],
 "ir074_c":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 3","scoreboard players add #fires fc_ir 1","execute store result score #last fc_ir run time query gametime"],
 "ir074_order":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players add #order fc_ir 4","scoreboard players add #fires fc_ir 1"],
 "ir074_sender_child":["scoreboard players add #fires fc_ir 1","execute if entity @s run scoreboard players set #entity_sender fc_ir 1"],
 "ir074_repeat_child":["scoreboard players add #fires fc_ir 1","execute if score #fires fc_ir matches ..2 run "+S+"repeat_child 1t"],
 "ir074_macro_body":["$scoreboard players set #order fc_ir $(v)"],
 "ir074_yes":["return 1"],
 "ir074_reload_body":["scoreboard players add #order fc_ir 100"],
 "ir074_reload_probe":["scoreboard players set #loaded fc_ir 1"],
}
TAGS={"ir074_order":["fc_ir:ir074_b","fc_ir:ir074_a"],"ir074_reload_tag":["fc_ir:ir074_a"]}
IDS=("a","b","c","order","sender_child","repeat_child","macro_body","reload_body")
original_fixture=base.fixture
def fixture(work):
    original_fixture(work)
    root=work/"world/datapacks"/base.PACK/"data/fc_ir/tags/function"
    root.mkdir(parents=True,exist_ok=True)
    for name,values in TAGS.items():(root/(name+".json")).write_text(json.dumps({"values":values}))
base.fixture=fixture
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return previous.options(arm)|{"FC_TYPED_IR_DATA_TERMINALS":str(arm!="native").lower(),
        "FC_TYPED_IR_SCHEDULE_TERMINALS":str(active(arm)).lower()}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir074_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
MOD=2147483647
def clock(c):
    c.command("execute store result score #clock fc_ir run time query gametime")
    return prior.score(c,"#clock")
def step(c,n=1):
    start=clock(c)
    reply=c.command(f"tick step {n}")
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        elapsed=(clock(c)-start)%MOD
        if elapsed==n:return
        assert elapsed<n,(reply,elapsed,n)
        time.sleep(.02)
    raise AssertionError(("tick step timeout",reply,start,clock(c)))
def setup(c):
    prior.establish(c)
    c.command("tick freeze")
    t=clock(c);time.sleep(.1);assert clock(c)==t,"game time not frozen"
def reset(c,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command("kill @e[type=minecraft:marker,tag=!fc061_marker]")
    # Clear ordinary IDs with native command. Tag events cannot be cleared
    # by the native IdentifierArgument, so all tag tests drain before reset.
    for name in IDS:c.command(C+name)
    for name in ("#due","#fires","#last","#entity_sender","#loaded"):
        c.command(f"scoreboard players set {name} fc_ir 0")
    return clock(c)
def snap(c,start):
    r=prior.snapshot(c)
    due=prior.score(c,"#due");last=prior.score(c,"#last")
    r.update(due=(due-start)%MOD if due else None,last=(last-start)%MOD if last else None,
        fires=prior.score(c,"#fires"),sender=prior.score(c,"#entity_sender"),
        elapsed=(clock(c)-start)%MOD)
    return r
def invoke(c,name,callback=False):
    target="function fc_ir:ir074_"+name+(" {delay:2}" if name=="macro" else "")
    if callback:target="execute store success score #success fc_ir run "+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==m["replace"]+m["append"]+m["clear"],m
    assert m["leaf"]==m["success"]+m["errors"] and m["queued"]>=m["leaf"],m
    assert m["lookups"]==m["replace"]+m["append"],m
    assert m["submitted"]==m["ids"]+m["tags"] and m["submitted"]<=m["success"],m
    assert m["zero"]+m["macro"]+m["missing_clear"]<=m["errors"],m
def reload_case(c,start):
    work=base.RUNS/"ci-ir017-native"/"world/datapacks"/base.PACK/"data/fc_ir"
    (work/"function/ir074_reload_body.mcfunction").write_text("scoreboard players add #order fc_ir 200\n")
    (work/"function/ir074_reload_probe.mcfunction").write_text("scoreboard players set #loaded fc_ir 2\n")
    (work/"tags/function/ir074_reload_tag.json").write_text(json.dumps({"values":["fc_ir:ir074_c"]}))
    c.command("reload")
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        c.command("function fc_ir:ir074_reload_probe")
        if prior.score(c,"#loaded")==2:break
        time.sleep(.1)
    else:raise AssertionError("reload completion not observed")
    assert clock(c)==start,"reload advanced frozen game time"
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"witnesses":{},"layouts":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        setup(c)
        for name in ROOTS:
            if name=="reload":continue # run after isolated pre-reload census
            start=reset(c)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            immediate=snap(c,start)
            frames=[]
            for _ in range(4):
                step(c);frames.append(snap(c,start))
            if name=="clear_after_fire":
                reply=c.command(STORE+C+"a")
                assert prior.score(c,"#success")==0,reply
            state=frames[-1];r["cases"][name+"/full"]={"immediate":immediate,"frames":frames}
            expected={"default":(1,1),"replace":(1,1),"append":(11,2),"dedup":(1,1),
                "order_same_tick":(213,3),"replace_order":(21,2),"clear":(0,0),"clear_missing":(0,0),
                "zero":(0,0),"macro_reject":(0,0),"missing":(0,0),"missing_zero":(0,0),
                "tag":(21,2),"tag_append":(2121,4),"id_tag":(421,3),"clear_id_only":(21,2),
                "seconds":(1,1),"rounded":(1,1),"day":(0,0),"large":(0,0),
                "guard":(1,1),"fanout":(1,1),"sender":(0,1),"nested":(1,1),"summon":(0,1),
                "macro":(1,1),"reschedule":(0,3),"census":(1,1),"return_suffix":(1,1),
                "unknown_prefix":(1,1),"reload":(2003,1),"clear_after_fire":(1,1)}
            assert (state["#order"],state["fires"])==expected[name],(name,state,expected[name])
            assert immediate["fires"]==0,(name,immediate)
            if name in ("default","replace","dedup","seconds","rounded"):assert immediate["due"]==2 and state["last"]==2,(name,immediate,state)
            if name=="append":assert immediate["due"]==3 and [f["fires"] for f in frames]==[1,1,2,2],frames
            if name=="clear":assert immediate["#result"]==2 and immediate["#success"]==1,immediate
            if name in ("zero","missing","missing_zero","macro_reject","clear_missing"):assert immediate["#success"]==0 and immediate["#after"]==1,(name,immediate)
            if name in ("sender","summon"):assert state["sender"]==0,state
            if name=="day":assert immediate["due"]==24000,immediate
            if name=="large":assert immediate["due"]==0,immediate
            if name=="reschedule":assert [f["fires"] for f in frames]==[1,2,3,3],frames
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout=c.command(f"functioncompiler coverage fc_ir:ir074_{name} 0");r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "schedule_terminal=-" not in layout,(name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name=="dedup":assert m["submitted"]==2,m
                    if name=="replace":assert m["replaced"]==2,m
                    if name=="clear":assert m["cleared"]==2,m
                    if name=="missing_zero":assert m["zero"]==0 and m["errors"]==1,m
                    if name=="zero":assert m["zero"]==1,m
                    if name=="macro_reject":assert m["macro"]==1,m
                else:
                    assert "schedule_terminal=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
            ("replace","append","dedup","order_same_tick","clear","guard","fanout","nested","reschedule")
            for q in (1,2,3,4,5,6,8,12,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("guard","fanout","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,limit,False) for name in ("fanout","guard","nested") for limit in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("default","clear","nested") for q in (4,12,65536)]
        for name,n,g,q,limit,callback in scenarios:
            start=reset(c,n,g)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            immediate=snap(c,start);step(c,4)
            r["cases"][f"{name}/{n}/{g}/{q}/{limit}/{callback}"]={"immediate":immediate,"final":snap(c,start)}
        start=reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir074_default").lower()
        step(c,4);r["cases"]["trace"]=snap(c,start)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        start=reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#calls")==1
        if arm!="native":
            m=metrics(c);r["metrics"]=m;conservation(m)
            if active(arm):
                for k in KEYS:assert m[k]>0,(k,m)
            else:assert not any(m.values()),m
            assert stat(c.command("functioncompiler ir008"),"direct_function_executed")==0
        step(c,4);assert prior.score(c,"#fires")==1
        # The existing census parser has one source-generation semantics.
        # Preserve the complete pre-reload log, then run a real reload test.
        l.flush()
        census_log=OUT/(arm+".pre-reload.log")
        census_log.write_text((OUT/"native.server.log").read_text(errors="replace"))
        start=reset(c)
        before=metrics(c) if arm!="native" else None
        invoke(c,"reload")
        immediate=snap(c,start)
        if arm!="native":
            r["layouts"]["reload"]=c.command("functioncompiler coverage fc_ir:ir074_reload 0")
            m=delta(before,metrics(c));r["witnesses"]["reload"]=m
            if active(arm):
                assert "outcome=COMPOSITIONAL_PLAN" in r["layouts"]["reload"] and "schedule_terminal=-" not in r["layouts"]["reload"],r["layouts"]["reload"]
                assert m["submitted"]==2 and m["ids"]==m["tags"]==1,m
                conservation(m)
            else:assert not any(m.values()),m
        reload_case(c,start)
        frames=[]
        for _ in range(4):step(c);frames.append(snap(c,start))
        assert immediate["fires"]==0 and frames[-1]["#order"]==2003 and frames[-1]["fires"]==1,(immediate,frames)
        r["cases"]["reload/full"]={"immediate":immediate,"frames":frames}
        if arm!="native":r["metrics"]=metrics(c);conservation(r["metrics"])
        r["status"]="accepted"
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        dest=OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log")
        (OUT/"native.server.log").replace(dest)
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
    census=parse(census_log.read_text(errors="replace"),"fc_ir");d=census["summary"]["dynamic"]
    assert d["visits"]==2 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir074_submitted"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR074_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r
def listener_run(arm):
    roots={
      "ir074_trigger":[S+"a 2t","scoreboard players set #ir013_trigger fc_ir 1",S+"b 2t append"],
      "ir074_cascade":[S+"a 2t","scoreboard players set #ir014_chain fc_ir 1",S+"b 2t append"],
      "ir074_drop":[S+"a 2t","scoreboard players set #ir014_drop fc_ir 1",S+"b 2t append"],
      "ir074_recreate":[S+"a 2t","scoreboard players set #ir014_recreate fc_ir 1",S+"b 2t append"],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append(S+"c 2t append")
    children["ir014_inject_second"].append(S+"c 2t append")
    children["ir014_inject_drop"].append(C+"a")
    children["ir014_inject_recreate"].append(S+"a 3t replace")
    base.FUNCTIONS=roots|CHILDREN|children
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        setup(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);start=reset(c)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                step(c,4)
                state=reentrant.snapshot(c)|snap(c,start)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:
                    assert state["injections"]>0,(name,state)
                    assert state["#order"]=={"ir074_trigger":132,"ir074_cascade":132,"ir074_drop":2,"ir074_recreate":21}[name],(name,state)
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["submitted"]>0 and r["metrics"]["cleared"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR074_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    roots={"ir074_"+k:v for k,v in ROOTS.items()}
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
