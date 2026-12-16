#!/usr/bin/env python3
"""C3B4: qualify shared lean code with independent oracle, then smoke the actual lean agent.

No timing claims. The diagnostic and lean helpers must have identical normalized
compiled method bodies for all shared nested classes.
"""
import hashlib,json,os,re,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path

import ci_ir078c0b7c3b3 as qualified
import ir078c0b7c3b4_agent as agent
from ir078c0b7c3b2_suite import run_selector,wait_loaded

ROOT=qualified.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3B4"
prior=qualified.legacy.prior
base=prior.fixture.base

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")

def bytecode(jar,name):
    s=subprocess.run(["javap","-c","-p","-s","-classpath",str(jar),name],
        text=True,capture_output=True,check=True).stdout
    return re.sub(r"#\d+","#CP",s)

def equivalence(diag,lean,dest):
    with zipfile.ZipFile(diag) as d,zipfile.ZipFile(lean) as l:
        shared=sorted(n for n in l.namelist() if n.endswith(".class") and n.startswith(
            ("IR078SelectorCounters$Lean","IR078SelectorCounters$MapAccess","IR078SelectorCounters$T0PresenceState")))
        assert shared and all(n in d.namelist() for n in shared)
        classes=sorted(n for n in l.namelist() if n.endswith(".class"))
        assert classes==sorted(shared+["IR078SelectorCounters.class"]),classes
    rows=[]
    for n in shared:
        name=n[:-6].replace("/",".")
        d,l=bytecode(diag,name),bytecode(lean,name)
        (dest/"bytecode").mkdir(exist_ok=True)
        (dest/"bytecode"/(name+".diagnostic.txt")).write_text(d)
        (dest/"bytecode"/(name+".lean.txt")).write_text(l)
        assert d==l,("compiled shared method divergence",name)
        rows.append({"class":name,"normalized_javap_sha256":hashlib.sha256(d.encode()).hexdigest()})
    result={"shared_source_sha256":agent.source_digest(),"shared_classes":rows,
            "lean_classes":classes,"diagnostic_classes_in_lean":False}
    write(dest/"shared-equivalence.json",result)
    return result

def smoke(stack,arm,dest,lean=None):
    dest.mkdir(parents=True,exist_ok=True)
    os.environ.update(FC_IR078C0A_FIXTURE_STACK=stack,FC_IR078C0_STACK=stack,
        FC_IR078C0_SELECTOR="true",FC_IR078C0_NBT="true",FC_IR078C0B3_FORCELOAD_FIX="true")
    os.environ.pop("FC_IR078C0B2_TRACE",None)
    base.OUT=dest;base.FUNCTIONS={}
    for shard in range(prior.holdout.SHARDS):
        base.FUNCTIONS.update(prior.holdout.functions("census",shard))
    base.options=lambda _:prior.flags("native","fc_ir")
    assert "-javaagent:" not in os.environ.get("JAVA_TOOL_OPTIONS","")
    runtime=dest/"runtime";old=None;p=c=l=None
    rows={}
    try:
        if arm=="lean":
            os.environ["FC_IR078_T0_LEAN"]="true"
            old=prior.census.activate_agent(runtime,*lean)
        else:os.environ.pop("FC_IR078_T0_LEAN",None)
        p,c,l=base.start("native")
        prior.pilot.verify_stack(c,stack,dest)
        prior.switch(c,stack,"native")
        c.command("gamerule doMobSpawning false")
        c.command("forceload add 0 0 112 48")
        saved=prior.setphase;prior.setphase=lambda *_:None
        try:qualified.legacy.setup_gate(c,stack,"s3_sparse",dest,None)
        finally:prior.setphase=saved
        c.command("tick unfreeze")
        c.command('summon minecraft:armor_stand 1.5 72.5 1.5 {NoGravity:1b,Invulnerable:1b,Tags:["fc4"]}')
        c.command('summon minecraft:marker 17.5 72.5 1.5 {Tags:["fc4","fc4_target"]}')
        c.command("tick freeze")
        spatial=",x=0,y=72,z=0,dx=18,dy=2,dz=2]"
        marker="@e[type=minecraft:marker,tag=fc4"+spatial
        absent="@e[type=minecraft:creeper,tag=fc4"+spatial
        def check(name,selector,expected):
            actual=run_selector(prior,c,selector)
            rows[name]={"selector":selector,"expected":expected,"actual":actual}
            assert actual==expected,(arm,name,expected,actual)
        check("cold_mixed",marker,1)
        check("steady_mixed",marker,1)
        check("absent",absent,0)
        check("absent_repeat",absent,0)
        check("limit",marker[:-1]+",limit=1]",1)
        check("nearest",marker[:-1]+",sort=nearest,limit=1]",1)
        check("negative","@e[type=!minecraft:marker,tag=fc4"+spatial,1)
        check("any","@e[tag=fc4"+spatial,2)
        check("nonspatial","@e[type=minecraft:marker,tag=fc4]",1)
        check("no_player","@a",0)
        c.command("tp @e[type=minecraft:marker,tag=fc4_target,limit=1] 1.5 72.5 1.5")
        check("moved_present",marker,1)
        check("old_section_absent","@e[type=minecraft:marker,tag=fc4,x=16,y=72,z=0,dx=2,dy=2,dz=2]",0)
        check("new_section_present","@e[type=minecraft:marker,tag=fc4,x=0,y=72,z=0,dx=2,dy=2,dz=2]",1)
        c.command('summon minecraft:marker 17.5 72.5 1.5 {Tags:["fc4","fc4_second"]}')
        check("new_add",marker,2)
        if stack=="lb113":
            prior.switch(c,stack,"indexed")
            check("bellows_indexed",marker,2)
            check("bellows_indexed_absent",absent,0)
            prior.switch(c,stack,"native")
            check("return_native",marker,2)
        c.command("tick unfreeze")
        c.command("kill @e[type=minecraft:marker,tag=fc4]")
        prior.wait_count(c,marker,0)
        check("after_remove",marker,0)
        check("after_remove_repeat",marker,0)
        pid=prior.find_server_thread(p.pid)[0]
        if arm=="lean":
            path=runtime/str(pid)
            assert not (path/"lean-transform-errors").exists()
            transforms=(path/"lean-transforms.tsv").read_text().splitlines()
            assert len(transforms)==3,transforms
            assert {x.split("\t")[0].rsplit("/",1)[1] for x in transforms}=={
                "ClassInstanceMultiMap","EntitySection","EntitySelector"},transforms
            assert not list(path.glob("*health*")) and not list(path.glob("*trace*"))
            for name in ("ClassInstanceMultiMap","EntitySection","EntitySelector"):
                f=path/(name+".instrumented.class")
                text=subprocess.run(["javap","-p","-c","-s",str(f)],check=True,text=True,capture_output=True).stdout
                (dest/(name+".lean.javap.txt")).write_text(text)
                assert "$Active" not in text and "$Candidate" not in text and "IR078SelectorCounters.begin:" not in text
            assert "Exception table:" in (dest/"EntitySelector.lean.javap.txt").read_text()
        else:transforms=[]
        result={"arm":arm,"rows":rows,"transforms":transforms,"status":"complete"}
        write(dest/"smoke.json",result)
        return result
    finally:
        try:
            if p is not None:prior.stop(p,c,l);prior.pilot.verify_loaded(dest,stack)
        finally:
            if old is not None:prior.census.restore_agent(old)
            prior.census.clean()
            for k in ("FC_IR078C0B3_FORCELOAD_FIX","FC_IR078_T0_LEAN"):os.environ.pop(k,None)
            for f in dest.rglob("*.log"):
                assert "IR078_T0_LEAN_FAILURE" not in f.read_text(errors="replace"),f

def run(stack):
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True)
    qualified.OUT=OUT
    actual_prepare=qualified.prepare;actual_verify=qualified.verify
    jars={}
    def prepare(root,src):
        jars["diagnostic"]=agent.prepare(root,src)
        shutil.copy2(src/"IR078SelectorCounters.java",dest/"diagnostic-helper.java.txt")
        shutil.copy2(src/"IR078SelectorAgent.java",dest/"diagnostic-agent.java.txt")
        return jars["diagnostic"]
    def verify(dest,report):
        actual_verify(dest,report)
        h={r["metric"]:int(r["value"]) for r in qualified.tsv(dest/"candidate-health.tsv")}
        assert h.get("lean_installed_mask")==7 and h.get("fixture_nested_scope")==1,h
    qualified.prepare=prepare;qualified.verify=verify
    os.environ["FC_IR078_T0_LEAN"]="true"
    try:qualified.run(stack)
    finally:qualified.prepare=actual_prepare;qualified.verify=actual_verify
    with tempfile.TemporaryDirectory(prefix="c3b4-lean-") as tmp:
        temp=Path(tmp);lean=agent.build_lean(temp,temp/"src")
        shutil.copy2(temp/"src/IR078SelectorCounters.java",dest/"lean-helper.java.txt")
        shutil.copy2(temp/"src/IR078SelectorAgent.java",dest/"lean-agent.java.txt")
        eq=equivalence(jars["diagnostic"][1],lean[1],dest)
        n=smoke(stack,"native",dest/"native-smoke")
        t=smoke(stack,"lean",dest/"lean-smoke",lean)
        assert n["rows"]==t["rows"]
    report=json.loads((dest/"report.json").read_text())
    result={"stack":stack,"status":"complete","oracle":report["candidate_verification"],
            "equivalence":eq,"smoke_pairs":len(n["rows"]),
            "performance_claim":False,"active_rejection_authorized":False}
    write(dest/"lean-verification.json",result)
    print("C3B4",stack,json.dumps({"health":result["oracle"]["health"],"smoke_pairs":result["smoke_pairs"],
        "shared_classes":len(eq["shared_classes"]),"shared_source_sha256":eq["shared_source_sha256"]}),flush=True)

def summary(root):
    reports={}
    for p in Path(root).rglob("lean-verification.json"):
        r=json.loads(p.read_text());assert r["stack"] not in reports
        reports[r["stack"]]=r
    assert set(reports)=={"lithium","lb113"},list(reports)
    assert all(r["status"]=="complete" for r in reports.values())
    assert len({r["equivalence"]["shared_source_sha256"] for r in reports.values()})==1
    write(OUT/"summary.json",{"status":"complete","stacks":reports,"performance_claim":False,"active_rejection_authorized":False})
    print("C3B4_SUMMARY",sorted(reports))

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="summary":summary(sys.argv[2])
    elif len(sys.argv)==2 and sys.argv[1] in ("lithium","lb113"):run(sys.argv[1])
    else:raise SystemExit("usage: ci_ir078c0b7c3b4.py lithium|lb113|summary raw")
