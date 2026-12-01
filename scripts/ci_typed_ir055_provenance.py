#!/usr/bin/env python3
"""IR055: linked lambda provenance, not an effect seal or optimization."""
from __future__ import annotations
import base64, hashlib, json, os, re, subprocess, tempfile
from pathlib import Path
from collections import Counter
import ci_typed_ir054_path as path
import ci_typed_ir054_effective as capture
import ci_typed_ir042_publisher as pub

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-055-PROVENANCE"
ASM_VERSION="9.9"

def build_link_agent(work):
    src=pub.base.ROOT/"tests/runtime/effective-bytecode"
    helper=work/"helper";helper.mkdir()
    classes=work/"link-classes";classes.mkdir()
    subprocess.run(["javac","--release","21","-d",str(helper),str(src/"IR055Bootstrap.java")],check=True)
    bridge=work/"bridge.jar"
    subprocess.run(["jar","cf",str(bridge),"-C",str(helper),"."],check=True)
    # Resolve an explicit diagnostic-only dependency; do not alter the mod's
    # dependencies or put ASM on the game/system classpath.
    init=work/"ir055-asm.gradle"
    init.write_text("""gradle.projectsEvaluated {
        rootProject.repositories.mavenCentral()
        rootProject.tasks.register('ir055ResolveAsm') {
            doLast {
                def dep = rootProject.dependencies.create('org.ow2.asm:asm:9.9')
                def conf = rootProject.configurations.detachedConfiguration(dep)
                conf.transitive = false
                println('IR055_ASM=' + conf.singleFile.absolutePath)
            }
        }
    }
    """)
    resolved=subprocess.run([str(pub.base.ROOT/"gradlew"),"--no-daemon","-q","-I",str(init),"ir055ResolveAsm"],
        cwd=pub.base.ROOT,text=True,capture_output=True,check=True,timeout=180)
    import shutil,zipfile
    matches=[l.split("=",1)[1] for l in resolved.stdout.splitlines() if l.startswith("IR055_ASM=")]
    assert len(matches)==1,matches
    asm=work/f"asm-{ASM_VERSION}.jar";shutil.copyfile(matches[0],asm)
    with zipfile.ZipFile(asm) as z:
        assert "org/objectweb/asm/ClassReader.class" in z.namelist()
        assert "Implementation-Version: 9.9" in z.read("META-INF/MANIFEST.MF").decode() or "Bundle-Version: 9.9" in z.read("META-INF/MANIFEST.MF").decode()
    subprocess.run(["javac","--release","21","-cp",str(asm),"-d",str(classes),str(src/"IR055LambdaAgent.java")],check=True)
    worker=work/"link-worker.jar"
    subprocess.run(["jar","cf",str(worker),"-C",str(classes),"."],check=True)
    launcher=work/"launcher-classes";launcher.mkdir()
    subprocess.run(["javac","--release","21","-d",str(launcher),str(src/"IR055AgentLauncher.java")],check=True)
    mf=work/"link.MF";mf.write_text("Manifest-Version: 1.0\nPremain-Class: IR055AgentLauncher\n\n")
    agent=work/"link.jar"
    subprocess.run(["jar","cfm",str(agent),str(mf),"-C",str(launcher),"."],check=True)
    opts=[f"-javaagent:{agent}={bridge}"]
    # Independent smoke test proves actual linkage rather than trusting the
    # class-name or bootstrap table. Two captured callbacks differ in value.
    smoke=work/"IR055Smoke.java"
    smoke.write_text('''package net.minecraft.server.commands;
public class IR055Smoke {
    static java.util.function.IntPredicate make(int x){return n->n==x;}
    public static void main(String[] args) throws Exception {
        var a=make(7);var b=make(9);
        var m=Class.forName("ir055.IR055Bootstrap",false,null).getMethod("describe",Object.class);
        String p=(String)m.invoke(null,a),q=(String)m.invoke(null,b);
        if(!a.test(7)||a.test(9)||!b.test(9)||!p.equals(q)||!p.contains("lambda$make$"))
            throw new AssertionError(p+" "+q);
        System.out.println("IR055_SMOKE "+p);
    }
}
''')
    subprocess.run(["javac","-d",str(work),str(smoke)],check=True)
    smoke_out=subprocess.run(["java",*opts,"-cp",str(work),"net.minecraft.server.commands.IR055Smoke"],check=True,text=True,capture_output=True)
    assert "IR055_SMOKE " in smoke_out.stdout,smoke_out.stdout
    (OUT/"link-smoke.txt").write_text(smoke_out.stdout+smoke_out.stderr)
    return opts,{"agent_sha256":capture.digest(agent),"bridge_sha256":capture.digest(bridge),"worker_sha256":capture.digest(worker),"asm_version":ASM_VERSION,"asm_sha256":capture.digest(asm)}

def dec(s):return base64.b64decode(s,validate=True).decode()

def parse(log,rows):
    objects={};fields=[];roots={}
    for line in log.splitlines():
        if "IR055_OBJECT " in line:
            m=re.search(r"IR055_OBJECT id=(\d+) class64=(\S+) link64=(\S+)",line);assert m,line
            i,c,l=m.groups();i=int(i);assert i not in objects
            link=dec(l);clazz=dec(c)
            parts=link.split("|")
            assert link=="unresolved" or len(parts)==10,link
            objects[i]={"class":clazz,"link":link,"linked":link!="unresolved","hidden_lambda":"$$Lambda" in clazz}
        elif "IR055_FIELD " in line:
            m=re.search(r"IR055_FIELD owner=(\d+) name64=(\S+) type64=(\S+) child=(\d+) value64=(\S*)",line);assert m,line
            i,n,t,ch,v=m.groups();fields.append({"owner":int(i),"name":dec(n),"type":dec(t),"child":int(ch),"value":dec(v)})
        elif "IR055_ROOT " in line:
            m=re.search(r"IR055_ROOT role=(\S+) identity64=(\S+) object=(\d+)",line);assert m,line
            role,identity,i=m.groups();key=(role,dec(identity));i=int(i)
            assert key not in roots or roots[key]==i
            roots[key]=i
    assert objects and roots
    assert all(r in objects for r in roots.values())
    assert all(f["owner"] in objects and (f["child"]==0 or f["child"] in objects) for f in fields)
    # Join the actual Phase-B identity strings, not hidden-class-name guesses.
    needed=set()
    for row in rows:
        needed.add(("provider",row["provider"]))
        for k in ("guardCallbacks","selectionCallbacks"):
            needed.update(tuple(item.split(":",1)) for item in row[k].split(","))
    assert needed<=roots.keys(),needed-roots.keys()
    direct={roots[k] for k in needed if objects[roots[k]]["hidden_lambda"]}
    provider={roots[k] for k in needed if k[0]=="provider"}
    assert direct and provider
    # Provider's actual access delegate, not the construction-only supplier.
    delegates={f["child"] for f in fields if f["owner"] in provider and f["name"]=="val$access" and f["child"]}
    assert len(delegates)==1,delegates
    reachable=set(roots.values())
    while True:
        more={f["child"] for f in fields if f["owner"] in reachable and f["child"]}-reachable
        if not more:break
        reachable|=more
    hidden={i for i in reachable if objects[i]["hidden_lambda"]}
    summary={"direct_hidden_objects":len(direct),"direct_linked":sum(objects[i]["linked"] for i in direct),
             "provider_delegate_linked":all(objects[i]["linked"] for i in delegates),
             "hidden_objects":len(hidden),"linked_hidden_objects":sum(objects[i]["linked"] for i in hidden),
             "unresolved_hidden":[{"id":i,**objects[i]} for i in sorted(hidden) if not objects[i]["linked"]],
             "inaccessible_fields":sum(f["value"]=="inaccessible" for f in fields),
             "structural_pairs":len(rows),"certified_pairs":0,"effect_authority":False,
             "direct_links":[{"id":i,**objects[i]} for i in sorted(direct|delegates)]}
    return {"objects":objects,"fields":fields,"roots":[{"role":k[0],"identity":k[1],"object":v} for k,v in roots.items()],"summary":summary}

def main():
    OUT.mkdir(parents=True,exist_ok=True);path.OUT=OUT
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    os.environ["FC_IR055_PROVENANCE"]="true"
    r={"status":"started","diagnostic_only":True,"effect_authority":False,"production_promotion":False}
    try:
        r["publisher"]=pub.base.original_publisher()
        with tempfile.TemporaryDirectory(prefix="ir055-") as t:
            work=Path(t)
            observer=capture.build_agent(work)
            opts,r["link_agent"]=build_link_agent(work)
            path.EXTRA+=("net/minecraft/server/permissions/LevelBasedPermissionSet",
                "net/minecraft/world/level/storage/CommandStorage$Container",
                "net/minecraft/commands/arguments/selector/EntitySelectorParser",
                "net/minecraft/commands/arguments/NbtPathArgument$NbtPath",
                "net/minecraft/server/commands/InCommandFunction",
                "net/minecraft/server/commands/data/DataCommands",
                "net/minecraft/world/scores/Scoreboard","net/minecraft/world/scores/ScoreAccess",
                "net/minecraft/world/scores/Score","net/minecraft/server/ServerScoreboard")
            r["arm"]=path.run("validated",observer,work/"definitions"," ".join(opts))
            folder=OUT/"validated"
            rows=json.loads((folder/"path.json").read_text())["rows"]
            graph=parse((folder/"ir052-original.server.log").read_text(errors="replace"),rows)
            (OUT/"provenance.json").write_text(json.dumps(graph,indent=2)+"\n")
            # Archive actual linked implementation owners, not guessed hidden names.
            pid,defs=capture.select_server(work/"definitions")
            owners={o["link"].split("|")[5].replace(".","/") for o in graph["objects"].values() if o["linked"]}
            linked_dir=OUT/"linked-owners";linked_dir.mkdir()
            linked_defs=[]
            for name in sorted(owners):
                paths=defs.get(name,[])
                if len(paths)!=1:
                    linked_defs.append({"name":name,"definitions":len(paths)});continue
                raw=paths[0]
                dump=subprocess.run(["javap","-p","-s","-c","-v",str(raw)],text=True,capture_output=True,check=True,timeout=60).stdout
                (linked_dir/(name.replace("/",".")+".javap.txt")).write_text(dump)
                linked_defs.append({"name":name,"sha256":capture.digest(raw),"definitions":1})
            r["linked_owner_definitions"]=linked_defs
            r["provenance"]=graph["summary"]
            print("IR055_SUMMARY "+json.dumps(r["provenance"]),flush=True)
        r["status"]="observed"
    except BaseException as e:
        r.update(status="invalid",error=repr(e));raise
    finally:(OUT/"results.json").write_text(json.dumps(r,indent=2)+"\n")

if __name__=="__main__":main()
