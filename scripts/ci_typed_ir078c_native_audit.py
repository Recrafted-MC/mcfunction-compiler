#!/usr/bin/env python3
"""IR078C1: native custom-data contract and actual publisher candidate inventory.
No production optimization or effect authority is asserted by this audit.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from collections import Counter
import ci_typed_ir054_effective as capture
import ci_typed_ir061_compositional as prior
import ci_typed_ir065_coverage as coverage
import ci_typed_ir073_data as data
from ci_typed_ir077_measurement import flags
base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-078C1-AUDIT"
CLASSES=("net/minecraft/server/commands/data/DataCommands",
         "net/minecraft/server/commands/data/DataAccessor",
         "net/minecraft/server/commands/data/EntityDataAccessor",
         "net/minecraft/world/entity/Entity",
         "net/minecraft/world/entity/Marker",
         "net/minecraft/world/item/component/CustomData",
         "net/minecraft/core/component/DataComponents",
         "net/minecraft/commands/arguments/NbtPathArgument$NbtPath",
         "net/minecraft/nbt/CompoundTag",
         "net/minecraft/commands/arguments/selector/EntitySelector",
         "net/minecraft/server/commands/ExecuteCommand")
E="@e[tag=fc061_1,limit=1]"
S="storage fc_ir:ir078c"
def write(path,obj):
    path.write_text(json.dumps(obj,indent=2)+"\n")
def native_witness(c):
    prior.establish(c)
    c.command(f"data modify entity {E} data set value {{x:7,negative:-1.25d,word:\"abcd\",obj:{{a:3}},nums:[1,2,3],rows:[{{a:1}},{{a:2}}],\"a.b\":9}}")
    r={}
    def query(label,command,expected=None,success=1):
        c.command("scoreboard players set #result fc_ir 999")
        c.command("scoreboard players set #success fc_ir 999")
        reply=c.command("execute store result score #result fc_ir store success score #success fc_ir run "+command)
        result=prior.score(c,"#result");ok=prior.score(c,"#success")
        r[label]={"command":command,"reply":reply,"result":result,"success":ok}
        if expected is not None:assert result==expected,(label,r[label])
        assert ok==success,(label,r[label])
    g=f"data get entity {E} "
    for name,path,expected in (("numeric","data.x",7),("negative","data.negative",-2),
          ("scaled","data.negative 2",-3),("string","data.word",4),("list","data.nums",3),
          ("nested","data.obj.a",3),("index","data.nums[1]",2),("quoted",'data."a.b"',9)):
        query(name,g+path,expected)
    query("missing",g+"data.absent",0,0)
    query("multi",g+"data.rows[].a",0,0)
    query("nonnumeric",g+"data.word 2",0,0)
    query("root",f"data get entity {E}")
    query("custom_root",g+"data")
    query("copy",f"data modify {S} copy set from entity {E} data.obj",1)
    query("write_after_copy",f"data modify entity {E} data.obj.a set value 11",1)
    query("copy_independent",f"data get {S} copy.a",3)
    query("live_read",g+"data.obj.a",11)
    query("no_change",f"data modify entity {E} data.obj.a set value 11",0,0)
    query("source_first",f"data modify entity @e[tag=fc078c_absent,limit=1] data.x set from entity {E} data.absent",0,0)
    query("target_missing",f"data modify entity @e[tag=fc078c_absent,limit=1] data.x set from entity {E} data.x",0,0)
    query("remove",f"data remove entity {E} data.obj.a",1)
    query("after_remove",g+"data.obj.a",0,0)
    query("empty_data",f"data modify entity {E} data set value {{}}",1)
    query("empty_missing",g+"data.x",0,0)
    r["empty_root_response"]=c.command(g+"data")
    # Record non-marker behavior without presuming data is exposed identically.
    c.command('summon minecraft:armor_stand 1 64 1 {Tags:["fc078c_stand"],NoGravity:1b}')
    stand="@e[tag=fc078c_stand,limit=1]"
    r["nonmarker"]={k:c.command(v) for k,v in {
        "read_before":f"data get entity {stand} data",
        "write":f"data modify entity {stand} data.x set value 7",
        "read_after":f"data get entity {stand} data.x"}.items()}
    return r
def inventory(pack):
    rows=[]
    # Lexical candidate inventory ONLY: keep full source and location. Do not
    # treat regex as a parser, macro expansion, or dynamic execution proof.
    for owner,lines in pack.functions.items():
        for index,line in enumerate(lines):
            kinds=[]
            if re.search(r"(?:^|\s)data get entity\s",line):kinds.append("entity-get")
            if re.search(r"\bfrom entity\s",line):kinds.append("entity-from")
            if re.search(r"\bdata (?:modify|remove|merge) entity\s",line):kinds.append("entity-write")
            if re.search(r"\b(?:if|unless) data entity\s",line):kinds.append("entity-predicate")
            if re.search(r"\b(?:as|at|if entity|unless entity) @e\[",line):kinds.append("selector-candidate")
            if kinds:rows.append({"owner":owner,"index":index,"source":line,"sha256":hashlib.sha256(line.encode()).hexdigest(),
                "macro_template":line.startswith("$"),"kinds":kinds})
    return rows
def join_census(pack,rows,archive):
    import zipfile
    with zipfile.ZipFile(archive) as z:
        paths=[p for p in z.namelist() if p.endswith("/report.json")]
        assert len(paths)==1,paths
        report=json.loads(z.read(paths[0]))
    arm=next(r for r in report["rows"] if r["arm"]=="ir076")
    assert arm["status"]=="complete"
    by={(r["owner"],r["index"]):r for r in rows}
    joins=[];unjoined=[]
    for site in arm["census"]["sites"]:
        if site["visits"]==0:continue
        row=by.get((site["owner"],site["index"]))
        if site["macro"]:
            # Macro source positions may be grouped across expansions; report
            # candidate identity without claiming exact expanded path.
            if row:unjoined.append({"candidate":row,"site":site})
        elif row and row["sha256"]==site["input_sha"]:
            joins.append({"candidate":row,"site":site})
    return {"plain_exact_joins":joins,"macro_candidate_groups_not_exact":unjoined}
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    base.OUT=OUT;base.FUNCTIONS={"ir078c_probe":[f"data get entity {E} data.x"]}
    base.options=lambda _:flags("native","fc_ir")
    result={"status":"started","classes":[],"effect_authority":False,"production_promotion":False}
    try:
        with tempfile.TemporaryDirectory(prefix="ir078c-") as tmp:
            root=Path(tmp);agent=capture.build_agent(root);dest=root/"definitions";dest.mkdir()
            old=os.environ.get("JAVA_TOOL_OPTIONS")
            assert not old or "-javaagent:" not in old
            os.environ["JAVA_TOOL_OPTIONS"]=((old or "")+f" -javaagent:{agent}={dest}").strip()
            try:
                p,c,l=base.start("native")
                try:
                    result["runtime_status"]=c.command("functioncompiler status")
                    assert "fixture_build=false" in result["runtime_status"]
                    result["witness"]=native_witness(c)
                finally:base.stop(p,c,l)
            finally:
                if old is None:os.environ.pop("JAVA_TOOL_OPTIONS",None)
                else:os.environ["JAVA_TOOL_OPTIONS"]=old
            for name in CLASSES:
                paths=list(dest.rglob(name+".class"))
                assert len(paths)==1,(name,paths)
                raw=paths[0].read_bytes()
                out=subprocess.run(["javap","-p","-s","-c",str(paths[0])],check=True,text=True,capture_output=True,timeout=60).stdout
                (OUT/(name.replace("/",".")+".javap.txt")).write_text(out)
                result["classes"].append({"name":name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)})
        artifacts={
          "blastback":(16202858644,""),
          "veinminer":(16201544018,""),
          "spawn-animations":(16201434715,"")}
        # Read authenticated artifact metadata; verify bytes before joining.
        plan=json.loads((base.ROOT/"docs/research/compiler-evidence-plan.json").read_text())
        result["publishers"]={}
        for name,(aid,_) in artifacts.items():
            pack=coverage.source(name);rows=inventory(pack);write(OUT/(name+"-candidate-source.json"),rows)
            row=next(r for r in plan["artifacts"] if r["id"]==aid)
            with tempfile.TemporaryDirectory() as tmp:
                archive=Path(tmp)/"census.zip"
                with archive.open("wb") as out:
                    subprocess.run(["gh","api",f"repos/{plan['repository']}/actions/artifacts/{aid}/zip"],stdout=out,check=True)
                assert row["digest"]=="sha256:"+hashlib.sha256(archive.read_bytes()).hexdigest()
                joined=join_census(pack,rows,archive)
            write(OUT/(name+"-dynamic-join.json"),joined)
            totals=Counter()
            for j in joined["plain_exact_joins"]:
                for k in j["candidate"]["kinds"]:totals[k]+=j["site"]["visits"]
            result["publishers"][name]={"sha256":pack.sha256,"candidate_sites":dict(Counter(k for r in rows for k in r["kinds"])),
                "plain_dynamic_candidate_visits":dict(totals),"macro_candidate_groups_not_exact":len(joined["macro_candidate_groups_not_exact"])}
        result["status"]="observed"
        print("IR078C1_AUDIT "+json.dumps({"classes":len(result["classes"]),"publishers":result["publishers"],"witnesses":len(result["witness"]),"effect_authority":False}),flush=True)
    except BaseException as exc:result.update(status="invalid",error=repr(exc));raise
    finally:write(OUT/"results.json",result)
if __name__=="__main__":main()
