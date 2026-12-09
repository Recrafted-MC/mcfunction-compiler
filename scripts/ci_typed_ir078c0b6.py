#!/usr/bin/env python3
"""Fixed repeated Blastback event trajectories, diagnostic only."""
import hashlib,json,os,statistics as st,sys
from pathlib import Path
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b4 as prior
import ci_typed_ir065_coverage as coverage
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as frozen
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
from ir078_bellows_spatial_artifact import verify
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B6"
ORDERS=("ABC","CBA")
EVENTS=8
def spread(xs):return (max(xs)-min(xs))/st.mean(xs)
def write(p,x):pilot.write(p,x)
def characterize(events):
    v=[e["cpu_ns_per_tick"] for e in events]
    quality=[e["cpu"]["host_quality_pass"] and e["cpu"]["server_thread_cpu_running_ns"]>=500_000_000 and 600<=e["ticks"]<=630 for e in events]
    # Counterfactual original early stop, not a new acceptance rule.
    n=next((n for n in range(2,5) if spread(v[n-2:n])<=.05),4)
    result={"cpu_ms":[x/1e6 for x in v],"quality":quality,"original_warmup_count":n,"original_holdout_spread":spread(v[n-2:n+1]),
            "original_warmup_pass":spread(v[n-2:n])<=.05,"first4_spread":spread(v[:4]),"last4_spread":spread(v[4:]),
            "last4_median_ms":st.median(v[4:])/1e6,"last4_quality":all(quality[4:]),
            "last4_stable":all(quality[4:]) and spread(v[4:])<=.05,
            "last4_vs_first4":st.median(v[4:])/st.median(v[:4])-1}
    result["telemetry"]=[{"event":i,"jit_ns":e.get("environment",{}).get("surviving_thread_running_ns_by_role",{}).get("jit_compiler"),"gc_ns":e.get("environment",{}).get("surviving_thread_running_ns_by_role",{}).get("gc"),"thread_accounting_incomplete":e.get("environment",{}).get("thread_accounting_incomplete"),"runqueue_wait_fraction":e["cpu"]["server_thread_runqueue_wait_fraction"],"ticks":e["ticks"],"capture_peak":e["max_sampled_capture"],"capture_polls":e["capture_polls"]} for i,e in enumerate(events)]
    return result
def run_arm(a,dest,reference):
    stack="lithium" if a=="A" else "lb113"
    prior.select(a);os.environ.update(FC_IR078C0_STACK=stack,FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true",FC_IR078C0B4_AGENT_WITNESS=str(dest/"agent-absence.json"))
    base=coverage.base;base.OUT=pub.OUT=dest;base.options=lambda _:flags("native","erb")
    p=c=l=None;r={"arm":a,"events":[],"status":"started"}
    try:
        p,c,l=base.launch("ir078c0b6-"+a);thread=find_server_thread(p.pid)
        status=json.loads((dest/"stack-status.json").read_text())
        assert ("bellows_spatial_patch" in status)==(a=="C")
        assert json.loads((dest/"agent-absence.json").read_text())["startup_agent_absent"]
        for i in range(EVENTS):
            e=pub.event(c,thread,f"trajectory-{i}")
            r["events"].append(e);write(dest/"trajectory.json",r)
            assert e["state"]==reference and e["max_sampled_capture"]>=1000 and 600<=e["ticks"]<=630,e
        r["analysis"]=characterize(r["events"]);r["status"]="complete"
        return r
    finally:
        try:
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:
            prior.clear()
            for k in ("FC_IR078C0_STACK","FC_IR078C0_SELECTOR","FC_IR078C0_NBT","FC_IR078C0B3_FORCELOAD_FIX","FC_IR078C0B4_AGENT_WITNESS"):os.environ.pop(k,None)
            write(dest/"trajectory.json",r)
def run(block):
    dest=OUT/str(block);dest.mkdir(parents=True,exist_ok=True);pack=coverage.source("blastback")
    assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest()==frozen.CENSUS_SHA
    ref=json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
    r={"block":block,"sha256":pack.sha256,"rows":[],"status":"started"}
    for i,a in enumerate(ORDERS[block]):
        d=dest/(str(i)+"-"+a);d.mkdir()
        try:x=run_arm(a,d,ref)
        except Exception as exc:x={"arm":a,"status":"invalid","error":repr(exc)}
        r["rows"].append({k:v for k,v in x.items() if k!="events"});write(dest/"stability.json",r)
        print("IR078C0B6_ARM",json.dumps(r["rows"][-1]),flush=True)
    r["status"]="complete" if all(x["status"]=="complete" for x in r["rows"]) else "invalid"
    write(dest/"stability.json",r);assert r["status"]=="complete"
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("stability.json")]
    complete=len(rows)==2 and {r["block"] for r in rows}=={0,1} and all(r["status"]=="complete" for r in rows)
    result={"complete":complete,"diagnostic_only":True,"blocks":sorted(rows,key=lambda r:r["block"])}
    if complete:
        result["last4_stable_arms"]=sum(x["analysis"]["last4_stable"] for r in rows for x in r["rows"])
        result["original_gate_pass_arms"]=sum(x["analysis"]["original_warmup_pass"] and x["analysis"]["original_holdout_spread"]<=.05 and all(x["analysis"]["quality"][:x["analysis"]["original_warmup_count"]+1]) for r in rows for x in r["rows"])
    write(OUT/"summary.json",result);print("IR078C0B6_SUMMARY",json.dumps(result),flush=True);assert complete
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:
        pilot.acquire();assert verify(prior.PATCH)["variant"]=="delegate";run(int(sys.argv[1]))
