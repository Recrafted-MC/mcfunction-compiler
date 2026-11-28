#!/usr/bin/env python3
"""IR048 same-JVM isolated cardinality CPU pilot with unchanged IR042 gates."""
from __future__ import annotations
import json
import os
import statistics as stats
import ci_typed_ir017 as base
import ci_typed_ir042_attribution as protocol
import ci_typed_ir041 as prior
import ci_typed_ir048 as native
from ci_typed_ir038 import stat

WORKLOAD=os.environ.get("FC_IR048_WORKLOAD","empty")
CARDINALITY={"empty":0,"singleton":1,"fanout":3}[WORKLOAD]
OUT=base.ROOT/("build/reports/COMPILER-IR-048-CPU-"+WORKLOAD.upper())
ARMS=("native","typed")
PARENT="ir017_ir048_perf"
CHILD="ir048_cpu_child"
SITES=32
SOURCE=[f"execute as {native.SELECT} at @s run function fc_native:{CHILD}"]*SITES+[
    "scoreboard players add #parents fc_ir 1"]
CHILD_SOURCE=["scoreboard players add #x fc_ir 1",
              "scoreboard players add @s fc_hits 1"]
DIAGNOSTIC=False
ORIGINAL_FIXTURE=base.fixture
ORIGINAL_SETUP=prior.setup

def options(mode):
    return protocol.options(mode) | native.options("bytecode") | {
        "FC_TYPED_IR040_BENCHMARK":"true",
        "FC_TYPED_IR048_BENCHMARK":"true",
        "FC_TYPED_IR042_BENCHMARK":"false",
        "FC_TYPED_IR041_BENCHMARK":"false",
        "FC_TYPED_IR_CONTEXT_DISPATCH":"true",
        "FC_TYPED_IR_DIRECT_FUNCTION":"true",
        "FC_TYPED_IR_DIRECT_FUNCTION_HARNESS":"true",
        "FC_TYPED_IR_DIRECT_FUNCTION_TOGGLE":"true",
        "FC_TYPED_IR_DIAGNOSTICS":str(DIAGNOSTIC).lower(),
        "FC_IR041_COMPILE_TIMING":"false",
        "FC_TYPED_IR_ARITHMETIC":"false",
        "FC_TYPED_IR_REENTRANT_TEST_OBSERVER":"false",
        "FC_IR048_NATIVE_HARNESS":"false",
        "FC_IR048_CENSUS":"false",
        "FC_COMPILER_EXEC_CENSUS":"false",
    }

def fixture(work):
    ORIGINAL_FIXTURE(work)
    folder=work/"world/datapacks"/base.PACK/"data/fc_native/function"
    folder.mkdir(parents=True,exist_ok=True)
    (folder/(PARENT+".mcfunction")).write_text("\n".join(SOURCE)+"\n")
    (folder/(CHILD+".mcfunction")).write_text("\n".join(CHILD_SOURCE)+"\n")
    assert (folder/(PARENT+".mcfunction")).read_bytes()==(
        folder.parent.parent/"fc_ir/function"/(PARENT+".mcfunction")).read_bytes()

def score(client,holder,objective="fc_ir"):
    return base.nullable_score(client,holder,objective)

def setup(client):
    # Load the fixture before freezing world simulation.
    native.establish(client)
    native.reset(client,CARDINALITY,1)
    client.command("scoreboard players set #selected fc_ir 0")
    client.command(f"execute as {native.SELECT} run scoreboard players add #selected fc_ir 1")
    assert score(client,"#selected")==CARDINALITY
    return ORIGINAL_SETUP(client)

def prepare(client,arm):
    answer=client.command("fc_ir012_direct off")
    assert "enabled=false" in answer,answer
    prior.prepare(client,"compound")
    client.command("scoreboard players set #parents fc_ir 0")
    client.command("scoreboard players set @e[tag=fc048_marker] fc_hits 0")
    client.command("gamerule minecraft:max_command_forks 65536")

def batch(client,arm,calls=protocol.CALLS):
    token="context_"+arm
    reply=client.command(f"execute positioned 0 64 0 run fc_ir040_batch {token} {calls}")
    assert f"IR040_BATCH {token} {calls}" in reply,reply

def validate(client,batches,calls=protocol.CALLS):
    parents=calls*batches
    hits=SITES*parents
    state={"parents":score(client,"#parents"),"x":score(client,"#x"),
           "hits":[score(client,f"@e[tag=fc048_{i},limit=1]","fc_hits") for i in range(1,4)]}
    expected={"parents":parents,"x":CARDINALITY*hits,
              "hits":[hits if i<=CARDINALITY else 0 for i in range(1,4)]}
    assert state==expected,(state,expected)
    return state

def counters(client):
    reply=client.command("functioncompiler ir008")
    return {k:stat(reply,k) for k in native.KEYS}

def preflight():
    global DIAGNOSTIC
    DIAGNOSTIC=True
    proc,client,log=base.start("bytecode")
    r={"workload":WORKLOAD,"cardinality":CARDINALITY,"arms":{}}
    try:
        r["freeze"]=setup(client)
        layout=client.command("functioncompiler ir016 fc_ir:"+PARENT)
        # Only H may lower. The completion witness must remain native.
        assert stat(layout,"typed_context_calls")==SITES,layout
        assert stat(layout,"typed_lines")==0 and "direct_candidate=false" in layout,layout
        assert stat(layout,"typed_calls")==stat(layout,"typed_guards")==stat(layout,"typed_stores")==0,layout
        r["layout"]=layout
        for name in (PARENT,CHILD):
            native_layout=client.command("functioncompiler ir016 fc_native:"+name)
            assert "no ledger entry" in native_layout,native_layout
        for arm in ARMS:
            prepare(client,arm)
            before=counters(client)
            batch(client,arm,128)
            state=validate(client,1,128)
            after=counters(client)
            d={k:after[k]-before[k] for k in native.KEYS}
            n=SITES*128 if arm=="typed" else 0
            expected=dict.fromkeys(native.KEYS,0)
            expected.update(ir048_entered=n,ir048_empty=n if CARDINALITY==0 else 0,
                ir048_single=n if CARDINALITY==1 else 0,
                ir048_multi=n if CARDINALITY>1 else 0,ir048_debits=2*n,
                ir048_empty_debits=n if CARDINALITY==0 else 0,
                ir048_modifiers=(1+CARDINALITY)*n,
                ir048_multi_stages=n if CARDINALITY>1 else 0,
                ir048_terminals=CARDINALITY*n)
            assert d==expected,(arm,d,expected)
            r["arms"][arm]={"state":state,"delta":d}
    finally:
        protocol.stop(proc,client,log,"diagnostic")
        DIAGNOSTIC=False
        protocol.save("diagnostic-preflight",r)
    print("IR048_CPU_PREFLIGHT "+json.dumps(r),flush=True)
    return r

def analyze(boots):
    blocks=[b for boot in boots for b in boot["blocks"]]
    aa=max((abs(b["reduction"]) for b in blocks if b["a"]==b["b"]),default=None)
    treatment=[b for b in blocks if (b["a"],b["b"])==ARMS]
    reductions=[b["reduction"] for b in treatment]
    medians=[stats.median([b["reduction"] for b in boot["blocks"] if (b["a"],b["b"])==ARMS])
             for boot in boots if any((b["a"],b["b"])==ARMS for b in boot["blocks"])]
    qualified=(len(boots)==protocol.BOOTS and all(b["status"]=="complete" for b in boots)
               and aa is not None and aa<=protocol.AA_LIMIT and len(reductions)==2*protocol.BOOTS
               and all(s["cpu_ns"]>=protocol.MIN_CPU_NS for b in treatment for s in b["samples"]))
    threshold=max(protocol.MIN_REDUCTION,2*aa) if aa is not None else None
    # A noisy or weak result is not proof of equivalence or of no regression.
    faster=qualified and min(reductions)>0 and min(medians)>=threshold
    slower=qualified and max(reductions)<0 and max(medians)<=-threshold
    return {"workload":WORKLOAD,"cardinality":CARDINALITY,
            "boot_statuses":[b["status"] for b in boots],"max_absolute_aa":aa,
            "qualified":bool(qualified),"required_effect":threshold,
            "paired_reductions":reductions,"boot_medians":medians,
            "median_reduction":stats.median(reductions) if reductions else None,
            "native_ns_per_parent":stats.median([b["a_ns_per_line"]*len(SOURCE) for b in treatment]) if treatment else None,
            "typed_ns_per_parent":stats.median([b["b_ns_per_line"]*len(SOURCE) for b in treatment]) if treatment else None,
            "pilot_gate_pass":bool(faster),"regression_detected":bool(slower),
            "finding":"speedup" if faster else "regression" if slower else "inconclusive" if qualified else "unqualified",
            "general_datapack_speedup":False}

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    base.OUT=protocol.OUT=OUT
    base.FUNCTIONS={PARENT:SOURCE}
    base.fixture=fixture
    base.options=options
    prior.setup=setup
    protocol.ARMS=ARMS
    protocol.PAIRS=(("native","native"),ARMS,("typed","typed"))
    protocol.TOP_LEVEL_LINES=len(SOURCE)
    protocol.MAX_BATCHES=1024
    protocol.prepare=prepare
    protocol.batch=batch
    protocol.validate=validate
    r={"status":"started","workload":WORKLOAD,"source":SOURCE,"child":CHILD_SOURCE,
       "boots":[],"production_promotion":False}
    try:
        r["preflight"]=preflight()
        for boot in range(protocol.BOOTS):
            r["boots"].append(protocol.run_boot(boot))
            protocol.save("results",r)
        r["summary"]=analyze(r["boots"])
        r["status"]="complete"
        print("IR048_CPU_SUMMARY "+json.dumps(r["summary"]),flush=True)
    except BaseException as error:
        r.update(status="invalid",error=repr(error))
        raise
    finally:
        protocol.save("results",r)

if __name__=="__main__":
    main()
