#!/usr/bin/env python3
"""C3A supplemental effective-class capture; no new gameplay transforms."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
import ci_typed_ir078c0b7c1 as prior
import ci_typed_ir078c0 as pilot
import ci_typed_ir078c0b as census
ROOT=pilot.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3A"
REQUIRED=(
 "net/minecraft/world/entity/EntityType",
 "net/minecraft/world/level/entity/EntityTypeTest",
 "net/minecraft/world/entity/Marker",
 "net/minecraft/world/phys/AABB",
 "net/minecraft/world/level/Level",
 "net/minecraft/world/level/entity/EntityAccess",
 "net/minecraft/world/level/entity/EntityInLevelCallback",
 "net/minecraft/commands/arguments/selector/options/EntitySelectorOptions",
)
OPTIONAL=(
 "net/minecraft/world/entity/EntityTypes",
 "net/minecraft/world/level/entity/TransientEntitySectionManager",
 "net/minecraft/world/level/entity/TransientEntitySectionManager$Callback",
 "net/minecraft/util/Continuation",
 "net/minecraft/util/AbortableIterationConsumer",
 "net/caffeinemc/mods/lithium/common/util/collections/ReferenceMaskedList",
)
NEEDLES=("getCollection","getAllInstances","lithium$getOrCreateAllOfTypeRaw","lithium$replaceCollectionAndGet",
         "lithium$getAllOfGroupType","entityTags","setBoundingBox","setPosRaw")
def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,indent=2)+"\n")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def disassemble(p,out):
    result=subprocess.run(["javap","-p","-c","-s",str(p)],check=True,capture_output=True,text=True).stdout
    out.write_text(result)
    return result
def prepare(src):
    original=ROOT/"tests/runtime/selector-architecture-agent"
    src.mkdir()
    shutil.copy2(original/"IR078SelectorCounters.java",src/"IR078SelectorCounters.java")
    text=(original/"IR078SelectorAgent.java").read_text()
    needle='                if(!SELECTOR.equals(name)&&!PARSER.equals(name)&&!LOOKUP.equals(name)&&!AUDIT.contains(name))return null;'
    assert text.count(needle)==1
    names=",".join(json.dumps(s) for s in REQUIRED+OPTIONAL)
    # Extra classes are copied byte-for-byte; do not feed them to the transforming visitor.
    extra='''                if (name != null && java.util.Set.of('''+names+''').contains(name)) {
                    try {
                        String basename=name.substring(name.lastIndexOf('/')+1);
                        Files.write(root.resolve(basename+".effective.class"),bytes);
                        Files.write(root.resolve(basename+".instrumented.class"),bytes);
                    } catch(Throwable e) {
                        try {Files.writeString(root.resolve("transform-errors"),name+" "+e+"\\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);}catch(Exception ignored){}
                    }
                    return null;
                }
'''
    (src/"IR078SelectorAgent.java").write_text(text.replace(needle,extra+needle))
def raw_callers(dest,stack):
    # Conservative constant-pool string prefilter; javap exact call sites retained.
    # This is an inventory of the pinned mod JARs only, not proof of absence of indirect/reflection/mixin calls.
    result=[]
    for key in pilot.STACK_MODS[stack]:
        name,pin=pilot.MODS[key];jar=pilot.MODS_DIR/name
        assert sha(jar)==pin
        with zipfile.ZipFile(jar) as z, tempfile.TemporaryDirectory() as tmp:
            for member in z.namelist():
                if not member.endswith(".class"):continue
                blob=z.read(member)
                if not any(n.encode() in blob for n in NEEDLES):continue
                p=Path(tmp)/"candidate.class";p.write_bytes(blob)
                text=subprocess.run(["javap","-p","-c","-s",str(p)],check=True,capture_output=True,text=True).stdout
                hits=[line.strip() for line in text.splitlines() if "//" in line and any(n in line for n in NEEDLES)]
                result.append({"jar":name,"jar_sha256":pin,"class":member,"hits":hits})
    write(dest/"mod-raw-access-inventory.json",result)
def run(stack):
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True)
    pins=pilot.acquire()
    with tempfile.TemporaryDirectory(prefix="ir078c3a-") as tmp:
        root=Path(tmp);src=root/"src";prepare(src)
        agent,helper=census.build_agent(root,src)
        report=prior.controlled(stack,dest,root/"runtime",agent,helper)
    assert report["status"]=="complete"
    assert report["lifecycle"]["unload"]["confirmed"] and report["lifecycle"]["reload"]["same_uuid"]
    classes={}
    for name in REQUIRED+OPTIONAL+("net/minecraft/world/entity/Entity","net/minecraft/server/level/ServerLevel","net/minecraft/commands/arguments/selector/EntitySelectorParser"):
        short=name.rsplit("/",1)[-1];p=dest/(short+".effective.class")
        if not p.exists():continue
        out=dest/(short+".javap.txt")
        text=disassemble(p,out)
        classes[name]={"sha256":sha(p),"bytes":p.stat().st_size}
        if name in REQUIRED+OPTIONAL:
            assert p.read_bytes()==(dest/(short+".instrumented.class")).read_bytes(),name
    missing=set(REQUIRED)-classes.keys()
    write(dest/"capture.json",{"stack":stack,"pins":pins,"classes":classes,"missing_required":sorted(missing),"lifecycle":report["lifecycle"],"status":"complete" if not missing else "incomplete"})
    assert not missing,missing
    raw_callers(dest,stack)
    print("C3A_CAPTURE",stack,len(classes),"required",len(REQUIRED),flush=True)
def summary(root):
    rows=[json.loads(p.read_text()) for p in Path(root).rglob("capture.json")]
    assert len(rows)==2 and {r["stack"] for r in rows}=={"lithium","lb113"},rows
    assert all(r["status"]=="complete" and not r["missing_required"] for r in rows),rows
    for p in Path(root).rglob("capture.json"):
        assert (p.parent/"mod-raw-access-inventory.json").is_file()
    write(OUT/"summary.json",{"status":"capture-complete","reports":rows,"note":"Static interpretation and C3B gates remain separate; no prototype or timing claim."})
if __name__=="__main__":
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    if sys.argv[1]=="summary":summary(sys.argv[2])
    else:run(sys.argv[1])
