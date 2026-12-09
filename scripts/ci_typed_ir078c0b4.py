#!/usr/bin/env python3
"""Resumed native-delegation campaign after C0B3 readiness qualification."""
import json
import os
from pathlib import Path
import statistics as st
import sys
import tempfile
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
import ci_typed_ir078c0b3 as readiness
import ci_typed_ir065_coverage as coverage
from ci_typed_ir077_publishers import spread
from ir078_bellows_spatial_artifact import OUT as PATCH_OUT,verify
OUT=pilot.ROOT/"build/reports/COMPILER-IR-078C0B4"
PATCH=PATCH_OUT/"delegate"/"bellows-1.1.3-spatial-research.jar"
ORDERS=("ABCCBA","BCAACB","CABBAC")
def write(p,x):pilot.write(p,x)
def select(a):
    if a=="C":os.environ["FC_IR078C0B1_PATCH"]=str(PATCH)
    else:os.environ.pop("FC_IR078C0B1_PATCH",None)
def clear():os.environ.pop("FC_IR078C0B1_PATCH",None)
def semantics(r):
    # Only observable outcomes, not elapsed readiness, UUIDs, or tracing.
    return {"phases":{p:{n:v["observed"] for n,v in d["cases"].items()} for p,d in r["oracle"].items()},
            "extended":{n:d["cases"][n]["observed"] for n,d in r["extended"].items()}}
def oracle():
    dest=OUT/"oracle";r={"plain":{},"instrumented":{},"readiness":{},"differences":{},"passed":False}
    mapping={"A":"A","B":"B1","C":"D1"}
    try:
        for mode in ("plain","instrumented"):
            for a in "ABC":
                result=readiness.main(mapping[a],0,out=dest/mode,instrumented=mode=="instrumented",extended=True)
                compact=readiness.compact(result)
                r["readiness"][mode+"/"+a]=compact;write(dest/"parity.json",r)
                assert compact["oracle_pass"] and (mode=="plain" or compact["trace_verified"]),compact
                r[mode][a]=semantics(result)
                assert len(r[mode][a]["extended"])==7
                write(dest/"parity.json",r)
        for a in "ABC":
            r["differences"][a]=r["plain"][a]!=r["plain"]["A"] or r["instrumented"][a]!=r["plain"][a]
        assert not any(r["differences"].values()),r
        r["passed"]=True
    finally:clear();write(dest/"parity.json",r)
    print("IR078C0B4_ORACLE",json.dumps(r),flush=True)
def count(block):
    dest=OUT/"census"/str(block);dest.mkdir(parents=True,exist_ok=True)
    pack=coverage.source("blastback");r={"block":block,"pack":pack.sha256,"rows":[]}
    with tempfile.TemporaryDirectory(prefix="ir078c0b4-census-") as tmp:
        root=Path(tmp);agent,helper=census.build_agent(root)
        for i,a in enumerate("ABC" if block==0 else "CBA"):
            d=dest/(str(i)+"-"+a);d.mkdir();select(a)
            try:
                x=census.run_arm("N" if a=="A" else "S",d,root/("runtime-"+a),agent,helper)
                rows=x["rows"]
                health=x["health"]
                assert health["unmapped_queries"]==0 and health["parser_errors"]=="0",health
                if a=="C":
                    assert not any(y["spatial"] and y["route"].startswith("indexed-") for y in rows)
                    assert any(not y["spatial"] and y["route"]=="indexed-collection" and y["visited"]>0 for y in rows)
                x.update(arm=a,spatial=sum(y["predicates"] for y in rows if y["spatial"]),nonspatial=sum(y["predicates"] for y in rows if not y["spatial"]),predicates=sum(y["predicates"] for y in rows))
            except Exception as exc:x={"arm":a,"status":"invalid","error":repr(exc)}
            finally:clear()
            r["rows"].append(x);write(dest/"census.json",r)
            print("IR078C0B4_CENSUS",json.dumps({k:v for k,v in x.items() if k!="rows"}),flush=True)
    assert all(x["status"]=="complete" for x in r["rows"])
    values={x["arm"]:x for x in r["rows"]}
    r["spatial_reduction_vs_B"]=1-values["C"]["spatial"]/values["B"]["spatial"]
    r["total_reduction_vs_B"]=1-values["C"]["predicates"]/values["B"]["predicates"]
    write(dest/"census.json",r)
    assert values["C"]["spatial"]<values["B"]["spatial"],"spatial mechanism not reproduced"
def measure(name,metric,block):
    dest=OUT/name/metric/str(block);dest.mkdir(parents=True,exist_ok=True)
    pack=coverage.source(name);r={"pack":name,"metric":metric,"block":block,"sha256":pack.sha256,"rows":[],"status":"started"}
    order=ORDERS[block] if name=="blastback" else ("ABC" if block==0 else "CBA")
    for i,a in enumerate(order):
        select(a);d=dest/(str(i)+"-"+a);d.mkdir();row={"arm":a,"status":"started"}
        try:
            assert not any("-javaagent:" in os.environ.get(k,"") for k in ("JAVA_TOOL_OPTIONS","JDK_JAVA_OPTIONS","_JAVA_OPTIONS"))
            os.environ.update(FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true",FC_IR078C0B4_AGENT_WITNESS=str(d/"agent-absence.json"))
            row.update(pilot.boot(pack,name,"A" if a=="A" else "B",metric,d))
            status=json.loads((d/"stack-status.json").read_text())
            assert ("bellows_spatial_patch" in status)==(a=="C"),status
            if a=="C":assert status["bellows_spatial_patch"]["variant"]=="delegate",status
            if a!="A":assert all("enabled" in status[k].lower() for k in ("nbt-optimizations","selector-optimizations","fix-block-access-forceload")),status
            row["agent_absence"]=json.loads((d/"agent-absence.json").read_text())
            assert row["agent_absence"]["startup_agent_absent"] and row["agent_absence"]["selector_trace_disabled"]
            if name=="veinminer" and a=="C":assert row["event"]["mods"]["bellows113"]["sha256"]==verify(PATCH)["patched_sha256"]
            row["status"]="complete"
        except Exception as exc:row.update(status="invalid",error=repr(exc))
        finally:
            clear()
            for k in ("FC_IR078C0_SELECTOR","FC_IR078C0_NBT","FC_IR078C0B3_FORCELOAD_FIX","FC_IR078C0B4_AGENT_WITNESS"):os.environ.pop(k,None)
        r["rows"].append(row);write(dest/"measurement.json",r)
        print("IR078C0B4_ARM",json.dumps({k:v for k,v in row.items() if k!="event"}),flush=True)
    r["status"]="complete" if all(x["status"]=="complete" for x in r["rows"]) else "invalid"
    if name=="spawn-animations" and r["status"]=="complete":
        keys=("id","present","present_ticks","duplicates","active","active_ticks","passed")
        stable=lambda row:[{k:a[k] for k in keys} for a in row["event"]["actors"]]
        assert all(stable(row)==stable(r["rows"][0]) for row in r["rows"])
        for row in r["rows"]:row["activation_median"]=st.median(a["first"] for a in row["event"]["actors"])
        control=next(row["activation_median"] for row in r["rows"] if row["arm"]=="A")
        assert all(abs(row["activation_median"]-control)<=1 for row in r["rows"])
    write(dest/"measurement.json",r);assert r["status"]=="complete"
def summary(root):
    root=Path(root);counts=[json.loads(p.read_text()) for p in root.rglob("census.json")]
    oracles=[json.loads(p.read_text()) for p in root.rglob("parity.json")]
    reports=[json.loads(p.read_text()) for p in root.rglob("measurement.json")]
    result={"census":[{"block":r["block"],"rows":[{k:v for k,v in x.items() if k!="rows"} for x in r["rows"]]} for r in counts],"oracle":oracles,"measurements":{},"no_promotion":True}
    for name in pilot.PACKS:
        for metric,key in (("cpu","cpu_ns_per_work"),("allocation","server_bytes_per_work")):
            blocks=[]
            for r in sorted((x for x in reports if x["pack"]==name and x["metric"]==metric),key=lambda x:x["block"]):
                if r["status"]!="complete":continue
                groups={a:[x[key] for x in r["rows"] if x["arm"]==a] for a in "ABC"};v={a:st.mean(xs) for a,xs in groups.items()}
                blocks.append({"block":r["block"],"values":v,"quality":all(x["quality_pass"] for x in r["rows"]),"spread":max(spread(xs) for xs in groups.values()) if name=="blastback" else None,"C_vs_B":1-v["C"]/v["B"],"C_vs_A":1-v["C"]/v["A"]})
            qualified=name=="blastback" and len(blocks)==3 and all(x["quality"] and x["spread"]<=.05 for x in blocks)
            threshold=max(.05,2*max((x["spread"] or 0 for x in blocks),default=0))
            result["measurements"][name+"/"+metric]={"blocks":blocks,"qualified":qualified,"threshold":threshold,"accepted_C_vs_B":qualified and all(x["C_vs_B"]>=threshold for x in blocks),"accepted_C_vs_A":qualified and all(x["C_vs_A"]>=threshold for x in blocks)}
    write(OUT/"summary.json",result);print("IR078C0B4_SUMMARY",json.dumps(result),flush=True)
    assert len(counts)==2 and len(oracles)==1 and oracles[0]["passed"] and len(reports)==14 and all(r["status"]=="complete" for r in reports) and all(x["status"]=="complete" for r in counts for x in r["rows"])
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:
        pilot.acquire();assert verify(PATCH)["variant"]=="delegate"
        if sys.argv[1]=="oracle":oracle()
        elif sys.argv[1]=="census":count(int(sys.argv[2]))
        else:measure(sys.argv[1],sys.argv[2],int(sys.argv[3]))
