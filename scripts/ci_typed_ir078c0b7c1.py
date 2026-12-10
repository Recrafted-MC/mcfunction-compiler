#!/usr/bin/env python3
"""Architecture census: effective class audit, actual section entries, lifecycle traffic.

Research agent only. No timing or adaptive routing claims.
"""
import csv,hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir078c0b7b2 as holdout
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B7C1"
SRC=pilot.ROOT/"tests/runtime/selector-architecture-agent"
LAYOUTS=("s3_sparse","s48_cluster","s96_spread","m6_large_other")
SHAPES=("near_all","mid_nearest","wide_box_all","tiny_box_one")
EXTRA=("native_sections","section_population_sum","storage_walks")
def write(p,x):pilot.write(p,x)
def setphase(window,name):
    (window.runtime/"phase-request").write_text(name)
    ack=window.runtime/"phase-ack";deadline=time.monotonic()+10
    while not ack.exists() or ack.read_text()!=name:
        assert time.monotonic()<deadline,("phase acknowledgment",name)
        time.sleep(.025)
def switch(c,stack,route):
    if stack=="lb113":return holdout.switch(c,route)
    assert route=="native"
def wait_count(c,sel,wanted,timeout=30):
    deadline=time.monotonic()+timeout;last=None
    while True:
        last=holdout.read_count(c,sel)
        if last==wanted:return last
        assert time.monotonic()<deadline,(sel,wanted,last)
        time.sleep(.1)
def gate(c,stack,layout,dest):
    c.command("tick unfreeze");switch(c,stack,"native")
    deadline=time.monotonic()+60
    while holdout.loaded(c)!=len(holdout.CHUNKS):
        assert time.monotonic()<deadline,"chunks unavailable"
        time.sleep(.1)
    assert holdout.forced(c)==len(holdout.CHUNKS)
    c.command("function fc_ir:fc7_setup_"+layout)
    total,local,decoys,_,_,_=holdout.LAYOUTS[layout]
    samples=[];streak=[];start=readiness.tick(c);deadline=time.monotonic()+60
    for _ in range(100):
        row={"tick":readiness.tick(c),"loaded":holdout.loaded(c),
             "all":holdout.read_count(c,"@e[tag=fc7_all]"),
             "tagged":holdout.read_count(c,"@e[tag=fc7_target]"),
             "local":holdout.read_count(c,holdout.selector(layout,"near_all","readiness"))}
        row["ready"]=row["loaded"]==len(holdout.CHUNKS) and row["all"]==total+decoys and row["tagged"]==total and row["local"]==local
        row["end_tick"]=readiness.tick(c);streak=readiness.next_streak(streak,row);samples.append(row)
        write(dest/(layout+"-readiness.json"),samples)
        if readiness.stable(streak):break
        assert row["end_tick"]-start<200 and time.monotonic()<deadline,"visibility timeout"
        time.sleep(.1)
    assert readiness.stable(streak)
    assert holdout.forced(c)==len(holdout.CHUNKS)
    c.command("tick freeze");tick=readiness.tick(c);time.sleep(.15);assert readiness.tick(c)==tick
    return tick
def query_fixtures(c,stack,dest,window):
    results=[]
    for layout in LAYOUTS:
        setphase(window,"setup_"+layout)
        tick=gate(c,stack,layout,dest)
        for shape in SHAPES:
            expected=holdout.expected(layout,shape)
            for route in (("native","indexed") if stack=="lb113" else ("native",)):
                setphase(window,"query_"+layout+"_"+shape+"_"+route);switch(c,stack,route)
                # Probe exact result with separate selector shape; the measured
                # batch selector is unique, so preflight queries cannot inflate it.
                assert holdout.read_count(c,holdout.selector(layout,shape,"architecture_preflight"))==expected
                holdout.setscore(c,"#sum",0);holdout.setscore(c,"#done",0)
                c.command("function fc_ir:fc7_diag_"+layout+"_"+shape+"_"+route)
                assert holdout.score(c,"#done")==holdout.DIAG_QUERIES
                assert holdout.score(c,"#sum")==expected*holdout.DIAG_QUERIES
                assert readiness.tick(c)==tick
                results.append({"layout":layout,"shape":shape,"route":route,"selector":holdout.selector(layout,shape,route),"expected":expected,"global_bound":holdout.index_bound(layout)})
        assert holdout.loaded(c)==len(holdout.CHUNKS) and holdout.forced(c)==len(holdout.CHUNKS)
    return results
def lifecycle(c,stack,window,dest):
    # Stable forced chunks, no mobs, known tagged stationary entities.
    switch(c,stack,"native");c.command("tick unfreeze")
    setphase(window,"cleanup");c.command("kill @e[tag=fc7_all]")
    wait_count(c,"@e[tag=fc7_all]",0)
    sel="@e[type=minecraft:marker,tag=fc7_life]"
    mut="@e[type=minecraft:marker,tag=fc7_life,tag=fc7_mut]"
    near="@e[type=minecraft:marker,tag=fc7_life,distance=..4]"
    remote="@e[type=minecraft:marker,tag=fc7_life,x=33,y=65.5,z=2,distance=..4]"
    n=16;result={"entities":n,"phases":[]}
    def stage(name,commands,checks):
        setphase(window,name)
        responses=[c.command(cmd) for cmd in commands]
        for query,wanted in checks:wait_count(c,query,wanted)
        if stack=="lb113":
            switch(c,stack,"indexed")
            for query,wanted in checks:assert holdout.read_count(c,query)==wanted,(name,query,wanted)
            switch(c,stack,"native")
        result["phases"].append({"name":name,"commands":commands,"responses":responses,"checks":checks,"indexed_checks":stack=="lb113"})
        write(dest/"lifecycle-witness.json",result)
    stage("create",[f'summon minecraft:marker 1.0 65.5 1.0 {{Tags:["fc7_life","fc7_base"]}}' for _ in range(n)],[(sel,n),(near,n)])
    stage("tag_add",["tag "+sel+" add fc7_mut"],[(mut,n)])
    stage("tag_add_noop",["tag "+sel+" add fc7_mut"],[(mut,n)])
    stage("move_within",["tp "+sel+" 2.0 65.5 2.0"],[(near,n)])
    stage("move_across",["tp "+sel+" 33.0 65.5 2.0"],[(near,0),(remote,n)])
    stage("tag_remove",["tag "+sel+" remove fc7_mut"],[(mut,0),(remote,n)])
    stage("tag_remove_noop",["tag "+sel+" remove fc7_mut"],[(mut,0)])
    stage("kill",["kill "+sel],[(sel,0)])
    # Distant forced chunk: do not assume unforce means immediate unload.
    setphase(window,"chunk_load")
    c.command("forceload add 1024 1024")
    def loaded():
        c.command("execute store success score #chunk fc_ir run execute if loaded 1024 65 1024")
        return holdout.score(c,"#chunk")
    deadline=time.monotonic()+60
    while not loaded():
        assert time.monotonic()<deadline,"remote chunk load timeout";time.sleep(.1)
    c.command('summon minecraft:marker 1025.0 65.5 1025.0 {Tags:["fc7_chunk"]}')
    chunk="@e[type=minecraft:marker,tag=fc7_chunk]"
    spatial_chunk="@e[type=minecraft:marker,tag=fc7_chunk,x=1025,y=65.5,z=1025,distance=..2]"
    wait_count(c,chunk,1);wait_count(c,spatial_chunk,1);uuid=c.command("data get entity @e[tag=fc7_chunk,limit=1] UUID")
    setphase(window,"chunk_unforce");c.command("forceload remove 1024 1024")
    deadline=time.monotonic()+35;observations=[]
    while True:
        row={"tick":readiness.tick(c),"loaded":loaded(),"native":holdout.read_count(c,chunk),"native_spatial":holdout.read_count(c,spatial_chunk)}
        if stack=="lb113":
            switch(c,stack,"indexed");row["indexed"]=holdout.read_count(c,chunk);row["indexed_spatial"]=holdout.read_count(c,spatial_chunk);switch(c,stack,"native")
        observations.append(row)
        if not row["loaded"] and not row["native"] or time.monotonic()>=deadline:break
        time.sleep(.25)
    result["unload"]={"confirmed":not observations[-1]["loaded"] and not observations[-1]["native"],"observations":observations}
    write(dest/"lifecycle-witness.json",result)
    setphase(window,"chunk_reload");c.command("forceload add 1024 1024")
    deadline=time.monotonic()+60
    while not loaded():
        assert time.monotonic()<deadline,"remote chunk reload timeout";time.sleep(.1)
    wait_count(c,chunk,1);wait_count(c,spatial_chunk,1)
    after=c.command("data get entity @e[tag=fc7_chunk,limit=1] UUID")
    assert uuid==after,(uuid,after)
    result["reload"]={"uuid_before":uuid,"uuid_after":after,"same_uuid":True}
    if stack=="lb113":
        switch(c,stack,"indexed");assert holdout.read_count(c,chunk)==1 and holdout.read_count(c,spatial_chunk)==1;switch(c,stack,"native")
    c.command("kill "+chunk);wait_count(c,chunk,0);c.command("forceload remove 1024 1024")
    write(dest/"lifecycle-witness.json",result)
    return result
def read_events(dest):
    events={}
    with (dest/"architecture-events.tsv").open() as f:
        for r in csv.DictReader(f,delimiter="\t"):
            events.setdefault(r["phase"],{})[r["method"]]=int(r["entries"])
    return events
def audit(dest,rows,stack):
    for r in rows:
        r.update({k:int(r[k]) for k in EXTRA})
        assert all(r[k]>=0 for k in EXTRA)
    transforms=(dest/"transforms.tsv").read_text()
    for x in ("EntitySection\tgetEntities\t","EntitySectionStorage\tforEachAccessibleNonEmptySection\t",
              "EntitySection\tadd\t","EntitySection\tremove\t","PersistentEntitySectionManager$Callback\tonMove\t","EntityLookup\tadd\t"):
        assert x in transforms,("missing effective hook",x)
    if stack=="lb113":
        for x in ("EntityLookup\tbellows_addEntityToTagMap\t","EntityLookup\tbellows_removeEntityFromTagMap\t"):
            assert x in transforms,x
    classes={}
    for name in ("EntitySection","EntitySectionStorage","ClassInstanceMultiMap","LevelEntityGetterAdapter",
                 "PersistentEntitySectionManager","PersistentEntitySectionManager$Callback","EntityLookup","EntitySelector","Visibility","TagCommand"):
        p=dest/(name+".effective.class")
        if not p.exists():continue
        dis=subprocess.run(["javap","-p","-c","-s",str(p)],check=True,capture_output=True,text=True).stdout
        (dest/(name+".javap.txt")).write_text(dis)
        classes[name]={"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size}
    assert all(k in classes for k in ("EntitySection","EntitySectionStorage","ClassInstanceMultiMap","LevelEntityGetterAdapter","PersistentEntitySectionManager$Callback","EntityLookup","EntitySelector")),classes
    return classes
def verify_query_rows(rows,requests):
    result=[]
    for q in requests:
        found=[r for r in rows if r["selector"]==q["selector"]]
        assert found and sum(r["queries"] for r in found)==holdout.DIAG_QUERIES,(q,found)
        assert all(r["spatial"] for r in found)
        vals={k:sum(r[k] for r in found) for k in ("queries","predicates","offered","visited","returned",*EXTRA)}
        if q["route"]=="native":
            assert not any(r["route"].startswith("indexed-") for r in found),found
            assert vals["storage_walks"]>0 and vals["native_sections"]>0,(q,vals)
            assert vals["section_population_sum"]>=vals["predicates"],(q,vals)
        else:
            assert any(r["route"]=="indexed-collection" for r in found),found
            assert vals["offered"]<=q["global_bound"]*holdout.DIAG_QUERIES,(q,vals)
            assert vals["native_sections"]==vals["storage_walks"]==0,(q,vals)
        assert vals["returned"]>=q["expected"]*holdout.DIAG_QUERIES,(q,vals)
        result.append({**q,**vals})
    return result
def controlled(stack,dest,root,agent,helper):
    os.environ.update(FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_STACK=stack,
        FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    base=fixture.base;base.OUT=dest;base.FUNCTIONS={}
    for shard in range(holdout.SHARDS):base.FUNCTIONS.update(holdout.functions("census",shard))
    base.options=lambda _:flags("native","fc_ir")
    old=census.activate_agent(root,agent,helper);window=census.Window(root,dest)
    p=c=l=None;report={"stack":stack,"kind":"controlled","status":"started"}
    try:
        p,c,l=base.start("native");pilot.verify_stack(c,stack,dest)
        c.command("gamerule doMobSpawning false");c.command("forceload add 0 0 112 48")
        window.start(find_server_thread(p.pid)[0])
        requests=query_fixtures(c,stack,dest,window)
        report["lifecycle"]=lifecycle(c,stack,window,dest)
        data=window.finish();assert data["health"]["parser_errors"]=="0" and data["health"]["unmapped_queries"]==0,data["health"]
        report["classes"]=audit(dest,data["rows"],stack)
        report["query_rows"]=verify_query_rows(data["rows"],requests)
        report["events"]=read_events(dest);report["health"]=data["health"]
        for phase in report["lifecycle"]["phases"]:report["events"].setdefault(phase["name"],{})
        e=report["events"]
        # Entry counts are not successful writes; assert nonzero expected
        # witnesses, not exact global counts contaminated by other entities.
        assert e["create"].get("EntitySection.add",0)>=16,e
        assert e["move_across"].get("EntitySection.add",0)>=16 and e["move_across"].get("EntitySection.remove",0)>=16,e
        assert e["kill"].get("EntitySection.remove",0)>=16,e
        if stack=="lb113":
            assert e["tag_add"].get("EntityLookup.bellows_addEntityToTagMap",0)>=16,e
            assert e["tag_remove"].get("EntityLookup.bellows_removeEntityFromTagMap",0)>=16,e
        report["status"]="complete"
    except Exception as exc:report["error"]=repr(exc);raise
    finally:
        window.close()
        try:
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:
            census.retain_agent_diagnostics(root,dest);census.restore_agent(old);census.clean()
            os.environ.pop("FC_IR078C0B3_FORCELOAD_FIX",None);write(dest/"architecture.json",report)
    return report
def publisher(arm,dest,root,agent,helper):
    # Same original Blastback reference restoration and capture as C0B.
    report={"kind":"blastback","arm":arm,"stack":census.ARMS[arm][0],"status":"started"}
    try:
        pack=census.coverage.source("blastback")
        report["publisher_sha256"]=pack.sha256
        r=census.run_arm(arm,dest,root,agent,helper)
        report["classes"]=audit(dest,r["rows"],report["stack"])
        assert r["health"]["parser_errors"]=="0" and r["health"]["unmapped_queries"]==0,r["health"]
        spatial=[x for x in r["rows"] if x["spatial"]]
        report["spatial_totals"]={k:sum(x[k] for x in spatial) for k in ("queries","predicates","offered","visited",*EXTRA)}
        report["events"]=read_events(dest);report["rows"]=r["rows"];report["health"]=r["health"]
        assert report["spatial_totals"]["queries"]>0
        if arm=="N":assert report["spatial_totals"]["native_sections"]>0
        report["status"]="complete"
    except Exception as exc:report["error"]=repr(exc);raise
    finally:write(dest/"architecture.json",report)
    return report
def run(kind,arm):
    dest=OUT/kind/arm;dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ir078c0b7c1-") as tmp:
        root=Path(tmp);agent,helper=census.build_agent(root,SRC)
        if kind=="controlled":report=controlled(arm,dest,root/"runtime",agent,helper)
        else:report=publisher(arm,dest,root/"runtime",agent,helper)
    print("IR078C0B7C1_ARM",json.dumps({k:v for k,v in report.items() if k not in ("rows","lifecycle","query_rows")}),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("architecture.json")]
    complete=len(rows)==4 and all(r["status"]=="complete" for r in rows) and {(r["kind"],r.get("arm",r["stack"])) for r in rows}=={("controlled","lithium"),("controlled","lb113"),("blastback","N"),("blastback","S")}
    result={"complete":complete,"diagnostic_only":True,"reports":rows}
    write(OUT/"summary.json",result)
    print("IR078C0B7C1_SUMMARY",json.dumps({"complete":complete,"reports":[{k:v for k,v in r.items() if k not in ("rows","lifecycle","query_rows","classes")} for r in rows]}),flush=True)
    assert complete
def publisher_summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("architecture.json")]
    complete=len(rows)==2 and all(r["status"]=="complete" and r["kind"]=="blastback" for r in rows) and {r["arm"] for r in rows}=={"N","S"}
    result={"complete":complete,"diagnostic_only":True,"reports":rows,"controlled_source_run":48479183187}
    write(OUT/"publisher-summary.json",result)
    print("IR078C0B7C1A_SUMMARY",json.dumps({"complete":complete,"reports":[{k:v for k,v in r.items() if k not in ("rows","classes")} for r in rows]}),flush=True)
    assert complete
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    elif sys.argv[1]=="publisher-summary":publisher_summary(sys.argv[2])
    else:pilot.acquire();run(sys.argv[1],sys.argv[2])
