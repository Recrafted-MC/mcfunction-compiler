#!/usr/bin/env python3
"""Blastback query-route/candidate census; instrumented observations, not timing."""
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
import ci_typed_ir078c0 as pilot
import ci_typed_ir065_coverage as coverage
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as frozen
import ci_typed_ir061_compositional as fixture
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
ROOT=pilot.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B"
ARMS={"N":("lithium",False),"O":("lb113",False),"S":("lb113",True)}
ORDERS=("NOS","SON")
NUMERIC=("queries","predicates","matched","returned","collections","offered","visited","early_stop_queries","native_lookup_calls","max_offered","max_predicates")
def write(p,x):pilot.write(p,x)
def build_agent(root,src=None):
    src=ROOT/"tests/runtime/selector-agent" if src is None else Path(src)
    helper=root/"helper";helper.mkdir();agent=root/"agent";agent.mkdir()
    subprocess.run(["javac","-d",str(helper),str(src/"IR078SelectorCounters.java")],check=True)
    asm=ROOT/"build/selector-agent-deps/selector-asm-relocated.jar";assert asm.is_file(),asm
    shutil.copy2(asm,root/asm.name)
    subprocess.run(["javac","-cp",str(asm),"-d",str(agent),str(src/"IR078SelectorAgent.java")],check=True)
    helper_jar=root/"helper.jar";agent_jar=root/"agent.jar"
    subprocess.run(["jar","cf",str(helper_jar),"-C",str(helper),"."],check=True)
    manifest=root/"manifest";manifest.write_text("Manifest-Version: 1.0\nPremain-Class: IR078SelectorAgent\nClass-Path: selector-asm-relocated.jar\n\n")
    subprocess.run(["jar","cfm",str(agent_jar),str(manifest),"-C",str(agent),"."],check=True)
    return agent_jar,helper_jar
def wait(path):
    end=time.monotonic()+30
    while not path.exists():
        if time.monotonic()>end:raise TimeoutError(str(path))
        time.sleep(.05)
class Window:
    def __init__(self,root,dest):self.root=root;self.dest=dest;self.active=False
    def start(self,pid):
        self.runtime=self.root/str(pid);assert self.runtime.is_dir()
        (self.runtime/"capture-on").touch();self.active=True;wait(self.runtime/"capture-ready")
    def finish(self):
        (self.runtime/"capture-on").unlink();self.active=False
        wait(self.runtime/"capture-done")
        for p in self.runtime.iterdir():
            if p.is_file():shutil.copy2(p,self.dest/p.name)
        assert not (self.runtime/"transform-errors").exists()
        assert not (self.runtime/"counter-error").exists()
        health=dict(line.split("\t") for line in (self.runtime/"counter-health.tsv").read_text().splitlines())
        assert health["active"]==health["scope_errors"]=="0",health
        rows=[]
        with (self.runtime/"queries.tsv").open() as inp:
            for row in csv.DictReader(inp,delimiter="\t"):
                row["selector"]=base64.b64decode(row.pop("selector_b64")).decode()
                row["spatial"]=row["spatial"]=="true"
                row.update({k:int(row[k]) for k in NUMERIC})
                assert row["matched"]<=row["predicates"] and row["visited"]<=row["offered"],row
                rows.append(row)
        assert rows and sum(x["queries"] for x in rows)>0
        assert any(x["selector"]!="<unmapped>" for x in rows),"no parsed selector mapping"
        health["unmapped_queries"]=sum(x["queries"] for x in rows if x["selector"]=="<unmapped>")
        health["total_queries"]=sum(x["queries"] for x in rows)
        transforms=(self.runtime/"transforms.tsv").read_text()
        for key in ("EntitySelector\taddEntities\t","EntitySelectorParser\tparse\t","EntityLookup\tgetEntities\t"):
            assert key in transforms,key
        return {"health":health,"rows":rows,"transforms":transforms}
    def close(self):
        if self.active:
            try:self.finish()
            except Exception as exc:(self.dest/"counter-close-error.txt").write_text(repr(exc))
def configure(arm):
    stack,on=ARMS[arm]
    os.environ["FC_IR078C0_STACK"]=stack
    os.environ["FC_IR078C0_SELECTOR"]=str(on).lower()
    os.environ["FC_IR078C0_NBT"]="false"
    return stack,on
def clean():
    for k in ("FC_IR078C0_STACK","FC_IR078C0_SELECTOR","FC_IR078C0_NBT","FC_IR078C0A_FIXTURE_STACK"):os.environ.pop(k,None)
def retain_agent_diagnostics(root,dest):
    target=dest/"agent-runtime"
    if root.exists():
        for path in root.rglob("*"):
            if path.is_file():
                out=target/path.relative_to(root);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,out)
def activate_agent(root,agent,helper):
    root.mkdir(parents=True,exist_ok=True)
    old=os.environ.get("JAVA_TOOL_OPTIONS","")
    assert "-javaagent:" not in old
    os.environ["JAVA_TOOL_OPTIONS"]=(old+" -javaagent:"+str(agent)+"="+str(root)+";"+str(helper)).strip()
    return old
def restore_agent(old):
    if old:os.environ["JAVA_TOOL_OPTIONS"]=old
    else:os.environ.pop("JAVA_TOOL_OPTIONS",None)
def run_arm(arm,dest,root,agent,helper):
    stack,on=configure(arm);base=coverage.base;base.OUT=pub.OUT=dest
    base.options=lambda _:flags("native","erb")
    assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest()==frozen.CENSUS_SHA
    reference=json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
    old=activate_agent(root,agent,helper)
    p=c=l=None;window=Window(root,dest)
    try:
        p,c,l=base.launch("ir078c0b-"+arm);thread=find_server_thread(p.pid)
        warm=[]
        for i in range(2):
            e=pub.event(c,thread,"warm-"+str(i));warm.append(e);assert e["state"]==reference
        write(dest/"warmup.json",warm)
        e=pub.event(c,thread,"census",recording=window);write(dest/"event.json",e)
        assert e["state"]==reference and e["max_sampled_capture"]>=1000 and 600<=e["ticks"]<=630
        data=e["profile"];rows=data["rows"]
        indexed=[r for r in rows if r["route"]=="indexed-collection"]
        assert bool(indexed)==on,(arm,indexed[:2])
        if stack=="lb113":
            assert "EntityLookup\tbellows_getTaggedEntities\t" in data["transforms"]
            assert "collection-iterator-next" in data["transforms"]
        if on:assert sum(r["visited"] for r in indexed)>0
        if os.environ.get("FC_IR078C0B1_PATCH"):
            assert not any(r["spatial"] for r in indexed),indexed[:5]
        return {"arm":arm,"status":"complete","ticks":e["ticks"],"health":data["health"],"rows":rows}
    finally:
        window.close()
        try:
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:
            retain_agent_diagnostics(root,dest);restore_agent(old);clean()
def run(block):
    dest=OUT/"census"/str(block);dest.mkdir(parents=True,exist_ok=True)
    pilot.acquire();pack=coverage.source("blastback")
    inventory=[{"owner":owner,"index":i,"source":line,"macro":line.startswith("$")} for owner,lines in pack.functions.items() for i,line in enumerate(lines) if "@e[" in line]
    write(dest/"publisher-selector-source.json",inventory)
    result={"block":block,"sha256":pack.sha256,"rows":[],"diagnostic_only":True}
    with tempfile.TemporaryDirectory(prefix="ir078c0b-") as tmp:
        root=Path(tmp);agent,helper=build_agent(root)
        for i,arm in enumerate(ORDERS[block]):
            d=dest/(str(i)+"-"+arm);d.mkdir()
            try:r=run_arm(arm,d,root/("runtime-"+arm),agent,helper)
            except Exception as exc:r={"arm":arm,"status":"invalid","error":repr(exc)}
            result["rows"].append(r);write(dest/"census.json",result)
            if r["status"]=="complete":
                rows=r["rows"];totals={k:sum(x[k] for x in rows) for k in NUMERIC if not k.startswith("max_")}
                routes=dict(Counter({route:sum(x["queries"] for x in rows if x["route"]==route) for route in set(x["route"] for x in rows)}))
                print("IR078C0B_ARM",json.dumps({"arm":arm,"totals":totals,"routes":routes,"top_shapes":sorted(rows,key=lambda x:x["predicates"],reverse=True)[:10],"health":r["health"]}),flush=True)
            else:print("IR078C0B_ERROR",json.dumps(r),flush=True)
    assert all(r["status"]=="complete" for r in result["rows"])
def oracle_arm(arm,dest,agent_spec=None):
    stack,on=configure(arm);os.environ["FC_IR078C0A_FIXTURE_STACK"]=stack
    base=fixture.base;dest.mkdir(parents=True,exist_ok=True);base.OUT=dest
    base.FUNCTIONS={"ir078c0b_collect":[
      "scoreboard players add #count fc_ir 1",
      "scoreboard players operation #mask fc_ir += @s fc_ir",
      "scoreboard players operation #order fc_ir *= #ten fc_ir",
      "scoreboard players operation #order fc_ir += @s fc_ir"]}
    base.options=lambda _:flags("native","fc_ir")
    p=c=l=None;results={};window=None;old=None
    try:
        if agent_spec:
            root,agent,helper=agent_spec;old=activate_agent(root,agent,helper);window=Window(root,dest)
        p,c,l=base.start("native")
        pilot.verify_stack(c,stack,dest);fixture.establish(c)
        c.command("scoreboard players set #ten fc_ir 10")
        for i in range(1,4):c.command(f"scoreboard players set @e[tag=fc061_{i},limit=1] fc_ir {2**(i-1)}")
        # Use nonzero-size stationary armor stands for positive spatial cases.
        c.command("kill @e[tag=fc078c0b_box]")
        for i,x in enumerate((1,4,7),1):
            c.command(f'summon minecraft:armor_stand {x} 66 1 {{NoGravity:1b,Tags:["fc078c0b_box","fc078c0b_box_{i}"]}}')
            sel=f"@e[type=minecraft:armor_stand,tag=fc078c0b_box_{i},limit=1]"
            deadline=time.monotonic()+15
            while True:
                c.command("scoreboard players set #ready fc_ir 0")
                c.command(f"execute as {sel} run scoreboard players set #ready fc_ir 1")
                if fixture.score(c,"#ready")==1:break
                if time.monotonic()>deadline:raise AssertionError("armor stand not visible")
                time.sleep(.1)
            c.command(f"scoreboard players set {sel} fc_ir {2**(i-1)}")
        if window:window.start(find_server_thread(p.pid)[0])
        def query(label,tail,order=False,spatial=False):
            for k in ("#count","#mask","#order"):c.command("scoreboard players set "+k+" fc_ir 0")
            prefix=("execute positioned 0 65 0 as @e[type=minecraft:armor_stand,tag=fc078c0b_box" if spatial else "execute positioned 0 64 1 as @e[type=minecraft:marker,tag=fc061_marker")
            cmd=prefix+tail+"] run function fc_ir:ir078c0b_collect"
            c.command(cmd)
            results[label]={"count":fixture.score(c,"#count"),"mask":fixture.score(c,"#mask")}
            if order:results[label]["order"]=fixture.score(c,"#order")
        query("all",",sort=nearest",True)
        query("box",",dx=2,dy=3,dz=2,sort=nearest",True,spatial=True)
        query("box_shifted",",x=3,y=65,z=0,dx=2,dy=3,dz=2,sort=nearest",True,spatial=True)
        query("box_all",",dx=8,dy=3,dz=2,sort=nearest",True,spatial=True)
        query("box_empty",",x=10,y=65,z=0,dx=2,dy=3,dz=2,sort=nearest",True,spatial=True)
        query("distance",",distance=..3,sort=nearest",True)
        query("nearest",",sort=nearest,limit=1",True);query("furthest",",sort=furthest,limit=2",True)
        query("negative",",tag=!fc061_2,sort=nearest",True);query("score",",scores={fc_ir=2..},sort=nearest",True)
        query("score_box",",dx=5,dy=3,dz=2,scores={fc_ir=2..},sort=nearest",True,spatial=True)
        query("empty",",tag=fc078c0b_missing")
        c.command("tag @e[tag=fc061_2,limit=1] add fc078c0b_new");query("tag_add",",tag=fc078c0b_new")
        c.command("tag @e[tag=fc061_2,limit=1] remove fc078c0b_new");query("tag_remove",",tag=fc078c0b_new")
        c.command("kill @e[tag=fc061_3,limit=1]");query("after_kill",",sort=nearest",True)
        expected={"all":(3,7,124),"box":(1,1,1),"box_shifted":(1,2,2),"box_all":(3,7,124),"box_empty":(0,0,0),"score_box":(1,2,2)}
        for name,(count,mask,order) in expected.items():
            assert results[name]=={"count":count,"mask":mask,"order":order},(arm,name,results[name])
        if window:
            capture=window.finish();write(dest/"preflight-counters.json",capture)
            rows=capture["rows"]
            box=[r for r in rows if "tag=fc078c0b_box," in r["selector"] and r["spatial"]]
            assert box and sum(r["predicates"] for r in box)>0,(arm,rows)
            indexed=[r for r in box if r["route"]=="indexed-collection"]
            patched=bool(os.environ.get("FC_IR078C0B1_PATCH"))
            assert bool(indexed)==(on and not patched),(arm,box)
            if on and not patched:assert sum(r["visited"] for r in indexed)>0,box
            if patched:assert any(r["route"]=="indexed-collection" and not r["spatial"] and r["visited"]>0 for r in rows),rows
        return results
    finally:
        write(dest/"oracle.json",results)
        try:
            if window:window.close()
            if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
        finally:
            if agent_spec:retain_agent_diagnostics(agent_spec[0],dest)
            if old is not None:restore_agent(old)
            clean()
def oracle():
    pilot.acquire();dest=OUT/"oracle";rows={}
    for a in "NOS":rows[a]=oracle_arm(a,dest/a)
    diff={a:[k for k in rows["N"] if rows[a][k]!=rows["N"][k]] for a in "OS"}
    result={"rows":rows,"differences":diff,"instrumented":{},"instrumented_differences":{},"preflight_pass":False}
    write(dest/"parity.json",result)
    assert not any(diff.values()),diff
    with tempfile.TemporaryDirectory(prefix="ir078c0b-preflight-") as tmp:
        root=Path(tmp);agent,helper=build_agent(root)
        for a in "NOS":
            observed=oracle_arm(a,dest/("instrumented-"+a),(root/("runtime-"+a),agent,helper))
            result["instrumented"][a]=observed
            result["instrumented_differences"][a]=[k for k in rows[a] if observed.get(k)!=rows[a][k]]
            write(dest/"parity.json",result)
            assert not result["instrumented_differences"][a],result
    result["preflight_pass"]=True;write(dest/"parity.json",result)
    print("IR078C0B_ORACLE",json.dumps(result),flush=True)
def summary(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("census.json")]
    oracles=[json.loads(p.read_text()) for p in Path(root).rglob("parity.json")]
    result={"blocks":[],"oracles":oracles,"diagnostic_only":True}
    for report in sorted(reports,key=lambda x:x["block"]):
        arms={}
        for r in report["rows"]:
            if r["status"]!="complete":arms[r["arm"]]=r;continue
            by={}
            for row in r["rows"]:
                key=(row["selector"],row["spatial"]);t=by.setdefault(key,Counter())
                for k in NUMERIC:
                    if not k.startswith("max_"):t[k]+=row[k]
            arms[r["arm"]]={"status":"complete","ticks":r["ticks"],"queries":sum(x["queries"] for x in r["rows"]),"predicates":sum(x["predicates"] for x in r["rows"]),"shapes":[{"selector":k[0],"spatial":k[1],**v} for k,v in sorted(by.items(),key=lambda x:x[1]["predicates"],reverse=True)]}
        result["blocks"].append({"block":report["block"],"arms":arms})
    write(OUT/"summary.json",result)
    for b in result["blocks"]:
        print("IR078C0B_SUMMARY",json.dumps({"block":b["block"],"arms":{a:{**v,"shapes":v.get("shapes",[])[:10]} for a,v in b["arms"].items()}}),flush=True)
    assert len(reports)==2 and len(oracles)==1 and oracles[0]["preflight_pass"] and not any(oracles[0]["differences"].values()) and not any(oracles[0]["instrumented_differences"].values()) and all(r["status"]=="complete" for rep in reports for r in rep["rows"])
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="oracle":oracle()
    elif sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(int(sys.argv[1]))
