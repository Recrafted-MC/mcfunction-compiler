#!/usr/bin/env python3
"""IR072 general scoreboard leaves, actual native rows, order and trigger state."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_reentrant as reentrant
import ci_typed_ir071_tags as previous
from ci_typed_ir065_coverage import parse,Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-072"
ARMS=previous.ARMS
KEYS=("lowered","entered","fallbacks","queued","skipped","leaf","success","errors","set","add","remove","operation","reset","reset_all","enable","resolved","single","multi","targets","operands","applied","unlocked","elided","trackers")
ALL="@e[type=minecraft:marker,tag=fc061_marker,sort=nearest]"
ACTIVE=prior.SEL
ONE="@e[tag=fc061_1,limit=1]"
AFTER="scoreboard players add #after fc_ir 1"
STORE=previous.STORE
OBJ="fc_test"
ROOTS={
 "dollar_set":[STORE+"scoreboard players set $offset fc_test 10"],
 "dollar_zero":[STORE+"scoreboard players set $offset fc_test 0"],
 "dollar_op":[STORE+"scoreboard players operation #temp fc_test += $offset fc_test"],
 "named":["scoreboard players set fc072Offline fc_test 19"],
 "multi_set":[STORE+f"scoreboard players set {ALL} fc_test 7"],
 "multi_zero":[STORE+f"scoreboard players set {ALL} fc_test 0"],
 "multi_add":[STORE+f"scoreboard players add {ALL} fc_test 5"],
 "multi_remove":[STORE+f"scoreboard players remove {ALL} fc_test 2"],
 "multi_op":[STORE+f"scoreboard players operation #temp fc_test += {ALL} fc_test"],
 "cartesian":[STORE+f"scoreboard players operation {ALL} fc_test += {ALL} fc_test"],
 "swap":[STORE+f"scoreboard players operation {ALL} fc_test >< $offset fc_test"],
 "divide":[STORE+f"scoreboard players operation #temp fc_test /= {ALL} fc_test",AFTER],
 "divide_partial":[STORE+f"scoreboard players operation #temp fc_test /= {ALL} fc_test",AFTER],
 "modulo":[STORE+f"scoreboard players operation #temp fc_test %= {ALL} fc_test"],
 "minimum":[STORE+f"scoreboard players operation {ALL} fc_test < $offset fc_test"],
 "maximum":[STORE+f"scoreboard players operation {ALL} fc_test > $offset fc_test"],
 "reset":[STORE+"scoreboard players reset #temp fc_test"],
 "reset_missing":[STORE+"scoreboard players reset #absent fc_test"],
 "reset_all":[STORE+"scoreboard players reset #temp"],
 "reset_multi":[STORE+f"scoreboard players reset {ALL} fc_test"],
 "reset_readonly":[STORE+"scoreboard players reset #temp fc_ro"],
 "wildcard":[STORE+"scoreboard players add * fc_test 1"],
 "wildcard_reset":[STORE+"scoreboard players reset * fc_test"],
 "enable":[STORE+"scoreboard players enable #temp fc_trigger"],
 "enable_again":[STORE+"scoreboard players enable #temp fc_trigger",AFTER],
 "enable_multi":[STORE+f"scoreboard players enable {ALL} fc_trigger"],
 "enable_mixed":[STORE+f"scoreboard players enable {ALL} fc_trigger"],
 "enable_wrong":[STORE+"scoreboard players enable #temp fc_test",AFTER],
 "missing_obj":[STORE+"scoreboard players set $offset fc_absent 1",AFTER],
 "missing_operand_obj":[STORE+"scoreboard players operation $offset fc_test += #temp fc_absent",AFTER],
 "readonly":[STORE+"scoreboard players set $offset fc_ro 1",AFTER],
 "empty_target":[STORE+"scoreboard players set @e[tag=fc072_absent] fc_test 1",AFTER],
 "empty_source":[STORE+"scoreboard players operation $offset fc_test += @e[tag=fc072_absent] fc_test",AFTER],
 "no_self":[STORE+"scoreboard players reset @s fc_test",AFTER],
 "self_reset":["scoreboard players reset @s fc_test"],
 "live_filter":[f"scoreboard players set {ALL} fc_test 7","scoreboard players add @e[tag=fc061_marker,scores={fc_test=7}] fc_test 2"],
 "guard":["execute if score #gate fc_ir matches 1 run scoreboard players reset #temp fc_test",AFTER],
 "fanout":[f"execute positioned 0 64 0 as {ACTIVE} store result score @s fc_out run scoreboard players reset @s fc_test",AFTER],
 "nested":["execute if score #gate fc_ir matches 1 run execute positioned 0 64 0 run scoreboard players set $offset fc_test 13"],
 "summon":["execute positioned 1 64 1 summon minecraft:marker run scoreboard players reset @s fc_test"],
 "macro":["$scoreboard players set $offset fc_test $(value)"],
 "census":["scoreboard players reset #temp fc_test","scoreboard players set #calls fc_ir 1"],
 "get":["scoreboard players get #temp fc_test"],
 "return_suffix":["return run scoreboard players reset #temp fc_test",AFTER],
 "unknown_prefix":["execute if function fc_ir:ir072_yes run scoreboard players reset #temp fc_test",AFTER],
}
EXCLUDED={"get","return_suffix","unknown_prefix"}
CHILDREN={"ir072_yes":["return 1"]}
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return previous.options(arm)|{"FC_TYPED_IR_TAG_MUTATIONS":str(arm!="native").lower(),
        "FC_TYPED_IR_GENERAL_SCORE":str(active(arm)).lower()}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir072_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def setup(c):
    prior.establish(c)
    c.command("scoreboard objectives add fc_test dummy")
    c.command("scoreboard objectives add fc_other dummy")
    c.command("scoreboard objectives add fc_trigger trigger")
    c.command("scoreboard objectives add fc_ro health")
def reset(c,name,n=3,gate=1):
    prior.reset(c,n,gate)
    c.command("kill @e[type=minecraft:marker,tag=!fc061_marker]")
    c.command("scoreboard players reset * fc_test")
    c.command("scoreboard players reset * fc_other")
    c.command("scoreboard players reset * fc_trigger")
    for i in range(1,4):
        c.command(f"scoreboard players set @e[tag=fc061_{i},limit=1] fc_test {i}")
    c.command("scoreboard players set #temp fc_test 12")
    c.command("scoreboard players set #temp fc_other 41")
    c.command("scoreboard players set $offset fc_test 10")
    if name=="divide_partial":
        c.command("scoreboard players set @e[tag=fc061_1] fc_test 2")
        c.command("scoreboard players set @e[tag=fc061_2] fc_test 0")
    if name=="enable_again":c.command("scoreboard players enable #temp fc_trigger")
    if name=="enable_mixed":c.command(f"scoreboard players enable {ONE} fc_trigger")
def snap(c,name):
    r=prior.snapshot(c)
    for h in ("#temp","$offset","fc072Offline","#absent"):
        r[h]=prior.score(c,h,OBJ)
    r["other"]=prior.score(c,"#temp","fc_other")
    for i in range(1,4):
        r[f"entity{i}"]=prior.score(c,f"@e[tag=fc061_{i},limit=1]",OBJ)
    if name.startswith("enable"):
        # Native independent probe: report how many holders still needed
        # enabling. Run only after capturing original result/success stores.
        selector=ALL if name in ("enable_multi","enable_mixed") else "#temp"
        c.command(f"execute store result score #probe fc_ir run scoreboard players enable {selector} fc_trigger")
        r["still_locked"]=prior.score(c,"#probe")
    return r
def invoke(c,name,callback=False):
    target="function fc_ir:ir072_"+name+(" {value:23}" if name=="macro" else "")
    if name=="self_reset":target=f"execute as {ONE} run "+target
    if callback:target=STORE+target
    return c.command(target)
def conservation(m):
    assert m["leaf"]==sum(m[k] for k in ("set","add","remove","operation","reset","reset_all","enable")),m
    assert m["leaf"]==m["success"]+m["errors"] and m["queued"]>=m["leaf"],m
    assert m["resolved"]==m["single"]+m["multi"] and m["resolved"]<=m["leaf"],m
    assert m["applied"]<=m["targets"] and m["elided"]<=m["single"],m
    assert m["unlocked"]<=m["applied"],m
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"witnesses":{},"layouts":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        setup(c)
        for name in ROOTS:
            reset(c,name)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snap(c,name);r["cases"][name+"/full"]=state
            expected={"dollar_set":{"$offset":10,"#result":10},"dollar_zero":{"$offset":0},
                "dollar_op":{"#temp":22,"#result":22},"named":{"fc072Offline":19},
                "multi_set":{"entity1":7,"entity2":7,"entity3":7,"#result":21},
                "multi_add":{"entity1":6,"entity2":7,"entity3":8,"#result":21},
                "multi_remove":{"entity1":-1,"entity2":0,"entity3":1,"#result":0},
                "multi_op":{"#temp":18,"#result":18},
                "divide_partial":{"#temp":6,"#result":0,"#success":0,"#after":1},
                "reset":{"#temp":None,"#result":1,"other":41},
                "reset_missing":{"#absent":None,"#result":1},
                "reset_all":{"#temp":None,"other":None,"#result":1},
                "reset_multi":{"entity1":None,"entity2":None,"entity3":None,"#result":3},
                "enable":{"#result":1,"#success":1,"still_locked":0},
                "enable_again":{"#result":0,"#success":0,"still_locked":0},
                "enable_multi":{"#result":3,"#success":1,"still_locked":0},
                "enable_mixed":{"#result":2,"#success":1,"still_locked":0},
                "enable_wrong":{"#result":0,"#success":0,"still_locked":1},
                "empty_target":{"#result":0,"#success":0,"#after":1},
                "empty_source":{"#result":0,"#success":0,"#after":1},
                "no_self":{"#result":0,"#success":0,"#after":1},
                "self_reset":{"entity1":None,"entity2":2,"entity3":3},
                "live_filter":{"entity1":9,"entity2":9,"entity3":9},
                "macro":{"$offset":23}}
            if name in expected:assert all(state[k]==v for k,v in expected[name].items()),(name,state,expected[name])
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                layout=c.command(f"functioncompiler coverage fc_ir:ir072_{name} 0");r["layouts"][name]=layout
                if active(arm) and name not in EXCLUDED:
                    assert "outcome=COMPOSITIONAL_PLAN" in layout and "general_score=-" not in layout,(name,layout)
                    assert m["entered"]>0 and m["leaf"]>0,(name,m)
                    conservation(m)
                    if name=="reset":assert m["elided"]==1 and m["reset"]==1,m
                    if name=="enable_again":assert m["errors"]==1 and m["unlocked"]==0,m
                    if name=="enable_mixed":assert m["unlocked"]==2 and m["multi"]==1,m
                    if name=="divide_partial":assert m["errors"]==1,m
                else:
                    assert "general_score=-" in layout,(name,layout)
                    assert not any(m.values()),(name,m)
        scenarios=[(name,3,1,q,65536,False) for name in
            ("dollar_op","multi_set","cartesian","swap","divide_partial","reset_multi","enable_mixed","fanout","guard","nested")
            for q in (1,2,3,4,5,6,8,12,32,65536)]
        scenarios += [(name,n,g,65536,65536,False) for name in ("guard","fanout","nested") for n,g in ((0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,65536,l,False) for name in ("fanout","guard","nested") for l in (1,2,3,4)]
        scenarios += [(name,3,1,q,65536,True) for name in ("dollar_set","reset","enable_mixed") for q in (4,12,65536)]
        for name,n,g,q,fork_limit,callback in scenarios:
            reset(c,name,n,g)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {fork_limit}")
            invoke(c,name,callback)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{g}/{q}/{fork_limit}/{callback}"]=snap(c,name)
        reset(c,"reset")
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir072_reset").lower()
        r["cases"]["trace"]=snap(c,"reset")
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c,"census")
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"census")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#temp",OBJ) is None and prior.score(c,"#calls")==1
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
        assert d["boundary"]==2 and d["native"]==0 and census["runtime_deltas"]["ir072_reset"]==1,(d,census["runtime_deltas"])
    elif arm=="control":assert d["boundary"]==1 and d["native"]==1,d
    else:assert d["native"]==2,d
    r["census_witness"]=d
    print("IR072_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r
def listener_run(arm):
    roots={
      "ir072_trigger":[f"scoreboard players set {ALL} fc_test 2","scoreboard players set #ir013_trigger fc_ir 1","scoreboard players operation $offset fc_test += #ir013_mark fc_ir"],
      "ir072_cascade":["scoreboard players set $offset fc_test 1","scoreboard players set #ir014_chain fc_ir 1","scoreboard players operation $offset fc_test += #ir014_marker fc_ir"],
      "ir072_drop":["scoreboard players reset #temp fc_test","scoreboard players set #ir014_drop fc_ir 1","scoreboard players operation $offset fc_test += #ir014_input fc_aux"],
      "ir072_recreate":["scoreboard players reset #temp fc_test","scoreboard players set #ir014_recreate fc_ir 1","scoreboard players operation $offset fc_test += #ir014_input fc_aux"],
    }
    children={k:v.copy() for k,v in reentrant.CHILDREN.items()}
    children["ir013_injected"].append("scoreboard players add $offset fc_test 7")
    children["ir014_inject_second"].append("scoreboard players reset #temp fc_test")
    children["ir014_inject_recreate"].append(f"scoreboard players set {ALL} fc_test 9")
    base.FUNCTIONS=roots|children
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native");r={"arm":arm,"cases":{}}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        setup(c)
        for name in roots:
            for q in (1,2,3,4,5,6,8,12,16,32,65536):
                reentrant.reset(c);reset(c,name)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)|snap(c,name)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:assert state["injections"]>0,(name,state)
        if arm!="native":
            r["metrics"]=metrics(c);conservation(r["metrics"])
            if active(arm):assert r["metrics"]["applied"]>0 and r["metrics"]["multi"]>0 and r["metrics"]["single"]>0,r
            else:assert not any(r["metrics"].values()),r
        print("IR072_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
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
    roots={"ir072_"+k:v for k,v in ROOTS.items()}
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
