#!/usr/bin/env python3
"""IR050: exact mapped predicate and native parsed-selector identity census."""
from __future__ import annotations
import base64, hashlib, json, os, re, subprocess, zipfile
from collections import Counter, defaultdict
from pathlib import Path
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir013 import stop

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-050-SELECTORS"
CLASS="net.minecraft.commands.arguments.selector.options.EntitySelectorOptions"
METHOD="lambda$bootStrap$43"

def mapped():
    init=OUT/"classpath.gradle"
    init.write_text('gradle.projectsEvaluated { rootProject.tasks.register("ir050Classpath") { doLast { println("IR050_CP=" + rootProject.sourceSets.main.compileClasspath.asPath) } } }\n')
    raw=subprocess.run([str(pub.base.ROOT/"gradlew"),"--no-daemon","-q","-I",str(init.resolve()),"ir050Classpath"],cwd=pub.base.ROOT,text=True,capture_output=True,timeout=180,check=True)
    cp=next(s.split("=",1)[1] for s in raw.stdout.splitlines() if s.startswith("IR050_CP="))
    name=CLASS.replace(".","/")+".class"
    jars=[]
    for path in cp.split(os.pathsep):
        p=Path(path)
        if p.is_file() and zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                if name in z.namelist():
                    jars.append((p,hashlib.sha256(z.read(name)).hexdigest()))
    assert len(jars)==1,jars
    text=subprocess.run(["javap","-p","-s","-c","-classpath",str(jars[0][0]),CLASS],text=True,capture_output=True,check=True,timeout=60).stdout
    (OUT/"selector-options.javap.txt").write_text(text)
    lines=text.splitlines()
    starts=[i for i,l in enumerate(lines) if METHOD+"(" in l]
    assert len(starts)==1,starts
    i=starts[0]
    end=next((j for j in range(i+1,len(lines)) if re.match(r"  (?:private|public|protected|static)",lines[j])),len(lines))
    body="\n".join(lines[i:end])
    assert re.search(r"descriptor: .*\)Z",body),body
    report={"mapped_class_sha256":jars[0][1],"mapped_jar":jars[0][0].name,
            "method":METHOD,"body":body,"tag_membership_confirmed":"Entity.entityTags:" in body and "java/util/Set.contains:" in body}
    print("IR050_MAPPED "+json.dumps(report),flush=True)
    return report

def selectors(line):
    """Lexical inventory only: balanced bracket/quoted selector text."""
    i=0
    while i<len(line):
        if line[i]!="@" or i+1>=len(line) or line[i+1] not in "aesprn":
            i+=1;continue
        start=i;i+=2
        if i<len(line) and line[i]=="[":
            depth=1;quote=None;escaped=False;i+=1
            while i<len(line) and depth:
                c=line[i];i+=1
                if escaped:escaped=False;continue
                if quote:
                    if c=="\\":escaped=True
                    elif c==quote:quote=None
                elif c in "\"'":quote=c
                elif c=="[":depth+=1
                elif c=="]":depth-=1
            if depth:continue
        yield start,line[start:i]

def inventory(pack):
    groups=defaultdict(list)
    for fid,lines in pack.functions.items():
        if not fid.startswith("erb:"):continue
        for i,line in enumerate(lines):
            for offset,selector in selectors(line):
                if selector.startswith("@e[") and "tag=" in selector:
                    groups[(fid,selector)].append({"index":i,"offset":offset})
    pairs=[]
    for (fid,selector),sites in groups.items():
        for a,b in zip(sites,sites[1:]):
            if a["index"]==b["index"]:continue
            between=pack.functions[fid][a["index"]:b["index"]+1]
            pairs.append({"function":fid,"selector":selector,"first":a,"second":b,
                "source_interval":between,"intervening_commands":len(between)-2,
                "reuse_proven":False})
    return {"lexical_sites":sum(map(len,groups.values())),"distinct_function_selector_pairs":len(groups),
            "repeated_pairs":pairs,"lexical_only":True}

def parse(log,pack):
    begin=re.findall(r"IR050_BEGIN registered=(\d+) objects=(\d+) outside=(\d+)",log)
    assert len(begin)==1 and log.count("IR050_END invalid=0")==1, "incomplete census"
    registered,objects,outside=map(int,begin[0])
    rows=[];seen=set()
    pattern=r"IR050_SITE key=(\S+) calls=(\d+) returns=(\d+) outputs=(\d+) max=(\d+) predicates=(\d+) passes=(\d+) input64=(\S*) selector64=(\S*)"
    for m in re.finditer(pattern,log):
        key,*counts,input64,selector64=m.groups()
        assert key not in seen;seen.add(key)
        row=dict(zip(("calls","returns","outputs","max_outputs","predicates","passes"),map(int,counts)))
        assert row["calls"]==row["returns"] and row["passes"]<=row["predicates"]
        assert row["outputs"]<=row["returns"]*row["max_outputs"]
        if key!="unattributed":
            fid,index,offset=key.rsplit(":",2);index=int(index);offset=int(offset)
            line=base64.b64decode(input64).decode();selector=base64.b64decode(selector64).decode()
            assert line==pack.functions[fid][index],(key,line,pack.functions[fid][index])
            assert line[offset:offset+len(selector)]==selector,(key,selector,line)
            row.update(function=fid,index=index,offset=offset,input=line,selector=selector)
        rows.append({"key":key,**row})
    assert "unattributed" in seen and registered>0
    attributed=[r for r in rows if r["key"]!="unattributed"]
    unknown=next(r for r in rows if r["key"]=="unattributed")
    total=sum(r["predicates"] for r in rows)+outside
    assert total>0 and sum(r["predicates"] for r in attributed)>0,"no dynamic attribution"
    return {"registered_sites":registered,"selector_objects":objects,"outside_predicates":outside,
            "total_predicates":total,"attributed_predicates":sum(r["predicates"] for r in attributed),
            "unattributed":unknown,"rows":sorted(attributed,key=lambda r:-r["predicates"])}

class Boundary:
    def __init__(self,client):self.client=client
    def command(self,command):
        return self.client.command({"functioncompiler exec-census-start":"fc_ir050_census start",
                                    "functioncompiler exec-census-stop":"fc_ir050_census stop"}.get(command,command))

def main():
    OUT.mkdir(parents=True,exist_ok=True);pub.OUT=OUT
    for key in list(os.environ):
        if key.startswith("FC_"):del os.environ[key]
    r={"status":"started","production_promotion":False,"diagnostic_only":True}
    try:
        r["mapped"]=mapped()
        r["publisher"]=pub.base.original_publisher()
        raw=census.CENSUS.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
        reference=json.loads(raw)["event"]["state"]
        pack=pub.Pack("blastback",pub.base.PACK,pub.base.PIN)
        r["inventory"]=inventory(pack)
        pub.save("results",r)
        pub.base.OUT=OUT
        pub.base.options=lambda _:pub.base.DISABLED_FLAGS | {
            "FC_WRAPPER_PROBE":"false","FC_TYPED_COMPILER_PROFILE":"","FC_TYPED_IR_MODE":"",
            "FC_IR050_CENSUS":"true","FC_IR048_CENSUS":"false"}
        proc,client,log=pub.base.launch("ir050-native")
        try:
            status=client.command("functioncompiler status")
            assert "fixture_build=true" in status,status
            r["event"]=pub.event(Boundary(client),label="ir050-native",census=True)
            assert r["event"]["state"]==reference,"native restoration mismatch"
        finally:stop(proc,client,log)
        r["census"]=parse((OUT/"ir050-native.server.log").read_text(errors="replace"),pack)
        r["status"]="observed"
        print("IR050_SUMMARY "+json.dumps({k:v for k,v in r["census"].items() if k!="rows"}|{"top_sites":r["census"]["rows"][:12]}),flush=True)
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:pub.save("results",r)
if __name__=="__main__":main()
