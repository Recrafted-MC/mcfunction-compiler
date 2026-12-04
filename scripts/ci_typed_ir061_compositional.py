#!/usr/bin/env python3
"""IR061: native differential of reusable ordered execute stages.
Production JAR, no fixture observer, no timing.
"""
import json
import os
import time
import ci_typed_ir017 as base
from ci_typed_ir013 import stat

OUT=base.ROOT/"build/reports/COMPILER-IR-061-COMPOSITIONAL"
SEL="@e[type=minecraft:marker,tag=fc061_active,sort=nearest]"
ROOTS={
    "ir061_mixed":[f"execute positioned 0 64 0 as {SEL} at @s if score @s fc_ir matches 2.. store result score @s fc_out run data get storage fc_ir:args value 1",
                   "scoreboard players add #after fc_ir 1"],
    "ir061_store_first":["execute store success score #success fc_ir positioned 0 64 0 if score #gate fc_ir matches 1 run data get storage fc_ir:args value 1",
                         "scoreboard players add #after fc_ir 1"],
    "ir061_order":[f"execute positioned 0 64 0 as {SEL} at @s run function fc_ir:ir061_child",
                   "scoreboard players add #after fc_ir 1"],
    "ir061_store_call":[f"execute positioned 0 64 0 as {SEL} store result score @s fc_out run function fc_ir:ir061_return",
                        "scoreboard players add #after fc_ir 1"],
    "ir061_double_store":[f"execute positioned 0 64 0 as {SEL} store success score @s fc_out store result score #result fc_ir run data get storage fc_ir:args value 1",
                          "scoreboard players add #after fc_ir 1"],
    "ir061_block":[f"execute positioned 0 64 0 as {SEL} at @s if block ~ ~ ~ minecraft:gold_block run tag @s add fc061_hit",
                   "scoreboard players add #after fc_ir 1"],
    "ir061_error":["execute store result score #bad fc_absent positioned 0 64 0 run scoreboard players add #calls fc_ir 100",
                   "scoreboard players add #after fc_ir 1"],
    "ir061_fork_error":[f"execute positioned 0 64 0 as {SEL} store result score @s fc_absent run scoreboard players add #calls fc_ir 100",
                        "scoreboard players add #after fc_ir 1"],
    "ir061_empty":[f"execute positioned 0 64 0 as {SEL} if score #gate fc_ir matches 1 store result score #result fc_ir run scoreboard players add #calls fc_ir 1",
                   "scoreboard players add #after fc_ir 1"],
    "ir061_opaque":[f"execute as {SEL} run return run function fc_ir:ir061_return",
                    "scoreboard players add #after fc_ir 100"],
    "ir061_single_store":["execute store result score #result fc_ir run data get storage fc_ir:args value 1"],
    "ir061_macro":["$execute positioned 0 64 0 if score #gate fc_ir matches $(gate) store result score #result fc_ir run data get storage fc_ir:args value 1"],
}
CHILDREN={
    "ir061_child":["scoreboard players operation #order fc_ir *= #ten fc_ir",
                   "scoreboard players operation #order fc_ir += @s fc_ir",
                   "scoreboard players add #calls fc_ir 1"],
    "ir061_return":["return 7"],
}
SCORES=("#after","#calls","#order","#result","#success")
QUOTAS=(1,2,3,4,5,6,7,8,10,12,16,24,32,65536)
SCENARIOS=[(name,n,gate) for name in ROOTS for n,gate in
           ((0,1),(1,1),(3,1),(3,0))]
def score(c,h,obj="fc_ir"):return base.nullable_score(c,h,obj)
def establish(c):
    c.command("forceload add 0 0")
    c.command("scoreboard objectives add fc_out dummy")
    c.command("kill @e[tag=fc061_marker]")
    deadline=time.monotonic()+20
    while True:
        c.command("setblock 1 64 1 minecraft:gold_block")
        c.command("execute store success score #ready fc_ir run execute if block 1 64 1 minecraft:gold_block")
        if score(c,"#ready")==1:break
        if time.monotonic()>deadline:raise AssertionError("chunk unavailable")
        time.sleep(.1)
    for i,x in enumerate((1,4,7),1):
        c.command(f"setblock {x} 64 1 minecraft:gold_block")
        c.command(f'summon minecraft:marker {x} 64 1 {{Tags:["fc061_marker","fc061_{i}"]}}')
        sel=f"@e[tag=fc061_{i},limit=1]"
        deadline=time.monotonic()+10
        while True:
            c.command("scoreboard players set #ready fc_ir 0")
            c.command(f"execute as {sel} run scoreboard players set #ready fc_ir 1")
            if score(c,"#ready")==1:break
            if time.monotonic()>deadline:raise AssertionError("marker unavailable")
            time.sleep(.1)
        c.command(f"scoreboard players set {sel} fc_ir {i}")
def reset(c,n,gate):
    c.command("gamerule minecraft:max_command_sequence_length 65536")
    c.command("gamerule minecraft:max_command_forks 65536")
    for h in SCORES:c.command(f"scoreboard players set {h} fc_ir 0")
    c.command("scoreboard players set #ten fc_ir 10")
    c.command(f"scoreboard players set #gate fc_ir {gate}")
    c.command("data modify storage fc_ir:args value set value 9")
    c.command("tag @e[tag=fc061_marker] remove fc061_active")
    c.command("tag @e[tag=fc061_marker] remove fc061_hit")
    c.command("scoreboard players set @e[tag=fc061_marker] fc_out -1")
    for i in range(1,n+1):c.command(f"tag @e[tag=fc061_{i}] add fc061_active")
def snapshot(c):
    out={h:score(c,h) for h in SCORES}
    for i in range(1,4):
        c.command(f"execute as @e[tag=fc061_{i},limit=1] run scoreboard players operation #probe fc_ir = @s fc_out")
        out[f"out{i}"]=score(c,"#probe")
        c.command("scoreboard players set #probe fc_ir 0")
        c.command(f"execute if entity @e[tag=fc061_{i},tag=fc061_hit] run scoreboard players set #probe fc_ir 1")
        out[f"hit{i}"]=score(c,"#probe")
    return out
def invoke(c,name):
    return c.command("function fc_ir:"+name+(" {gate:1}" if name=="ir061_macro" else ""))
def options(arm):
    typed=arm!="native"
    return {"FC_WRAPPER_PROBE":str(typed).lower(),
            "FC_TYPED_COMPILER_PROFILE":"validated" if typed else "",
            "FC_TYPED_IR_NAMESPACE":"fc_ir" if typed else "",
            "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if typed else "",
            "FC_TYPED_IR_UNIFIED":str(typed).lower(),
            "FC_TYPED_IR_COMPOSITIONAL":str(arm in ("interpreter","bytecode")).lower(),
            "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true",
            "FC_TYPED_IR_DIRECT_FUNCTION":"false","FC_TYPED_IR_CONTEXT_DISPATCH":"true",
            "FC_SELECTIVE_MACRO_ARGUMENTS":"true"}
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"layouts":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        establish(c)
        # Qualify admission before the lengthy state matrix, including the
        # actual scalar-context and store adapter. Record evidence on failure.
        if arm!="native":
            reset(c,3,1)
            invoke(c,"ir061_macro")
            for name in ROOTS:
                reply=c.command("functioncompiler coverage fc_ir:"+name+" 0")
                r["layouts"][name]=reply
            r["preflight_diagnostics"]=c.command("functioncompiler ir008")
            print("IR061_PREFLIGHT "+json.dumps({"arm":arm,"layouts":r["layouts"],
                       "diagnostics":r["preflight_diagnostics"]}),flush=True)
            if arm in ("interpreter","bytecode"):
                for name,reply in r["layouts"].items():
                    assert ("outcome=COMPOSITIONAL_PLAN" in reply)==(name!="ir061_opaque"),(name,reply)
                assert stat(r["preflight_diagnostics"],"ir061_entered")>0,r["preflight_diagnostics"]
        for name,n,gate in SCENARIOS:
            for quota in QUOTAS:
                reset(c,n,gate)
                c.command(f"gamerule minecraft:max_command_sequence_length {quota}")
                invoke(c,name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=snapshot(c)
                r["cases"][f"{name}/{n}/{gate}/{quota}"]=state
                if quota==65536 and n==3 and gate==1:
                    if name=="ir061_order":assert state["#order"]==123 and state["#calls"]==3,state
                    if name=="ir061_mixed":assert [state[f"out{i}"] for i in (1,2,3)]==[-1,9,9],state
                    if name=="ir061_store_call":assert [state[f"out{i}"] for i in (1,2,3)]==[7,7,7],state
                    if name=="ir061_double_store":assert state["#result"]==9 and all(state[f"out{i}"]==1 for i in (1,2,3)),state
        for limit in (1,2,3,4):
            reset(c,3,1)
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,"ir061_order")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"fork/{limit}"]=snapshot(c)
        reset(c,3,1)
        before=stat(c.command("functioncompiler ir008"),"ir061_fallbacks") if arm in ("interpreter","bytecode") else None
        answer=c.command("debug function fc_ir:ir061_order")
        assert "trace" in answer.lower(),answer
        r["cases"]["trace"]=snapshot(c)
        if arm in ("interpreter","bytecode"):
            r["trace_diagnostics"]=c.command("functioncompiler ir008")
            assert stat(r["trace_diagnostics"],"ir061_fallbacks")>before,(before,r["trace_diagnostics"])
        # An outer store produces a non-empty callback before the inner plan.
        reset(c,3,1)
        c.command("execute store result score #result fc_ir run function fc_ir:ir061_single_store")
        r["cases"]["callback"]=snapshot(c)
        if arm!="native":
            for name in ROOTS:
                reply=c.command("functioncompiler coverage fc_ir:"+name+" 0")
                r["layouts"][name]=reply
                if arm in ("interpreter","bytecode"):
                    assert ("outcome=COMPOSITIONAL_PLAN" in reply)==(name!="ir061_opaque"),(name,reply)
            d=c.command("functioncompiler ir008");r["diagnostics"]=d
            if arm in ("interpreter","bytecode"):
                for k in ("lowered","entered","fallbacks","debits","empty_debits","modifiers","multi_stages","errors","limit_errors","empty","ordinary","custom","sources"):
                    assert stat(d,"ir061_"+k)>0,(k,d)
                assert stat(d,"direct_function_executed")==0,d
            else:assert stat(d,"ir061_lowered")==0,d
        r["status"]="accepted"
        print("IR061_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"diagnostics":r.get("diagnostics"),"layouts":r["layouts"]}),flush=True)
        return r
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").rename(OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base.OUT=OUT;base.FUNCTIONS=ROOTS|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_") or k=="ORG_GRADLE_PROJECT_fcIntegrationFixtures":del os.environ[k]
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for arm in ("native","previous","interpreter","bytecode"):
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            diff={k:(v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v}
            assert row["cases"]==ref,(arm,list(diff.items())[:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
