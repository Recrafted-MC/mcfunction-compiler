#!/usr/bin/env python3
"""IR059: ordinary and macro functions through one detached typed front end.
Real production build, native state oracle; not a CPU campaign.
"""
import json
import os
import ci_typed_ir017 as base
from ci_typed_ir013 import stat

OUT=base.ROOT/"build/reports/COMPILER-IR-059-UNIFIED"
base.OUT=OUT
base.FUNCTIONS={
    "ir059_plain":[
        "scoreboard players set #x fc_ir 2",
        "scoreboard players add #x fc_ir 3",
        "execute if score #x fc_ir matches 5 run scoreboard players add #y fc_ir 7",
        "execute if score #x fc_ir matches 1..10 if score #x fc_ir matches 0..20 run scoreboard players add #y fc_ir 2",
        "scoreboard players operation #x fc_ir += #y fc_ir",
        "data modify storage fc_ir:witness output set value 17",
        "scoreboard players add #x fc_ir 1",
        "scoreboard players add #y fc_ir 1",
    ],
    "ir059_macro":[
        "$scoreboard players set #x fc_ir $(value)",
        "$scoreboard players set #y fc_ir $(value)",
        "execute if score #x fc_ir matches 1.. run scoreboard players add #y fc_ir 2",
        "execute if score #x fc_ir matches 1.. if score #x fc_ir matches 0.. run scoreboard players add #x fc_ir 1",
        "scoreboard players operation #x fc_ir += #y fc_ir",
        "data modify storage fc_ir:witness output set value 23",
        "scoreboard players add #y fc_ir 1",
        "scoreboard players add #x fc_ir 1",
    ],
    "ir059_missing":[
        "$scoreboard players set #x fc_absent $(value)",
        "scoreboard players add #y fc_ir 1",
        "execute if score #x fc_absent matches 1.. run scoreboard players add #y fc_ir 100",
        "scoreboard players add #y fc_ir 2",
    ],
}
QUOTAS=(1,2,3,4,5,6,7,8,9,10,12,16,32,65536)

def reset(c):
    c.command("gamerule minecraft:max_command_sequence_length 65536")
    for h in ("#x","#y"):
        c.command(f"scoreboard players set {h} fc_ir 0")
    c.command("data modify storage fc_ir:witness output set value 0")

def snapshot(c):
    return {"x":base.nullable_score(c,"#x","fc_ir"),
            "y":base.nullable_score(c,"#y","fc_ir"),
            "storage":c.command("data get storage fc_ir:witness output")}

def call(c,command,quota=65536):
    reset(c)
    c.command(f"gamerule minecraft:max_command_sequence_length {quota}")
    c.command(command)
    c.command("gamerule minecraft:max_command_sequence_length 65536")
    return snapshot(c)

def typed_delta(c,command):
    before=c.command("functioncompiler ir008")
    state=call(c,command)
    after=c.command("functioncompiler ir008")
    return state,stat(after,"executed_steps")-stat(before,"executed_steps")

def run(arm):
    typed=arm!="native"
    unified=arm.startswith("unified")
    base.options=lambda _:{
        "FC_WRAPPER_PROBE":str(typed).lower(),
        "FC_TYPED_COMPILER_PROFILE":"validated" if typed else "",
        "FC_TYPED_IR_NAMESPACE":"fc_ir" if typed else "",
        "FC_TYPED_IR_MODE":"interpreted" if arm=="unified_interpreted" else "bytecode" if typed else "",
        "FC_TYPED_IR_UNIFIED":str(unified).lower(),
        "FC_TYPED_IR_DIAGNOSTICS":"true",
        "FC_SELECTIVE_MACRO_ARGUMENTS":str(typed).lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS_METRICS":"true",
        "FC_SCORE_ADD_PROTOTYPE":"false",
        "FC_FUSED_REGION_PROTOTYPE":"false",
        "FC_BYTECODE_REGION_PROTOTYPE":"false",
        "FC_TYPED_IR_DIRECT_FUNCTION":"false",
        "FC_TYPED_IR_CONTEXT_DISPATCH":"false",
    }
    p,c,l=base.start("native")
    try:
        status=c.command("functioncompiler status")
        assert "fixture_build=false" in status,status
        states={}
        for quota in QUOTAS:
            for name,cmd in [
                ("plain","function fc_ir:ir059_plain"),
                ("positive","function fc_ir:ir059_macro {value:3}"),
                ("negative","function fc_ir:ir059_macro {value:-2}"),
                ("missing_objective","function fc_ir:ir059_missing {value:3}"),
            ]:
                states[f"{name}/{quota}"]=call(c,cmd,quota)
        for i in (*range(12),0,7,11,0):
            states[f"churn/{len(states)}"]=call(c,f"function fc_ir:ir059_macro {{value:{i}}}")
        c.command("data modify storage fc_ir:args input set value {value:4,unused:[1,2,3]}")
        states["storage"]=call(c,"function fc_ir:ir059_macro with storage fc_ir:args input")
        states["missing_key"]=call(c,"function fc_ir:ir059_macro {unused:1}")
        states["invalid_expansion"]=call(c,'function fc_ir:ir059_macro {value:"bad"}')
        if typed:
            _,plain_steps=typed_delta(c,"function fc_ir:ir059_plain")
            _,macro_steps=typed_delta(c,"function fc_ir:ir059_macro {value:3}")
            assert plain_steps>0,(arm,plain_steps)
            print("IR059_COVERAGE "+json.dumps({"arm":arm,"plain_steps":plain_steps,"macro_steps":macro_steps}),flush=True)
            if unified:assert macro_steps>0,(arm,macro_steps)
            else:assert macro_steps==0,(arm,macro_steps)
            metrics=c.command("functioncompiler status")
            before=stat(metrics,"selective_macro_arguments_used")
            _,storage_steps=typed_delta(c,"function fc_ir:ir059_macro with storage fc_ir:args input")
            after=c.command("functioncompiler status")
            assert stat(after,"selective_macro_arguments_used")>before,after
            if unified:assert storage_steps>0,(arm,storage_steps)
        else:plain_steps=macro_steps=storage_steps=0
        # Reload invalidates the native template and its wrapper-owned derivative
        # cache; same tuple must execute the changed source, not the old plan.
        work=base.RUNS/"ci-ir017-native"
        path=work/"world/datapacks"/base.PACK/"data/fc_ir/function/ir059_macro.mcfunction"
        path.write_text("\n".join(base.FUNCTIONS["ir059_macro"]+["scoreboard players add #x fc_ir 19"])+"\n")
        c.command("reload")
        import time
        deadline=time.monotonic()+40
        # RCON reload may return before publication; observe marker via an
        # independent changed function rather than infer success from time.
        while True:
            state=call(c,"function fc_ir:ir059_macro {value:3}")
            if state["x"]==29:break # 3+1+(3+2)+1+19
            if time.monotonic()>=deadline:raise AssertionError(("reload",arm,state))
            time.sleep(.25)
        states["reloaded"]=state
        return {"arm":arm,"states":states,"plain_steps":plain_steps,
                "macro_steps":macro_steps,"storage_steps":storage_steps,
                "status":status,"diagnostic":c.command("functioncompiler ir008")}
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").rename(OUT/("reference-native.server.log" if arm=="native" else arm+".server.log"))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_") or k=="ORG_GRADLE_PROJECT_fcIntegrationFixtures":del os.environ[k]
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for arm in ("native","validated","unified_interpreted","unified_bytecode"):
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["states"]
            differences={k:{"native":v,"actual":row["states"].get(k)} for k,v in ref.items() if row["states"].get(k)!=v}
            assert not differences,(arm,differences)
            print("IR059_ARM "+json.dumps({k:v for k,v in row.items() if k in ("arm","plain_steps","macro_steps","storage_steps")}),flush=True)
        result["status"]="accepted"
        print("IR059_SUMMARY "+json.dumps({"status":"accepted","cases_per_arm":len(ref)}),flush=True)
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:
        (OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
