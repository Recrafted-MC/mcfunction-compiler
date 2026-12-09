#!/usr/bin/env python3
"""Rerun only the invalid C0B4 Vein Miner cells; no promotion."""
import json
import os
from pathlib import Path
import sys
import ci_typed_ir078c0b4 as prior
from ir078_bellows_spatial_artifact import verify
OUT=prior.pilot.ROOT/"build/reports/COMPILER-IR-078C0B4A"
def summary(root):
    reports=[json.loads(p.read_text()) for p in Path(root).rglob("measurement.json")]
    expected={(m,b) for m in ("cpu","allocation") for b in (0,1)}
    complete=len(reports)==4 and {(r["metric"],r["block"]) for r in reports}==expected and all(r["status"]=="complete" for r in reports)
    result={"complete":complete,"descriptive_only":True,"blocks":[]}
    for r in sorted(reports,key=lambda r:(r["metric"],r["block"])):
        row={"metric":r["metric"],"block":r["block"],"status":r["status"],"arms":[]}
        key="cpu_ns_per_work" if r["metric"]=="cpu" else "server_bytes_per_work"
        for x in r["rows"]:
            row["arms"].append({k:v for k,v in x.items() if k in ("arm","status","quality_pass","error","cpu_ns_per_work","server_bytes_per_work","jvm_bytes_per_work","wall_ns_per_work","agent_absence")})
        if r["status"]=="complete":
            v={x["arm"]:x[key] for x in r["rows"]}
            assert set(v)==set("ABC") and min(v.values())>0
            row.update(values=v,C_vs_B=1-v["C"]/v["B"],C_vs_A=1-v["C"]/v["A"],quality=all(x["quality_pass"] for x in r["rows"]))
        result["blocks"].append(row)
    prior.write(OUT/"summary.json",result);print("IR078C0B4A_SUMMARY",json.dumps(result),flush=True)
    assert complete,"incomplete targeted rerun"
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:
        prior.OUT=OUT;prior.pilot.acquire()
        assert verify(prior.PATCH)["variant"]=="delegate"
        prior.measure("veinminer",sys.argv[1],int(sys.argv[2]))
