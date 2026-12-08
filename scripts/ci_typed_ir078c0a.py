#!/usr/bin/env python3
"""Bellows-aware data-terminal gate: same-stack oracle, mechanism and paired measurement."""
import json
import os
from pathlib import Path
import statistics as st
import sys
import ci_typed_ir078c0 as pilot
import ci_typed_ir078b as vm
import ci_typed_ir065_coverage as coverage
import ci_typed_ir073_data as data
import ci_typed_ir077_measurement as measure
from ci_typed_ir077_publishers import spread
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0A"
ORDERS=("EFGGFE","FGEEGF","GEFFEG")
def write(p,x):pilot.write(p,x)
def expected(status,requested,enabled,bellows,bypass=False):
    for k,v in (("requested",requested),("enabled",enabled),("bellows_present",bellows),("research_bypass",bypass)):
        assert f"typed_data_{k}={str(v).lower()}" in status,status
def opts(typed):
    return measure.flags("ir076" if typed else "native","fc_ir")|{"FC_TYPED_IR_DIAGNOSTICS":str(typed).lower()}
def fixture(stack,typed,dest):
    base=data.base;dest.mkdir(parents=True,exist_ok=True);base.OUT=dest
    base.FUNCTIONS={"ir073_"+k:v for k,v in data.ROOTS.items()}|data.CHILDREN
    base.options=lambda _:opts(typed)
    os.environ["FC_IR078C0A_FIXTURE_STACK"]=stack
    p,c,l=base.start("native")
    r={"stack":stack,"typed":typed,"cases":{},"status":"started"}
    try:
        status=c.command("functioncompiler status");r["runtime_status"]=status
        expected(status,typed,typed and stack!="lb113",stack=="lb113")
        pilot.verify_stack(c,stack,dest)
        data.setup(c)
        for name in data.ROOTS:
            data.reset(c,name);data.invoke(c,name);r["cases"][name+"/full"]=data.snap(c)
        for name in ("copy","entity_write","entity_read","source_first","target_missing","fanout","guard","nested","append_self"):
            for q in (1,2,3,4,6,8,12,32,65536):
                data.reset(c,name)
                c.command(f"gamerule minecraft:max_command_sequence_length {q}")
                data.invoke(c,name,callback=True)
                c.command("gamerule minecraft:max_command_sequence_length 65536")
                r["cases"][name+"/"+str(q)]=data.snap(c)
        if typed:
            raw=c.command("functioncompiler ir008");r["metrics"]=raw
            import re
            counters={k:int(v) for k,v in re.findall(r"\b(ir073_\w+)=(\d+)",raw)}
            assert "ir073_leaf" in counters
            assert (counters["ir073_leaf"]>0)==(stack!="lb113"),counters
            assert "ir061_entered=" in raw and int(re.search(r"\bir061_entered=(\d+)",raw)[1])>0,raw
        r["status"]="complete"
        return r
    finally:
        base.stop(p,c,l);os.environ.pop("FC_IR078C0A_FIXTURE_STACK",None)
        write(dest/"fixture.json",r)
def parity(stack):
    dest=OUT/"parity"/stack;dest.mkdir(parents=True,exist_ok=True)
    pilot.acquire()
    a=fixture(stack,False,dest/"native");b=fixture(stack,True,dest/"guarded")
    mismatches=[k for k in a["cases"] if a["cases"][k]!=b["cases"].get(k)]
    write(dest/"parity.json",{"cases":len(a["cases"]),"mismatches":mismatches,"passed":not mismatches})
    assert not mismatches,mismatches
    print("IR078C0A_PARITY",stack,len(a["cases"]),flush=True)
def boot(arm,metric,dest):
    # E native control, F explicitly reproduces previous experimental bypass,
    # G uses automatic gate with data flag requested, not manual ablation.
    r=vm.boot("C" if arm=="E" else "D",metric,dest,stack="lb113",
              interaction_mechanism=metric=="mechanism",research_bypass=arm=="F")
    pilot.verify_loaded(dest,"lb113")
    e=r["event"]
    assert not e["ir078c0_data_ablation"]
    expected(e["ir078c0a_typed_status"],arm!="E",arm=="F",True,arm=="F")
    if metric=="mechanism":
        d=coverage.deltas(e["ir078c0_before"],e["ir078c0_after"])
        if arm=="E":
            assert not d or d.get("ir073_leaf",0)==0,d
            r["typed_counters_available"]="ir073_leaf" in d
        else:
            assert "ir073_leaf" in d and (d["ir073_leaf"]>0)==(arm=="F"),d
            assert d.get("ir061_entered",0)>0,d
        r["data_counters"]={k:v for k,v in d.items() if k.startswith("ir073_")}
    return r
def run(metric,block):
    dest=OUT/metric/str(block);dest.mkdir(parents=True,exist_ok=True)
    pilot.acquire();pack=coverage.source("veinminer")
    report={"metric":metric,"block":block,"rows":[],"status":"started","sha256":pack.sha256}
    for i,arm in enumerate("EFG" if metric=="mechanism" else ORDERS[block]):
        row={"arm":arm,"status":"started"};report["rows"].append(row)
        try:row.update(boot(arm,metric,dest/(str(i)+"-"+arm)),status="complete")
        except Exception as e:row.update(status="invalid",error=repr(e))
        write(dest/"report.json",report)
        print("IR078C0A_ARM",json.dumps({k:v for k,v in row.items() if k!="event"}),flush=True)
    report["status"]="complete" if all(r["status"]=="complete" for r in report["rows"]) else "invalid"
    write(dest/"report.json",report);assert report["status"]=="complete"
def summary(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("report.json") if "COMPILER-IR-078C0A" in str(p)]
    parity_reports=[json.loads(p.read_text()) for p in Path(root).rglob("parity.json")]
    result={"reports":len(reports),"parity":parity_reports,"metrics":{},"no_promotion":True}
    for metric,key in (("cpu","cpu_ns_per_work"),("allocation","server_bytes_per_work")):
        blocks=[]
        for r in sorted((x for x in reports if x["metric"]==metric),key=lambda x:x["block"]):
            if r["status"]!="complete":continue
            groups={a:[x[key] for x in r["rows"] if x["arm"]==a] for a in "EFG"}
            m={a:st.mean(v) for a,v in groups.items()}
            blocks.append({"block":r["block"],"values":m,"spread":max(spread(v) for v in groups.values()),"quality":all(x["quality_pass"] for x in r["rows"]),"guard_reduction":1-m["G"]/m["F"],"guard_vs_native":1-m["G"]/m["E"]})
        threshold=max(.05,2*max((x["spread"] for x in blocks),default=0))
        qualified=len(blocks)==3 and all(x["quality"] and x["spread"]<=.05 for x in blocks)
        result["metrics"][metric]={"blocks":blocks,"threshold":threshold,"qualified":qualified,"accepted":qualified and all(x["guard_reduction"]>=threshold for x in blocks)}
    result["mechanism"]=[{k:v for k,v in x.items() if k!="event"} for r in reports if r["metric"]=="mechanism" for x in r["rows"]]
    write(OUT/"summary.json",result);print(json.dumps(result,indent=2))
    assert len(reports)==7 and len(parity_reports)==2 and all(p["passed"] for p in parity_reports) and all(r["status"]=="complete" for r in reports)
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="parity":parity(sys.argv[2])
    elif sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(sys.argv[1],int(sys.argv[2]))
