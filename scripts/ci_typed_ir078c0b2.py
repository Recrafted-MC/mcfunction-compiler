#!/usr/bin/env python3
"""Small same-world spatial correctness diagnostic, not a benchmark."""
import base64
import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir061_compositional as fixture
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop
from ci_typed_ir077_measurement import flags
from ir078_bellows_spatial_artifact import OUT as PATCH_OUT,verify
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B2"
CASES={
 "box_tag":("armor_stand","tag=fc078c0b2_box,dx=2,dy=3,dz=2",1,1,1),
 "box_untagged":("armor_stand","scores={fc_ir=1..4},dx=2,dy=3,dz=2",1,1,1),
 "shift_tag":("armor_stand","tag=fc078c0b2_box,x=3,y=65,z=0,dx=2,dy=3,dz=2",1,2,2),
 "shift_untagged":("armor_stand","scores={fc_ir=1..4},x=3,y=65,z=0,dx=2,dy=3,dz=2",1,2,2),
 "all_box_tag":("armor_stand","tag=fc078c0b2_box,dx=8,dy=3,dz=2",3,7,124),
 "all_box_untagged":("armor_stand","scores={fc_ir=1..4},dx=8,dy=3,dz=2",3,7,124),
 "empty_box":("armor_stand","tag=fc078c0b2_box,x=10,y=65,z=0,dx=2,dy=3,dz=2",0,0,0),
 "score_box":("armor_stand","tag=fc078c0b2_box,dx=5,dy=3,dz=2,scores={fc_ir=2..4}",1,2,2),
 "distance_tag":("marker","tag=fc061_marker,distance=..3",1,1,1),
 "distance_untagged":("marker","scores={fc_ir=1..4},distance=..3",1,1,1),
 "global_tag":("armor_stand","tag=fc078c0b2_box",3,7,124),
 "global_marker":("marker","tag=fc061_marker",3,7,124),
 "nearest_tag":("armor_stand","tag=fc078c0b2_box,limit=1",1,1,1),
}
def write(p,x):pilot.write(p,x)
def trace_rows(path):
    with path.open() as inp:
        rows=list(csv.DictReader(inp,delimiter="\t"))
    for r in rows:
        for k in list(r):
            if k.endswith("_b64"):r["returned_entities" if k=="returned_b64" else k[:-4]]=base64.b64decode(r.pop(k)).decode()
        for k in ("native_spatial","handler_spatial","predicates","matched","returned"):r[k]=int(r[k])
    return rows
def main(arm):
    assert arm in "ABCD"
    dest=OUT/arm;dest.mkdir(parents=True,exist_ok=True)
    stack="lithium" if arm=="A" else "lb113"
    pilot.acquire()
    os.environ.update(FC_IR078C0_STACK=stack,FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="false",FC_IR078C0B2_TRACE="true")
    if arm in "CD":
        patch=(PATCH_OUT/"delegate" if arm=="D" else PATCH_OUT)/"bellows-1.1.3-spatial-research.jar"
        manifest=verify(patch);assert manifest["variant"]==("manual" if arm=="C" else "delegate")
        os.environ["FC_IR078C0B1_PATCH"]=str(patch)
    base=fixture.base;base.OUT=dest
    base.FUNCTIONS={"ir078c0b2_collect":["scoreboard players add #count fc_ir 1","scoreboard players operation #mask fc_ir += @s fc_ir","scoreboard players operation #order fc_ir *= #ten fc_ir","scoreboard players operation #order fc_ir += @s fc_ir"]}
    base.options=lambda _:flags("native","fc_ir")
    result={"arm":arm,"phases":{},"status":"started","diagnostic_only":True}
    p=c=l=window=None;old=None
    with tempfile.TemporaryDirectory(prefix="ir078c0b2-") as tmp:
        root=Path(tmp);agent,helper=census.build_agent(root);runtime=root/"runtime"
        try:
            old=census.activate_agent(runtime,agent,helper);window=census.Window(runtime,dest)
            p,c,l=base.start("native")
            result["stack"]=pilot.verify_stack(c,stack,dest)
            fixture.establish(c)
            c.command("scoreboard players set #ten fc_ir 10")
            for i,x in enumerate((1,4,7),1):
                c.command(f"scoreboard players set @e[tag=fc061_{i},limit=1] fc_ir {2**(i-1)}")
                c.command(f'summon minecraft:armor_stand {x} 66 1 {{NoGravity:1b,Tags:["fc078c0b2_box","fc078c0b2_box_{i}"]}}')
                sel=f"@e[type=minecraft:armor_stand,tag=fc078c0b2_box_{i},limit=1]"
                deadline=time.monotonic()+15
                while True:
                    c.command("scoreboard players set #ready fc_ir 0")
                    c.command(f"execute as {sel} run scoreboard players set #ready fc_ir 1")
                    if fixture.score(c,"#ready")==1:break
                    if time.monotonic()>deadline:raise AssertionError("armor stand unavailable")
                    time.sleep(.1)
                c.command(f"scoreboard players set {sel} fc_ir {2**(i-1)}")
            window.start(find_server_thread(p.pid)[0])
            # Same entities, same server, same spatial coordinates. Repeat on
            # both sides of the off phase to distinguish route vs readiness.
            for phase,on in (("on1",True),("off",False),("on2",True)):
                phase_result={"selector_enabled":on if arm!="A" else None,"cases":{},"positions":{}}
                result["phases"][phase]=phase_result
                if arm!="A":
                    c.command("bellows selector-optimizations "+str(on).lower())
                    reply=c.command("bellows selector-optimizations")
                    assert ("enabled" if on else "disabled") in reply.lower(),reply
                    phase_result["readback"]=reply
                for i in range(1,4):
                    for tag in (f"fc061_{i}",f"fc078c0b2_box_{i}"):
                        phase_result["positions"][tag]=c.command(f"data get entity @e[tag={tag},limit=1] Pos")
                for name,(kind,tail,count,mask,order) in CASES.items():
                    for k in ("#count","#mask","#order"):c.command(f"scoreboard players set {k} fc_ir 0")
                    pos="0 64 1" if kind=="marker" else "0 65 0"
                    # Negative unique tag identifies phase and case in raw trace,
                    # never supplies a positive index for the untagged cases.
                    selector=f"@e[type=minecraft:{kind},{tail},tag=!fc078c0b2_{phase}_{name},sort=nearest]"
                    cmd=f"execute positioned {pos} as {selector} run function fc_ir:ir078c0b2_collect"
                    raw=c.command(cmd)
                    observed={k:fixture.score(c,"#"+k) for k in ("count","mask","order")}
                    expected=dict(count=count,mask=mask,order=order)
                    phase_result["cases"][name]={"selector":selector,"observed":observed,"expected":expected,"matches":observed==expected,"reply":raw}
                write(dest/"diagnostic.json",result)
            capture=window.finish();write(dest/"counters.json",capture)
            assert (dest/"trace-dropped.txt").read_text()=="0"
            traces=trace_rows(dest/"query-trace.tsv")
            assert traces
            for phase,pdata in result["phases"].items():
                for name,data in pdata["cases"].items():
                    rows=[t for t in traces if t["selector"]==data["selector"]]
                    assert rows,(phase,name,data["selector"])
                    assert all("reflection-error:" not in t["candidates"]+t["returned_entities"] for t in rows),rows
                    data["trace"]=rows
                    # Exactly one level for these selectors; count the route
                    # at the actual call site, not the mixin handler entry.
                    if name not in ("global_tag","global_marker","nearest_tag"):
                        assert any(t["box"]!="null" for t in rows),(phase,name,rows)
            result["status"]="complete"
        finally:
            try:
                if window:window.close()
                if p is not None:stop(p,c,l);pilot.verify_loaded(dest,stack)
            finally:
                census.retain_agent_diagnostics(runtime,dest)
                if old is not None:census.restore_agent(old)
                census.clean()
                for k in ("FC_IR078C0B1_PATCH","FC_IR078C0B2_TRACE"):os.environ.pop(k,None)
                write(dest/"diagnostic.json",result)
    print("IR078C0B2_RESULT",json.dumps({"arm":arm,"status":result["status"],"phases":{p:{n:{"observed":v["observed"],"matches":v["matches"],"trace":[{k:t[k] for k in ("box","route","native_spatial","handler_spatial","predicates","matched")} for t in v["trace"]]} for n,v in d["cases"].items()} for p,d in result["phases"].items()}}),flush=True)
def summary(root):
    rows={r["arm"]:r for p in Path(root).rglob("diagnostic.json") if (r:=json.loads(p.read_text())).get("status")=="complete"}
    report={"arms":sorted(rows),"candidate_pass":False,"diagnostic_only":True,"mismatches":{},"route_witnesses":{}}
    for arm,r in rows.items():
        report["mismatches"][arm]={p:[n for n,v in d["cases"].items() if not v["matches"]] for p,d in r["phases"].items()}
        report["route_witnesses"][arm]={p:{n:{"native":sum(t["native_spatial"] for t in v["trace"]),"handler":sum(t["handler_spatial"] for t in v["trace"]),"predicates":sum(t["predicates"] for t in v["trace"]),"indexed":any(t["route"]=="indexed-collection" for t in v["trace"])} for n,v in d["cases"].items()} for p,d in r["phases"].items()}
    if set(rows)==set("ABCD"):
        w=report["route_witnesses"]["D"]
        spatial=[n for n in CASES if n not in ("global_tag","global_marker","nearest_tag")]
        report["candidate_pass"]=not any(report["mismatches"]["A"].values()) and not any(report["mismatches"]["D"].values()) and all(w[p][n]["native"]>0 and w[p][n]["handler"]==0 and not w[p][n]["indexed"] for p in ("on1","off","on2") for n in spatial) and all(w[p]["global_tag"]["indexed"] for p in ("on1","on2"))
    write(OUT/"summary.json",report);print("IR078C0B2_SUMMARY",json.dumps(report),flush=True)
    assert set(rows)==set("ABCD"),"incomplete diagnostic"
    # A failed candidate is a scientific result; report it explicitly, without
    # claiming performance readiness or launching the full campaign.
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:main(sys.argv[1])
