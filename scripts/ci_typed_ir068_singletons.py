#!/usr/bin/env python3
"""Native differential and actual deferred singleton witnesses (no timing)."""
import json
import os
import sys
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_terminals as term
import ci_typed_ir063_reentrant as reentrant
from ci_typed_ir065_coverage import flags, parse, Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-068"
ARMS=("native","control","interpreter","bytecode")
KEYS=("lowered","bare","guarded","entered","fallbacks","queued","leaf","direct","leaf_fallbacks","mutations","binaries","errors")
GUARD="execute if score #gate fc_ir matches 1 "
ROOTS={
    "set":["scoreboard players set #x fc_ir -8"],
    "add":["scoreboard players add #x fc_ir 3"],
    "remove":["scoreboard players remove #x fc_ir 2"],
    "overflow":["scoreboard players add #max fc_ir 1"],
    "self":["scoreboard players add @s fc_ir 3"],
    "missing":["scoreboard players add #x fc_absent 3"],
    "readonly":["scoreboard players add #x fc_readonly 3"],
    "missing_operand":["scoreboard players operation #x fc_ir += #y fc_absent"],
    "absent_rows":["scoreboard players operation #new fc_ir += #absent fc_ir"],
    "zero_divisor":["scoreboard players operation #new fc_ir /= #zero fc_ir"],
    "zero_modulo":["scoreboard players operation #new fc_ir %= #zero fc_ir"],
    "guard":[GUARD+"run scoreboard players add #x fc_ir 3"],
    "compound":[GUARD+"if score #gate fc_ir matches 1.. run scoreboard players add #x fc_ir 3"],
    "guard_missing":["execute if score #never fc_guard matches 1 run scoreboard players add #x fc_ir 3"],
    "guard_self":["execute if score @s fc_ir matches 2.. run scoreboard players add @s fc_ir 4"],
    "unsupported":["scoreboard players add @e[tag=fc061_marker] fc_ir 1"],
    "macro":["$scoreboard players add #x fc_ir $(delta)"],
    "child_barrier":["scoreboard players add #x fc_ir 1","function fc_ir:ir068_child","scoreboard players add #x fc_ir 2"],
    "return_barrier":["scoreboard players add #x fc_ir 1","return 7","scoreboard players add #x fc_ir 100"],
    "recreate":["scoreboard players add #x fc_aux 3","scoreboard objectives remove fc_aux","scoreboard objectives add fc_aux dummy","scoreboard players add #x fc_aux 5"],
    "region":["scoreboard players add #x fc_ir 1","scoreboard players add #x fc_ir 2"],
    "tail":["scoreboard players add #x fc_ir 1"]*65,
    "witness":["scoreboard players add #x fc_ir 1","data modify storage fc_ir:args value set value 9",GUARD+"run scoreboard players add #x fc_ir 2"],
}
for name,op in (("assign","="),("plus","+="),("minus","-="),("multiply","*="),("divide","/="),("modulo","%="),("min","<"),("max",">"),("swap","><")):
    ROOTS[name]=[f"scoreboard players operation #x fc_ir {op} #y fc_ir"]
ROOTS["alias"]=["scoreboard players operation #x fc_ir += #x fc_ir"]
CHILDREN={"ir068_child":["scoreboard players add #x fc_ir 4"]}
FULL={"set":{"#x":-8},"add":{"#x":-4},"remove":{"#x":-9},"overflow":{"#max":-2147483648},
      "guard":{"#x":-4},"compound":{"#x":-4},"guard_missing":{"#x":-7},"macro":{"#x":-2},
      "child_barrier":{"#x":0},"return_barrier":{"#x":-6},"region":{"#x":-4},"tail":{"#x":58},
      "recreate":{"aux_exists":True,"aux":5},"witness":{"#x":-4},"alias":{"#x":-14},
      "assign":{"#x":3},"plus":{"#x":-4},"minus":{"#x":-10},"multiply":{"#x":-21},
      "divide":{"#x":-3},"modulo":{"#x":2},"min":{"#x":-7},"max":{"#x":3},"swap":{"#x":3,"#y":-7}}
QUOTAS=(1,2,3,4,5,6,8,12,16,32,64,65,66,67,68,65536)
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    return flags("native" if arm=="native" else "consolidated","fc_ir")|{
        "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if arm!="native" else "",
        "FC_TYPED_IR_RETURN_TRANSFER":str(arm!="native").lower(),
        "FC_TYPED_IR_STANDALONE_TERMINALS":str(active(arm)).lower(),
        "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true"}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir068_"+k) for k in KEYS}
def delta(a,b):return {k:b[k]-a[k] for k in a}
def reset(c,n=3,gate=1):
    term.reset(c,n,gate)
    c.command("scoreboard players reset #never fc_guard")
def invoke(c,name,mode="plain"):
    target="function fc_ir:ir068_"+name+(" {delta:5}" if name=="macro" else "")
    if mode=="self":target=f"execute positioned 0 64 0 as {prior.SEL} run "+target
    if mode=="callback":target="execute store result score #result fc_ir store success score #success fc_ir run "+target
    return c.command(target)
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"status":"started","cases":{},"layouts":{},"witnesses":{}}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c);c.command("scoreboard objectives add fc_readonly health")
        for name in ROOTS:
            reset(c)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=term.snapshot(c);r["cases"][name+"/full"]=state
            assert all(state[k]==v for k,v in FULL.get(name,{}).items()),(name,state)
            if arm!="native":
                m=delta(before,metrics(c));r["witnesses"][name]=m
                index=64 if name=="tail" else 0
                layout=c.command(f"functioncompiler coverage fc_ir:ir068_{name} {index}")
                r["layouts"][name]=layout
                if active(arm) and name not in ("region","unsupported"):
                    assert "standalone=true" in layout,(name,layout)
                elif not active(arm) or name in ("region","unsupported"):
                    assert "standalone=false" in layout,(name,layout)
                if active(arm) and name in ("set","add","remove","assign","plus","guard","compound","overflow","macro"):
                    assert m["entered"]==m["queued"]==m["leaf"]==m["direct"]==1,(name,m)
                if active(arm) and name in ("missing","readonly","missing_operand","self"):
                    assert m["leaf"]==m["leaf_fallbacks"]==1 and m["direct"]==0,(name,m)
                if active(arm) and name in ("zero_divisor","zero_modulo"):
                    assert m["leaf"]==m["direct"]==m["errors"]==1,(name,m)
                if active(arm) and name=="guard_missing":
                    assert m["entered"]==1 and m["queued"]==m["leaf"]==0,(name,m)
                if not active(arm):assert not any(m.values()),(name,m)
        # Preserve the existing mixed-region layout and explicit direct rejection.
        if arm!="native":
            raw=c.command("functioncompiler ir016 fc_ir:ir068_tail")
            assert "direct_candidate=false" in raw and ("J1:64" in raw or "I1:64" in raw),raw
            assert stat(c.command("functioncompiler ir008"),"direct_function_executed")==0
        scenarios=[(name,3,1,q,"plain",65536) for name in
                   ("add","guard","compound","zero_divisor","child_barrier","return_barrier","recreate","tail","witness") for q in QUOTAS]
        scenarios += [(name,n,g,65536,"self",65536) for name in ("self","guard_self","guard","compound") for n,g in ((0,1),(1,1),(3,1),(3,0))]
        scenarios += [(name,3,0,65536,"plain",65536) for name in ("guard","compound")]
        scenarios += [(name,3,1,q,"callback",65536) for name in ("add","guard","zero_divisor","missing","return_barrier") for q in (2,4,8,65536)]
        scenarios += [(name,3,1,65536,"plain",limit) for name in ("add","guard","compound") for limit in (1,2)]
        for name,n,gate,q,mode,limit in scenarios:
            reset(c,n,gate)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name,mode)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"{name}/{n}/{gate}/{q}/{mode}/{limit}"]=term.snapshot(c)
        reset(c)
        before=metrics(c) if arm!="native" else None
        assert "trace" in c.command("debug function fc_ir:ir068_add").lower()
        r["cases"]["trace"]=term.snapshot(c)
        if active(arm):
            m=delta(before,metrics(c));assert m["fallbacks"]==1 and m["leaf"]==0,m
        reset(c)
        b=Boundary(c,arm);assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        invoke(c,"witness");assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert prior.score(c,"#x")==-4
        if arm!="native":
            r["metrics"]=metrics(c)
            m=r["metrics"]
            assert m["leaf"]==m["direct"]+m["leaf_fallbacks"],m
            assert m["direct"]==m["mutations"]+m["binaries"],m
            if active(arm):assert all(m[k]>0 for k in KEYS),m
        r["status"]="accepted"
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        dest=OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log")
        (OUT/"native.server.log").replace(dest)
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
    census=parse(dest.read_text(errors="replace"),"fc_ir")
    d=census["summary"]["dynamic"];assert d["visits"]==3 and d["native_ambiguous"]==0,(arm,d)
    if active(arm):
        assert d["native"]==1 and d["boundary"]==2 and census["runtime_deltas"]["ir068_direct"]==2,(d,census["runtime_deltas"])
    else:assert d["native"]==3,d
    r["census_witness"]=d
    print("IR068_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics"),"census":d}),flush=True)
    return r

def reentrant_run(arm):
    roots={
        "ir068_trigger":["scoreboard players set #ir013_trigger fc_ir 1","data modify storage fc_ir:args value set value 9","scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
        "ir068_cascade":["scoreboard players set #ir014_chain fc_ir 1","data modify storage fc_ir:args value set value 9","scoreboard players operation #seen fc_ir = #ir014_marker fc_ir"],
        "ir068_replace":["scoreboard players set #ir014_recreate fc_ir 1","data modify storage fc_ir:args value set value 9","scoreboard players operation #seen fc_ir = #ir014_input fc_aux"],
        "ir068_drop":["scoreboard players set #ir014_drop fc_ir 1","data modify storage fc_ir:args value set value 9","scoreboard players add #ir014_input fc_aux 3"],
        "ir068_fanout":[f"execute positioned 0 64 0 as {prior.SEL} run function fc_ir:ir068_trigger"],
    }
    base.FUNCTIONS=roots|reentrant.CHILDREN
    base.options=lambda _:options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true","FC_IR065_CENSUS":"false"}
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"status":"started"}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        prior.establish(c)
        for name in roots:
            for q in (1,2,3,4,5,6,7,8,10,12,16,32,65536):
                reentrant.reset(c);before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=reentrant.snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:assert state["injections"]>0,(name,state)
        if arm!="native":
            r["metrics"]=metrics(c)
            if active(arm):assert r["metrics"]["direct"]>0 and r["metrics"]["leaf_fallbacks"]>0,r["metrics"]
            else:assert not any(r["metrics"].values()),r["metrics"]
        r["status"]="accepted"
        print("IR068_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"metrics":r.get("metrics")}),flush=True)
        return r
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").replace(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")

def main():
    global OUT
    listener=len(sys.argv)>1 and sys.argv[1]=="reentrant"
    if listener:OUT=OUT.with_name(OUT.name+"-REENTRANT")
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT;base.FUNCTIONS={"ir068_"+k:v for k,v in ROOTS.items()}|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    result={"status":"started","arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            row=(reentrant_run if listener else run)(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:10])
        result["status"]="accepted"
    except BaseException as error:
        result.update(status="invalid",error=repr(error));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
