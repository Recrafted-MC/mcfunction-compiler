#!/usr/bin/env python3
"""Spawn Animations selector census, same fixed 240-tick scenario as C0B4."""
import json
import os
from pathlib import Path
import re
import statistics as st
import sys
import tempfile
import time
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b4 as prior
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn
from ci_typed_ir077_measurement import flags
from ci_server_event_cpu import find_server_thread
from ir078_bellows_spatial_artifact import verify
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B5"
ORDERS=("ABC","CBA")
TOTAL_KEYS=("queries","predicates","matched","returned","collections","offered","visited","early_stop_queries","native_lookup_calls")
def write(p,x):pilot.write(p,x)
class Recording:
    """Adapt the existing fixed-window measurement hook; no CPU or JMX timing."""
    def __init__(self,root,dest):
        self.window=census.Window(root,dest)
    def flags(self,ns):return flags("native",ns)
    def start(self,pid,c):
        # Match C0B4's idle warmup before opening the diagnostic window.
        time.sleep(8)
        self.window.start(find_server_thread(pid)[0])
    def finish(self):return self.window.finish()
    def close(self):self.window.close()

def classify(selector):
    # Unique observer-only fixture actor tags. Do not infer a publisher owner
    # just from absence of the fixture tag; dynamic selectors can be ambiguous.
    return "observer_fixture" if re.search(r"(?:^|[,\[])tag=fc066_a\d{2}(?:[,\]]|$)",selector) else "other"

def totals(rows):return {k:sum(r[k] for r in rows) for k in TOTAL_KEYS}
def group(rows):
    out={}
    for r in rows:
        for label in ("all", "spatial" if r["spatial"] else "nonspatial",classify(r["selector"]),classify(r["selector"])+("/spatial" if r["spatial"] else "/nonspatial")):
            a=out.setdefault(label,{k:0 for k in TOTAL_KEYS})
            for k in TOTAL_KEYS:a[k]+=r[k]
    return out
def run_arm(pack,a,dest,root,agent,helper):
    stack="lithium" if a=="A" else "lb113"
    prior.select(a);os.environ.update(FC_IR078C0_STACK=stack,FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    spawn.OUT=dest;old=census.activate_agent(root,agent,helper);rec=Recording(root,dest)
    try:
        event=spawn.run(pack,"native",measurement=rec)
        write(dest/"event.json",event)
        pilot.verify_loaded(dest,stack)
        status=json.loads((dest/"stack-status.json").read_text())
        assert ("bellows_spatial_patch" in status)==(a=="C"),status
        if a=="C":assert status["bellows_spatial_patch"]["variant"]=="delegate"
        if a!="A":assert all("enabled" in status[k].lower() for k in ("nbt-optimizations","selector-optimizations","fix-block-access-forceload")),status
        assert event["passed"] and event["connected_players"]==4 and event["ticks"]==240 and len(event["actors"])==24,event
        for actor in event["actors"]:
            assert actor["active_ticks"]==60 and actor["last"]-actor["first"]+1==60 and actor["completion"]==actor["last"]+1 and 3<=actor["first"]<=6,actor
        capture=event["measurement"];rows=capture["rows"];health=capture["health"]
        assert health["active"]==health["parser_errors"]==health["scope_errors"]=="0" and health["unmapped_queries"]==0,health
        indexed=[r for r in rows if r["route"]=="indexed-collection"]
        assert bool(indexed)==(a!="A")
        if a!="A":assert sum(r["visited"] for r in indexed)>0
        if a=="C":
            assert not any(r["spatial"] and r["route"].startswith("indexed-") for r in rows)
            assert any(not r["spatial"] and r["visited"]>0 for r in indexed)
        assert any(classify(r["selector"])=="observer_fixture" for r in rows)
        return {"arm":a,"status":"complete","ticks":event["ticks"],"actors":event["actors"],"health":health,"groups":group(rows),"rows":rows}
    finally:
        try:rec.close()
        finally:
            census.retain_agent_diagnostics(root,dest);census.restore_agent(old);prior.clear();census.clean()
            os.environ.pop("FC_IR078C0B3_FORCELOAD_FIX",None)
def count(block):
    dest=OUT/str(block);dest.mkdir(parents=True,exist_ok=True)
    pack=coverage.source("spawn-animations")
    inventory=[{"owner":owner,"index":i,"source":line,"macro":line.startswith("$")} for owner,lines in pack.functions.items() for i,line in enumerate(lines) if "@e[" in line]
    write(dest/"publisher-selector-source.json",inventory)
    r={"block":block,"sha256":pack.sha256,"rows":[],"diagnostic_only":True,"status":"started"}
    try:
        with tempfile.TemporaryDirectory(prefix="ir078c0b5-") as tmp:
            root=Path(tmp);agent,helper=census.build_agent(root)
            for i,a in enumerate(ORDERS[block]):
                d=dest/(str(i)+"-"+a);d.mkdir()
                try:x=run_arm(pack,a,d,root/("runtime-"+a),agent,helper)
                except Exception as exc:x={"arm":a,"status":"invalid","error":repr(exc)}
                r["rows"].append(x);write(dest/"spawn-census.json",r)
                print("IR078C0B5_ARM",json.dumps({k:v for k,v in x.items() if k not in ("rows","actors")}),flush=True)
        assert all(x["status"]=="complete" for x in r["rows"])
        keys=("id","present","present_ticks","duplicates","active","active_ticks","passed")
        stable=lambda x:[{k:a[k] for k in keys} for a in x["actors"]]
        assert all(stable(x)==stable(r["rows"][0]) for x in r["rows"])
        medians={x["arm"]:st.median(a["first"] for a in x["actors"]) for x in r["rows"]}
        assert all(abs(v-medians["A"])<=1 for v in medians.values()),medians
        r["activation_medians"]=medians;r["status"]="complete"
    finally:write(dest/"spawn-census.json",r)
def shape_delta(rows):
    by={a:{} for a in "ABC"}
    for x in rows:
        for r in x["rows"]:
            key=(r["selector"],r["spatial"])
            v=by[x["arm"]].setdefault(key,{"queries":0,"predicates":0,"visited":0,"routes":set()})
            for k in ("queries","predicates","visited"):v[k]+=r[k]
            v["routes"].add(r["route"])
    output=[]
    for selector,spatial in sorted(set().union(*(set(x) for x in by.values()))):
        if not spatial:continue
        row={"selector":selector,"attribution":classify(selector),"arms":{}}
        for a in "ABC":
            x=by[a].get((selector,spatial),{"queries":0,"predicates":0,"visited":0,"routes":set()})
            row["arms"][a]={**x,"routes":sorted(x["routes"]),"predicates_per_query":x["predicates"]/x["queries"] if x["queries"] else None}
        row["C_minus_B"]=row["arms"]["C"]["predicates"]-row["arms"]["B"]["predicates"]
        output.append(row)
    return sorted(output,key=lambda r:abs(r["C_minus_B"]),reverse=True)
def summary(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("spawn-census.json")]
    complete=len(reports)==2 and {r["block"] for r in reports}=={0,1} and all(r["status"]=="complete" for r in reports)
    result={"complete":complete,"diagnostic_only":True,"blocks":[]}
    for r in sorted(reports,key=lambda r:r["block"]):
        x={"block":r["block"],"status":r["status"],"arms":[{k:v for k,v in a.items() if k not in ("rows","actors")} for a in r["rows"]]}
        if r["status"]=="complete":x["spatial_shapes"]=shape_delta(r["rows"])
        result["blocks"].append(x)
    write(OUT/"summary.json",result)
    print("IR078C0B5_SUMMARY",json.dumps({"complete":complete,"blocks":[{**b,"spatial_shapes":b.get("spatial_shapes",[])[:12]} for b in result["blocks"]]}),flush=True)
    assert complete
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:
        pilot.acquire();assert verify(prior.PATCH)["variant"]=="delegate"
        count(int(sys.argv[1]))
