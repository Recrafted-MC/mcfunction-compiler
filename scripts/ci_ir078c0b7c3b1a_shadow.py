#!/usr/bin/env python3
"""Disposable T0 shadow diagnostic; no native rejection."""
import base64,csv,json,os,sys,tempfile
from pathlib import Path
import ci_typed_ir078c0b7c1 as prior
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
from ci_typed_ir078c0b7b2 import read_count
ROOT=pilot.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3B1A"
SRC=ROOT/"tests/runtime/selector-shadow-agent"
def prepare(src):
    src.mkdir()
    old=ROOT/"tests/runtime/selector-architecture-agent"
    helper=(old/"IR078SelectorCounters.java").read_text()
    n='Files.writeString(root.resolve("capture-done"),"done\\n");'
    assert helper.count(n)==1
    helper=helper.replace(n,'Shadow.dump(root);\n                '+n).rstrip()
    assert helper.endswith("}")
    (src/"IR078SelectorCounters.java").write_text(helper[:-1]+(SRC/"ShadowA.inc").read_text()+"\n}\n")
    agent=(old/"IR078SelectorAgent.java").read_text()
    n="                            if(!query&&!parse&&!routing&&!collection&&!nativeRoute&&!handler&&!section&&!walk&&!lifecycle)return mv;"
    assert agent.count(n)==1
    agent=agent.replace(n,(SRC/"map-visitor.inc").read_text()+n)
    n="                                    super.visitMethodInsn(opcode,owner,m,d,itf);"
    assert agent.count(n)==1
    (src/"IR078SelectorAgent.java").write_text(agent.replace(n,n+"\n"+(SRC/"find-visitor.inc").read_text()))
original=prior.lifecycle
def lifecycle(c,stack,window,dest):
    result=original(c,stack,window,dest)
    prior.switch(c,stack,"native");c.command("tick unfreeze")
    prior.setphase(window,"closure_setup")
    c.command("kill @e[tag=fc_t0a]")
    # Interior of distinct forced sections, away from expanded section bounds.
    coords={"src":85.5,"dst":101.5}
    for side,x in coords.items():
        c.command(f'summon minecraft:armor_stand {x} 72.5 40.5 {{NoGravity:1b,Invulnerable:1b,Tags:["fc_t0a","fc_t0a_{side}"]}}')
    # Use marker tag common to both sections; source/destination distinction is geometric.
    # Query tag fc_t0a_src/dst only for anchors, marker probe uses shared src tag even after migration.
    probes=[]
    def check(stage,src,dst,exposed=False):
        prior.setphase(window,stage)
        for side,wanted in (("src",src),("dst",dst)):
            x=coords[side]
            for typ,n,tag in (("armor_stand",1,"fc_t0a_"+side),("marker",wanted,"fc_t0a_src")):
                sel=f"@e[type=minecraft:{typ},tag={tag},x={x},y=72.5,z=40.5,distance=..0.25]"
                assert read_count(c,sel)==n,(stage,side,typ,n)
                decision="fallback" if exposed and side=="src" else ("present" if n else "reject")
                probes.append({"phase":stage,"side":side,"type":"minecraft:"+typ,"selector":sel,"count":n,"decision":decision})
    check("closure_initial",0,0)
    prior.setphase(window,"closure_add_new")
    for _ in range(4):c.command('summon minecraft:marker 85.5 72.5 40.5 {Tags:["fc_t0a","fc_t0a_src"]}')
    check("closure_after_new",4,0)
    prior.setphase(window,"closure_add_existing")
    c.command('summon minecraft:marker 85.5 72.5 40.5 {Tags:["fc_t0a","fc_t0a_src"]}')
    check("closure_after_existing",5,0)
    prior.setphase(window,"closure_migrate")
    c.command("tp @e[type=minecraft:marker,tag=fc_t0a_src] 101.5 72.5 40.5")
    check("closure_after_migrate",0,5)
    prior.setphase(window,"closure_remove_last")
    c.command("kill @e[type=minecraft:marker,tag=fc_t0a_src]")
    prior.wait_count(c,"@e[type=minecraft:marker,tag=fc_t0a_src]",0)
    check("closure_after_remove",0,0)
    # One intentional read-only raw exposure on live source at marker query.
    # Armor stand query precedes exposure, so only its first probe is still present.
    check("closure_expose",0,0,True)
    for p in probes:
        if p["phase"]=="closure_expose" and p["side"]=="src" and p["type"]=="minecraft:armor_stand":p["decision"]="present"
    check("closure_after_expose",0,0,True)
    prior.setphase(window,"closure_cleanup")
    c.command("kill @e[tag=fc_t0a]");prior.wait_count(c,"@e[tag=fc_t0a]",0)
    result["closure"]={"probes":probes,"cleanup":True}
    write(dest/"closure-fixtures.json",result["closure"])
    return result
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2)+"\n")
def run(stack):
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True);pins=pilot.acquire()
    with tempfile.TemporaryDirectory(prefix="ir078c3b1a-") as tmp:
        root=Path(tmp);src=root/"src";prepare(src);agent,helper=census.build_agent(root,src)
        prior.lifecycle=lifecycle
        try:r=prior.controlled(stack,dest,root/"runtime",agent,helper)
        finally:prior.lifecycle=original
    assert r["status"]=="complete" and r["lifecycle"]["unload"]["confirmed"] and r["lifecycle"]["reload"]["same_uuid"]
    h={x["metric"]:int(x["value"]) for x in csv.DictReader((dest/"shadow-health.tsv").open(),delimiter="\t")}
    rows=[{"phase":x["phase"],"selector":base64.b64decode(x["selector_b64"]).decode(),"metric":x["metric"],"value":int(x["value"])} for x in csv.DictReader((dest/"shadow-rows.tsv").open(),delimiter="\t")]
    result={"stack":stack,"pins":pins,"health":h,"rows":rows,"status":"captured","lifecycle":r["lifecycle"],"native_health":r["health"]}
    write(dest/"shadow-a.json",result)
    for k in ("errors","false_rejection","valid_query_mismatch","valid_mutation_mismatch"):assert h.get(k,0)==0,(k,h,(dest/"shadow-errors.txt").read_text())
    for k in ("typed_sections","exact_sections","oracle_absent","materialized","tracked_mutations","base_add","base_remove","fixture_complete","fixture_duplicate_failed_remove","fixture_raw_same_size","fixture_raw_typed","fixture_array_replace","fixture_function_replace","fixture_exception_replace"):assert h.get(k,0)>0,(k,h)
    assert h["typed_sections"]==h.get("unsupported_test",0)+h["exact_sections"],h
    assert h["exact_sections"]==sum(h.get(k,0) for k in ("valid_sections","fallback_sections","unsupported_entity")),h
    assert h.get("safe_rejections",0)<=h["oracle_absent"]
    assert not (dest/"shadow-errors.txt").read_text()
    transforms=(dest/"transforms.tsv").read_text()
    for x in ("shadow-add","shadow-remove","shadow-getAllInstances","shadow-lithium$getOrCreateAllOfTypeRaw","shadow-lithium$replaceCollectionAndGet","shadow-native-find"):assert x in transforms,x
    assert transforms.count("shadow-lithium$replaceCollectionAndGet")==2
    for k in ("registry_initialized","live_base_add","live_base_remove","injected_live_exposure","fixture_fallback_same_size","fixture_fallback_raw_typed","fixture_fallback_array","fixture_fallback_function","fixture_fallback_exception","fixture_fallback_pre_materialization"):
        assert h.get(k,0)>0,(k,h)
    for k in ("base_add","base_remove","base_noop","tracked_mutations","materialized"):
        assert h.get(k,0)==h.get("live_"+k,0)+h.get("detached_"+k,0),(k,h)
    # Each named query must see the same single, pre-materialized section.
    by={}
    for x in rows:by.setdefault((x["phase"],x["selector"]),{})[x["metric"]]=x["value"]
    ids={}
    for probe in r["lifecycle"]["closure"]["probes"]:
        v=by[(probe["phase"],probe["selector"])]
        assert v["exact_sections"]==1 and v["typed_sections"]==1,(probe,v)
        assert v["probe_maintained_count"]==v["probe_oracle_count"]==probe["count"],(probe,v)
        assert v.get("probe_decision_"+probe["decision"])==1,(probe,v)
        sid=v["probe_storage_id"]
        assert ids.setdefault(probe["side"],sid)==sid,(probe,v,ids)
    assert ids["src"]!=ids["dst"]
    mutations=list(csv.DictReader((dest/"shadow-mutations.tsv").open(),delimiter="\t"))
    def verify_deltas(phase,side,delta,start,finish):
        records=[m for m in mutations if m["phase"]==phase and m["type"]=="minecraft:marker" and int(m["storage_id"])==ids[side]]
        assert len(records)==abs(finish-start),(phase,side,records)
        for i,m in enumerate(records):
            assert int(m["delta"])==delta and int(m["before"])==start+i*delta and int(m["after"])==start+(i+1)*delta and m["valid"]=="true",m
    verify_deltas("closure_add_new","src",1,0,4)
    verify_deltas("closure_add_existing","src",1,4,5)
    verify_deltas("closure_migrate","src",-1,5,0)
    verify_deltas("closure_migrate","dst",1,0,5)
    verify_deltas("closure_remove_last","dst",-1,5,0)
    result["closure_verified"]={"storage_ids":ids,"live_marker_adds":10,"live_marker_removes":10,"probes":len(r["lifecycle"]["closure"]["probes"]),"mutations":mutations}

    result["status"]="complete";result["coverage_pass"]=h.get("safe_rejections",0)>0;write(dest/"shadow-a.json",result);print("C3B1A",stack,json.dumps(h),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("shadow-a.json")]
    assert len(rows)==2 and {r["stack"] for r in rows}=={"lithium","lb113"} and all(r["status"]=="complete" and r.get("closure_verified") for r in rows),rows
    write(OUT/"summary.json",{"status":"complete","coverage_pass":all(r["coverage_pass"] for r in rows),"active_rejection_authorized":False,"reports":rows})
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(sys.argv[1])
