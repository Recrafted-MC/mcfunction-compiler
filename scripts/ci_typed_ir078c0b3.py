#!/usr/bin/env python3
"""Tick-based visibility/readiness differential; no timing qualification."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b2 as prior
import ci_typed_ir061_compositional as fixture
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
from ci_typed_ir077_measurement import flags
from ir078_bellows_spatial_artifact import OUT as PATCH_OUT,verify
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B3"
CELLS=("A","B0","B1","C0","C1","D0","D1")
PROBES=("global_tag","global_marker","box_tag","shift_tag","all_box_tag","distance_tag")
MAX_TICKS=200
STABLE_TICKS=20
STABLE_SAMPLES=5
MAX_POLLS=100
def write(p,x):pilot.write(p,x)
def score(c,name):return fixture.score(c,name)
def tick(c):
    c.command("execute store result score #b3_tick fc_ir run time query gametime")
    t=score(c,"#b3_tick");assert isinstance(t,int) and t>=0,t
    return t
def witness(c):
    c.command("execute store success score #b3_forced fc_ir run forceload query 0 0")
    c.command("execute store success score #b3_loaded fc_ir run execute if loaded 0 64 0")
    return {"forced":score(c,"#b3_forced")==1,"loaded":score(c,"#b3_loaded")==1,"raw_forceload":c.command("forceload query 0 0")}
def switch(c,arm,on):
    if arm=="A":return None
    c.command("bellows selector-optimizations "+str(on).lower())
    raw=c.command("bellows selector-optimizations")
    assert ("enabled" if on else "disabled") in raw.lower(),raw
    return raw
def run_cases(c,arm,on,label,names,cases_spec=None):
    cases_spec=prior.CASES if cases_spec is None else cases_spec
    start=tick(c);reply=switch(c,arm,on);before=witness(c)
    cases={}
    for name in names:
        kind,tail,count,mask,order=cases_spec[name]
        for k in ("#count","#mask","#order"):c.command("scoreboard players set "+k+" fc_ir 0")
        pos="0 64 1" if kind=="marker" else "0 65 0"
        sort="" if ",sort=" in tail else ",sort=nearest"
        selector=f"@e[type=minecraft:{kind},{tail},tag=!fc078c0b3_{label}_{name}{sort}]"
        cmd=f"execute positioned {pos} as {selector} run function fc_ir:ir078c0b2_collect"
        raw=c.command(cmd)
        observed={k:score(c,"#"+k) for k in ("count","mask","order")}
        expected=dict(count=count,mask=mask,order=order)
        cases[name]={"selector":selector,"observed":observed,"expected":expected,"matches":observed==expected,"reply":raw}
    after=witness(c);end=tick(c)
    return {"start_tick":start,"end_tick":end,"switch":reply,"before":before,"after":after,"cases":cases}
def ready(row,names=PROBES):
    return all(row[k]["forced"] and row[k]["loaded"] for k in ("before","after")) and all(row["cases"][n]["matches"] for n in names)
def next_streak(streak,poll):
    if not poll["ready"]:return []
    end=poll["end_tick"]
    if streak and end<=streak[-1]:return streak
    return streak+[end]
def stable(streak):
    return len(streak)>=STABLE_SAMPLES and streak[-1]-streak[0]>=STABLE_TICKS
def setup(c,r,dest):
    # Same setup as C0B2, preserving its potentially premature indexed
    # readiness. The new gate below is independent of this setup check.
    r["setup_start_tick"]=tick(c)
    fixture.establish(c)
    r["after_marker_setup_tick"]=tick(c)
    c.command("scoreboard players set #ten fc_ir 10")
    for i,x in enumerate((1,4,7),1):
        c.command(f"scoreboard players set @e[tag=fc061_{i},limit=1] fc_ir {2**(i-1)}")
        c.command(f'summon minecraft:armor_stand {x} 66 1 {{NoGravity:1b,Tags:["fc078c0b2_box","fc078c0b2_box_{i}"]}}')
        sel=f"@e[type=minecraft:armor_stand,tag=fc078c0b2_box_{i},limit=1]"
        deadline=time.monotonic()+15
        while True:
            c.command("scoreboard players set #ready fc_ir 0")
            c.command(f"execute as {sel} run scoreboard players set #ready fc_ir 1")
            if score(c,"#ready")==1:break
            if time.monotonic()>deadline:raise AssertionError("armor stand unavailable")
            time.sleep(.1)
        c.command(f"scoreboard players set {sel} fc_ir {2**(i-1)}")
    r["setup_end_tick"]=tick(c)
    r["setup_witness"]=witness(c)
    write(dest/"readiness.json",r)
def trace_check(r,rows):
    by={}
    for t in rows:by.setdefault(t["selector"],[]).append(t)
    arm=r["cell"][0]
    for i,p in enumerate(r["polls"]):
        for mode in ("native","enabled"):
            for n,v in p[mode]["cases"].items():
                ts=by.get(v["selector"],[])
                assert ts,(i,mode,n)
                assert all("reflection-error:" not in t["candidates"]+t["returned_entities"] for t in ts),ts
                v["route"]={"indexed":any(t["route"]=="indexed-collection" for t in ts),"native_spatial":sum(t["native_spatial"] for t in ts),"handler_spatial":sum(t["handler_spatial"] for t in ts),"predicates":sum(t["predicates"] for t in ts)}
                if mode=="native" or arm=="A":
                    assert not v["route"]["indexed"],(i,mode,n,v)
                    if n not in ("global_tag","global_marker","nearest_tag"):assert v["route"]["native_spatial"]>0 and v["route"]["handler_spatial"]==0,(i,mode,n,v)
    for phase,d in r["oracle"].items():
        on=phase!="off"
        for n,v in d["cases"].items():
            ts=by.get(v["selector"],[]);assert ts,(phase,n)
            assert all("reflection-error:" not in t["candidates"]+t["returned_entities"] for t in ts),ts
            v["trace"]=ts
            route={"indexed":any(t["route"]=="indexed-collection" for t in ts),"native_spatial":sum(t["native_spatial"] for t in ts),"handler_spatial":sum(t["handler_spatial"] for t in ts),"predicates":sum(t["predicates"] for t in ts)}
            v["route"]=route
            if n not in ("global_tag","global_marker","nearest_tag"):
                if not on or arm in ("A","D"):assert route["native_spatial"]>0 and route["handler_spatial"]==0 and not route["indexed"],(phase,n,route)
                if on and arm=="C":assert route["handler_spatial"]>0 and not route["indexed"],(phase,n,route)
    if arm!="A":
        # On-mode global positive-tag query must actually use the index once
        # readiness is established, not just report a config switch.
        if r["gate_pass"]:
            for n in ("global_tag","global_marker"):
                assert r["polls"][-1]["enabled"]["cases"][n]["route"]["indexed"],n
                for phase in ("on1","on2"):assert r["oracle"][phase]["cases"][n]["route"]["indexed"],(phase,n)
    r["trace_verified"]=True
def main(cell,rep,*,out=OUT,instrumented=True,extended=False):
    assert cell in CELLS and rep in (0,1)
    arm=cell[0];stack="lithium" if arm=="A" else "lb113"
    dest=out/cell/str(rep);dest.mkdir(parents=True,exist_ok=True)
    pilot.acquire()
    os.environ.update(FC_IR078C0_STACK=stack,FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="false")
    if instrumented:os.environ["FC_IR078C0B2_TRACE"]="true"
    if arm!="A":os.environ["FC_IR078C0B3_FORCELOAD_FIX"]="true" if cell[1]=="1" else "false"
    if arm in "CD":
        patch=(PATCH_OUT/"delegate" if arm=="D" else PATCH_OUT)/"bellows-1.1.3-spatial-research.jar"
        assert verify(patch)["variant"]==("manual" if arm=="C" else "delegate")
        os.environ["FC_IR078C0B1_PATCH"]=str(patch)
    base=fixture.base;base.OUT=dest
    base.FUNCTIONS={"ir078c0b2_collect":["scoreboard players add #count fc_ir 1","scoreboard players operation #mask fc_ir += @s fc_ir","scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players operation #order fc_ir += @s fc_ir"]}
    base.options=lambda _:flags("native","fc_ir")
    r={"cell":cell,"replicate":rep,"forceload_fix":None if arm=="A" else cell[1]=="1","polls":[],"oracle":{},"gate_pass":False,"trace_verified":False,"status":"started","diagnostic_only":True}
    p=c=l=window=None;old=None
    with tempfile.TemporaryDirectory(prefix="ir078c0b3-") as tmp:
        root=Path(tmp);runtime=root/"runtime"
        try:
            if instrumented:
                agent,helper=census.build_agent(root)
                old=census.activate_agent(runtime,agent,helper);window=census.Window(runtime,dest)
            p,c,l=base.start("native")
            r["stack"]=pilot.verify_stack(c,stack,dest)
            setup(c,r,dest)
            if window:window.start(find_server_thread(p.pid)[0])
            r["poll_start_tick"]=tick(c);deadline=time.monotonic()+60;streak=[]
            for i in range(MAX_POLLS):
                row={"index":i}
                modes=("enabled","native") if (rep+i)%2==0 else ("native","enabled")
                row["mode_order"]=modes
                for mode in modes:
                    row[mode]=run_cases(c,arm,mode=="enabled",f"p{i}_{mode}",PROBES)
                row["end_tick"]=max(row[m]["end_tick"] for m in modes)
                row["native_ready"]=ready(row["native"])
                row["index_ready"]=ready(row["enabled"],("global_tag","global_marker"))
                row["ready"]=row["native_ready"] and row["index_ready"]
                streak=next_streak(streak,row)
                row["streak_samples"]=len(streak)
                row["streak_ticks"]=streak[-1]-streak[0] if streak else 0
                r["polls"].append(row)
                write(dest/"readiness.json",r)
                if stable(streak):
                    r["gate_pass"]=True;break
                if row["end_tick"]-r["poll_start_tick"]>=MAX_TICKS or time.monotonic()>=deadline:break
                # Sampling cadence only; readiness is determined by observed
                # game ticks, identity matches and persistent force-load status.
                time.sleep(.1)
            if r["gate_pass"]:
                for phase,on in (("on1",True),("off",False),("on2",True)):
                    r["oracle"][phase]=run_cases(c,arm,on,phase,tuple(prior.CASES))
                    write(dest/"readiness.json",r)
                r["final_native"]=run_cases(c,arm,False,"final_native",PROBES)
            if extended and r["gate_pass"]:
                switch(c,arm,True)
                extra={}
                def check(label,tail,expected):
                    spec={label:("marker",tail,*expected)}
                    extra[label]=run_cases(c,arm,True,label,(label,),spec)
                    assert ready(extra[label],(label,)),extra[label]
                check("furthest","tag=fc061_marker,limit=2,sort=furthest",(2,6,42))
                check("negative","tag=fc061_marker,tag=!fc061_2",(2,5,14))
                check("score_global","tag=fc061_marker,scores={fc_ir=2..}",(2,6,24))
                check("empty_global","tag=fc061_marker,tag=fc078c0b3_missing",(0,0,0))
                c.command("tag @e[tag=fc061_2,limit=1] add fc078c0b3_new")
                check("tag_add","tag=fc061_marker,tag=fc078c0b3_new",(1,2,2))
                c.command("tag @e[tag=fc061_2,limit=1] remove fc078c0b3_new")
                check("tag_remove","tag=fc061_marker,tag=fc078c0b3_new",(0,0,0))
                c.command("kill @e[tag=fc061_3,limit=1]")
                check("after_kill","tag=fc061_marker",(2,3,12))
                r["extended"]=extra
            if window:
                capture=window.finish();write(dest/"counters.json",capture)
                assert (dest/"trace-dropped.txt").read_text()=="0"
                assert capture["health"]["unmapped_queries"]==0 and capture["health"]["parser_errors"]=="0",capture["health"]
                trace_check(r,prior.trace_rows(dest/"query-trace.tsv"))
            r["status"]="complete"
        except Exception as exc:
            r["error"]=repr(exc);raise
        finally:
            try:
                if window:window.close()
                if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
            finally:
                census.retain_agent_diagnostics(runtime,dest)
                if old is not None:census.restore_agent(old)
                census.clean()
                for k in ("FC_IR078C0B1_PATCH","FC_IR078C0B2_TRACE","FC_IR078C0B3_FORCELOAD_FIX"):os.environ.pop(k,None)
                write(dest/"readiness.json",r)
    print("IR078C0B3_RESULT",json.dumps(compact(r)),flush=True)
    return r
def compact(r):
    first={}
    for mode,key in (("native","native_ready"),("enabled","index_ready")):
        q=next((p for p in r["polls"] if p[key]),None)
        first[mode]=None if q is None else [q[mode]["start_tick"]-r["setup_end_tick"],q[mode]["end_tick"]-r["setup_end_tick"]]
    return {"cell":r["cell"],"replicate":r["replicate"],"status":r["status"],"first_ready_tick_intervals":first,"polls":len(r["polls"]),"gate_pass":r["gate_pass"],"trace_verified":r["trace_verified"],"gate_tick":r["polls"][-1]["end_tick"]-r["setup_end_tick"] if r["gate_pass"] else None,"native_unready_polls":sum(not p["native_ready"] for p in r["polls"]),"indexed_unready_polls":sum(not p["index_ready"] for p in r["polls"]),"forced_failures":sum(not p[m][k]["forced"] for p in r["polls"] for m in ("native","enabled") for k in ("before","after")),"loaded_failures":sum(not p[m][k]["loaded"] for p in r["polls"] for m in ("native","enabled") for k in ("before","after")),"oracle_mismatches":{p:[n for n,v in d["cases"].items() if not v["matches"]] for p,d in r["oracle"].items()},"oracle_pass":r["gate_pass"] and len(r["oracle"])==3 and all(ready(d,tuple(prior.CASES)) for d in r["oracle"].values()) and ready(r["final_native"])}
def summary(root):
    raw=[json.loads(p.read_text()) for p in Path(root).rglob("readiness.json")]
    expected={(cell,rep) for cell in CELLS for rep in (0,1)}
    rows=[compact(r) for r in raw if r["status"]=="complete"]
    complete=len(raw)==len(rows)==len(expected) and {(r["cell"],r["replicate"]) for r in rows}==expected
    result={"complete":complete,"rows":sorted(rows,key=lambda r:(r["cell"],r["replicate"])),"diagnostic_only":True,"no_performance_launch":True}
    for variant in "CD":
        result[variant+"_candidate_pass"]=complete and all(r["oracle_pass"] and r["trace_verified"] for r in rows if r["cell"][0] in ("A",variant))
    # Factor contrasts are observed readiness distributions, not causal proof.
    write(OUT/"summary.json",result);print("IR078C0B3_SUMMARY",json.dumps(result),flush=True)
    assert complete,"incomplete diagnostic campaign"
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:main(sys.argv[1],int(sys.argv[2]))
