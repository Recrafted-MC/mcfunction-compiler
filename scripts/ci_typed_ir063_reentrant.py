#!/usr/bin/env python3
"""Use the actual IR013/014 scoreboard listener, not a simulated queue."""
import json
import os
import ci_typed_ir061_compositional as prior
import ci_typed_ir063_terminals as term
from ci_typed_ir013 import stat
base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-063-REENTRANT"
P=term.P+"run "
ROOTS={
    "ir063_trigger":[P+"scoreboard players set #ir013_trigger fc_ir 1",
                     P+"scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
    "ir063_fanout":[term.P+f"as {prior.SEL} store result score @s fc_out run scoreboard players add #ir013_trigger fc_ir 1",
                    P+"scoreboard players operation #seen fc_ir = #ir013_mark fc_ir"],
    "ir063_replace":[P+"scoreboard players set #ir014_recreate fc_ir 1",
                     P+"scoreboard players operation #seen fc_ir = #ir014_input fc_aux"],
    "ir063_drop":[P+"scoreboard players set #ir014_drop fc_ir 1",
                  term.P+"store success score #success fc_ir run scoreboard players add #ir014_input fc_aux 3",
                  P+"scoreboard players add #seen fc_ir 1"],
    "ir063_cascade":[P+"scoreboard players set #ir014_chain fc_ir 1",
                     P+"scoreboard players operation #seen fc_ir = #ir014_marker fc_ir"],
}
CHILDREN={
    "ir013_injected":["scoreboard players add #ir013_mark fc_ir 7","scoreboard players add #ir013_count fc_ir 1"],
    "ir014_inject_recreate":["scoreboard objectives remove fc_aux","scoreboard objectives add fc_aux dummy","scoreboard players set #ir014_input fc_aux 19"],
    "ir014_inject_drop":["scoreboard objectives remove fc_aux"],
    "ir014_inject_first":["scoreboard players set #ir014_second fc_ir 1",
                         "scoreboard players operation #inner fc_ir = #ir014_marker fc_ir",
                         "scoreboard players add #ir014_marker fc_ir 2"],
    "ir014_inject_second":["scoreboard players add #ir014_marker fc_ir 9"],
}
QUOTAS=(1,2,3,4,5,6,7,8,10,12,16,24,32,65536)
WATCHED=("#ir013_trigger","#ir014_recreate","#ir014_drop","#ir014_chain","#ir014_second")
HOLDERS=("#seen","#inner","#ir013_mark","#ir013_count","#ir014_marker")
EXPECTED={"trigger":{"#seen":7,"#ir013_count":1},"fanout":{"#seen":21,"#ir013_count":3},
          "replace":{"#seen":19,"aux":19},"drop":{"#seen":1,"aux_exists":False,"#success":0},
          "cascade":{"#seen":11,"#inner":9}}
def reset(c):
    prior.reset(c,3,1)
    for h in WATCHED:c.command(f"scoreboard players reset {h} fc_ir")
    for h in HOLDERS:c.command(f"scoreboard players set {h} fc_ir 0")
    c.command("scoreboard objectives remove fc_aux")
    c.command("scoreboard objectives add fc_aux dummy")
    c.command("scoreboard players set #ir014_input fc_aux 2")
def snapshot(c):
    r=prior.snapshot(c)
    r.update({h:prior.score(c,h) for h in WATCHED+HOLDERS})
    r["aux_exists"]="fc_aux" in c.command("scoreboard objectives list")
    r["aux"]=prior.score(c,"#ir014_input","fc_aux") if r["aux_exists"] else None
    return r
def run(arm):
    base.options=lambda _:term.options(arm)|{"FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"true"}
    p,c,l=base.start("native")
    r={"arm":arm,"cases":{},"witnesses":{},"status":"started"}
    try:
        assert "fixture_build=true" in c.command("functioncompiler status")
        prior.establish(c)
        for name in ROOTS:
            for q in QUOTAS:
                reset(c)
                before=stat(c.command("fc_ir013_status"),"reentrant_test_injections")
                m=term.metrics(c) if arm!="native" else None
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                c.command("function fc_ir:"+name)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                state=snapshot(c)
                state["injections"]=stat(c.command("fc_ir013_status"),"reentrant_test_injections")-before
                r["cases"][f"{name}/{q}"]=state
                if q==65536:
                    short=name.removeprefix("ir063_")
                    assert all(state[k]==v for k,v in EXPECTED[short].items()),(name,state)
                    assert state["injections"]==(3 if short=="fanout" else 2 if short=="cascade" else 1),(name,state)
                    if arm!="native":
                        after=term.metrics(c);delta={k:after[k]-m[k] for k in m}
                        r["witnesses"][name]=delta
                        if term.active(arm):
                            assert delta["direct"]==(4 if short=="fanout" else 2),(name,delta)
                            assert delta["fallbacks"]==(1 if short=="drop" else 0),(name,delta)
                        else:assert not any(delta.values()),(name,delta)
        r["status"]="accepted"
        print("IR063_REENTRANT "+json.dumps({"arm":arm,"cases":len(r["cases"]),"witnesses":r["witnesses"]}),flush=True)
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        base.stop(p,c,l)
        (OUT/"native.server.log").rename(OUT/("reference-native.server.log" if arm=="native" else arm+".server.log"))
        (OUT/(arm+".json")).write_text(json.dumps(r,indent=2)+"\n")
def main():
    OUT.mkdir(parents=True,exist_ok=True);base.OUT=OUT;base.FUNCTIONS=ROOTS|CHILDREN
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    assert os.environ.get("ORG_GRADLE_PROJECT_fcIntegrationFixtures")=="true"
    result={"status":"started","arms":[],"production_promotion":False}
    try:
        for arm in ("native","composition_control","interpreter","bytecode"):
            row=run(arm);result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:8])
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
