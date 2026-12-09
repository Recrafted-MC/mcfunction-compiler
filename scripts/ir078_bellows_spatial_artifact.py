#!/usr/bin/env python3
"""Build/verify a research-only one-class replacement of pinned Bellows 1.1.3."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from mod_artifacts import MODS,MODS_DIR,verify_mod_jar
ROOT=Path(__file__).resolve().parents[1]
CLASS="net/smithed/bellows/mixin/selector/EntitySelectorMixin.class"
UPSTREAM="7c53a5cde1baa8a3eccf1d208d0828a66b880965"
OUT=ROOT/"build/reports/COMPILER-IR-078C0B1/patch"
ORIGINAL=MODS_DIR/MODS["bellows113"][0]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(path):
    path=Path(path).resolve();manifest=json.loads((path.parent/"patch.json").read_text())
    verify_mod_jar(ORIGINAL,"bellows113")
    assert manifest["upstream_commit"]==UPSTREAM and manifest["original_sha256"]==sha(ORIGINAL)
    assert manifest["patched_sha256"]==sha(path)
    with zipfile.ZipFile(ORIGINAL) as a,zipfile.ZipFile(path) as b:
        assert a.namelist()==b.namelist()
        assert len(set(a.namelist()))==len(a.namelist())
        changed=[n for n in a.namelist() if a.read(n)!=b.read(n)]
        assert changed==[CLASS],changed
        assert hashlib.sha256(b.read(CLASS)).hexdigest()==manifest["patched_class_sha256"]
    return manifest
def selected(original):
    if os.environ.get("FC_IR078C0B1_PATCH") and Path(original).name==MODS["bellows113"][0]:
        path=Path(os.environ["FC_IR078C0B1_PATCH"]);verify(path);return path
    return Path(original)
def replace_entry(original,target,entry,replacement):
    """Write a disposable copy; never mutate source ZipInfo objects."""
    original,target=Path(original),Path(target)
    assert original.resolve()!=target.resolve(),"source and target must differ"
    with zipfile.ZipFile(original) as a:
        names=a.namelist()
        assert len(names)==len(set(names)) and entry in names
        assert not any(n.upper().startswith("META-INF/") and n.upper().endswith((".SF",".RSA",".DSA",".EC")) for n in names),"signed release"
        original_class=a.read(entry)
        assert original_class!=replacement,"replacement is identical"
        with zipfile.ZipFile(target,"w") as b:
            b.comment=a.comment
            for item in a.infolist():
                payload=replacement if item.filename==entry else a.read(item)
                b.writestr(copy.copy(item),payload)
        # Re-read in the same open archive: detects mutated header offsets.
        assert a.read(entry)==original_class
        assert a.testzip() is None
    with zipfile.ZipFile(original) as a,zipfile.ZipFile(target) as b:
        assert a.namelist()==b.namelist()
        assert b.testzip() is None
        assert a.comment==b.comment
        assert [n for n in a.namelist() if a.read(n)!=b.read(n)]==[entry]
    return original_class

def build(variant="manual"):
    assert variant in ("manual","delegate"),variant
    out=OUT if variant=="manual" else OUT/"delegate"
    verify_mod_jar(ORIGINAL,"bellows113")
    clazz=ROOT/"build/bellows-spatial-class"/CLASS;assert clazz.is_file(),clazz
    assert list((ROOT/"build/bellows-spatial-class").rglob("*.class"))==[clazz]
    out.mkdir(parents=True,exist_ok=True)
    target=out/"bellows-1.1.3-spatial-research.jar"
    original_hash=sha(ORIGINAL)
    original_class=replace_entry(ORIGINAL,target,CLASS,clazz.read_bytes())
    assert sha(ORIGINAL)==original_hash
    manifest={"variant":variant,"upstream_commit":UPSTREAM,"original_sha256":sha(ORIGINAL),"patched_sha256":sha(target),"original_class_sha256":hashlib.sha256(original_class).hexdigest(),"patched_class_sha256":sha(clazz),"changed_entry":CLASS}
    (out/"patch.json").write_text(json.dumps(manifest,indent=2)+"\n")
    verify(target)
    for label,jar in (("original",ORIGINAL),("patched",target)):
        result=subprocess.run(["javap","-p","-c","-s","-classpath",str(jar),CLASS.removesuffix(".class").replace("/",".")],capture_output=True,text=True,check=True)
        (out/(label+".javap.txt")).write_text(result.stdout)
    a=(out/"original.javap.txt").read_text();b=(out/"patched.javap.txt").read_text()
    assert "isEmpty:()Z" in a and "isEmpty:()Z" not in b,(a,b)
    assert "bellows_getEntities" in b and ("ServerLevel.getEntities" in b)==(variant=="manual"),b
    source="bellows-spatial-delegate" if variant=="delegate" else "bellows-spatial-patch"
    shutil.copy2(ROOT/"tests/runtime"/source/"spatial-routing.patch",out/"spatial-routing.patch")
    print("IR078C0B1_PATCH",json.dumps(manifest),flush=True)
if __name__=="__main__":build(sys.argv[1] if len(sys.argv)>1 else "manual")
