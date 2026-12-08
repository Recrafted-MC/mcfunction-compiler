#!/usr/bin/env python3
"""Conservative IR077 descriptive paired-block disposition; no pseudo-replication."""
import json
from pathlib import Path
import statistics as stats
import sys

ARMS=("native","ir075","ir076")
PACKS=("blastback","veinminer","spawn-animations")
METRICS=("cpu","allocation")
LIMIT=.05

def compare(campaigns, key, baseline, treatment):
    blocks=[]
    for c in sorted(campaigns,key=lambda c:c["order_id"]):
        if c["status"]!="complete" or len(c["rows"])!=6 or not all(r.get("quality_pass") for r in c["rows"]):
            continue
        rows=c["rows"]
        vals={a:[r[key] for r in rows if r["arm"]==a] for a in (baseline,treatment)}
        if any(len(v)!=2 or min(v)<=0 for v in vals.values()):continue
        a,b=vals[baseline],vals[treatment]
        blocks.append({"order_id":c["order_id"],"baseline_values":a,"treatment_values":b,
            "aa":max(abs(a[0]-a[1])/stats.mean(a),abs(b[0]-b[1])/stats.mean(b)),
            "reduction":1-stats.mean(b)/stats.mean(a)})
    aa=max((b["aa"] for b in blocks),default=None)
    threshold=max(LIMIT,2*aa) if aa is not None else None
    qualified=(len(blocks)==3 and {b["order_id"] for b in blocks}=={0,1,2} and aa<=LIMIT)
    reductions=[b["reduction"] for b in blocks]
    decision=("unqualified" if not qualified else
        "accepted_scoped_reduction" if min(reductions)>=threshold else
        "detected_scoped_regression" if max(reductions)<=-threshold else "inconclusive")
    return {"decision":decision,"key":key,"baseline":baseline,"treatment":treatment,
        "qualified":qualified,"blocks":blocks,"max_aa":aa,"threshold":threshold,
        "median_reduction":stats.median(reductions) if reductions else None,
        "inference":"descriptive runner-block gate; no confidence interval or universal promotion"}

def main(root):
    campaigns=[json.loads(p.read_text()) for p in sorted(root.rglob("campaign.json"))]
    summary={}
    for pack in PACKS:
        for metric in METRICS:
            group=[c for c in campaigns if c["pack"]==pack and c["metric"]==metric]
            ids=[c["order_id"] for c in group]
            if sorted(ids)!=[0,1,2]:
                summary[pack+"/"+metric]={"status":"missing_or_duplicate_campaigns","order_ids":ids};continue
            primary="cpu_ns_per_work" if metric=="cpu" else "server_bytes_per_work"
            if pack!="veinminer": primary="cpu_ns_per_tick" if metric=="cpu" else "server_bytes_per_tick"
            summary[pack+"/"+metric]={"status":"analyzed","comparisons":[compare(group,primary,a,b)
                for a,b in (("native","ir075"),("native","ir076"),("ir075","ir076"))]}
    result={"campaign_count":len(campaigns),"summary":summary,"default_promotion":False}
    dest=Path("build/reports/COMPILER-IR-077-SUMMARY");dest.mkdir(parents=True,exist_ok=True)
    (dest/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    assert len(campaigns)==18 and all(v["status"]=="analyzed" for v in summary.values())
    assert all(c["status"]=="complete" for c in campaigns), "invalid campaign retained"

if __name__=="__main__":main(Path(sys.argv[1]))
