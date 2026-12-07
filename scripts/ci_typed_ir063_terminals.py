#!/usr/bin/env python3
"""IR063 production native differential and exact deferred terminal witnesses."""
import json
import os
import re
import ci_typed_ir061_compositional as prior
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-063-TERMINALS"
P="execute positioned 0 64 0 "
SEL=prior.SEL
ROOTS={
    "ir063_set":[P+"store result score #result fc_ir run scoreboard players set #x fc_ir -7"],
    "ir063_add":[P+"store result score #result fc_ir run scoreboard players add #x fc_ir 3"],
    "ir063_remove":[P+"store result score #result fc_ir run scoreboard players remove #x fc_ir 3"],
    "ir063_overflow":[P+"run scoreboard players add #max fc_ir 1"],
    "ir063_predicates":[P+f"as {SEL} if score @s fc_ir matches 2.. if score @s fc_ir matches 1.. store result score @s fc_out run scoreboard players add @s fc_ir 4"],
    "ir063_order":[P+f"as {SEL} store result score @s fc_out run scoreboard players operation #x fc_ir += @s fc_ir"],
    "ir063_double_store":[P+"store success score #success fc_ir store result score #result fc_ir run scoreboard players remove #x fc_ir 2"],
    "ir063_missing":[P+"store success score #success fc_ir run scoreboard players add #x fc_absent 3"],
    "ir063_readonly":[P+"store success score #success fc_ir run scoreboard players add #x fc_readonly 3"],
    "ir063_missing_self":[P+"store success score #success fc_ir run scoreboard players add @s fc_ir 3"],
    "ir063_missing_operand":[P+"store success score #success fc_ir run scoreboard players operation #x fc_ir += #y fc_absent"],
    "ir063_zero_divisor":[P+"store success score #success fc_ir run scoreboard players operation #new fc_ir /= #zero fc_ir"],
    "ir063_zero_modulo":[P+"store success score #success fc_ir run scoreboard players operation #new fc_ir %= #zero fc_ir"],
    "ir063_fork_error":[P+f"as {SEL} store success score @s fc_out run scoreboard players operation @s fc_ir /= #zero fc_ir"],
    "ir063_alias":[P+"store result score #result fc_ir run scoreboard players operation #x fc_ir += #x fc_ir"],
    "ir063_unsupported":[P+"run scoreboard players add @e[tag=fc061_marker] fc_ir 1"],
    "ir063_macro":["$"+P+"store result score #result fc_ir run scoreboard players add #x fc_ir $(delta)"],
    "ir063_recreate":[P+"run scoreboard players add #x fc_aux 3",
                      "scoreboard objectives remove fc_aux",
                      "scoreboard objectives add fc_aux dummy",
                      P+"store result score #result fc_ir run scoreboard players add #x fc_aux 5"],
    "ir063_absent_rows":[P+"store result score #result fc_ir run scoreboard players operation #new fc_ir += #absent fc_ir"],
}
for label,operator in (("assign","="),("plus","+="),("minus","-="),("multiply","*="),
                       ("min","<"),("max",">"),("divide","/="),("modulo","%="),("swap","><")):
    ROOTS["ir063_"+label]=[P+f"store result score #result fc_ir run scoreboard players operation #x fc_ir {operator} #y fc_ir"]
# A subsequent source command tests native continuation after errors and quota.
for lines in ROOTS.values():lines.append("scoreboard players add #after fc_ir 1")
KEYS=("entered","direct","fallbacks","mutations","binaries","callbacks","arithmetic","errors","objective_aliases")
QUOTAS=(1,2,3,4,5,6,7,8,12,16,65536)
SCENARIOS=((0,1),(1,1),(3,1),(3,-1))
FALLBACKS={"missing","readonly","missing_self","missing_operand"}
ARITHMETIC={"divide","modulo","swap","zero_divisor","zero_modulo","fork_error"}
ERRORS={"zero_divisor","zero_modulo","fork_error"}
BINARY={"assign","plus","minus","multiply","min","max","divide","modulo","swap","order","alias","absent_rows"}|ARITHMETIC
def active(arm):return arm in ("interpreter","bytecode")
def options(arm):
    mode="native" if arm=="native" else "interpreter" if arm=="interpreter" else "bytecode"
    return prior.options(mode)|{"FC_TYPED_IR_STAGE_PREDICATES":str(arm!="native").lower(),
                               "FC_TYPED_IR_STAGE_TERMINALS":str(active(arm)).lower()}
def reset(c,n,gate):
    prior.reset(c,n,gate)
    for h,v in (("#x",-7),("#y",3),("#max",2147483647),("#zero",0)):
        c.command(f"scoreboard players set {h} fc_ir {v}")
    for h in ("#new","#absent"):c.command(f"scoreboard players reset {h} fc_ir")
    c.command("scoreboard objectives remove fc_aux")
    c.command("scoreboard objectives add fc_aux dummy")
    c.command("scoreboard players set #x fc_aux 10")
    for i in range(1,4):c.command(f"scoreboard players set @e[tag=fc061_{i},limit=1] fc_ir {i}")
def snapshot(c):
    r=prior.snapshot(c)
    for h in ("#x","#y","#max","#new","#absent"):r[h]=prior.score(c,h)
    # A truncated remove/recreate sequence may leave the objective absent.
    # Keep objective existence distinct from an existing objective with no row.
    r["aux_exists"]=bool(re.search(r"\bfc_aux\b",c.command("scoreboard objectives list")))
    r["aux"]=prior.score(c,"#x","fc_aux") if r["aux_exists"] else None
    for i in range(1,4):
        c.command(f"execute as @e[tag=fc061_{i},limit=1] run scoreboard players operation #probe fc_ir = @s fc_ir")
        r[f"score{i}"]=prior.score(c,"#probe")
    return r
def invoke(c,name):
    return c.command("function fc_ir:"+name+(" {delta:5}" if name=="ir063_macro" else ""))
def metrics(c):
    raw=c.command("functioncompiler ir008")
    return {k:stat(raw,"ir063_"+k) for k in KEYS}
def witness(short,delta):
    entries=0 if short=="unsupported" else 2 if short in ("predicates","recreate") else 3 if short in ("order","fork_error") else 1
    fallback=entries if short in FALLBACKS else 0
    direct=entries-fallback
    expected={"entered":entries,"fallbacks":fallback,"direct":direct,
              "binaries":direct if short in BINARY else 0,
              "mutations":0 if short in BINARY else direct,
              "arithmetic":direct if short in ARITHMETIC else 0,
              "errors":direct if short in ERRORS else 0}
    # All supported paths except plain overflow and first recreate mutation
    # are store-bearing; success/error callbacks remain native.
    expected["callbacks"]=0 if short=="overflow" else 1 if short=="recreate" else direct
    assert all(delta[k]==v for k,v in expected.items()),(short,expected,delta)
def full_witness(short,state):
    expected={
        "set":{"#x":-7,"#result":-7},"add":{"#x":-4,"#result":-4},"remove":{"#x":-10,"#result":-10},
        "overflow":{"#max":-2147483648},"predicates":{"score1":1,"score2":6,"score3":7,"out1":-1,"out2":6,"out3":7},
        "order":{"#x":-1,"out1":-6,"out2":-4,"out3":-1},
        "double_store":{"#x":-9,"#result":-9,"#success":1},
        "assign":{"#x":3},"plus":{"#x":-4},"minus":{"#x":-10},"multiply":{"#x":-21},
        "min":{"#x":-7},"max":{"#x":3},"divide":{"#x":-3},"modulo":{"#x":2},
        "swap":{"#x":3,"#y":-7},"alias":{"#x":-14},
        "macro":{"#x":-2,"#result":-2},"recreate":{"aux_exists":True,"aux":5,"#result":5},
        "zero_divisor":{"#new":0,"#success":0},"zero_modulo":{"#new":0,"#success":0},
        "absent_rows":{"#new":0,"#absent":0},"fork_error":{"out1":0,"out2":0,"out3":0},
    }.get(short,{"#x":-7,"#success":0} if short in FALLBACKS else {})
    assert all(state[k]==v for k,v in expected.items()),(short,expected,state)
def run(arm):
    base.options=lambda _:options(arm)
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"layouts":{},"witnesses":{},"status":"started"}
    try:
        assert "fixture_build=false" in c.command("functioncompiler status")
        prior.establish(c)
        c.command("scoreboard objectives add fc_readonly health")
        for name in ROOTS:
            short=name.removeprefix("ir063_")
            reset(c,3,1)
            before=metrics(c) if arm!="native" else None
            invoke(c,name)
            state=snapshot(c);r["cases"][name+"/witness"]=state
            full_witness(short,state)
            if arm!="native":
                after=metrics(c);delta={k:after[k]-before[k] for k in KEYS}
                layout=c.command("functioncompiler coverage fc_ir:"+name+" 0")
                r["layouts"][name]=layout;r["witnesses"][name]=delta
                assert "outcome=COMPOSITIONAL_PLAN" in layout,layout
                assert ("typed_terminal=true" in layout)==(active(arm) and short!="unsupported"),(name,layout)
                if active(arm):witness(short,delta)
                else:assert not any(delta.values()),(name,delta)
        print("IR063_PREFLIGHT "+json.dumps({"arm":arm,"witnesses":r["witnesses"]}),flush=True)
        for name in ROOTS:
            for n,gate in SCENARIOS:
                for quota in QUOTAS:
                    reset(c,n,gate)
                    c.command(f"gamerule minecraft:max_command_sequence_length {quota}")
                    invoke(c,name)
                    c.command("gamerule minecraft:max_command_sequence_length 65536")
                    state=snapshot(c)
                    r["cases"][f"{name}/{n}/{gate}/{quota}"]=state
                    if name=="ir063_recreate" and quota==4:
                        assert state["aux_exists"] is False and state["aux"] is None,state
        for limit in (1,2,3,4):
            reset(c,3,1)
            c.command(f"gamerule minecraft:max_command_forks {limit}")
            invoke(c,"ir063_order")
            c.command("gamerule minecraft:max_command_forks 65536")
            r["cases"][f"fork/{limit}"]=snapshot(c)
        reset(c,3,1)
        before=metrics(c) if arm!="native" else None
        c.command("debug function fc_ir:ir063_predicates")
        r["cases"]["trace"]=snapshot(c)
        if active(arm):assert metrics(c)==before
        r["diagnostics"]=c.command("functioncompiler ir008") if arm!="native" else None
        r["status"]="accepted"
        print("IR063_ARM "+json.dumps({"arm":arm,"cases":len(r["cases"]),"diagnostics":r["diagnostics"]}),flush=True)
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").rename(OUT/("reference-native.server.log" if arm=="native" else arm+".server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base.OUT=OUT;base.FUNCTIONS=ROOTS
    for k in list(os.environ):
        if k.startswith("FC_") or k=="ORG_GRADLE_PROJECT_fcIntegrationFixtures":del os.environ[k]
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for arm in ("native","composition_control","interpreter","bytecode"):
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            diffs={k:(v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v}
            assert row["cases"]==ref,(arm,list(diffs.items())[:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
