#!/usr/bin/env python3
"""Separate Vein data-terminal ablation and Blastback Bellows query/maintenance study."""
import hashlib
import json
import os
from pathlib import Path
import statistics as st
import sys
from collections import Counter
import ci_typed_ir078c0 as pilot
import ci_typed_ir078b as vm
import ci_typed_ir065_coverage as coverage
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as frozen
from ci_typed_ir077_measurement import AllocationProbe,flags
from ci_typed_ir077_publishers import spread
from ci_typed_ir078a_profile import Recording,window_events
from analyze_veinminer_jfr_cpu import _frames
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
import subprocess
from datetime import datetime
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0-FOLLOWUP"
VEIN={"E":("C",False),"F":("D",False),"G":("D",True)}
VORDERS=("EFGGFE","FGE EGF".replace(" ",""),"GEF FEG".replace(" ",""))
# N=no Bellows, O=installed both off, S=selector only, T=NBT only, B=both on
BLAST={"N":("lithium",False,False),"O":("lb113",False,False),"S":("lb113",True,False),"T":("lb113",False,True),"B":("lb113",True,True)}
BORDERS=("NOSTB","B T S O N".replace(" ",""))
def write(p,x):pilot.write(p,x)
def vein(arm,metric,dest):
    code,ablate=VEIN[arm]
    r=vm.boot(code,metric,dest,stack="lb113",data_ablation=ablate,interaction_mechanism=metric=="mechanism")
    pilot.verify_loaded(dest,"lb113")
    e=r["event"];assert e["ir078c0_data_ablation"]==ablate
    if metric=="mechanism":
        d=coverage.deltas(e["ir078c0_before"],e["ir078c0_after"])
        assert "ir073_leaf" in d,d
        assert (d["ir073_leaf"]>0)==(arm=="F"),d
        r["data_terminal_deltas"]={k:v for k,v in d.items() if k.startswith("ir073_")}
    return r
def path_counts(rec,tid):
    # Mixin handlers are woven into Minecraft classes: match method names too.
    raw=subprocess.run(["jfr","print","--json","--stack-depth","128","--events","jdk.CPUTimeSample,jdk.CPUTimeSamplesLost",str(rec.path)],capture_output=True,text=True,timeout=120,check=True)
    events=json.loads(raw.stdout)["recording"]["events"]
    start=datetime.fromisoformat((rec.dest/"window-start.txt").read_text())
    end=datetime.fromisoformat((rec.dest/"window-end.txt").read_text())
    events,_=window_events(events,tid,"profile-cpu",start,end)
    counts=Counter();methods=Counter();n=0
    for e in events:
        if e["type"]!="jdk.CPUTimeSample":continue
        v=e["values"];t=v.get("eventThread") or {}
        if t.get("javaName")!="Server thread" or int(t.get("osThreadId") or -1)!=tid or v.get("failed"):continue
        frames=_frames(v)
        if not frames:continue
        n+=1;labels=set()
        for c,m in frames:
            if "bellows" in (c+"."+m).lower():
                labels.add("bellows-any");methods[c+"."+m]+=1
                if any(k in m.lower() for k in ("addentitytotagmap","removeentityfromtagmap","bellows_add","bellows_remove","bellows_load")):labels.add("bellows-index-maintenance")
                if any(k in m.lower() for k in ("gettaggedentities","getentities","addentities")):labels.add("bellows-index-query")
            if c.startswith("net.minecraft.commands.arguments.selector."):labels.add("selector")
            if c.startswith("net.minecraft.world.level.entity."):labels.add("entity-lookup")
            if c.startswith("net.minecraft.world.entity.") and m in ("save","saveWithoutId","load"):labels.add("entity-serialization")
        counts.update(labels)
    return {"samples":n,"paths":dict(counts),"fractions":{k:v/n for k,v in counts.items()},"bellows_frames":methods.most_common(50)}
def blast(arm,metric,dest):
    stack,selector,nbt=BLAST[arm];base=coverage.base
    os.environ.update(FC_IR078C0_STACK=stack)
    if stack=="lb113":os.environ.update(FC_IR078C0_SELECTOR=str(selector).lower(),FC_IR078C0_NBT=str(nbt).lower())
    base.OUT=pub.OUT=dest;base.options=lambda _:flags("native","erb")
    assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest()==frozen.CENSUS_SHA
    reference=json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
    p,c,log=base.launch("ir078c0-"+arm);probe=rec=None
    try:
        thread=find_server_thread(p.pid);warm=[]
        for i in range(4 if metric!="profile" else 2):
            e=pub.event(c,thread,"warm-"+str(i));warm.append(e);write(dest/"warmup.json",warm)
            assert e["state"]==reference
            if metric!="profile" and len(warm)>=2 and spread([x["cpu_ns_per_tick"] for x in warm[-2:]])<=.05:break
        if metric=="allocation":probe=AllocationProbe(dest/"allocation")
        if metric=="profile":rec=Recording(dest,"profile-cpu")
        e=pub.event(c,thread,"measured",allocation=probe,recording=rec);write(dest/"event.json",e)
        assert e["state"]==reference and e["max_sampled_capture"]>=1000 and 600<=e["ticks"]<=630
        cpu=e["cpu"];stable=spread([x["cpu_ns_per_tick"] for x in warm[-2:]])<=.05
        host=cpu["host_quality_pass"] and cpu["server_thread_cpu_running_ns"]>=500_000_000
        warm_host=all(x["cpu"]["host_quality_pass"] and x["cpu"]["server_thread_cpu_running_ns"]>=500_000_000 and 600<=x["ticks"]<=630 for x in warm)
        holdout=spread([x["cpu_ns_per_tick"] for x in warm[-2:]]+[e["cpu_ns_per_tick"]])<=.05
        r={"event":e,"cpu_ns_per_work":e["cpu_ns_per_tick"],"quality_pass":host and warm_host and stable and (holdout or metric!="cpu"),
            "warmup_stable":stable,"holdout_stable":holdout,"host_quality_pass":host,"warmup_host_quality":warm_host}
        if probe:r["server_bytes_per_work"]=e["allocation"]["delta"]["server_bytes"]/e["ticks"]
        if rec:
            a=rec.analyze(cpu["server_thread_tid"]);x=path_counts(rec,cpu["server_thread_tid"])
            assert x["samples"]==a["samples"]
            r["attribution"]={"categories":a["categories"],"paths":a["overlapping_paths"],"bellows":x}
            r["quality_pass"]=host and warm_host # mechanism only, not timing qualification
            write(dest/"bellows-paths.json",x)
        return r
    finally:
        if rec:rec.close()
        if probe:probe.close()
        stop(p,c,log)
        pilot.verify_loaded(dest,stack)
        for k in ("FC_IR078C0_STACK","FC_IR078C0_SELECTOR","FC_IR078C0_NBT"):os.environ.pop(k,None)
def run(pack,metric,block):
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    dest=OUT/pack/metric/str(block);dest.mkdir(parents=True,exist_ok=True)
    r={"pack":pack,"metric":metric,"block":block,"status":"started","rows":[]}
    try:
        r["mods"]=pilot.acquire();p=coverage.source(pack);r["publisher_sha256"]=p.sha256
        order=("EFG" if metric=="mechanism" else VORDERS[block]) if pack=="veinminer" else BORDERS[block]
        for i,arm in enumerate(order):
            d=dest/(str(i)+"-"+arm);d.mkdir()
            row={"arm":arm,"status":"started"};r["rows"].append(row);write(dest/"followup.json",r)
            try:row.update((vein if pack=="veinminer" else blast)(arm,metric,d),status="complete")
            except Exception as exc:row.update(status="invalid",error=repr(exc))
            write(dest/"followup.json",r)
            print("IR078C0_FOLLOWUP",json.dumps({k:v for k,v in row.items() if k!="event"}),flush=True)
        r["status"]="complete" if all(x["status"]=="complete" for x in r["rows"]) else "invalid"
    finally:write(dest/"followup.json",r)
    assert r["status"]=="complete"
def summary(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("followup.json")]
    result={"reports":len(reports),"groups":{},"no_promotion":True}
    for pack,metric in (("veinminer","cpu"),("veinminer","allocation"),("veinminer","mechanism"),("blastback","cpu"),("blastback","allocation"),("blastback","profile")):
        blocks=[r for r in reports if r["pack"]==pack and r["metric"]==metric]
        g={"blocks":[]};result["groups"][pack+"/"+metric]=g
        for r in sorted(blocks,key=lambda x:x["block"]):
            rows=r["rows"];good=r["status"]=="complete" and all(x.get("quality_pass") for x in rows)
            block={"block":r["block"],"good":good,"bad_arms":[x["arm"] for x in rows if x["status"]!="complete" or not x.get("quality_pass")]}
            if metric in ("cpu","allocation") and r["status"]=="complete":
                key="cpu_ns_per_work" if metric=="cpu" else "server_bytes_per_work"
                groups={a:[x[key] for x in rows if x["arm"]==a] for a in set(x["arm"] for x in rows)}
                v={a:st.mean(xs) for a,xs in groups.items()};block["values"]=v
                if pack=="veinminer":
                    block["same_arm_spread"]=max(spread(xs) for xs in groups.values())
                    block["recovery_fraction"]=(v["F"]-v["G"])/(v["F"]-v["E"]) if v["F"]>v["E"] else None
                    block["reductions"]={"typed_cost":1-v["F"]/v["E"],"ablation_vs_full":1-v["G"]/v["F"],"ablation_vs_control":1-v["G"]/v["E"]}
                else:block["reductions"]={a:1-v[a]/v["N"] for a in v if a!="N"}
            else:block["observations"]=[{k:v for k,v in x.items() if k!="event"} for x in rows]
            g["blocks"].append(block)
        if pack=="veinminer" and metric in ("cpu","allocation"):
            bs=g["blocks"];qualified=len(bs)==3 and all(x["good"] and x["same_arm_spread"]<=.05 for x in bs)
            threshold=max(.05,2*max((x.get("same_arm_spread",0) for x in bs),default=0))
            g.update(qualified=qualified,threshold=threshold,ablation_reduction_accepted=qualified and all(x["reductions"]["ablation_vs_full"]>=threshold for x in bs))
    write(OUT/"summary.json",result);print(json.dumps(result,indent=2))
    assert len(reports)==13 and all(r["status"]=="complete" for r in reports)
if __name__=="__main__":
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
