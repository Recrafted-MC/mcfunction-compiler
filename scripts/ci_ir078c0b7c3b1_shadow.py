#!/usr/bin/env python3
"""Disposable T0 shadow diagnostic; no native rejection."""
import base64,csv,json,os,sys,tempfile
from pathlib import Path
import ci_typed_ir078c0b7c1 as prior
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
from ci_typed_ir078c0b7b2 import read_count
ROOT=pilot.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3B1"
SRC=ROOT/"tests/runtime/selector-shadow-agent"
def prepare(src):
    src.mkdir()
    old=ROOT/"tests/runtime/selector-architecture-agent"
    helper=(old/"IR078SelectorCounters.java").read_text()
    n='Files.writeString(root.resolve("capture-done"),"done\\n");'
    assert helper.count(n)==1
    helper=helper.replace(n,'Shadow.dump(root);\n                '+n).rstrip()
    assert helper.endswith("}")
    (src/"IR078SelectorCounters.java").write_text(helper[:-1]+(SRC/"Shadow.inc").read_text()+"\n}\n")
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
    prior.switch(c,stack,"native");c.command("tick unfreeze");prior.setphase(window,"shadow_setup")
    c.command("kill @e[tag=fc_t0]")
    for _ in range(64):c.command('summon minecraft:marker 81.0 65.5 33.0 {Tags:["fc_t0"]}')
    c.command('summon minecraft:armor_stand 81.0 65.5 33.0 {NoGravity:1b,Tags:["fc_t0"]}')
    q="x=81,y=65.5,z=33,distance=..2,tag=fc_t0"
    prior.wait_count(c,"@e["+q+"]",65);prior.setphase(window,"shadow_dense")
    checks=[("type=minecraft:marker",64),("type=minecraft:creeper",0),("type=minecraft:armor_stand",1),("type=!minecraft:marker",1)]
    for expr,n in checks:
        for _ in range(8):assert read_count(c,"@e["+q+","+expr+"]")==n,(expr,n)
    prior.setphase(window,"shadow_migrate");c.command("tp @e[tag=fc_t0,type=minecraft:marker] 97.0 65.5 33.0")
    prior.wait_count(c,"@e["+q+",type=minecraft:marker]",0)
    prior.wait_count(c,"@e[x=97,y=65.5,z=33,distance=..2,tag=fc_t0,type=minecraft:marker]",64)
    prior.setphase(window,"shadow_cleanup");c.command("kill @e[tag=fc_t0]");prior.wait_count(c,"@e[tag=fc_t0]",0)
    result["shadow_dense"]={"checks":checks,"migrated":64,"cleanup":True};return result
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2)+"\n")
def run(stack):
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True);pins=pilot.acquire()
    with tempfile.TemporaryDirectory(prefix="ir078c3b1-") as tmp:
        root=Path(tmp);src=root/"src";prepare(src);agent,helper=census.build_agent(root,src)
        prior.lifecycle=lifecycle
        try:r=prior.controlled(stack,dest,root/"runtime",agent,helper)
        finally:prior.lifecycle=original
    assert r["status"]=="complete" and r["lifecycle"]["unload"]["confirmed"] and r["lifecycle"]["reload"]["same_uuid"]
    h={x["metric"]:int(x["value"]) for x in csv.DictReader((dest/"shadow-health.tsv").open(),delimiter="\t")}
    rows=[{"phase":x["phase"],"selector":base64.b64decode(x["selector_b64"]).decode(),"metric":x["metric"],"value":int(x["value"])} for x in csv.DictReader((dest/"shadow-rows.tsv").open(),delimiter="\t")]
    result={"stack":stack,"pins":pins,"health":h,"rows":rows,"status":"captured","lifecycle":r["lifecycle"],"native_health":r["health"]}
    write(dest/"shadow.json",result)
    for k in ("errors","false_rejection","valid_query_mismatch","valid_mutation_mismatch"):assert h.get(k,0)==0,(k,h,(dest/"shadow-errors.txt").read_text())
    for k in ("typed_sections","exact_sections","oracle_absent","materialized","tracked_mutations","base_add","base_remove","unsupported_test","fixture_complete","fixture_duplicate_failed_remove","fixture_raw_same_size","fixture_raw_typed","fixture_array_replace","fixture_function_replace","fixture_exception_replace"):assert h.get(k,0)>0,(k,h)
    assert h["exact_sections"]==sum(h.get(k,0) for k in ("valid_sections","fallback_sections","unsupported_entity")),h
    assert h.get("safe_rejections",0)<=h["oracle_absent"]
    assert not (dest/"shadow-errors.txt").read_text()
    transforms=(dest/"transforms.tsv").read_text()
    for x in ("shadow-add","shadow-remove","shadow-getAllInstances","shadow-lithium$getOrCreateAllOfTypeRaw","shadow-lithium$replaceCollectionAndGet","shadow-native-find"):assert x in transforms,x
    assert transforms.count("shadow-lithium$replaceCollectionAndGet")==2
    assert any(x["phase"]=="shadow_dense" and x["metric"]=="oracle_absent" and "type=minecraft:creeper" in x["selector"] and x["value"]>0 for x in rows)
    result["status"]="complete";result["coverage_pass"]=h.get("safe_rejections",0)>0;write(dest/"shadow.json",result);print("C3B1",stack,json.dumps(h),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("shadow.json")]
    assert len(rows)==2 and {r["stack"] for r in rows}=={"lithium","lb113"} and all(r["status"]=="complete" for r in rows),rows
    write(OUT/"summary.json",{"status":"complete","coverage_pass":all(r["coverage_pass"] for r in rows),"active_rejection_authorized":False,"reports":rows})
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(sys.argv[1])
