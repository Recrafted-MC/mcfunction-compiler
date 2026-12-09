#!/usr/bin/env python3
"""Same-world, fixed-state spatial/indexed cost screen. No adaptive policy."""
import json,os,statistics as st,sys,tempfile,time
from pathlib import Path
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread,read_thread_schedstat,cgroup_throttle_count,event_cpu_delta
from ci_typed_ir013 import stop
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7A"
# Global positive-tag cardinality, local tagged count, local decoys, distribution.
LAYOUTS={
 "small":(16,4,0,"compact"),
 "medium":(128,4,0,"compact"),
 "large":(1024,4,0,"compact"),
 "dense":(128,4,128,"compact"),
 "spread":(128,4,128,"spread"),
 "local16":(128,16,128,"spread"),
}
SHAPES={
 "near_all":(3,"arbitrary",None),
 "near_one":(3,"arbitrary",1),
 "mid_nearest":(25,"nearest",5),
 "mid_random":(25,"random",5),
 "wide_random":(60,"random",5),
 "wide_all":(60,"arbitrary",None),
}
CHUNKS=[(x,z) for x in range(0,113,16) for z in range(0,49,16)]
INNER=256
OUTER=16
CALLS=2
QUERIES=INNER*OUTER*CALLS
DIAG_QUERIES=64
MIN_CPU_NS=20_000_000
LIMIT=.10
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
    total,local,decoys,dist=LAYOUTS[layout]
    result=[(1,65,1,True,True)]*local
    result += [(97+16*(i%2),65,1+16*((i//2)%4),True,False) for i in range(total-local)]
    result += [(1,65,1,False,True) if dist=="compact" else (17+16*(i%3),65+16*((i//9)%2),1+16*((i//3)%3),False,False) for i in range(decoys)]
    return result
def setup_commands(layout):
    commands=["kill @e[tag=fc7_all]"]
    for x,y,z,target,local in positions(layout):
        tags=["fc7_all"]+(["fc7_target"] if target else [])+(["fc7_local"] if target and local else [])
        commands.append(f"summon minecraft:marker {x} {y} {z} "+json.dumps({"Tags":tags},separators=(",",":")))
    return commands
def query_command(sel):
    return f"execute positioned 0 65 0 store result score #hits fc_ir run execute if entity {sel}"
def query_pair(sel):
    return [query_command(sel),"scoreboard players operation #sum fc_ir += #hits fc_ir"]
def functions(mode):
    fn={}
    fn["fc7_loaded"]=["scoreboard players set #loaded fc_ir 0"]+[f"execute if loaded {x} 65 {z} run scoreboard players add #loaded fc_ir 1" for x,z in CHUNKS]
    for layout in LAYOUTS:
        fn["fc7_setup_"+layout]=setup_commands(layout)
        for shape in SHAPES:
            key=layout+"_"+shape
            if mode=="timing":
                fn["fc7_inner_"+key]=query_pair(selector(layout,shape))*INNER
                fn["fc7_batch_"+key]=["function fc_ir:fc7_inner_"+key]*OUTER
            else:
                for route in ("native","indexed"):
                    fn["fc7_diag_"+key+"_"+route]=query_pair(selector(layout,shape,route))*DIAG_QUERIES
    if mode=="timing":
        fn["fc7_inner_control"]=["execute store result score #hits fc_ir run scoreboard players get #expected fc_ir","scoreboard players operation #sum fc_ir += #hits fc_ir"]*INNER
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
    total,local,decoys,_=LAYOUTS[layout]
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
        rows[route]={"count":n,"nonlocal":wrong}
    return rows
def sample(c,thread,layout,shape,route,frozen_tick):
    switch(c,"native" if route=="control" else route)
    setscore(c,"#sum",0);setscore(c,"#expected",expected(layout,shape))
    # Control is descriptive only, not subtracted from observed CPU.
    name="control" if route=="control" else layout+"_"+shape
    b=read_thread_schedstat(*thread);th0=cgroup_throttle_count();wall=time.monotonic_ns()
    for _ in range(CALLS):c.command("function fc_ir:fc7_batch_"+name)
    a=read_thread_schedstat(*thread);elapsed=time.monotonic_ns()-wall
    cpu=event_cpu_delta(b,a,th0,cgroup_throttle_count())
    actual=score(c,"#sum")
    assert actual==expected(layout,shape)*QUERIES,(layout,shape,route,actual)
    assert readiness.tick(c)==frozen_tick,"world changed during sample"
    return {"route":route,"queries":QUERIES,"sum":actual,"cpu":cpu,"wall_ns":elapsed,
            "cpu_ns_per_query":cpu["server_thread_cpu_running_ns"]/QUERIES,
            "quality":cpu["host_quality_pass"] and cpu["server_thread_cpu_running_ns"]>=MIN_CPU_NS}
def compare(samples):
    groups={k:[r["cpu_ns_per_query"] for r in samples if r["route"]==k] for k in ("native","indexed")}
    assert all(len(x)==2 for x in groups.values())
    means={k:st.mean(x) for k,x in groups.items()}
    spreads={k:(max(x)-min(x))/means[k] for k,x in groups.items()}
    quality=all(r["quality"] for r in samples) and max(spreads.values())<=LIMIT
    threshold=max(LIMIT,2*max(spreads.values()))
    gain=1-means["indexed"]/means["native"]
    # Symmetric ratio threshold for either winner.
    winner="indexed" if quality and gain>=threshold else "native" if quality and 1-means["native"]/means["indexed"]>=threshold else "inconclusive"
    return {"means":means,"spreads":spreads,"quality":quality,"threshold":threshold,"indexed_reduction":gain,"winner":winner}
def diagnose(c,layout,shape,route,frozen_tick):
    switch(c,route);setscore(c,"#sum",0)
    c.command(f"function fc_ir:fc7_diag_{layout}_{shape}_{route}")
    assert score(c,"#sum")==expected(layout,shape)*DIAG_QUERIES
    assert readiness.tick(c)==frozen_tick
    return selector(layout,shape,route)
def run(mode,rep):
    assert mode in ("timing","census") and rep in (0,1)
    dest=OUT/mode/str(rep);dest.mkdir(parents=True,exist_ok=True)
    os.environ.update(FC_IR078C0A_FIXTURE_STACK="lb113",FC_IR078C0_STACK="lb113",FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    if mode=="timing":os.environ["FC_IR078C0B4_AGENT_WITNESS"]=str(dest/"agent-absence.json")
    base=fixture.base;base.OUT=dest;base.FUNCTIONS=functions(mode);base.options=lambda _:flags("native","fc_ir")
    p=c=l=window=None;old=None
    report={"mode":mode,"replicate":rep,"layouts":{},"status":"started","no_promotion":True}
    with tempfile.TemporaryDirectory(prefix="ir078c0b7a-") as tmp:
        root=Path(tmp);runtime=root/"runtime"
        try:
            if mode=="census":
                agent,helper=census.build_agent(root);old=census.activate_agent(runtime,agent,helper);window=census.Window(runtime,dest)
            p,c,l=base.start("native")
            pilot.verify_stack(c,"lb113",dest);thread=find_server_thread(p.pid)
            c.command("gamerule doMobSpawning false")
            c.command("forceload add 0 0 112 48")
            if window:window.start(thread[0])
            layouts=list(LAYOUTS) if rep==0 else list(reversed(LAYOUTS))
            for li,layout in enumerate(layouts):
                frozen_tick=gate(c,layout,dest);pts=positions(layout)
                total,local,decoys,distribution=LAYOUTS[layout]
                r={"global_tagged":total,"local_tagged":local,"decoys":decoys,"distribution":distribution,
                   "occupied_fixture_sections":len({(x//16,y//16,z//16) for x,y,z,_,_ in pts}),"frozen_tick":frozen_tick,"cases":{}}
                report["layouts"][layout]=r
                shapes=list(SHAPES) if rep==0 else list(reversed(SHAPES))
                for si,shape in enumerate(shapes):
                    case={"preflight":preflight(c,layout,shape)}
                    r["cases"][shape]=case
                    if mode=="timing":
                        # Both routes receive fixed warmup. Keep warmup samples.
                        order=("native","indexed") if (li+si+rep)%2==0 else ("indexed","native")
                        case["warmup"]=[sample(c,thread,layout,shape,k,frozen_tick) for k in order]
                        case["samples"]=[sample(c,thread,layout,shape,k,frozen_tick) for k in order+tuple(reversed(order))]
                        case["comparison"]=compare(case["samples"])
                    else:
                        case["selectors"]={k:diagnose(c,layout,shape,k,frozen_tick) for k in ("native","indexed")}
                    write(dest/"crossover.json",report)
                assert loaded(c)==len(CHUNKS) and forced(c)==len(CHUNKS)
                if mode=="timing":
                    r["control"]=sample(c,thread,layout,"near_all","control",frozen_tick)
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
                            assert sum(x["returned"] for x in rows)>=DIAG_QUERIES
                            assert any(x["route"]=="indexed-collection" for x in rows)==(route=="indexed"),rows
                            if route=="native":assert not any(x["route"].startswith("indexed-") for x in rows)
                            case["routes"][route]={"predicates":sum(x["predicates"] for x in rows),"queries":DIAG_QUERIES,"rows":rows}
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
    print("IR078C0B7A_COMPLETE",mode,rep,len(report["layouts"]),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("crossover.json")]
    complete=len(rows)==4 and {(r["mode"],r["replicate"]) for r in rows}=={(m,r) for m in ("timing","census") for r in (0,1)} and all(r["status"]=="complete" for r in rows)
    result={"complete":complete,"diagnostic_only":True,"cases":[]}
    if complete:
        for layout in LAYOUTS:
            for shape in SHAPES:
                t=[r["layouts"][layout]["cases"][shape]["comparison"] for r in rows if r["mode"]=="timing"]
                c=[{k:v["predicates"]/v["queries"] for k,v in r["layouts"][layout]["cases"][shape]["routes"].items()} for r in rows if r["mode"]=="census"]
                winners={x["winner"] for x in t}
                winner=next(iter(winners)) if len(winners)==1 else "inconclusive"
                result["cases"].append({"layout":layout,"shape":shape,"timing":t,"predicate_per_query":c,"replicated_winner":winner})
    write(OUT/"summary.json",result)
    print("IR078C0B7A_SUMMARY",json.dumps(result),flush=True);assert complete
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:pilot.acquire();run(sys.argv[1],int(sys.argv[2]))
