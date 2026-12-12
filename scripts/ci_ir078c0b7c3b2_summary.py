#!/usr/bin/env python3
import json,sys
from pathlib import Path
raw=Path(sys.argv[1])
reports=list(raw.rglob("report.json"))
found={}
for p in reports:
    try:r=json.loads(p.read_text())
    except Exception:continue
    if "active_verification" not in r:continue
    found[p.parent.name]=r
if set(found)!={"lithium","lb113"}: raise SystemExit(f"expected both stack reports, found {sorted(found)}")
for stack,r in found.items():
    if r.get("status")!="complete": raise SystemExit(f"{stack}: campaign incomplete")
    h=r["active_verification"]["health"]
    if h.get("errors",0) or h.get("active_rejections",0)!=h.get("oracle_absent",0):
        raise SystemExit(f"{stack}: active qualification failed")
out=Path("build/reports/COMPILER-IR-078C0B7C3B2")
out.mkdir(parents=True,exist_ok=True)
result={"status":"complete","stacks":{k:v["active_verification"] for k,v in found.items()},
        "active_rejection_authorized":False,"performance_claim":False}
(out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
print("C3B2_SUMMARY",json.dumps({"status":"complete","stacks":sorted(found),"active_rejection_authorized":False}))
