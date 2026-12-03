#!/usr/bin/env python3
"""IR060 coverage conservation and actual shared-plan admission.
Extend the accepted IR059 native matrix without changing its original harness.
"""
import json
import os
import re
import ci_typed_ir059_unified as prior
from ci_typed_ir013 import stat

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-060-COVERAGE"
OUTCOMES=("opaque","represented_native","typed_singleton","typed_interpreter","typed_bytecode",
          "native_call_plan","native_guard_plan","native_store_plan","native_context_plan")
EXTRA={
    "ir060_mixed":[
        "scoreboard players set #x fc_ir 2",
        "scoreboard players add #x fc_ir 3",
        "function fc_ir:ir060_child",
        "execute if score #x fc_ir matches 5 run function fc_ir:ir060_child",
        "execute if score #x fc_ir matches 5 run tag @s add fc060_hit",
        "execute store result score #y fc_ir run data get storage fc_ir:args value 1",
        "execute positioned 0 64 0 if score #x fc_ir matches 5 store result score #y fc_ir run data get storage fc_ir:args value 1",
        "scoreboard players add #x fc_ir 1",
        "data modify storage fc_ir:witness output set value 1",
        "return 7",
    ],
    "ir060_child":["scoreboard players add #y fc_ir 1"],
    "ir060_compound":[
        "execute if score #x fc_ir matches 1.. if score #x fc_ir matches 0.. run scoreboard players add #y fc_ir 2",
        "scoreboard players add #y fc_ir 1",
    ],
    "ir060_long":["data modify storage fc_ir:witness output set value 1"]*260,
}
def fields(reply):
    return dict(re.findall(r"(\w+)=([^\s]+)",reply))
def totals(reply):
    f=fields(reply)
    n=int(f["source_lines"])
    assert sum(int(f[k]) for k in OUTCOMES)==n,reply
    assert 0<=int(f["opaque_stage"])<=int(f["parsed"])<=n,reply
    return f
def site(c,name,index,stages,outcome,terminal=None):
    reply=c.command(f"functioncompiler coverage fc_ir:{name} {index}")
    f=fields(reply)
    assert f.get("stages")==stages and f.get("outcome")==outcome,(name,index,reply)
    if terminal is not None:assert f.get("terminal")==terminal,reply
    return f
def verify(c,arm):
    prefix="functioncompiler coverage"
    if not arm.startswith("unified"):
        assert "no observation" in c.command(prefix+" fc_ir:ir060_mixed")
        assert totals(c.command(prefix))["source_lines"]=="0"
        return {}
    bytecode=arm.endswith("bytecode")
    typed="TYPED_BYTECODE" if bytecode else "TYPED_INTERPRETER"
    mixed=totals(c.command(prefix+" fc_ir:ir060_mixed"))
    assert int(mixed["source_lines"])==10 and int(mixed["parsed"])==10,mixed
    for k,n in (("native_call_plan",2),("native_guard_plan",1),("native_store_plan",1),
                ("typed_singleton",1),("represented_native",3)):
        assert int(mixed[k])==n,mixed
    assert int(mixed[typed.lower()])==2,mixed
    rows=[
        site(c,"ir060_mixed",0,"-",typed,"scoreboard"),
        site(c,"ir060_mixed",2,"-","NATIVE_CALL_PLAN","function"),
        site(c,"ir060_mixed",3,"CONDITION,RUN","NATIVE_CALL_PLAN","function"),
        site(c,"ir060_mixed",4,"CONDITION,RUN","NATIVE_GUARD_PLAN","tag"),
        site(c,"ir060_mixed",5,"STORE,RUN","NATIVE_STORE_PLAN","data"),
        site(c,"ir060_mixed",6,"CONTEXT,CONDITION,STORE,RUN","REPRESENTED_NATIVE","data"),
        site(c,"ir060_mixed",7,"-","TYPED_SINGLETON","scoreboard"),
        site(c,"ir060_mixed",9,"-","REPRESENTED_NATIVE","return"),
        site(c,"ir060_compound",0,"CONDITION,CONDITION,RUN",typed,"scoreboard"),
    ]
    assert rows[2]["terminal_kind"]=="CUSTOM" and rows[3]["terminal_kind"]=="ORDINARY",rows
    long=totals(c.command(prefix+" fc_ir:ir060_long"))
    assert long["source_lines"]=="260" and long["retained_sites"]=="256",long
    assert "site unavailable" in c.command(prefix+" fc_ir:ir060_long 256")
    assert "no observation" in c.command(prefix+" fc_ir:ir059_macro")
    # A native-instantiated macro is accounted under the original owner; on
    # repeat native cache hit, the compiled derivative must not be re-recorded.
    c.command("function fc_ir:ir059_macro {value:3}")
    macro=totals(c.command(prefix+" fc_ir:ir059_macro"))
    assert macro["source_lines"]=="8" and macro[typed.lower()]=="7",macro
    c.command("function fc_ir:ir059_macro {value:3}")
    assert totals(c.command(prefix+" fc_ir:ir059_macro"))==macro
    return {"mixed":mixed,"sites":rows,"long":long,"macro":macro,"cumulative":totals(c.command(prefix))}
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    prior.OUT=base.OUT=OUT
    base.FUNCTIONS.update(EXTRA)
    for k in list(os.environ):
        if k.startswith("FC_") or k=="ORG_GRADLE_PROJECT_fcIntegrationFixtures":del os.environ[k]
    result={"status":"started","arms":[],"production_promotion":False}
    start=base.start
    try:
        for arm in ("native","validated","unified_interpreted","unified_bytecode"):
            captured={}
            def checked_start(mode):
                options=base.options
                base.options=lambda m: options(m)|{"FC_TYPED_IR_COVERAGE":"true"}
                p,c,l=start(mode)
                try:captured.update(verify(c,arm))
                except BaseException:
                    base.stop(p,c,l)
                    (OUT/"native.server.log").rename(OUT/(arm+".server.log"))
                    raise
                return p,c,l
            base.start=checked_start
            row=prior.run(arm)
            row["coverage"]=captured
            result["arms"].append(row)
            ref=result["arms"][0]["states"]
            assert row["states"]==ref,(arm,{k:(v,row["states"].get(k)) for k,v in ref.items() if row["states"].get(k)!=v})
            print("IR060_ARM "+json.dumps({"arm":arm,"cases":len(ref),"coverage":captured}),flush=True)
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:
        base.start=start
        (OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
