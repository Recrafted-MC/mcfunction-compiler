#!/usr/bin/env python3
"""Decision-boundary and early-termination crossover, no adaptive implementation."""
import json,math,os,statistics as st,sys,tempfile,time
from pathlib import Path
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread,read_thread_schedstat,cgroup_throttle_count,event_cpu_delta
from ci_typed_ir013 import stop
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7A2"
# Complete cardinality/density grid for five representative shapes;
# matched early/late/absent controls for three arbitrary-limit-one shapes.
# Each value is (global tagged, local tagged, decoys, distribution, creation order).
LAYOUTS={
    f"b{n}_d{d}":(n,4,d,"spread","targets_first")
    for n in (8,16,32,64,128) for d in (0,16,64,128,256,512)
}
LAYOUTS.update({
    f"e{n}_d{d}_{kind}":(n,0 if kind=="absent" else 1,d,"compact",
                         "decoys_first" if kind=="late" else "targets_first")
    for n in (16,64) for d in (64,512) for kind in ("early","late","absent")
})
SHARDS=4
def shard_layouts(shard,rep):
    assert shard in range(SHARDS) and rep in (0,1)
    names=list(LAYOUTS)[shard::SHARDS]
    return names if rep==0 else list(reversed(names))
SHAPES={
 "near_all":(3,"arbitrary",None),
 "near_one":(3,"arbitrary",1),
 "mid_nearest":(25,"nearest",5),
 "mid_random":(25,"random",5),
 "wide_all":(60,"arbitrary",None),
 "mid_one":(25,"arbitrary",1),
 "wide_one":(60,"arbitrary",1),
}
def shapes_for(layout):
    return ("near_all","near_one","mid_nearest","mid_random","wide_all") if layout.startswith("b") else ("near_one","mid_one","wide_one")
def condition_count():
    return sum(len(shapes_for(layout)) for layout in LAYOUTS)
CHUNKS=[(x,z) for x in range(0,113,16) for z in range(0,49,16)]
INNER=256
OUTER=16
BATCH_QUERIES=INNER*OUTER
CALIBRATION_CALLS=2
CALIBRATION_SAMPLES=2
MIN_CALLS=2
MAX_CALLS=64
TARGET_CPU_NS=100_000_000
CONTROL_CALLS=32
DIAG_QUERIES=64
MIN_CPU_NS=20_000_000
LIMIT=.10
def calibrated_calls(samples):
    # Conservative estimate: use the cheaper of the fixed pilot samples.
    # No adaptation after the measurement order begins.
    assert len(samples)==CALIBRATION_SAMPLES
    rates=[r["cpu"]["server_thread_cpu_running_ns"]/r["calls"] for r in samples]
    assert min(rates)>0
    return min(MAX_CALLS,max(MIN_CALLS,math.ceil(TARGET_CPU_NS/min(rates))))
def write(p,x):pilot.write(p,x)
def score(c,h):return fixture.score(c,h)
def setscore(c,h,n):c.command(f"scoreboard players set {h} fc_ir {n}")
def selector(layout,shape,mode="timed"):
    radius,sort,limit=SHAPES[shape]
    cap="" if limit is None else f",limit={limit}"
    return f"@e[type=minecraft:marker,tag=fc7_target,distance=..{radius},sort={sort}{cap},tag=!fc7_{layout}_{shape}_{mode}]"
def expected(layout,shape):
    local=LAYOUTS[layout][1];limit=SHAPES[shape][2]
    return local if limit is None else min(local,limit)
def positions(layout):
    total,local,decoys,dist,creation=LAYOUTS[layout]
    targets=[(1,65,1,True,True)]*local
    targets += [(97+16*(i%2),65,1+16*((i//2)%4),True,False) for i in range(total-local)]
    unrelated=[(1,65,1,False,False) if dist=="compact" else (1+16*(i%3),65+16*((i//9)%3),1+16*((i//3)%3),False,False) for i in range(decoys)]
    # Creation order is an intervention, not a promise of traversal order.
    return unrelated+targets if creation=="decoys_first" else targets+unrelated
def setup_commands(layout):
    commands=["kill @e[tag=fc7_all]"]
    for x,y,z,target,local in positions(layout):
        tags=["fc7_all"]+(["fc7_target"] if target else [])+(["fc7_local"] if target and local else [])
        commands.append(f"summon minecraft:marker {x} {y} {z} "+json.dumps({"Tags":tags},separators=(",",":")))
    return commands
def query_command(sel):
    return f"execute positioned 0 65 0 store result score #hits fc_ir run execute if entity {sel}"
def query_pair(sel):
    # A missing match may leave a result store unwritten; reset explicitly.
    # Count iterations separately, so a zero-sum truncated batch cannot pass.
    return ["scoreboard players set #hits fc_ir 0",query_command(sel),
            "scoreboard players operation #sum fc_ir += #hits fc_ir",
            "scoreboard players add #done fc_ir 1"]
def functions(mode,shard):
    fn={}
    fn["fc7_loaded"]=["scoreboard players set #loaded fc_ir 0"]+[f"execute if loaded {x} 65 {z} run scoreboard players add #loaded fc_ir 1" for x,z in CHUNKS]
    for layout in shard_layouts(shard,0):
        fn["fc7_setup_"+layout]=setup_commands(layout)
        for shape in shapes_for(layout):
            key=layout+"_"+shape
            if mode=="timing":
                fn["fc7_inner_"+key]=query_pair(selector(layout,shape))*INNER
                fn["fc7_batch_"+key]=["function fc_ir:fc7_inner_"+key]*OUTER
            else:
                for route in ("native","indexed"):
                    fn["fc7_diag_"+key+"_"+route]=query_pair(selector(layout,shape,route))*DIAG_QUERIES
    if mode=="timing":
        fn["fc7_inner_control"]=["scoreboard players set #hits fc_ir 0","execute store result score #hits fc_ir run scoreboard players get #expected fc_ir","scoreboard players operation #sum fc_ir += #hits fc_ir","scoreboard players add #done fc_ir 1"]*INNER
        fn["fc7_batch_control"]=["function fc_ir:fc7_inner_control"]*OUTER
    return fn
def read_count(c,sel):
    setscore(c,"#hits",0);c.command(query_command(sel));return score(c,"#hits")
def loaded(c):
    c.command("function fc_ir:fc7_loaded");return score(c,"#loaded")
def forced(c):
    count=0
    for x,z in CHUNKS:
        c.command(f"execute store success score #forced fc_ir run forceload query {x} {z}")
        count+=score(c,"#forced")
    return count
def switch(c,route):
    return readiness.switch(c,"B",route=="indexed")
def gate(c,layout,dest):
    # Before summoning, prove every requested chunk is loaded and retained.
    c.command("tick unfreeze");switch(c,"native")
    deadline=time.monotonic()+60
    while loaded(c)!=len(CHUNKS):
        if time.monotonic()>deadline:raise AssertionError("chunks not loaded")
        time.sleep(.1)
    assert forced(c)==len(CHUNKS)
    c.command("function fc_ir:fc7_setup_"+layout)
    streak=[];samples=[];deadline=time.monotonic()+60;start=readiness.tick(c)
    total,local,decoys,_,_=LAYOUTS[layout]
    for i in range(100):
        row={"tick":readiness.tick(c),"loaded":loaded(c),
             "all":read_count(c,"@e[type=minecraft:marker,tag=fc7_all]"),
             "tagged":read_count(c,"@e[type=minecraft:marker,tag=fc7_target]"),
             "local":read_count(c,selector(layout,"near_all"))}
        row["ready"]=row["loaded"]==len(CHUNKS) and row["all"]==total+decoys and row["tagged"]==total and row["local"]==local
        row["end_tick"]=readiness.tick(c)
        streak=readiness.next_streak(streak,row);samples.append(row)
        write(dest/(layout+"-readiness.json"),samples)
        if readiness.stable(streak):break
        if row["end_tick"]-start>=200 or time.monotonic()>deadline:raise AssertionError("native visibility timeout")
        time.sleep(.1)
    assert readiness.stable(streak)
    assert forced(c)==len(CHUNKS)
    c.command("tick freeze")
    tick=readiness.tick(c);time.sleep(.15)
    assert readiness.tick(c)==tick,"world did not freeze"
    for route in ("native","indexed"):
        switch(c,route)
        assert read_count(c,"@e[type=minecraft:marker,tag=fc7_all]")==total+decoys
        assert read_count(c,"@e[type=minecraft:marker,tag=fc7_target]")==total
    assert readiness.tick(c)==tick
    return tick
def preflight(c,layout,shape):
    wanted=expected(layout,shape);rows={}
    for route in ("native","indexed"):
        switch(c,route)
        sel=selector(layout,shape)
        n=read_count(c,sel)
        setscore(c,"#wrong",0)
        c.command(f"execute positioned 0 65 0 as {sel} unless entity @s[tag=fc7_local] run scoreboard players add #wrong fc_ir 1")
        wrong=score(c,"#wrong")
        assert n==wanted and wrong==0,(layout,shape,route,n,wanted,wrong)
        setscore(c,"#absent",0)
        c.command(f"execute positioned 0 65 0 unless entity {sel} run scoreboard players set #absent fc_ir 1")
        absent=score(c,"#absent")
        assert absent==int(wanted==0),(layout,shape,route,absent,wanted)
        rows[route]={"count":n,"nonlocal":wrong,"absence_witness":absent}
    return rows
def sample(c,thread,layout,shape,route,frozen_tick,calls):
    assert MIN_CALLS<=calls<=MAX_CALLS
    queries=BATCH_QUERIES*calls
    switch(c,"native" if route=="control" else route)
    setscore(c,"#sum",0);setscore(c,"#done",0);setscore(c,"#expected",expected(layout,shape))
    # Control is descriptive only, not subtracted from observed CPU.
    name="control" if route=="control" else layout+"_"+shape
    b=read_thread_schedstat(*thread);th0=cgroup_throttle_count();wall=time.monotonic_ns()
    for _ in range(calls):c.command("function fc_ir:fc7_batch_"+name)
    a=read_thread_schedstat(*thread);elapsed=time.monotonic_ns()-wall
    cpu=event_cpu_delta(b,a,th0,cgroup_throttle_count())
    actual=score(c,"#sum");done=score(c,"#done")
    assert done==queries and actual==expected(layout,shape)*queries,(layout,shape,route,actual,done,queries)
    assert readiness.tick(c)==frozen_tick,"world changed during sample"
    duration_pass=cpu["server_thread_cpu_running_ns"]>=MIN_CPU_NS
    return {"route":route,"calls":calls,"queries":queries,"executed":done,"sum":actual,"cpu":cpu,"wall_ns":elapsed,
            "cpu_ns_per_query":cpu["server_thread_cpu_running_ns"]/queries,
            "duration_pass":duration_pass,"host_pass":cpu["host_quality_pass"],
            "quality":cpu["host_quality_pass"] and duration_pass}
def compare(samples):
    groups={k:[r["cpu_ns_per_query"] for r in samples if r["route"]==k] for k in ("native","indexed")}
    assert all(len(x)==2 for x in groups.values())
    means={k:st.mean(x) for k,x in groups.items()}
    spreads={k:(max(x)-min(x))/means[k] for k,x in groups.items()}
    assert all(len({r["calls"] for r in samples if r["route"]==k})==1 for k in groups)
    gates={"duration":all(r["duration_pass"] for r in samples),"host":all(r["host_pass"] for r in samples),"repeatability":max(spreads.values())<=LIMIT}
    quality=all(gates.values())
    threshold=max(LIMIT,2*max(spreads.values()))
    gain=1-means["indexed"]/means["native"]
    # Symmetric ratio threshold for either winner.
    winner="indexed" if quality and gain>=threshold else "native" if quality and 1-means["native"]/means["indexed"]>=threshold else "inconclusive"
    return {"means":means,"spreads":spreads,"quality":quality,"gates":gates,"threshold":threshold,"indexed_reduction":gain,"winner":winner}
def diagnose(c,layout,shape,route,frozen_tick):
    switch(c,route);setscore(c,"#sum",0);setscore(c,"#done",0)
    c.command(f"function fc_ir:fc7_diag_{layout}_{shape}_{route}")
    assert score(c,"#done")==DIAG_QUERIES
    assert score(c,"#sum")==expected(layout,shape)*DIAG_QUERIES
    assert readiness.tick(c)==frozen_tick
    return selector(layout,shape,route)
def run(mode,rep,shard):
    assert mode in ("timing","census") and rep in (0,1) and shard in range(SHARDS)
    dest=OUT/mode/str(rep)/str(shard);dest.mkdir(parents=True,exist_ok=True)
    os.environ.update(FC_IR078C0A_FIXTURE_STACK="lb113",FC_IR078C0_STACK="lb113",FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    if mode=="timing":os.environ["FC_IR078C0B4_AGENT_WITNESS"]=str(dest/"agent-absence.json")
    base=fixture.base;base.OUT=dest;base.FUNCTIONS=functions(mode,shard);base.options=lambda _:flags("native","fc_ir")
    p=c=l=window=None;old=None
    report={"mode":mode,"replicate":rep,"shard":shard,"layouts":{},"status":"started","no_promotion":True}
    with tempfile.TemporaryDirectory(prefix="ir078c0b7a2-") as tmp:
        root=Path(tmp);runtime=root/"runtime"
        try:
            if mode=="census":
                agent,helper=census.build_agent(root);old=census.activate_agent(runtime,agent,helper);window=census.Window(runtime,dest)
            p,c,l=base.start("native")
            pilot.verify_stack(c,"lb113",dest);thread=find_server_thread(p.pid)
            c.command("gamerule doMobSpawning false")
            c.command("forceload add 0 0 112 48")
            if window:window.start(thread[0])
            layouts=shard_layouts(shard,rep)
            for li,layout in enumerate(layouts):
                frozen_tick=gate(c,layout,dest);pts=positions(layout)
                total,local,decoys,distribution,creation=LAYOUTS[layout]
                r={"global_tagged":total,"local_tagged":local,"decoys":decoys,"distribution":distribution,"creation_order":creation,
                   "occupied_fixture_sections":len({(x//16,y//16,z//16) for x,y,z,_,_ in pts}),"frozen_tick":frozen_tick,"cases":{}}
                report["layouts"][layout]=r
                shapes=list(shapes_for(layout)) if rep==0 else list(reversed(shapes_for(layout)))
                for si,shape in enumerate(shapes):
                    radius=SHAPES[shape][0]
                    # These are geometric fixture proxies, not measured
                    # native lookup section visits or native predicate counts.
                    inside=[p for p in pts if p[0]**2+(p[1]-65)**2+p[2]**2<=radius**2]
                    box=[p for p in pts if max(abs(p[0]),abs(p[1]-65),abs(p[2]))<=radius+2]
                    case={"preflight":preflight(c,layout,shape),"fixture_geometry":{"within_radius":len(inside),"within_radius_decoys":sum(not p[3] for p in inside),
                          "box_occupied_sections_proxy":len({(p[0]//16,p[1]//16,p[2]//16) for p in box})}}
                    r["cases"][shape]=case
                    if mode=="timing":
                        # Warm up both routes, then run a separate fixed pilot
                        # in balanced order. Pilot outcomes only select duration.
                        order=("native","indexed") if (li+si+rep+shard)%2==0 else ("indexed","native")
                        case["warmup"]=[sample(c,thread,layout,shape,k,frozen_tick,CALIBRATION_CALLS) for k in order]
                        case["calibration"]=[sample(c,thread,layout,shape,k,frozen_tick,CALIBRATION_CALLS) for k in order+tuple(reversed(order))]
                        case["fixed_calls"]={k:calibrated_calls([r for r in case["calibration"] if r["route"]==k]) for k in order}
                        write(dest/"crossover.json",report)
                        case["samples"]=[sample(c,thread,layout,shape,k,frozen_tick,case["fixed_calls"][k]) for k in order+tuple(reversed(order))]
                        case["comparison"]=compare(case["samples"])
                    else:
                        case["selectors"]={k:diagnose(c,layout,shape,k,frozen_tick) for k in ("native","indexed")}
                    write(dest/"crossover.json",report)
                assert loaded(c)==len(CHUNKS) and forced(c)==len(CHUNKS)
                if mode=="timing":
                    r["control"]=sample(c,thread,layout,shapes_for(layout)[0],"control",frozen_tick,CONTROL_CALLS)
                c.command("tick unfreeze")
            if window:
                capture=window.finish();write(dest/"counters.json",capture)
                health=capture["health"];assert health["active"]==health["parser_errors"]==health["scope_errors"]=="0" and health["unmapped_queries"]==0,health
                for layout,r in report["layouts"].items():
                    for shape,case in r["cases"].items():
                        case["routes"]={}
                        for route,sel in case["selectors"].items():
                            rows=[x for x in capture["rows"] if x["selector"]==sel]
                            assert rows and all(x["spatial"] for x in rows),(layout,shape,route)
                            assert sum(x["queries"] for x in rows)==DIAG_QUERIES,(layout,shape,route,rows)
                            assert sum(x["returned"] for x in rows)>=expected(layout,shape)*DIAG_QUERIES
                            if expected(layout,shape)==0:assert sum(x["returned"]+x["matched"] for x in rows)==0,rows
                            assert any(x["route"]=="indexed-collection" for x in rows)==(route=="indexed"),rows
                            if route=="native":assert not any(x["route"].startswith("indexed-") for x in rows)
                            case["routes"][route]={"predicates":sum(x["predicates"] for x in rows),"queries":DIAG_QUERIES,
                                "matched":sum(x["matched"] for x in rows),"returned":sum(x["returned"] for x in rows),
                                "offered":sum(x["offered"] for x in rows),"visited":sum(x["visited"] for x in rows),
                                "early_stop_queries":sum(x["early_stop_queries"] for x in rows),"rows":rows}
                report["health"]=health
            report["status"]="complete"
        except Exception as exc:
            report["error"]=repr(exc);raise
        finally:
            try:
                if window:window.close()
                if p is not None:stop(p,c,l);pilot.verify_loaded(dest,"lb113")
            finally:
                if old is not None:census.restore_agent(old)
                census.retain_agent_diagnostics(runtime,dest)
                census.clean()
                for k in ("FC_IR078C0B3_FORCELOAD_FIX","FC_IR078C0B4_AGENT_WITNESS"):os.environ.pop(k,None)
                write(dest/"crossover.json",report)
    print("IR078C0B7A2_COMPLETE",mode,rep,shard,len(report["layouts"]),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("crossover.json")]
    expected_runs={(m,r,s) for m in ("timing","census") for r in (0,1) for s in range(SHARDS)}
    complete=len(rows)==len(expected_runs) and {(r["mode"],r["replicate"],r["shard"]) for r in rows}==expected_runs and all(r["status"]=="complete" and set(r["layouts"])==set(shard_layouts(r["shard"],r["replicate"])) for r in rows)
    result={"complete":complete,"diagnostic_only":True,"cases":[],"runs":[{"mode":r["mode"],"replicate":r["replicate"],"shard":r["shard"],"status":r["status"],"error":r.get("error")} for r in rows]}
    if complete:
        by={(r["mode"],r["replicate"],layout):d for r in rows for layout,d in r["layouts"].items()}
        for layout in LAYOUTS:
            for shape in shapes_for(layout):
                td=[by["timing",rep,layout]["cases"][shape] for rep in (0,1)]
                cd=[by["census",rep,layout]["cases"][shape] for rep in (0,1)]
                t=[x["comparison"] for x in td]
                c=[{k:v["predicates"]/v["queries"] for k,v in x["routes"].items()} for x in cd]
                winners={x["winner"] for x in t}
                winner=next(iter(winners)) if len(winners)==1 else "inconclusive"
                direction="indexed" if all(x["indexed_reduction"]>0 for x in t) else "native" if all(x["indexed_reduction"]<0 for x in t) else "mixed"
                result["cases"].append({"layout":layout,"shape":shape,"global_tagged":LAYOUTS[layout][0],"local_tagged":LAYOUTS[layout][1],"decoys":LAYOUTS[layout][2],"creation_order":LAYOUTS[layout][4],"geometry":td[0]["fixture_geometry"],"timing":t,"fixed_calls":[x["fixed_calls"] for x in td],"predicate_per_query":c,"route_witnesses":[{k:{kk:vv for kk,vv in v.items() if kk!="rows"} for k,v in x["routes"].items()} for x in cd],"replicated_winner":winner,"descriptive_direction":direction})
        assert len(result["cases"])==condition_count()
        result["winners"]={k:sum(c["replicated_winner"]==k for c in result["cases"]) for k in ("indexed","native","inconclusive")}
        result["groups"]={}
        for label,subset in [("boundary",[c for c in result["cases"] if c["layout"].startswith("b")])]+[(kind,[c for c in result["cases"] if c["layout"].endswith("_"+kind)]) for kind in ("early","late","absent")]:
            result["groups"][label]={"conditions":len(subset),"winners":{k:sum(c["replicated_winner"]==k for c in subset) for k in ("indexed","native","inconclusive")},"directions":{k:sum(c["descriptive_direction"]==k for c in subset) for k in ("indexed","native","mixed")}}
        result["directions"]={k:sum(c["descriptive_direction"]==k for c in result["cases"]) for k in ("indexed","native","mixed")}
        result["gate_failures"]={str(rep):{k:sum(not c["timing"][rep]["gates"][k] for c in result["cases"]) for k in ("duration","host","repeatability")} for rep in (0,1)}
    write(OUT/"summary.json",result)
    print("IR078C0B7A2_SUMMARY",json.dumps({k:v for k,v in result.items() if k!="cases"}|{"cells":[{"layout":c["layout"],"shape":c["shape"],"winner":c["replicated_winner"],"direction":c["descriptive_direction"],"indexed_reductions":[x["indexed_reduction"] for x in c["timing"]],"predicates":c["predicate_per_query"]} for c in result["cases"]]}),flush=True)
    assert complete,"incomplete crossover matrix"
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:pilot.acquire();run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
