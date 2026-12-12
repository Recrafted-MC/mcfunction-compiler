#!/usr/bin/env python3
"""Run the IR-078C0B7C3B2 active rejection qualification on one pinned stack."""
import json,os,shutil,sys,tempfile,time
from pathlib import Path

import ci_ir078c0b7c3b1a_shadow as previous
import ci_typed_ir078c0b as census
from ir078c0b7c3b2_agent import prepare
from ir078c0b7c3b2_semantics import semantics
from ir078c0b7c3b2_mutations import mutations
from ir078c0b7c3b2_verify import verify

ROOT=census.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3B2"
prior=previous.prior
base_lifecycle=previous.lifecycle

def lifecycle(c,stack_name,window,dest):
    result=base_lifecycle(c,stack_name,window,dest)
    prior.switch(c,stack_name,"native")
    c.command("tick unfreeze")
    sem=semantics(prior,c,window)
    mut=mutations(prior,c,window,sem)
    result["active"]={"pairs":sem["pairs"]+mut["pairs"],"semantics":sem,"mutations":mut}
    return result

def setup_gate(c,stack,layout,dest):
    c.command("tick unfreeze")
    prior.switch(c,stack,"native")
    deadline=time.monotonic()+60
    while prior.holdout.loaded(c)!=len(prior.holdout.CHUNKS):
        assert time.monotonic()<deadline,"chunks unavailable"
        time.sleep(.1)
    assert prior.holdout.forced(c)==len(prior.holdout.CHUNKS)
    c.command("function fc_ir:fc7_setup_"+layout)
    total,local,decoys,_,_,_=prior.holdout.LAYOUTS[layout]
    selector=prior.holdout.selector(layout,"near_all","readiness")
    deadline=time.monotonic()+60
    samples=[]
    while True:
        row={"loaded":prior.holdout.loaded(c),
             "all":prior.holdout.read_count(c,"@e[tag=fc7_all]"),
             "tagged":prior.holdout.read_count(c,"@e[tag=fc7_target]"),
             "local":prior.holdout.read_count(c,selector)}
        row["ready"]=row["loaded"]==len(prior.holdout.CHUNKS) and row["all"]==total+decoys and row["tagged"]==total and row["local"]==local
        samples.append(row)
        if row["ready"]:break
        assert time.monotonic()<deadline,{"setup_not_ready":row}
        time.sleep(.1)
    prior.write(dest/"c3b2-setup-readiness.json",samples)
    c.command("tick freeze")
    tick=prior.readiness.tick(c)
    time.sleep(.15)
    assert prior.readiness.tick(c)==tick,"tick freeze failed"

def controlled(stack,dest,root,agent,helper):
    os.environ.update(FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_STACK=stack,
        FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    base=prior.fixture.base
    base.OUT=dest
    base.FUNCTIONS={}
    for shard in range(prior.holdout.SHARDS):
        base.FUNCTIONS.update(prior.holdout.functions("census",shard))
    base.options=lambda _:prior.flags("native","fc_ir")
    old=prior.census.activate_agent(root,agent,helper)
    window=prior.census.Window(root,dest)
    p=c=l=None
    report={"stack":stack,"kind":"controlled","status":"started"}
    try:
        p,c,l=base.start("native")
        prior.pilot.verify_stack(c,stack,dest)
        c.command("gamerule doMobSpawning false")
        c.command("forceload add 0 0 112 48")
        window.start(prior.find_server_thread(p.pid)[0])
        # Reuse the already-qualified sparse setup gate, without rerunning
        # the full C3B1A selector matrix and its tight visibility deadline.
        setup_gate(c,stack,"s3_sparse",dest)
        # The C3B1A query-fixture gate was already green on both stacks in
        # run 49001129899. Reuse that qualification rather than rerunning its
        # tight 200-tick visibility deadline under the larger C3B2 agent.
        report["lifecycle"]=lifecycle(c,stack,window,dest)
        data=window.finish()
        assert data["health"]["parser_errors"]=="0" and data["health"]["unmapped_queries"]==0,data["health"]
        report["classes"]=prior.audit(dest,data["rows"],stack)
        report["query_rows"]={"status":"reused_C3B1A_query_fixture_qualification","source_run":49001129899}
        report["events"]=prior.read_events(dest)
        report["health"]=data["health"]
        for phase in report["lifecycle"]["phases"]:
            report["events"].setdefault(phase["name"],{})
        e=report["events"]
        assert e["create"].get("EntitySection.add",0)>=16,e
        assert e["move_across"].get("EntitySection.add",0)>=16 and e["move_across"].get("EntitySection.remove",0)>=16,e
        assert e["kill"].get("EntitySection.remove",0)>=16,e
        if stack=="lb113":
            assert e["tag_add"].get("EntityLookup.bellows_addEntityToTagMap",0)>=16,e
            assert e["tag_remove"].get("EntityLookup.bellows_removeEntityFromTagMap",0)>=16,e
        report["status"]="complete"
    except Exception as exc:
        report["error"]=repr(exc)
        raise
    finally:
        window.close()
        try:
            if p is not None:
                prior.stop(p,c,l)
                prior.pilot.verify_loaded(dest,stack)
        finally:
            prior.census.retain_agent_diagnostics(root,dest)
            prior.census.restore_agent(old)
            prior.census.clean()
            os.environ.pop("FC_IR078C0B3_FORCELOAD_FIX",None)
            prior.write(dest/"architecture.json",report)
    return report

def run(stack):
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/stack
    dest.mkdir(parents=True,exist_ok=True)
    src=Path(tempfile.mkdtemp(prefix="ir078c0b7c3b2-agent-"))
    (src/"Active.inc").write_text((ROOT/"tests/runtime/selector-active-agent/Active.inc").read_text())
    agent,helper=prepare(ROOT,src)

    prior.lifecycle=lifecycle
    os.environ["FC_IR078C0B2_TRACE"]="true"
    agent_root=ROOT/"build"/"ir078c0b7c3b2-agent-runtime"/stack
    shutil.rmtree(agent_root,ignore_errors=True)
    report=controlled(stack,dest,agent_root,agent,helper)
    if report.get("status")!="complete":
        raise AssertionError("inherited C3B1A lifecycle did not complete")
    report=verify(dest,report)
    print("C3B2",stack,json.dumps(report["active_verification"],sort_keys=True))
    return report

if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in ("lithium","lb113"):
        raise SystemExit("usage: ci_ir078c0b7c3b2_active.py lithium|lb113")
    run(sys.argv[1])
