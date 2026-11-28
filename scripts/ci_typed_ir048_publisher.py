#!/usr/bin/env python3
"""IR048 original Blastback incremental CPU pilot, exact five-function scope."""
from __future__ import annotations
import hashlib
import json
import os
import re
import statistics as stats
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir048 import KEYS
from ci_typed_ir013 import stop,stat
from ci_server_event_cpu import find_server_thread

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-048-PUBLISHER"
SCHEDULE=("base","context","context","base","context","base","base","context")
LIMIT=.05
MIN_CPU=500_000_000
TARGETS=()
SITES=()
REFERENCE=None

def options(arm,diagnostic):
    return pub.base.DISABLED_FLAGS | {
        "FC_TYPED_COMPILER_PROFILE":"validated",
        "FC_WRAPPER_PROBE":"true",
        "FC_TYPED_IR_MODE":"bytecode",
        "FC_TYPED_IR_NAMESPACE":"erb",
        "FC_TYPED_IR_FUNCTION_FILTER":",".join(TARGETS),
        "FC_TYPED_IR_CONTEXT_DISPATCH":str(arm=="context").lower(),
        "FC_TYPED_IR_DIAGNOSTICS":str(diagnostic).lower(),
        "FC_TYPED_IR_DIRECT_FUNCTION":"false",
        "FC_TYPED_IR_NATIVE_FORK_PLAN":"false",
        "FC_TYPED_IR_COMPILED_FORK":"false",
        "FC_IR048_CENSUS":"false",
        "FC_IR048_NATIVE_HARNESS":"false",
        "FC_IR041_COMPILE_TIMING":"false",
        "FC_IR042_COMPILE_TARGET":"",
        "FC_BENCH_COMPILE_TIMING":"false",
        "FC_FUNCTION_TIMING":"false",
        "FC_SCORE_ADD_METRICS":"false",
        "FC_SCORE_ADD_TIMING":"false",
        "FC_RUNTIME_TRACE":"false",
        "FC_COMMAND_CALLBACK_METRICS":"false",
        "FC_SCHED_ARCH_COUNTERS":"false",
        "FC_TYPED_IR_COST_POLICY":"",
    }

def launch(label,arm,diagnostic):
    pub.base.OUT=OUT
    pub.base.options=lambda _:options(arm,diagnostic)
    return pub.base.launch(label)

def verify_status(client):
    status=client.command("functioncompiler status")
    assert "typed_profile=validated" in status and "fixture_build=false" in status,status
    return status

def ledger(client,pack,arm):
    result={}
    sites=set()
    for fid in TARGETS:
        raw=client.command("functioncompiler ir016 "+fid)
        assert raw.startswith("IR016 function="+fid+" ") and "..." not in raw,raw
        assert "direct_candidate=false" in raw,raw
        spans={}
        pos=0
        for k,start,length in re.findall(r"([A-Z])(\d+):(\d+)",raw.split("layout=",1)[1]):
            start,length=int(start)-1,int(length)
            assert start==pos and length>=1,raw
            for i in range(start,start+length):
                spans[str(i)]=k
                if k=="H":sites.add((fid,i))
            pos+=length
        assert pos==len(pack.functions[fid])==stat(raw,"source_lines"),raw
        assert sum(k=="H" for k in spans.values())==stat(raw,"typed_context_calls"),raw
        result[fid]={"raw":raw,"spans":spans}
    expected={(s["function"],s["index"]) for s in SITES} if arm=="context" else set()
    assert sites==expected,(sites,expected)
    return result

def counters(client):
    raw=client.command("functioncompiler ir008")
    return {k:stat(raw,k) for k in KEYS}

class BoundaryClient:
    """Reuse exact native census event boundaries without enabling a census."""
    def __init__(self,client):
        self.client=client
        self.before=None
        self.after=None
    def command(self,command):
        if command=="functioncompiler exec-census-start":
            assert self.before is None
            self.before=counters(self.client)
            return "FC_EXEC started (IR048 counter boundary only)"
        if command=="functioncompiler exec-census-stop":
            assert self.before is not None and self.after is None
            self.after=counters(self.client)
            return "FC_EXEC ended overflow=0 (IR048 counter boundary only)"
        return self.client.command(command)

def diagnostic(pack,arm):
    label="diagnostic-"+arm
    proc,client,log=launch(label,arm,True)
    r={"arm":arm,"status":"started"}
    try:
        r["profile"]=verify_status(client)
        r["ledgers"]=ledger(client,pack,arm)
        wrapped=BoundaryClient(client)
        r["event"]=pub.event(wrapped,label=label,census=True)
        assert r["event"]["state"]==REFERENCE,"frozen native restoration mismatch"
        assert wrapped.before is not None and wrapped.after is not None
        d={k:wrapped.after[k]-wrapped.before[k] for k in KEYS}
        r["runtime_deltas"]=d
        if arm=="base":
            assert not any(d.values()),d
        else:
            assert d["ir048_entered"]>0 and d["ir048_empty"]>0 and d["ir048_single"]>0,d
            assert d["ir048_entered"]==d["ir048_empty"]+d["ir048_single"],d
            assert d["ir048_single"]==d["ir048_terminals"],d
            assert not any(d[k] for k in ("ir048_multi","ir048_fallbacks","ir048_errors","ir048_limit_errors","ir048_lowered")),d
            assert d["ir048_empty_debits"]>0 and d["ir048_modifiers"]>0,d
        r["status"]="accepted"
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        stop(proc,client,log)
        pub.save(label,r)
        print("IR048_PUBLISHER_DIAG "+json.dumps({k:v for k,v in r.items() if k not in ("event","ledgers")}),flush=True)

def match_layouts(a,b):
    expected={(s["function"],str(s["index"])) for s in SITES}
    for fid in TARGETS:
        x,y=a[fid]["spans"],b[fid]["spans"]
        assert x.keys()==y.keys()
        for i in x:
            if (fid,i) in expected:
                assert x[i] in ("V","F","S") and y[i]=="H",(fid,i,x[i],y[i])
            else:
                assert x[i]==y[i],(fid,i,x[i],y[i])

def cost(e):
    return e["cpu_ns_per_tick"]

def spread(events):
    values=[cost(e) for e in events]
    return (max(values)-min(values))/stats.median(values)

def quality(e):
    return (e["cpu"]["host_quality_pass"]
            and e["cpu"]["server_thread_cpu_running_ns"]>=MIN_CPU
            and e["environment"]["affinity_stable"]
            and 600<=e["ticks"]<=630)

def timed(index,arm):
    label=f"boot-{index}-{arm}"
    proc,client,log=launch(label,arm,False)
    r={"arm":arm,"index":index,"status":"started","warmup":[],"measurement":[]}
    try:
        r["profile"]=verify_status(client)
        thread=find_server_thread(proc.pid)
        def sample(name):
            e=pub.event(client,thread,label+"-"+name)
            assert e["state"]==REFERENCE,"frozen native restoration mismatch"
            return e
        # Fixed cap; keep every event, no selective retries of treatment.
        for i in range(4):
            r["warmup"].append(sample("warm"+str(i)))
            pub.save(label,r)
            if len(r["warmup"])>=2 and spread(r["warmup"][-2:])<=LIMIT:
                break
        else:
            r["status"]="warmup_unqualified";return r
        # Every warmup and measurement must satisfy host/exposure gate.
        if not all(quality(e) for e in r["warmup"]):
            r["status"]="warmup_host_unqualified";return r
        for i in range(2):
            r["measurement"].append(sample("measured"+str(i)))
            pub.save(label,r)
        r["median_cpu_ns_per_tick"]=stats.median(map(cost,r["measurement"]))
        r["measurement_spread"]=spread(r["measurement"])
        r["holdout_spread"]=spread(r["warmup"][-2:]+r["measurement"])
        r["status"]="complete" if (all(quality(e) for e in r["measurement"])
                 and r["holdout_spread"]<=LIMIT) else "measurement_unqualified"
        return r
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        stop(proc,client,log)
        pub.save(label,r)
        print("IR048_PUBLISHER_BOOT "+json.dumps({k:v for k,v in r.items() if k not in ("profile","warmup","measurement")}),flush=True)

def analyze(boots):
    complete=len(boots)==len(SCHEDULE) and all(b["status"]=="complete" for b in boots)
    blocks=[]
    for i in (0,4):
        group=boots[i:i+4]
        if len(group)!=4 or any(b["status"]!="complete" for b in group):continue
        a=[b["median_cpu_ns_per_tick"] for b in group if b["arm"]=="base"]
        b=[b["median_cpu_ns_per_tick"] for b in group if b["arm"]=="context"]
        blocks.append({"order":"ABBA" if i==0 else "BAAB",
                       "base_ns_per_tick":stats.mean(a),"context_ns_per_tick":stats.mean(b),
                       "base_aa":abs(1-a[1]/a[0]),"context_aa":abs(1-b[1]/b[0]),
                       "reduction":1-stats.mean(b)/stats.mean(a)})
    aa=max((max(b["base_aa"],b["context_aa"]) for b in blocks),default=None)
    qualified=complete and aa is not None and aa<=LIMIT and len(blocks)==2
    threshold=max(LIMIT,2*aa) if aa is not None else None
    reductions=[b["reduction"] for b in blocks]
    faster=qualified and min(reductions)>=threshold
    slower=qualified and max(reductions)<=-threshold
    return {"qualified":bool(qualified),"max_absolute_aa":aa,"required_effect":threshold,
            "blocks":blocks,"median_reduction":stats.median(reductions) if reductions else None,
            "finding":"speedup" if faster else "regression" if slower else "inconclusive" if qualified else "unqualified",
            "pilot_gate_pass":bool(faster),"regression_detected":bool(slower),
            "general_datapack_speedup":False}

def main():
    global TARGETS,SITES,REFERENCE
    OUT.mkdir(parents=True,exist_ok=True)
    # No inherited optimizer toggles; explicit matching profile below.
    for key in list(os.environ):
        if key.startswith("FC_"):del os.environ[key]
    pub.OUT=OUT
    publisher=pub.base.original_publisher()
    raw=census.CENSUS.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
    ref=json.loads(raw)
    pack=pub.Pack("blastback",pub.base.PACK,pub.base.PIN)
    SITES=census.join(ref,pack)
    TARGETS=tuple(sorted({s["function"] for s in SITES}))
    assert len(TARGETS)==5 and len(SITES)==7
    REFERENCE=ref["event"]["state"]
    a,b=options("base",False),options("context",False)
    assert {k for k in a if a[k]!=b[k]}=={"FC_TYPED_IR_CONTEXT_DISPATCH"}
    r={"status":"started","publisher":publisher,"sites":SITES,"targets":TARGETS,
       "schedule":SCHEDULE,"arms":{"base":a,"context":b},"diagnostic":{},"boots":[],
       "production_promotion":False}
    try:
        for arm in ("base","context"):
            r["diagnostic"][arm]=diagnostic(pack,arm)
            pub.save("results",r)
        match_layouts(r["diagnostic"]["base"]["ledgers"],r["diagnostic"]["context"]["ledgers"])
        for index,arm in enumerate(SCHEDULE):
            r["boots"].append(timed(index,arm))
            pub.save("results",r)
        r["summary"]=analyze(r["boots"])
        r["status"]="complete"
        print("IR048_PUBLISHER_SUMMARY "+json.dumps(r["summary"]),flush=True)
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:
        pub.save("results",r)

if __name__=="__main__":
    main()
