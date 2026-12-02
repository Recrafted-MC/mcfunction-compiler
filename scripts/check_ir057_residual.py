#!/usr/bin/env python3
"""IR057: independently reprocess accepted IR049 raw CPU samples; no server."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile
from analyze_veinminer_jfr_cpu import interpret_events, _frames
from ci_typed_ir049_attribution import nearest

SHA="d2faa55deee505f79a6007aa3037bb3ea1fa13771df65c71c4662f82fa2b0887"
ROOT="COMPILER-IR-049-ATTRIBUTION/"
SCHEDULE=("native","validated","validated","native")
SELECTOR="net.minecraft.commands.arguments.selector."
ORCHESTRATION=("queue-or-function","brigadier","function-command","execute-command","compiler")
QUEUE=("net.minecraft.commands.execution.","net.minecraft.server.ServerFunctionManager","net.minecraft.commands.functions.")
# This classification is conservative descriptive accounting, not a removable
# cost estimate. State effects may be nested inside any command callback.
def classify(frames):
    cat=nearest(frames)
    if any(c.startswith(SELECTOR) for c,_ in frames):
        return "selector-descendant"
    if cat in ORCHESTRATION:
        return "nonselector-orchestration-nearest"
    if cat in ("world-entity-state","score-state","nbt-and-codec","data-command","score-command"):
        return "nonselector-state-nearest"
    return "nonselector-other"

def analyze(events, tid):
    quality=interpret_events(events,tid)
    counts=Counter();cross=Counter();leaves=Counter();stacks=Counter();commands=Counter()
    truncated=0
    for event in events:
        if event.get("type")!="jdk.CPUTimeSample":continue
        v=event.get("values") or {};t=v.get("eventThread") or {}
        if t.get("javaName")!="Server thread" or int(t.get("osThreadId") or -1)!=tid:continue
        frames=_frames(v)
        if v.get("failed") is True or not frames:continue
        truncated+=int((v.get("stackTrace") or {}).get("truncated") is True)
        group=classify(frames);cat=nearest(frames)
        counts[group]+=1;cross[(group,cat)]+=1
        if group=="selector-descendant":continue
        leaf=".".join(frames[0])
        leaves[(group,leaf)]+=1
        # Keep complete nonselector stack prefixes, not just top 30 global
        # stacks. Retain nearest named command as a separate observation.
        stacks[(group,tuple(".".join(f) for f in frames[:20]))]+=1
        cmd=next((".".join(f) for f in frames if f[0].startswith("net.minecraft.server.commands.")),"none")
        commands[(group,cmd)]+=1
    n=quality["valid_server_cpu_samples"]
    assert sum(counts.values())==n and truncated==0
    return {"quality":quality,"groups":dict(counts),
            "cross_tab":[{"group":g,"nearest":c,"samples":v} for (g,c),v in cross.most_common()],
            "nonselector_leaves":[{"group":g,"method":m,"samples":v} for (g,m),v in leaves.most_common()],
            "nonselector_stacks":[{"group":g,"frames":s,"samples":v} for (g,s),v in stacks.most_common()],
            "nonselector_command_frames":[{"group":g,"method":m,"samples":v} for (g,m),v in commands.most_common()]}

def run(archive):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==SHA
    results=[]
    with zipfile.ZipFile(archive) as z,tempfile.TemporaryDirectory(prefix="ir057-") as tmp:
        assert z.testzip() is None
        prior=json.loads(z.read(ROOT+"results.json"))
        assert prior["status"]=="observed" and tuple(prior["schedule"])==SCHEDULE
        for i,b in enumerate(prior["boots"]):
            assert b["status"]=="accepted" and b["arm"]==SCHEDULE[i]
            label=f"boot-{i}-{b['arm']}"
            path=Path(tmp)/(label+".jfr")
            path.write_bytes(z.read(ROOT+path.name))
            assert hashlib.sha256(path.read_bytes()).hexdigest()==b["profile_sha256"]
            raw=subprocess.run(["jfr","print","--json","--stack-depth","128","--events",
                "jdk.CPUTimeSample,jdk.CPUTimeSamplesLost",str(path)],
                text=True,capture_output=True,timeout=120,check=True)
            r=analyze(json.loads(raw.stdout)["recording"]["events"],int(b["thread"][1]))
            assert r["quality"]==b["attribution"]["quality"],label
            # Independent reproduction of original categories and inclusive selector.
            rec=Counter()
            for row in r["cross_tab"]:rec[row["nearest"]]+=row["samples"]
            assert rec=={k:v["samples"] for k,v in b["attribution"]["nearest_frame_categories"].items()}
            assert r["groups"].get("selector-descendant",0)==b["attribution"]["overlapping_ancestor_presence"]["selector"]["samples"]
            r.update(arm=b["arm"],label=label,profile_sha256=b["profile_sha256"])
            results.append(r)
            print("IR057_BOOT "+json.dumps({"label":label,"groups":r["groups"],"valid":r["quality"]["valid_server_cpu_samples"]}),flush=True)
    pooled={}
    for arm in ("native","validated"):
        boots=[r for r in results if r["arm"]==arm];groups=Counter();stacks=Counter()
        for r in boots:
            groups.update(r["groups"])
            for row in r["nonselector_stacks"]:
                if row["group"]=="nonselector-orchestration-nearest":
                    stacks[tuple(row["frames"])]+=row["samples"]
        n=sum(groups.values())
        pooled[arm]={"samples":n,"groups":{k:{"samples":v,"fraction":v/n} for k,v in groups.items()},
                     "top_orchestration_prefixes":[{"frames":s,"samples":v,"fraction_of_all":v/n} for s,v in stacks.most_common(30)]}
    return {"status":"observed","archive_sha256":SHA,"boots":results,"pooled":pooled,
            "diagnostic_only":True,"production_promotion":False,
            "interpretation":"Disjoint full-stack selector presence first, then nearest category; not exclusive method time, removable cost, or causal speedup. Nonselector does not imply compiler-owned."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    result=run(a.archive)
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print("IR057_SUMMARY "+json.dumps({k:{"samples":v["samples"],"groups":v["groups"]} for k,v in result["pooled"].items()}),flush=True)
