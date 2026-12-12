#!/usr/bin/env python3
"""Run the IR-078C0B7C3B2 active rejection qualification on one pinned stack."""
import json,os,shutil,sys,tempfile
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
base_lifecycle=prior.lifecycle

def run(stack):
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/stack
    dest.mkdir(parents=True,exist_ok=True)
    src=Path(tempfile.mkdtemp(prefix="ir078c0b7c3b2-agent-"))
    (src/"Active.inc").write_text((ROOT/"tests/runtime/selector-active-agent/Active.inc").read_text())
    agent,helper=prepare(ROOT,src)

    def lifecycle(c,stack_name,window,unused):
        result=base_lifecycle(c,stack_name,window,unused)
        prior.switch(c,stack_name,"native")
        c.command("tick unfreeze")
        sem=semantics(prior,c,window)
        mut=mutations(prior,c,window,sem)
        result["active"]={
            "pairs":sem["pairs"]+mut["pairs"],
            "semantics":sem,
            "mutations":mut
        }
        return result

    prior.lifecycle=lifecycle
    os.environ["FC_IR078C0B2_TRACE"]="true"
    agent_root=ROOT/"build"/"ir078c0b7c3b2-agent-runtime"/stack
    shutil.rmtree(agent_root,ignore_errors=True)
    report=prior.controlled(stack,dest,agent_root,agent,helper)
    if report.get("status")!="complete":
        raise AssertionError("inherited C3B1A lifecycle did not complete")
    report=verify(dest,report)
    print("C3B2",stack,json.dumps(report["active_verification"],sort_keys=True))
    return report

if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in ("lithium","lb113"):
        raise SystemExit("usage: ci_ir078c0b7c3b2_active.py lithium|lb113")
    run(sys.argv[1])
