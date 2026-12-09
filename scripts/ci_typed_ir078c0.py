#!/usr/bin/env python3
"""IR078C0 six-cell Lithium-held-constant Bellows/typed/selective pilot.
Fresh JVMs, paired runner blocks, descriptive only; no promotion.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics as st
import sys
from collections import Counter
from ci_typed_ir015_fetch import fetch_bytes
from mod_artifacts import MODS, MODS_DIR, STACK_MODS, verify_mod_jar
from ci_typed_ir077_measurement import flags as baseline_flags
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"build/reports/COMPILER-IR-078C0"
ARMS={
 "A":("lithium","native",False),
 "B":("lb113","native",False),
 "C":("lithium","native",True),
 "D":("lithium","ir076",True),
 "E":("lb113","native",True),
 "F":("lb113","ir076",True),
}
ORDERS=("ABF CED".replace(" ",""),"DECFBA")
PACKS=("blastback","veinminer","spawn-animations")
NS={"blastback":"erb","veinminer":"vm","spawn-animations":"spawnanimations"}
def write(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2)+"\n")
def acquire():
    MODS_DIR.mkdir(parents=True,exist_ok=True)
    for key in ("lithium","bellows113"):
        filename,pin=MODS[key];target=MODS_DIR/filename
        if not target.exists():
            url=("https://api.modrinth.com/v2/version/QoiW2Z70" if key=="bellows113" else
                 "https://api.modrinth.com/v2/project/lithium/version?game_versions=%5B%2226.3%22%5D&loaders=%5B%22fabric%22%5D")
            raw=json.loads(fetch_bytes(url,maximum=8_000_000));versions=raw if isinstance(raw,list) else [raw]
            matches=[(v["id"],f) for v in versions for f in v["files"] if f["filename"]==filename]
            assert len(matches)==1,(key,[x[0] for x in matches])
            vid,f=matches[0];blob=fetch_bytes(f["url"],maximum=40_000_000)
            assert hashlib.sha256(blob).hexdigest()==pin,key
            target.write_bytes(blob)
        verify_mod_jar(target,key)
    return {k:{"file":MODS[k][0],"sha256":MODS[k][1]} for k in ("lithium","bellows113")}
def install_stack(work,stack):
    assert stack in ("lithium","lb113")
    dest=Path(work)/"mods";dest.mkdir()
    for key in STACK_MODS[stack]:
        filename,_=MODS[key];verify_mod_jar(MODS_DIR/filename,key)
        from ir078_bellows_spatial_artifact import selected,sha
        source=selected(MODS_DIR/filename)
        shutil.copy2(source,dest/filename)
        assert sha(source)==sha(dest/filename)
def verify_stack(c,stack,dest):
    version=c.command("bellows version")
    result={"stack":stack,"bellows_version_response":version}
    if os.environ.get("FC_IR078C0B1_PATCH"):
        from ir078_bellows_spatial_artifact import verify
        assert stack=="lb113"
        result["bellows_spatial_patch"]=verify(os.environ["FC_IR078C0B1_PATCH"])
    if stack=="lb113":
        assert "1.1.3" in version,version
        for name in ("nbt-optimizations","selector-optimizations","debug-mode","fix-block-access-forceload"):
            setting={"nbt-optimizations":"FC_IR078C0_NBT","selector-optimizations":"FC_IR078C0_SELECTOR","fix-block-access-forceload":"FC_IR078C0B3_FORCELOAD_FIX"}.get(name)
            if setting and setting in os.environ:
                assert os.environ[setting] in ("true","false")
                c.command("bellows "+name+" "+os.environ[setting])
            raw=c.command("bellows "+name)
            expected="disabled" if name=="debug-mode" or (setting and os.environ.get(setting)=="false") else "enabled"
            assert expected in raw.lower(),(name,raw)
            result[name]=raw
    else:
        assert "1.1.3" not in version,version
    write(Path(dest)/"stack-status.json",result)
    return result
def flags_for(arm,ns,metrics=False,data=True):
    stack,typed,macro=ARMS[arm]
    return baseline_flags(typed,ns)|{"FC_WRAPPER_PROBE":str(typed!="native" or macro).lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS":str(macro).lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS_METRICS":str(metrics).lower(),
        "FC_TYPED_IR_DATA_TERMINALS":str(typed!="native" and data).lower()}
def verify_loaded(dest,stack):
    logs=list(dest.rglob("*.server.log"))+list(dest.rglob("server.log"))
    assert logs, str(dest)
    raw="\n".join(p.read_text(errors="replace") for p in logs)
    assert re.search(r"(?m)^\s*[-| ]*lithium\s+0\.26\.2",raw), "Lithium load witness absent"
    assert bool(re.search(r"(?m)^\s*[-| ]*bellows\s+1\.1\.3",raw))==(stack=="lb113"),"Bellows load witness mismatch"
def boot(pack,name,arm,metric,dest):
    import ci_typed_ir077_publishers as prior
    import ci_typed_ir077_measurement as measure
    import ci_typed_ir078b as vm
    stack,typed,macro=ARMS[arm];dest.mkdir(parents=True,exist_ok=True)
    os.environ["FC_IR078C0_STACK"]=stack
    old=prior.flags;old_m=measure.flags
    try:
        if name=="veinminer":
            code="D" if typed!="native" else "C" if macro else "A"
            r=vm.boot(code,metric,dest,stack=stack)
        else:
            prior.flags=measure.flags=lambda ignored,ns:flags_for(arm,ns)
            r=prior.blastback(typed,metric,dest) if name=="blastback" else prior.spawn_animations(pack,typed,metric,dest)
            cpu=r["cpu"]["server_thread_cpu_running_ns"];work=r["ticks"]
            r["cpu_ns_per_work"]=cpu/work
            r["quality_pass"]=r["cpu"]["host_quality_pass"] and cpu>=500_000_000 and r["warmup_stable"] and r["warmup_host_quality"] and r["holdout_stable"] is not False
            if metric=="allocation":
                r["server_bytes_per_work"]=r["allocation"]["delta"]["server_bytes"]/work
        verify_loaded(dest,stack)
        assert (dest/"stack-status.json").is_file()
        return r
    finally:
        prior.flags=old;measure.flags=old_m;os.environ.pop("FC_IR078C0_STACK",None)
def run(name,metric,block):
    from ci_typed_ir065_coverage import source
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    dest=OUT/name/metric/str(block);dest.mkdir(parents=True,exist_ok=True)
    report={"pack":name,"metric":metric,"block":block,"status":"started","rows":[],"descriptive_only":True}
    try:
        report["mods"]=acquire();pack=source(name);report["publisher_sha256"]=pack.sha256
        for i,arm in enumerate(ORDERS[block]):
            row={"arm":arm,"stack":ARMS[arm][0],"flags":flags_for(arm,NS[name]),"status":"started"}
            report["rows"].append(row);write(dest/"pilot.json",report)
            try:row.update(boot(pack,name,arm,metric,dest/(str(i)+"-"+arm)),status="complete")
            except Exception as exc:row.update(status="invalid",error=repr(exc))
            write(dest/"pilot.json",report)
            print("IR078C0_ARM",json.dumps({k:v for k,v in row.items() if k!="event"}),flush=True)
        report["status"]="complete" if all(r["status"]=="complete" for r in report["rows"]) else "invalid"
    finally:write(dest/"pilot.json",report)
    assert report["status"]=="complete"
def contrasts(rows,key):
    v={r["arm"]:r[key] for r in rows}
    assert set(v)==set(ARMS) and min(v.values())>0
    return {"values":v,"reductions":{name:1-v[b]/v[a] for name,a,b in (
        ("bellows_native","A","B"),("selective_lithium","A","C"),("typed_lithium","C","D"),
        ("bellows_selective","C","E"),("selective_bellows","B","E"),("typed_bellows","E","F"),
        ("bellows_combined","D","F"),("combined_bellows_vs_lithium_native","A","F"))}}
def summarize(root):
    rs=[json.loads(p.read_text()) for p in Path(root).rglob("pilot.json")]
    result={"reports":len(rs),"descriptive_only":True,"groups":{}}
    for name in PACKS:
        for metric,key in (("cpu","cpu_ns_per_work"),("allocation","server_bytes_per_work")):
            blocks=[r for r in rs if r["pack"]==name and r["metric"]==metric]
            good=[contrasts(r["rows"],key)|{"block":r["block"]} for r in blocks if r["status"]=="complete" and all(x.get("quality_pass") for x in r["rows"])]
            result["groups"][name+"/"+metric]={"blocks":good,"all_reports":[{"block":r["block"],"status":r["status"],"failed_arms":[x["arm"] for x in r["rows"] if x["status"]!="complete" or not x.get("quality_pass")]} for r in blocks]}
    write(OUT/"summary.json",result);print(json.dumps(result,indent=2))
    assert len(rs)==12 and all(r["status"]=="complete" for r in rs)
if __name__=="__main__":
    if sys.argv[1]=="summary":summarize(sys.argv[2])
    else:run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
