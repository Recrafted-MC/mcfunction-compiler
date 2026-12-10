#!/usr/bin/env python3
"""Independent held-out routing-policy screen; no mod changes."""
import json,math,os,statistics as st,sys,tempfile,time
from ir078_spatial_policy import VALIDATE,POLICIES,evaluate,route as policy_route
from pathlib import Path
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread,read_thread_schedstat,cgroup_throttle_count,event_cpu_delta
from ci_typed_ir013 import stop
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7B2A"
# Held-out fixtures are fixed before any measurements. Unlike A/A1/A2:
# unseen cardinalities/densities, distinct target coordinates, skewed and
# interleaved arrangements, and optional second positive tag.
# Values: global target tags, local matching targets, decoys, distribution,
# creation order, extra decoys with second tag (None = one positive tag).
LAYOUTS={
 "s3_sparse":(3,1,0,"spread","targets_first",None),
 "s6_sparse":(6,3,0,"spread","targets_first",None),
 "s12_sparse":(12,3,0,"spread","targets_first",None),
 "s24_sparse":(24,6,0,"spread","targets_first",None),
 "s48_sparse":(48,3,0,"spread","targets_first",None),
 "s96_sparse":(96,6,0,"spread","targets_first",None),
 "s3_cluster":(3,1,96,"compact","decoys_first",None),
 "s6_skew":(6,3,384,"skew","interleave",None),
 "s12_cluster":(12,3,96,"compact","interleave",None),
 "s24_skew":(24,6,384,"skew","targets_first",None),
 "s48_cluster":(48,1,384,"compact","decoys_first",None),
 "s96_spread":(96,3,384,"spread","interleave",None),
 "m3_sparse":(3,1,20,"spread","targets_first",2),
 "m6_cluster":(6,3,96,"compact","decoys_first",1),
 "m6_large_other":(6,3,96,"spread","interleave",40),
 "m12_skew":(12,3,384,"skew","interleave",2),
 "m24_cluster":(24,6,96,"compact","decoys_first",8),
 "m48_spread":(48,3,384,"spread","interleave",16),
 "m6_absent":(6,0,96,"compact","targets_first",2),
 "s24_absent":(24,0,384,"skew","decoys_first",None),
}
SHARDS=4
def shard_layouts(shard,rep):
    assert shard in range(SHARDS) and rep in (0,1)
    names=list(LAYOUTS)[shard::SHARDS]
    return names if rep==0 else list(reversed(names))
# extent is a proxy for max AABB half-span, also used by offline policy.
SHAPES={
 "near_all":(3,"arbitrary",None),
 "tiny_box_one":(2,"arbitrary",1),
 "mid_nearest":(12,"nearest",3),
 "mid_furthest":(12,"furthest",2),
 "mid_one":(12,"arbitrary",2),
 "wide_random":(40,"random",2),
 "wide_box_all":(40,"arbitrary",None),
}
BOXES={"tiny_box_one":(3,2,2),"wide_box_all":(79,7,15)}
ORIGIN=(.5,65,.5)
def inside_marker_box(point,extents,origin=ORIGIN):
    """Strict intersection for zero-volume markers, nonnegative dx/dy/dz."""
    assert all(d>=0 for d in extents)
    return all(o<x<o+d+1 for x,o,d in zip(point,origin,extents))
def shapes_for(layout):return tuple(SHAPES)
def condition_count():return len(LAYOUTS)*len(SHAPES)
def second_count(layout):
    total,local,decoys,_,_,extra=LAYOUTS[layout]
    return None if extra is None else max(local,total//2)+min(extra,decoys)
def index_bound(layout):
    n=LAYOUTS[layout][0];other=second_count(layout)
    return n if other is None else max(n,other)
def features(layout,shape):
    extent,sort,limit=SHAPES[shape]
    return {"n":index_bound(layout),"extent":extent,"early":sort=="arbitrary" and limit is not None}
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
    tag2="" if second_count(layout) is None else ",tag=fc7_second"
    spatial=f"distance=..{radius}" if shape not in BOXES else ",".join(f"d{k}={v}" for k,v in zip("xyz",BOXES[shape]))
    return f"@e[type=minecraft:marker,tag=fc7_target{tag2},{spatial},sort={sort}{cap},tag=!fc7_{layout}_{shape}_{mode}]"
def expected(layout,shape):
    local=LAYOUTS[layout][1];limit=SHAPES[shape][2]
    return local if limit is None else min(local,limit)
def positions(layout):
    total,local,decoys,dist,creation,extra=LAYOUTS[layout]
    targets=[(round(.7+i*.35,2),65.5,.75,True,True) for i in range(local)]
    targets += [(97+16*(i%2),65,1+16*((i//2)%4),True,False) for i in range(total-local)]
    if dist=="compact":unrelated=[(1,65,1,False,False)]*decoys
    elif dist=="skew":unrelated=[(2+(i%3)*16,65+8*((i//9)%2),34+8*((i//3)%2),False,False) for i in range(decoys)]
    else:unrelated=[(2+16*(i%3),65+8*((i//9)%2),2+16*((i//3)%3),False,False) for i in range(decoys)]
    if creation=="decoys_first":return unrelated+targets
    if creation=="interleave":
        # Deterministic interleave, not assumed iterator order.
        result=[];offset=0
        for i,p in enumerate(targets):
            stop=(i+1)*decoys//len(targets)
            result.extend(unrelated[offset:stop]);result.append(p);offset=stop
        result.extend(unrelated[offset:]);return result
    return targets+unrelated
def memberships(layout):
    total,local,decoys,dist,creation,extra=LAYOUTS[layout]
    ti=di=li=0;result=[]
    for p in positions(layout):
        x,y,z,target,local_target=p
        tags=["fc7_all"]
        if target:
            tags.append("fc7_target");ti+=1
            if local_target:
                li+=1;tags.extend(("fc7_local",f"fc7_id{li}"))
            if extra is not None and ti<=max(local,total//2):tags.append("fc7_second")
        else:
            di+=1
            if extra is not None and di<=extra:tags.append("fc7_second")
        result.append((p,tags))
    return result
def setup_commands(layout):
    commands=["kill @e[tag=fc7_all]"]
    for (x,y,z,target,local),tags in memberships(layout):
        commands.append(f"summon minecraft:marker {float(x)} {float(y)} {float(z)} "+json.dumps({"Tags":tags},separators=(",",":")))
    return commands
def query_command(sel):
    return f"execute positioned 0.5 65 0.5 store result score #hits fc_ir run execute if entity {sel}"
def query_pair(sel):
    # A missing match may leave a result store unwritten; reset explicitly.
    # Count iterations separately, so a zero-sum truncated batch cannot pass.
    return ["scoreboard players set #hits fc_ir 0",query_command(sel),
            "scoreboard players operation #sum fc_ir += #hits fc_ir",
            "scoreboard players add #done fc_ir 1"]
def functions(mode,shard):
    fn={"fc7_order":["scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players operation #order fc_ir += @s fc_ir","scoreboard players add #order_count fc_ir 1"]}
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
    total,local,decoys,_,_,_=LAYOUTS[layout]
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
        if second_count(layout) is not None:assert read_count(c,"@e[type=minecraft:marker,tag=fc7_second]")==second_count(layout)
    switch(c,"native")
    setscore(c,"#ten",10)
    for i in range(1,local+1):c.command(f"scoreboard players set @e[type=minecraft:marker,tag=fc7_id{i}] fc_ir {i}")
    assert readiness.tick(c)==tick
    return tick
def preflight(c,layout,shape,*,witness=None):
    wanted=expected(layout,shape);rows={}
    for route in ("native","indexed"):
        switch(c,route)
        sel=selector(layout,shape)
        n=read_count(c,sel)
        setscore(c,"#wrong",0)
        c.command(f"execute positioned 0.5 65 0.5 as {sel} unless entity @s[tag=fc7_local] run scoreboard players add #wrong fc_ir 1")
        wrong=score(c,"#wrong")
        if witness is not None:
            witness.update(route=route,selector=sel,expected=wanted,count=n,nonlocal_count=wrong)
        assert n==wanted and wrong==0,(layout,shape,route,n,wanted,wrong)
        setscore(c,"#absent",0)
        c.command(f"execute positioned 0.5 65 0.5 unless entity {sel} run scoreboard players set #absent fc_ir 1")
        absent=score(c,"#absent")
        assert absent==int(wanted==0),(layout,shape,route,absent,wanted)
        setscore(c,"#order",0);setscore(c,"#order_count",0)
        c.command(f"execute positioned 0.5 65 0.5 as {sel} run function fc_ir:fc7_order")
        order=score(c,"#order");order_count=score(c,"#order_count")
        assert order_count==wanted
        ids=[] if wanted==0 else [int(x) for x in str(order)]
        assert len(ids)==wanted and len(set(ids))==wanted and all(1<=i<=LAYOUTS[layout][1] for i in ids),(layout,shape,route,ids)
        sort=SHAPES[shape][1]
        if sort=="nearest":assert ids==list(range(1,wanted+1)),(layout,shape,route,ids)
        if sort=="furthest":assert ids==list(range(LAYOUTS[layout][1],LAYOUTS[layout][1]-wanted,-1)),(layout,shape,route,ids)
        rows[route]={"count":n,"nonlocal":wrong,"absence_witness":absent,"ordered_ids":ids}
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
    with tempfile.TemporaryDirectory(prefix="ir078c0b7b2a-") as tmp:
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
                total,local,decoys,distribution,creation,extra=LAYOUTS[layout]
                r={"global_tagged":total,"local_tagged":local,"decoys":decoys,"distribution":distribution,"creation_order":creation,"second_tag_size":second_count(layout),"index_bound":index_bound(layout),
                   "occupied_fixture_sections":len({(x//16,y//16,z//16) for x,y,z,_,_ in pts}),"frozen_tick":frozen_tick,"cases":{}}
                report["layouts"][layout]=r
                shapes=list(shapes_for(layout)) if rep==0 else list(reversed(shapes_for(layout)))
                for si,shape in enumerate(shapes):
                    radius=SHAPES[shape][0]
                    # These are geometric fixture proxies, not measured
                    # native lookup section visits or native predicate counts.
                    if shape in BOXES:
                        dx,dy,dz=BOXES[shape]
                        inside=[p for p in pts if inside_marker_box(p[:3],(dx,dy,dz))]
                        box=inside
                    else:
                        inside=[p for p in pts if (p[0]-.5)**2+(p[1]-65)**2+(p[2]-.5)**2<=radius**2]
                        box=[p for p in pts if max(abs(p[0]-.5),abs(p[1]-65),abs(p[2]-.5))<=radius+2]
                    case={"preflight":preflight(c,layout,shape),"policy_features":features(layout,shape),"fixture_geometry":{"within_radius":len(inside),"within_radius_decoys":sum(not p[3] for p in inside),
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
                            else:assert sum(x["offered"] for x in rows)<=index_bound(layout)*DIAG_QUERIES,(layout,shape,rows)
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
    print("IR078C0B7B2A_COMPLETE",mode,rep,shard,len(report["layouts"]),flush=True)
def holdout_gate(cases,policy):
    selected=[c for c in cases if policy_route(policy,c["n"],c["extent"],c["early"])=="indexed"]
    q=[c for c in selected if all(t["quality"] for t in c["timing"])]
    metrics=evaluate(cases,policy)
    # Do not select on holdout; cap8 is primary, two challengers reported.
    # Require both-quality coverage of selected cells, real positive winners,
    # no >25% harm in any individually quality-passing indexed sample,
    # and no replicated native winner routed to index.
    penalties=[t["means"]["indexed"]/t["means"]["native"]-1 for c in selected for t in c["timing"] if t["quality"]]
    gains=[]
    for rep in (0,1):
        rs=[c for c in cases if all(t["quality"] for t in c["timing"])]
        ns=sum(c["timing"][rep]["means"]["native"] for c in rs)
        ps=sum(c["timing"][rep]["means"][policy_route(policy,c["n"],c["extent"],c["early"])] for c in rs)
        gains.append(1-ps/ns if ns else None)
    gates={"coverage":len(q)>=12 and len(q)>=.4*len(selected),
           "indexed_wins":sum(c["replicated_winner"]=="indexed" for c in q)>=5,
           "no_native_winner":not any(c["replicated_winner"]=="native" for c in q),
           "bounded_observed_harm":max([0]+penalties)<=.25,
           "both_rep_savings":all(g is not None and g>=.10 for g in gains)}
    return {"policy":policy,"selected":len(selected),"both_quality_selected":len(q),"max_individually_qualified_index_penalty":max([0]+penalties),"replicate_savings":gains,"gates":gates,"screen_pass":all(gates.values()),"metrics":metrics}
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("crossover.json")]
    expected_runs={(m,r,s) for m in ("timing","census") for r in (0,1) for s in range(SHARDS)}
    complete=len(rows)==len(expected_runs) and {(r["mode"],r["replicate"],r["shard"]) for r in rows}==expected_runs and all(r["status"]=="complete" and set(r["layouts"])==set(shard_layouts(r["shard"],r["replicate"])) for r in rows)
    result={"complete":complete,"diagnostic_only":True,"cases":[],"primary":"cap8","prototype_authorized":False,"runs":[{"mode":r["mode"],"replicate":r["replicate"],"shard":r["shard"],"status":r["status"],"error":r.get("error")} for r in rows]}
    if complete:
        by={(r["mode"],r["replicate"],layout):d for r in rows for layout,d in r["layouts"].items()}
        for layout in LAYOUTS:
            for shape in shapes_for(layout):
                td=[by["timing",rep,layout]["cases"][shape] for rep in (0,1)]
                cd=[by["census",rep,layout]["cases"][shape] for rep in (0,1)]
                t=[x["comparison"] for x in td];winners={x["winner"] for x in t}
                witness=[{k:{kk:vv for kk,vv in v.items() if kk!="rows"} for k,v in x["routes"].items()} for x in cd]
                c={"layout":layout,"shape":shape,**features(layout,shape),"dual_tag":second_count(layout) is not None,"geometry":td[0]["fixture_geometry"],"timing":t,"replicated_winner":next(iter(winners)) if len(winners)==1 else "inconclusive","route_witnesses":witness,"preflight":[x["preflight"] for x in td+cd]}
                c["order_differences"]=sum(x["native"]["ordered_ids"]!=x["indexed"]["ordered_ids"] for x in c["preflight"])
                result["cases"].append(c)
        assert len(result["cases"])==condition_count()
        result["policies"]={p:{"quality":evaluate(result["cases"],p),"all_descriptive":evaluate(result["cases"],p,False)} for p in POLICIES}
        result["holdout_screens"]={p:holdout_gate(result["cases"],p) for p in VALIDATE}
        result["winners"]={k:sum(c["replicated_winner"]==k for c in result["cases"]) for k in ("indexed","native","inconclusive")}
        result["order_differences"]={s:sum(c["order_differences"] for c in result["cases"] if c["shape"]==s) for s in SHAPES}
        result["gate_failures"]={str(rep):{k:sum(not c["timing"][rep]["gates"][k] for c in result["cases"]) for k in ("duration","host","repeatability")} for rep in (0,1)}
    write(OUT/"summary.json",result)
    print("IR078C0B7B2A_SUMMARY",json.dumps({k:v for k,v in result.items() if k!="cases"}),flush=True)
    assert complete,"incomplete heldout matrix"
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:pilot.acquire();run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
