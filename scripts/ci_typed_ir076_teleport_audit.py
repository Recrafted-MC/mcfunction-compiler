#!/usr/bin/env python3
"""Capture effective teleport terminal contracts in the pinned production runtime."""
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
OUT=base.ROOT/"build/reports/COMPILER-IR-076-TELEPORT-AUDIT"
CLASSES=("net/minecraft/server/commands/TeleportCommand",
         "net/minecraft/commands/arguments/EntityArgument",
         "net/minecraft/commands/arguments/selector/EntitySelector",
         "net/minecraft/commands/arguments/coordinates/Vec3Argument",
         "net/minecraft/commands/arguments/coordinates/WorldCoordinates",
         "net/minecraft/commands/arguments/coordinates/LocalCoordinates",
         "net/minecraft/world/entity/Entity")
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    base.OUT=OUT
    base.FUNCTIONS={"ir076_native_audit":["execute as @e[tag=fc061_1,limit=1] run tp @s ~ ~ ~","teleport @e[tag=fc061_2,limit=1] 3 65 4 15 25","tp @e[tag=fc061_1,limit=1] @e[tag=fc061_2,limit=1]","tp @e[tag=fc061_1,limit=1] ^ ^ ^1 facing 0 64 0"]}

    base.options=lambda _:coverage.flags("native","fc_ir")
    result={"status":"started","classes":[]}
    try:
        with tempfile.TemporaryDirectory(prefix="ir076-") as tmp:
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
                    c.command("function fc_ir:ir076_native_audit")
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
                  if owner in ("vm:queue/append_here","vm:detection/upsert_target","spawnanimations:internal/animation/dig_up/verify") or ("tp " in line or "teleport " in line)]
            (OUT/(name+"-teleport-source.json")).write_text(json.dumps(rows,indent=2)+"\n")
            result[name+"_teleport_sites"]=len(rows)
        result["status"]="observed"
        print("IR076_AUDIT "+json.dumps(result),flush=True)
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
