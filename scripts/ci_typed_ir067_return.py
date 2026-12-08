#!/usr/bin/env python3
"""IR067: native differential for explicit return transfer, not timing."""
import json
import os
import sys
from collections import Counter
import ci_typed_ir061_compositional as prior
from ci_typed_ir065_coverage import flags, parse, qualify, Boundary
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-067"
SEL=prior.SEL
DEAD="scoreboard players add #dead fc_ir 100"
CHILDREN={
    "ir067_child":["scoreboard players add #x fc_ir 3","return 7",DEAD],
    "ir067_fail_child":["scoreboard players add #x fc_ir 2","return fail",DEAD],
    "ir067_no_return":["scoreboard players add #x fc_ir 4"],
    "ir067_nested_child":["return run function fc_ir:ir067_child",DEAD],
    "ir067_macro_child":["$return $(value)",DEAD],
}
ROOTS={
    "ir067_value":["return -7",DEAD],
    "ir067_zero":["return 0",DEAD],
    "ir067_fail":["return fail",DEAD],
    "ir067_run_score":["return run scoreboard players add #x fc_ir 3",DEAD],
    "ir067_run_child":["return run function fc_ir:ir067_child",DEAD],
    "ir067_nested":["return run function fc_ir:ir067_nested_child",DEAD],
    "ir067_run_fail":["return run function fc_ir:ir067_fail_child",DEAD],
    "ir067_run_no_return":["return run function fc_ir:ir067_no_return",DEAD],
    "ir067_run_missing":["return run scoreboard players add #x fc_absent 3",DEAD],
    "ir067_guard_value":["execute if score #gate fc_ir matches 1 run return 7",DEAD],
    "ir067_guard_fail":["execute if score #gate fc_ir matches 1 run return fail",DEAD],
    "ir067_guard_run":["execute if score #gate fc_ir matches 1 run return run function fc_ir:ir067_child",DEAD],
    "ir067_guard_pair":["execute if score #gate fc_ir matches 1 if score #gate fc_ir matches 1.. run return run function fc_ir:ir067_child",DEAD],
    "ir067_inner_guard":["return run execute if score #gate fc_ir matches 1 run scoreboard players add #x fc_ir 3",DEAD],
    "ir067_fanout_value":[f"execute positioned 0 64 0 as {SEL} run return 8",DEAD],
    "ir067_fanout_run":[f"execute positioned 0 64 0 as {SEL} run return run scoreboard players add #x fc_ir 3",DEAD],
    "ir067_inner_fanout":[f"return run execute positioned 0 64 0 as {SEL} run scoreboard players add #x fc_ir 3",DEAD],
    "ir067_store":["execute store result score #inner fc_ir run return run function fc_ir:ir067_child",DEAD],
    "ir067_store_fail":["execute store success score #inner fc_ir run return fail",DEAD],
    "ir067_prefix_error":["execute store result score #inner fc_absent run return 7",DEAD],
    "ir067_outer_call":["function fc_ir:ir067_nested_child","scoreboard players add #after fc_ir 1"],
    "ir067_macro":["$execute if score #gate fc_ir matches 1 run return run function fc_ir:ir067_macro_child {value:$(value)}",DEAD],
    # Unknown custom prefix must retain the exact original entry.
    "ir067_opaque":["execute if function fc_ir:ir067_child run return 5",DEAD],
    "ir067_before_after":["scoreboard players add #x fc_ir 1","scoreboard players add #x fc_ir 2","return run function fc_ir:ir067_child",DEAD,"scoreboard players add #dead fc_ir 200"],
    "ir067_witness":["scoreboard players set #x fc_ir 2","execute if score #gate fc_ir matches 1 run return run scoreboard players add #x fc_ir 3",DEAD],
}
HOLDERS=("#x","#dead","#after","#inner","#result","#success")
QUOTAS=(1,2,3,4,5,6,7,8,12,16,32,65536)
# Broad quota truncation on representative forms; full execution for all.
QUOTA_ROOTS=("value","fail","run_score","nested","guard_run","guard_pair","inner_guard","fanout_run","store","before_after")
ARMS=("native","control","interpreter","bytecode")

def options(arm):
    return flags("native" if arm=="native" else "consolidated","fc_ir") | {
        "FC_TYPED_IR_MODE":"interpreted" if arm=="interpreter" else "bytecode" if arm!="native" else "",
        "FC_TYPED_IR_RETURN_TRANSFER":str(arm in ("interpreter","bytecode")).lower(),
        "FC_TYPED_IR_COVERAGE":"true","FC_TYPED_IR_DIAGNOSTICS":"true",
    }
def reset(c,n,gate):
    c.command("gamerule minecraft:max_command_sequence_length 65536")
    c.command("gamerule minecraft:max_command_forks 65536")
    for h in HOLDERS:c.command(f"scoreboard players set {h} fc_ir "+("-999" if h in ("#result","#success","#inner") else "0"))
    c.command(f"scoreboard players set #gate fc_ir {gate}")
    c.command("tag @e[tag=fc061_marker] remove fc061_active")
    for i in range(1,n+1):c.command(f"tag @e[tag=fc061_{i}] add fc061_active")
def invoke(c,name):
    return c.command("execute store result score #result fc_ir store success score #success fc_ir run function fc_ir:ir067_"+name+(" {value:11}" if name=="macro" else ""))
def snap(c):return {h:base.nullable_score(c,h,"fc_ir") for h in HOLDERS}
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir067_"+k) for k in ("lowered","entered","fallbacks","run","value","fail","empty_run","sources")}

def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    row={"arm":arm,"status":"started","cases":{},"witnesses":{},"layouts":{}}
    active=arm in ("interpreter","bytecode")
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        # Independent full-result witnesses, plus the differential below.
        expected={"value":{"#result":-7,"#dead":0},"zero":{"#result":0,"#dead":0},
                  "run_score":{"#x":3,"#result":3,"#dead":0},
                  "run_child":{"#x":3,"#result":7,"#dead":0},
                  "nested":{"#x":3,"#result":7,"#dead":0},
                  "outer_call":{"#x":3,"#after":1,"#dead":0},
                  "before_after":{"#x":6,"#result":7,"#dead":0}}
        scenarios=[(name,3,1,65536,65536) for name in (k.removeprefix("ir067_") for k in ROOTS)]
        scenarios += [(name,n,gate,65536,65536) for name in ("guard_value","guard_fail","guard_run","guard_pair","inner_guard","fanout_value","fanout_run","inner_fanout","macro") for n,gate in ((0,0),(0,1),(1,1),(3,0))]
        scenarios += [(name,3,1,q,65536) for name in QUOTA_ROOTS for q in QUOTAS[:-1]]
        scenarios += [(name,3,1,65536,limit) for name in ("fanout_run","fanout_value","inner_fanout") for limit in (1,2,3,4)]
        for name,n,gate,q,limit in scenarios:
            reset(c,n,gate)
            c.command(f"gamerule minecraft:max_command_sequence_length {q}")
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,name)
            c.command("gamerule minecraft:max_command_sequence_length 65536")
            c.command("gamerule minecraft:max_command_forks 65536")
            state=snap(c);key=f"{name}/{n}/{gate}/{q}/{limit}"
            row["cases"][key]=state
            if (n,gate,q,limit)==(3,1,65536,65536):
                assert all(state[k]==v for k,v in expected.get(name,{}).items()),(key,state)
        if arm!="native":
            for name in ROOTS|CHILDREN:
                if name in ("ir067_macro","ir067_macro_child"):continue
                index=2 if name=="ir067_before_after" else 1 if name in ("ir067_child","ir067_fail_child","ir067_witness") else 0
                row["layouts"][name]=c.command(f"functioncompiler coverage fc_ir:{name} {index}")
            # Explicitly distinguish direct return transfer from opaque/native.
            if active:
                for name,kind in (("value","VALUE"),("fail","FAIL"),("run_score","RUN"),("guard_run","RUN"),("guard_value","VALUE"),("fanout_run","RUN"),("store","RUN"),("prefix_error","VALUE")):
                    reply=row["layouts"]["ir067_"+name]
                    assert "control_transfer="+kind in reply,(name,reply)
                assert "control_transfer=-" in row["layouts"]["ir067_opaque"],row["layouts"]["ir067_opaque"]
            else:assert all("control_transfer=-" in r for r in row["layouts"].values()),row["layouts"]
            before=metrics(c)
        reset(c,3,1)
        answer=c.command("debug function fc_ir:ir067_guard_run")
        assert "trace" in answer.lower(),answer
        row["cases"]["trace"]=snap(c)
        if active:
            after=metrics(c)
            assert after["fallbacks"]>before["fallbacks"],(before,after)
        # Source-attempt witness: first set, guarded transfer, discarded tail.
        reset(c,3,1)
        b=Boundary(c,arm)
        assert "FC_EXEC started" in b.command("functioncompiler exec-census-start")
        c.command("function fc_ir:ir067_witness")
        assert "overflow=0" in b.command("functioncompiler exec-census-stop")
        assert base.nullable_score(c,"#x","fc_ir")==5
        assert base.nullable_score(c,"#dead","fc_ir")==0
        if arm!="native":
            row["metrics"]=metrics(c)
            if active:
                assert all(row["metrics"][k]>0 for k in ("lowered","entered","run","value","fail","empty_run","fallbacks")),row["metrics"]
                assert stat(c.command("functioncompiler ir008"),"ir062_evaluated")>0
            else:assert not any(row["metrics"].values()),row["metrics"]
            assert stat(c.command("functioncompiler ir008"),"direct_function_executed")==0
        row["status"]="accepted"
    finally:
        base.stop(p,c,l)
        dest=OUT/(arm+".server.log" if arm!="native" else "reference-native.server.log")
        (OUT/"native.server.log").replace(dest)
        (OUT/(arm+".json")).write_text(json.dumps(row,indent=2)+"\n")
    census=parse(dest.read_text(errors="replace"),"fc_ir")
    d=census["summary"]["dynamic"]
    assert d["visits"]==2 and d["native_ambiguous"]==0,(arm,d)
    if active:
        assert d["native"]==1 and d["boundary"]==1,d
        assert census["runtime_deltas"]["ir067_run"]==1,census["runtime_deltas"]
    else:assert d["native"]==2,d
    row["census_witness"]=d
    print("IR067_ARM "+json.dumps({k:v for k,v in row.items() if k!="cases"}|{"cases":len(row["cases"])}),flush=True)
    return row

def main():
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT;base.FUNCTIONS=ROOTS|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    result={"status":"started","arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:10])
        result["status"]="accepted"
    except BaseException as error:
        result.update(status="invalid",error=repr(error));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
