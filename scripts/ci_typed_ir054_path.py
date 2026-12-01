#!/usr/bin/env python3
"""IR054B: actual branch and receiver coverage, NOT an effect certificate."""
from __future__ import annotations
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import ci_typed_ir052_forwarding as witness
import ci_typed_ir049_attribution as profile
import ci_typed_ir054_effective as capture
import ci_typed_ir042_publisher as pub

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-054-PATH"
BASE_OPTIONS=witness.options
FIELDS=("guard","selection","instantiate","miss","returns","providers","accessors",
        "matchedCallee","provider","accessor","profiler","permission","callback","callee",
        "arguments","tags","guardCallbacks","selectionCallbacks")
IDENTITIES=("provider","accessor","profiler","permission","callback","callee","guardCallbacks","selectionCallbacks")
EXTRA=(
    "net/minecraft/commands/execution/Frame",
    "net/minecraft/commands/execution/ExecutionControl",
    "net/minecraft/commands/CommandResultCallback",
    "net/minecraft/commands/execution/tasks/BuildContexts$TopLevel",
    "net/minecraft/server/permissions/PermissionSet",
    "net/minecraft/world/entity/Entity",
    "net/minecraft/nbt/CompoundTag",
    "net/minecraft/nbt/IntTag",
    "dev/functioncompiler/ProbeConfiguration",
    "dev/functioncompiler/TypedCompilerConfiguration",
    "dev/functioncompiler/TypedScoreIRDirectScheduler",
    "dev/functioncompiler/DirectSchedulerPrototype",
    "net/minecraft/server/commands/ArgProvider",
    "net/minecraft/server/commands/data/StorageDataAccessor",
    "net/minecraft/world/level/storage/CommandStorage",
)

def parse(log,original):
    pairs={(p["guard"],p["selection"]):p for p in original["witnesses"]}
    queries={q["ordinal"]:q for q in original["queries"]}
    rows=[]
    seen=set()
    for line in log.splitlines():
        if "IR054_PATH " not in line:continue
        tokens=line.split("IR054_PATH ",1)[1].split()
        kv=dict(t.split("=",1) for t in tokens)
        assert len(tokens)==len(FIELDS) and set(kv)==set(FIELDS),kv
        for k in FIELDS[:7]:kv[k]=int(kv[k])
        assert kv["matchedCallee"] in ("true","false")
        kv["matchedCallee"]=kv["matchedCallee"]=="true"
        key=(kv["guard"],kv["selection"])
        assert key in pairs and key not in seen,key
        seen.add(key)
        assert all(kv[k]>=0 for k in FIELDS[2:7])
        assert kv["miss"]<=kv["instantiate"] and kv["returns"]<=kv["instantiate"]
        q=queries[kv["selection"]]
        kv["exposed_predicates"]=q["predicates"]
        # A structural screen only. Class names, object IDs, and a native cache
        # hit do not establish that effective code is pure.
        kv["cache_hit_observed"]=kv["instantiate"]==kv["returns"]==1 and kv["miss"]==0 and kv["matchedCallee"]
        kv["storage_path_observed"]=kv["providers"]==kv["accessors"]==1 and "StorageDataAccessor#" in kv["accessor"]
        kv["structural_candidate"]=kv["cache_hit_observed"] and kv["storage_path_observed"] and all(
            kv[k] not in ("-","missing","null") for k in ("profiler","permission","callback","guardCallbacks","selectionCallbacks"))
        rows.append(kv)
    assert seen==set(pairs),f"missing path witnesses: {len(pairs)-len(seen)}"
    summary={"pairs":len(rows),"cache_hit_pairs":sum(r["cache_hit_observed"] for r in rows),
             "miss_entries":sum(r["miss"] for r in rows),
             "structural_candidates":sum(r["structural_candidate"] for r in rows),
             "exposed_predicates":sum(r["exposed_predicates"] for r in rows),
             "structural_candidate_predicates":sum(r["exposed_predicates"] for r in rows if r["structural_candidate"]),
             "receiver_classes":{k:dict(Counter(re.sub(r"#\d+","",r[k]) for r in rows)) for k in IDENTITIES},
             "unique_identity_strings":{k:len({r[k] for r in rows}) for k in IDENTITIES},
             "argument_types":dict(Counter(r["arguments"] for r in rows)),
             "stringified_tag_types":dict(Counter(r["tags"] for r in rows)),
             "certified_pairs":0,"effect_authority":False}
    return rows,summary

def dependencies(root,folder,rows):
    pid,defs=capture.select_server(root)
    wanted=set(capture.REQUIRED)|set(EXTRA)
    # Hidden generated lambda names cannot be resolved from ordinary captured
    # definitions. Preserve those gaps rather than substituting owner bytes.
    for r in rows:
        for k in IDENTITIES:
            for item in r[k].split(","):
                item=re.sub(r"^(modifier|command):","",item)
                name=re.sub(r"#\d+$","",item)
                if name not in ("-","null","missing"):
                    wanted.add(name.replace(".","/"))
    folder.mkdir()
    found=[];missing=[]
    for name in sorted(wanted):
        paths=defs.get(name,[])
        if len(paths)!=1:
            missing.append({"name":name,"definitions":len(paths)})
            continue
        p=paths[0]
        dump=subprocess.run(["javap","-p","-s","-c","-v",str(p)],text=True,
                            capture_output=True,check=True,timeout=60).stdout
        (folder/(name.replace("/",".")+".javap.txt")).write_text(dump)
        found.append({"name":name,"sha256":capture.digest(p),"loader":p.relative_to(pid).parts[0]})
    return {"server_pid":pid.name,"disassembled":found,"unresolved":missing,
            "diagnostic_fixture_transforms_present":True,"effect_authority":False}

def run(arm,agent,root,extra_jvm_options=""):
    folder=OUT/arm
    folder.mkdir()
    witness.OUT=folder
    # Same native/validated profile configuration as IR049; selective macro
    # arguments and experimental direct scheduling remain explicitly disabled.
    def opts(focus,perturb):
        return BASE_OPTIONS(focus,perturb)|profile.options(arm)|{
            "FC_IR050_CENSUS":"true","FC_IR050_EXPANDED":"true","FC_IR050_NAMESPACES":"erb",
            "FC_IR051_FOCUS":focus,"FC_IR052_WITNESS":"true","FC_IR052_PERTURB":"false",
            "FC_IR054_PATH":"true"}
    witness.options=opts
    root.mkdir()
    old=os.environ.get("JAVA_TOOL_OPTIONS")
    assert not re.search(r"-javaagent:|-agentlib:|-agentpath:",old or "")
    os.environ["JAVA_TOOL_OPTIONS"]=((old or "")+f" -javaagent:{agent}={root} "+extra_jvm_options).strip()
    try:
        original=witness.original()
    finally:
        if old is None:os.environ.pop("JAVA_TOOL_OPTIONS",None)
        else:os.environ["JAVA_TOOL_OPTIONS"]=old
    assert ("typed_profile=validated" in original["runtime_status"])==(arm=="validated"),original["runtime_status"]
    (folder/"original.json").write_text(json.dumps(original,indent=2)+"\n")
    rows,summary=parse((folder/"ir052-original.server.log").read_text(errors="replace"),original)
    (folder/"path.json").write_text(json.dumps({"rows":rows,"summary":summary},indent=2)+"\n")
    dep=dependencies(root,folder/"effective-dependencies",rows)
    (folder/"dependencies.json").write_text(json.dumps(dep,indent=2)+"\n")
    print("IR054B_ARM "+json.dumps({"arm":arm,**summary,
          "dependency_definitions":len(dep["disassembled"]),"unresolved_definitions":len(dep["unresolved"])}),flush=True)
    return {"arm":arm,"event":original["event"],"profile":original["runtime_status"],
            "summary":summary,"dependencies":dep}

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    r={"status":"started","arms":[],"diagnostic_only":True,"effect_authority":False,"production_promotion":False}
    try:
        r["publisher"]=pub.base.original_publisher()
        with tempfile.TemporaryDirectory(prefix="ir054b-") as t:
            work=Path(t);agent=capture.build_agent(work)
            r["agent_sha256"]=capture.digest(agent)
            for arm in ("native","validated"):
                r["arms"].append(run(arm,agent,work/arm))
                (OUT/"results.json").write_text(json.dumps(r,indent=2)+"\n")
        r["status"]="observed"
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:(OUT/"results.json").write_text(json.dumps(r,indent=2)+"\n")

if __name__=="__main__":main()
