#!/usr/bin/env python3
"""Capture effective scoreboard contracts in the pinned production runtime."""
import json
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import ci_typed_ir054_effective as capture
import ci_typed_ir061_compositional as prior
import ci_typed_ir065_coverage as coverage

base=prior.base
OUT=base.ROOT/"build/reports/COMPILER-IR-073-NATIVE-AUDIT"
CLASSES=("net/minecraft/server/commands/data/DataCommands",
         "net/minecraft/server/commands/data/DataCommands$DataProvider",
         "net/minecraft/server/commands/data/StorageDataAccessor",
         "net/minecraft/server/commands/data/EntityDataAccessor",
         "net/minecraft/server/commands/data/BlockDataAccessor",
         "net/minecraft/commands/arguments/NbtPathArgument$NbtPath",
         "net/minecraft/commands/arguments/NbtTagArgument")
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    base.OUT=OUT
    base.FUNCTIONS={"ir073_native_audit":["data modify storage fc_ir:args list set value []","data modify storage fc_ir:args list append value 1","data modify storage fc_ir:args value set from storage fc_ir:args list[0]","data get storage fc_ir:args value","data merge entity @e[tag=fc061_1,limit=1] {Tags:[\"fc061_1\"]}","data get block 1 64 1","data remove storage fc_ir:args list"]}
    base.options=lambda _:coverage.flags("native","fc_ir")
    result={"status":"started","classes":[]}
    try:
        with tempfile.TemporaryDirectory(prefix="ir073-") as tmp:
            root=Path(tmp)
            agent=capture.build_agent(root)
            dest=root/"definitions";dest.mkdir()
            old=os.environ.get("JAVA_TOOL_OPTIONS")
            assert not old or "-javaagent:" not in old
            os.environ["JAVA_TOOL_OPTIONS"]=((old or "")+f" -javaagent:{agent}={dest}").strip()
            try:
                p,c,l=base.start("native")
                try:
                    prior.establish(c)
                    c.command("function fc_ir:ir073_native_audit")
                    result["runtime_status"]=c.command("functioncompiler status")
                    assert "fixture_build=false" in result["runtime_status"]
                finally:base.stop(p,c,l)
            finally:
                if old is None:os.environ.pop("JAVA_TOOL_OPTIONS",None)
                else:os.environ["JAVA_TOOL_OPTIONS"]=old
            for name in CLASSES:
                paths=list(dest.rglob(name+".class"))
                assert len(paths)==1,(name,paths)
                data=paths[0].read_bytes()
                javap=subprocess.run(["javap","-p","-s","-c",str(paths[0])],check=True,text=True,capture_output=True).stdout
                (OUT/(name.replace("/",".")+".javap.txt")).write_text(javap)
                result["classes"].append({"name":name,"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)})
        for name in ("blastback","veinminer","spawn-animations"):
            pack=coverage.source(name)
            rows=[{"owner":owner,"index":i,"source":line}
                  for owner,lines in pack.functions.items() for i,line in enumerate(lines)
                  if "data " in line]
            (OUT/(name+"-data-source.json")).write_text(json.dumps(rows,indent=2)+"\n")
            result[name+"_data_sites"]=len(rows)
        result["status"]="observed"
        print("IR073_AUDIT "+json.dumps(result),flush=True)
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
