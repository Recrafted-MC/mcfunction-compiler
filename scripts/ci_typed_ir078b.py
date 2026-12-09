#!/usr/bin/env python3
"""IR078B factorial Vein Miner study; separate uninstrumented CPU/JMX/counter arms."""
import json
import os
from pathlib import Path
import statistics as st
import subprocess
import sys
from ci_typed_ir077_measurement import flags
from ci_typed_ir065_coverage import source,base
ROOT=base.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078B"
ARMS=("A","B","C","D")
ORDERS=(("A","B","D","C"),("B","C","A","D"),("C","D","B","A"),("D","A","C","B"))
def arm_flags(arm,metrics=False):
    assert arm in ARMS and (not metrics or arm in ("C","D"))
    return flags("ir076" if arm in ("B","D") else "native","vm")|{
        "FC_WRAPPER_PROBE":str(arm!="A").lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS":str(arm in ("C","D")).lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS_METRICS":str(metrics).lower()}
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2)+"\n")
def boot(arm,metric,dest,stack="fabric",data_ablation=False,interaction_mechanism=False,research_bypass=False):
    dest.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not k.startswith("FC_")}
    env.update(FC_IR077_RUN_ARM="ir076" if arm in ("B","D") else "native",
        FC_IR077_METRIC="allocation" if metric=="allocation" else "cpu",
        FC_IR077_OUTPUT=str(dest),FC_IR078B_ARM=arm,
        FC_IR078B_METRICS=str(metric=="mechanism").lower())
    if stack!="fabric":
        assert stack in ("lithium","lb113")
        env["FC_IR078C0_STACK"]=stack
    if os.environ.get("FC_IR078C0B1_PATCH"):
        assert stack=="lb113"
        env["FC_IR078C0B1_PATCH"]=os.environ["FC_IR078C0B1_PATCH"]
    for key in ("FC_IR078C0B4_AGENT_WITNESS","FC_IR078C0_SELECTOR","FC_IR078C0_NBT","FC_IR078C0B3_FORCELOAD_FIX"):
        if key in os.environ:env[key]=os.environ[key]
    if data_ablation:
        assert arm=="D" and stack=="lb113"
        env["FC_IR078C0_DATA_ABLATION"]="true"
    if research_bypass:
        assert arm=="D" and stack=="lb113"
        env["FC_IR078C0A_RESEARCH_BYPASS"]="true"
    if interaction_mechanism:
        assert metric=="mechanism" and stack=="lb113"
        env["FC_IR078C0_MECHANISM"]="true"
    cmd=[sys.executable,str(ROOT/"scripts/run_veinminer_profile.py"),
        "--stack",stack,"--compiler-mode","off","--side","4","--capture-timeout","150",
        "--no-spark","--capture-server-thread-cpu","--tick-stability-diagnostics",
        "--setup-rcon-timeout-seconds","30","--startup-readiness-record",str(dest/"startup.json")]
    with (dest/"runner.log").open("w") as log:
        p=subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=750)
    assert p.returncode==0,(dest/"runner.log").read_text()[-4000:]
    e=json.loads((dest/"results.json").read_text())
    assert e["ir078b_arm"]==arm and e["valid_native_workload"] and e["work_after"]==e["work_expected"]==63
    assert e["ir078b_metrics"]==(metric=="mechanism") and e["spark"] is None
    assert e["diagnostic_only"]==(metric=="mechanism")
    cpu=e["server_thread_event_cpu"];allocation=e["ir077_allocation"]
    r={"event":e,"cpu_ns_per_work":cpu["server_thread_cpu_running_ns"]/63,
        "wall_ns_per_work":e["operation_completion_seconds"]*1e9/63,
        "quality_pass":cpu["host_quality_pass"] and cpu["server_thread_cpu_running_ns"]>=500_000_000 and e["tick_pre_event_stability"]["stable"]}
    if metric=="allocation":
        assert allocation is not None
        r["server_bytes_per_work"]=allocation["delta"]["server_bytes"]/63
        r["jvm_bytes_per_work"]=allocation["delta"]["jvm_bytes"]/63
    else:assert allocation is None
    if metric=="mechanism":
        assert e["selective_macro_argument_calls_delta"]>0
        assert e["selective_macro_diagnostics_delta"]["attempted"]>=e["selective_macro_argument_calls_delta"]
        r["macro_used"]=e["selective_macro_argument_calls_delta"]
        r["macro_diagnostics"]=e["selective_macro_diagnostics_delta"]
    return r
def run(metric,block):
    dest=OUT/metric/str(block);dest.mkdir(parents=True,exist_ok=True)
    order=("C","D","D","C") if metric=="mechanism" else ORDERS[block]+tuple(reversed(ORDERS[block]))
    report={"metric":metric,"block":block,"order":order,"status":"started","rows":[]}
    try:
        report["publisher_sha256"]=source("veinminer").sha256
        for i,arm in enumerate(order):
            row={"arm":arm,"index":i,"flags":arm_flags(arm,metric=="mechanism"),"status":"started"}
            report["rows"].append(row);write(dest/"factorial.json",report)
            try:row.update(boot(arm,metric,dest/(str(i)+"-"+arm)),status="complete")
            except Exception as exc:row.update(status="invalid",error=repr(exc))
            write(dest/"factorial.json",report)
            print("IR078B_ARM",json.dumps({k:v for k,v in row.items() if k!="event"}),flush=True)
        report["status"]="complete" if all(r["status"]=="complete" for r in report["rows"]) else "invalid"
    finally:write(dest/"factorial.json",report)
    assert report["status"]=="complete"
def compare(rows,key):
    means={a:st.mean(r[key] for r in rows if r["arm"]==a) for a in ARMS}
    spread=max((max(v)-min(v))/st.mean(v) for a in ARMS for v in [[r[key] for r in rows if r["arm"]==a]])
    a,b,c,d=(means[x] for x in ARMS)
    return {"means":means,"max_same_arm_spread":spread,
        "reductions":{"typed_alone":1-b/a,"macro_alone":1-c/a,"typed_with_macro":1-d/c,
        "macro_with_typed":1-d/b,"combined":1-d/a},
        "multiplicative_interaction":d*a/(b*c)-1}
def summarize(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("factorial.json")]
    result={"campaign_count":len(reports),"metrics":{},"default_promotion":False}
    for metric,key in (("cpu","cpu_ns_per_work"),("allocation","server_bytes_per_work")):
        blocks=[r for r in reports if r["metric"]==metric]
        valid=[compare(r["rows"],key)|{"block":r["block"]} for r in blocks if r["status"]=="complete" and len(r["rows"])==8 and all(x["quality_pass"] for x in r["rows"])]
        aa=max((r["max_same_arm_spread"] for r in valid),default=None)
        qualified=len(valid)==4 and {r["block"] for r in valid}==set(range(4)) and aa<=.05
        threshold=max(.05,2*aa) if aa is not None else None
        decisions={}
        for name in ("typed_alone","macro_alone","typed_with_macro","macro_with_typed","combined"):
            v=[r["reductions"][name] for r in valid]
            decisions[name]={"median":st.median(v) if v else None,"blocks":v,"decision":
                "unqualified" if not qualified else "accepted_scoped_reduction" if min(v)>=threshold else "detected_scoped_regression" if max(v)<=-threshold else "inconclusive"}
        result["metrics"][metric]={"blocks":valid,"qualified":qualified,"threshold":threshold,"contrasts":decisions,
            "interaction_median":st.median(r["multiplicative_interaction"] for r in valid) if valid else None}
    result["mechanism"]=[{k:v for k,v in x.items() if k!="event"} for r in reports if r["metric"]=="mechanism" for x in r["rows"]]
    write(OUT/"summary.json",result);print(json.dumps(result,indent=2))
    assert len(reports)==9 and all(r["status"]=="complete" for r in reports)
if __name__=="__main__":
    if sys.argv[1]=="summary":summarize(sys.argv[2])
    else:run(sys.argv[1],int(sys.argv[2]))
