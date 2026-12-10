#!/usr/bin/env python3
"""Exact typed-section traversal counts; independent controlled and publisher gates.

Instrumentation only; no elapsed-time or cost qualification.
"""
import json,os,sys,tempfile,time
from pathlib import Path
import ci_typed_ir078c0b7c1 as prior
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir078c0b7b2 as holdout
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7C2A"
SRC=pilot.ROOT/"tests/runtime/selector-traversal-agent"
KEYS=("class_collections","class_offered","native_visits","type_tests","type_passed",
      "aabb_tests","aabb_passed","consumer_calls","abort_tests","aborts",
      "class_cache_builds","class_cache_visits","native_early_stop_queries")
COUNTS=("queries","predicates","matched","returned","offered","visited",*prior.EXTRA,*KEYS)
ORDERS=("early","late","mixed")
CASES={
    "tiny_all":("x=81,y=65.5,z=33,distance=..0.1",1),
    "tiny_one":("x=81,y=65.5,z=33,distance=..0.1,limit=1",1),
    "absent":("x=83,y=65.5,z=33,distance=..0.1",0),
    "wide_all":("x=81,y=65.5,z=33,distance=..20",1),
}
def write(p,x):pilot.write(p,x)
def selector(order,case):
    spatial,_=CASES[case]
    return f"@e[type=minecraft:marker,tag=fc8_target,{spatial},sort=arbitrary,tag=!fc8_{order}_{case}]"
def oracle_functions():
    return {f"fc8_{order}_{case}":holdout.query_pair(selector(order,case))*holdout.DIAG_QUERIES
            for order in ORDERS for case in CASES}
def sums(rows):return {k:sum(int(r[k]) for r in rows) for k in COUNTS}
def validate_row(r):
    for k in KEYS:r[k]=int(r[k])
    assert all(r[k]>=0 for k in (*KEYS,*prior.EXTRA)),r
    assert r["class_collections"]==r["native_sections"],r
    assert r["native_visits"]<=r["class_offered"]<=r["section_population_sum"],r
    assert r["type_tests"]==r["native_visits"],r
    assert r["type_passed"]<=r["type_tests"],r
    assert r["aabb_tests"]==r["type_passed"],r
    assert r["aabb_passed"]<=r["aabb_tests"],r
    assert r["consumer_calls"]==r["aabb_passed"]==r["abort_tests"],r
    assert r["aborts"]<=r["native_sections"] and r["aborts"]<=r["abort_tests"],r
    assert r["native_early_stop_queries"]<=min(r["queries"],r["aborts"]),r
    # Other consumer filters may suppress the selector predicate. Do not
    # equate nonspatial/indexed invocations with typed spatial work.
    if r["spatial"] and r["route"]=="unindexed":
        assert r["predicates"]<=r["consumer_calls"],r
    if r["route"]=="indexed-collection":
        assert r["native_sections"]==r["native_visits"]==0,r
    return r
def audit(dest,rows,stack):
    classes=prior.audit(dest,rows,stack)
    transforms=(dest/"transforms.tsv").read_text()
    for key in ("typed-class-find","typed-iterator-next","typed-type-test","typed-aabb-intersect",
                "typed-consumer","typed-abort-test","cache-iterator-next"):
        # Exactly one effective site for each operation in pinned build.
        assert sum(("\t"+key+"\t") in line for line in transforms.splitlines())==1,(key,transforms)
    assert "ClassInstanceMultiMap\tcreateAllOfType\t" in transforms
    for r in rows:validate_row(r)
    return classes
def selected(rows,sel):
    rs=[r for r in rows if r["selector"]==sel]
    assert rs and sum(r["queries"] for r in rs)==holdout.DIAG_QUERIES,(sel,rs)
    assert all(r["spatial"] for r in rs)
    return sums(rs)
def oracle_expect(order,case,v):
    n=holdout.DIAG_QUERIES
    population=73 if order=="mixed" else 65
    assert v["native_sections"]==v["class_collections"]==n,v
    assert v["section_population_sum"]==population*n,v
    assert 65*n<=v["class_offered"]<=population*n,v
    if case=="tiny_one":
        assert n<=v["native_visits"]<=v["class_offered"],v
        assert v["aborts"]==n,v
    else:
        assert v["native_visits"]==v["class_offered"],v
        assert v["aborts"]==v["native_early_stop_queries"]==0,v
        assert v["type_passed"]==65*n,v
    wanted=CASES[case][1]*n
    # All 65 markers fall within wide radius; only target in tiny radius.
    # Class/type filtering of nonmarkers may be done before tryCast.
    box=65*n if case=="wide_all" else wanted
    assert v["aabb_passed"]==v["consumer_calls"]==v["predicates"]==box,v
    assert v["matched"]==v["returned"]==wanted,v
def oracle(c,stack,dest,window):
    c.command("tick unfreeze");prior.switch(c,stack,"native")
    c.command("kill @e[tag=fc7_all]")
    prior.wait_count(c,"@e[tag=fc7_all]",0)
    requests=[]
    for order in ORDERS:
        prior.setphase(window,"oracle_setup_"+order)
        c.command("tick unfreeze");c.command("kill @e[tag=fc8_all]")
        prior.wait_count(c,"@e[tag=fc8_all]",0)
        target='summon minecraft:marker 81.0 65.5 33.0 {Tags:["fc8_all","fc8_target"]}'
        decoy='summon minecraft:marker 90.0 65.5 42.0 {Tags:["fc8_all"]}'
        commands=([target]+[decoy]*64) if order=="early" else ([decoy]*64+[target])
        if order=="mixed":
            commands+=['summon minecraft:armor_stand 90.0 65.5 42.0 {NoGravity:1b,Tags:["fc8_all"]}']*8
        for cmd in commands:c.command(cmd)
        want=73 if order=="mixed" else 65
        streak=[];samples=[];start=readiness.tick(c);deadline=time.monotonic()+60
        for _ in range(100):
            row={"tick":readiness.tick(c),"all":holdout.read_count(c,"@e[tag=fc8_all]"),
                 "marker":holdout.read_count(c,"@e[type=minecraft:marker,tag=fc8_all]"),
                 "target":holdout.read_count(c,"@e[type=minecraft:marker,tag=fc8_target,distance=..0.1,x=81,y=65.5,z=33]")}
            row["ready"]=row["all"]==want and row["marker"]==65 and row["target"]==1
            row["end_tick"]=readiness.tick(c);streak=readiness.next_streak(streak,row);samples.append(row)
            write(dest/("oracle-"+order+"-readiness.json"),samples)
            if readiness.stable(streak):break
            assert row["end_tick"]-start<200 and time.monotonic()<deadline,"oracle readiness"
            time.sleep(.1)
        assert readiness.stable(streak)
        c.command("tick freeze");tick=readiness.tick(c);time.sleep(.15);assert readiness.tick(c)==tick
        for case,(_,wanted) in CASES.items():
            prior.setphase(window,"oracle_"+order+"_"+case)
            holdout.setscore(c,"#sum",0);holdout.setscore(c,"#done",0)
            c.command("function fc_ir:fc8_"+order+"_"+case)
            assert holdout.score(c,"#done")==holdout.DIAG_QUERIES
            assert holdout.score(c,"#sum")==wanted*holdout.DIAG_QUERIES
            assert readiness.tick(c)==tick
            requests.append({"order":order,"case":case,"selector":selector(order,case)})
    c.command("tick unfreeze");c.command("kill @e[tag=fc8_all]")
    return requests
def controlled(stack,dest,root,agent,helper):
    os.environ.update(FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_STACK=stack,
        FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    base=fixture.base;base.OUT=dest;base.FUNCTIONS=oracle_functions()
    for shard in range(holdout.SHARDS):base.FUNCTIONS.update(holdout.functions("census",shard))
    base.options=lambda _:flags("native","fc_ir")
    old=census.activate_agent(root,agent,helper);window=census.Window(root,dest)
    p=c=l=None;report={"stack":stack,"kind":"controlled","status":"started"}
    try:
        p,c,l=base.start("native");pilot.verify_stack(c,stack,dest)
        c.command("gamerule doMobSpawning false");c.command("forceload add 0 0 112 48")
        window.start(find_server_thread(p.pid)[0])
        requests=prior.query_fixtures(c,stack,dest,window)
        oracles=oracle(c,stack,dest,window)
        data=window.finish();assert data["health"]["parser_errors"]=="0" and data["health"]["unmapped_queries"]==0,data["health"]
        report["classes"]=audit(dest,data["rows"],stack)
        report["health"]=data["health"]
        report["query_rows"]=prior.verify_query_rows(data["rows"],requests)
        for q in report["query_rows"]:q.update({k:selected(data["rows"],q["selector"])[k] for k in KEYS})
        report["oracles"]=[]
        for q in oracles:
            v=selected(data["rows"],q["selector"])
            report["oracles"].append({**q,**v});write(dest/"traversal.json",report)
            oracle_expect(q["order"],q["case"],v)
        # At least one actual skipped suffix in the oracle, not just a
        # continuation abort at the final candidate. Do not assume order.
        assert any(q["native_early_stop_queries"]>0 for q in report["oracles"]),report["oracles"]
        report["status"]="complete"
    except Exception as exc:report["error"]=repr(exc);raise
    finally:
        window.close()
        try:
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:
            census.retain_agent_diagnostics(root,dest);census.restore_agent(old);census.clean()
            os.environ.pop("FC_IR078C0B3_FORCELOAD_FIX",None);write(dest/"traversal.json",report)
    return report
def publisher(arm,dest,root,agent,helper):
    report={"kind":"blastback","arm":arm,"stack":census.ARMS[arm][0],"status":"started"}
    try:
        pack=census.coverage.source("blastback");report["publisher_sha256"]=pack.sha256
        r=census.run_arm(arm,dest,root,agent,helper)
        report["classes"]=audit(dest,r["rows"],report["stack"])
        assert r["health"]["parser_errors"]=="0" and r["health"]["unmapped_queries"]==0,r["health"]
        spatial=[x for x in r["rows"] if x["spatial"]]
        report["spatial_totals"]=sums(spatial);report["rows"]=r["rows"];report["health"]=r["health"]
        report["events"]=prior.read_events(dest)
        assert report["spatial_totals"]["queries"]>0
        if arm=="N":assert report["spatial_totals"]["native_visits"]>0
        report["top_native_shapes"]=sorted(spatial,key=lambda x:x["native_visits"],reverse=True)[:15]
        report["status"]="complete"
    except Exception as exc:report["error"]=repr(exc);raise
    finally:write(dest/"traversal.json",report)
    return report
def run(kind,arm):
    dest=OUT/kind/arm;dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ir078c0b7c2a-") as tmp:
        root=Path(tmp);agent,helper=census.build_agent(root,SRC)
        report=controlled(arm,dest,root/"runtime",agent,helper) if kind=="controlled" else publisher(arm,dest,root/"runtime",agent,helper)
    print("IR078C0B7C2A_ARM",json.dumps({k:v for k,v in report.items() if k not in ("classes","rows","query_rows","top_native_shapes")}),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("traversal.json")]
    complete=len(rows)==4 and all(r["status"]=="complete" for r in rows) and {(r["kind"],r.get("arm",r["stack"])) for r in rows}=={("controlled","lithium"),("controlled","lb113"),("blastback","N"),("blastback","S")}
    result={"complete":complete,"diagnostic_only":True,"reports":rows}
    write(OUT/"summary.json",result)
    print("IR078C0B7C2A_SUMMARY",json.dumps({"complete":complete,"reports":[{k:v for k,v in r.items() if k not in ("classes","rows","query_rows","oracles","top_native_shapes")} for r in rows]}),flush=True)
    assert complete
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:pilot.acquire();run(sys.argv[1],sys.argv[2])
