#!/usr/bin/env python3
"""IR051: actual native audit-loop query order and cost, source/mapped legality audit."""
from __future__ import annotations
import base64, hashlib, json, os, re, statistics, subprocess, zipfile
from collections import Counter, defaultdict, deque
from pathlib import Path
import ci_typed_ir050_selectors as prior
import ci_typed_ir050_expanded as expanded
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir013 import stop

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-051-AUDIT-LOOP"
FOCUS="erb:restore/audit_loop_macro"
CLASSES=(
    "net.minecraft.commands.arguments.selector.EntitySelector",
    "net.minecraft.commands.arguments.selector.options.EntitySelectorOptions",
    "net.minecraft.server.level.ServerLevel",
    "net.minecraft.world.level.entity.EntityLookup",
    "net.minecraft.world.level.entity.LevelEntityGetterAdapter",
    "net.minecraft.commands.execution.tasks.BuildContexts",
    "net.minecraft.commands.execution.tasks.CallFunction",
    "net.minecraft.commands.execution.ExecutionContext",
    "net.minecraft.commands.execution.CommandQueueEntry",
    "net.minecraft.commands.functions.MacroFunction",
    "net.minecraft.server.commands.ExecuteCommand",
    "net.minecraft.server.commands.FunctionCommand",
)

def mapped():
    init=OUT/"classpath.gradle"
    init.write_text('gradle.projectsEvaluated { rootProject.tasks.register("ir051Classpath") { doLast { println("IR051_CP=" + rootProject.sourceSets.main.compileClasspath.asPath) } } }\n')
    raw=subprocess.run([str(pub.base.ROOT/"gradlew"),"--no-daemon","-q","-I",str(init.resolve()),"ir051Classpath"],cwd=pub.base.ROOT,text=True,capture_output=True,timeout=180,check=True)
    cp=next(s.split("=",1)[1] for s in raw.stdout.splitlines() if s.startswith("IR051_CP="))
    hashes={}
    for clazz in CLASSES:
        name=clazz.replace(".","/")+".class"
        found=[]
        for path in cp.split(os.pathsep):
            p=Path(path)
            if p.is_file() and zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    if name in z.namelist():found.append((p,hashlib.sha256(z.read(name)).hexdigest()))
        assert len(found)==1,(clazz,found)
        p,digest=found[0]
        text=subprocess.run(["javap","-p","-s","-c","-classpath",str(p),clazz],text=True,capture_output=True,check=True,timeout=60).stdout
        (OUT/(clazz.rsplit(".",1)[-1]+".javap.txt")).write_text(text)
        hashes[clazz]={"class_sha256":digest,"jar":p.name}
    return hashes

CALL=re.compile(r"\bfunction\s+([a-z0-9_.-]+:[a-z0-9_./-]+)(?=\s|$)")
def source_review(pack):
    root=pack.functions[FOCUS]
    assert len(root)>=2 and "audit_one" in root[0] and FOCUS in root[1]
    a=[s for _,s in prior.selectors(root[0]) if s.startswith("@e[")]
    b=[s for _,s in prior.selectors(root[1]) if s.startswith("@e[")]
    assert len(a)==len(b)==1 and a==b and "limit=1" in a[0],(a,b)
    pending=deque([FOCUS,"erb:restore/audit_one"]); seen=set(); bodies={}; missing=set(); truncated=False
    while pending:
        fid=pending.popleft()
        if fid in seen:continue
        if len(seen)>=128:truncated=True;break
        seen.add(fid)
        if fid not in pack.functions:missing.add(fid);continue
        lines=pack.functions[fid]
        bodies[fid]=[{"index":i,"input":line,"barrier":expanded.barrier(line),
                      "static_callees":CALL.findall(line)} for i,line in enumerate(lines)]
        for line in lines:
            pending.extend(CALL.findall(line))
    return {"root":FOCUS,"same_lexical_selector":a[0],"functions":bodies,
            "unresolved_static_callees":sorted(missing),"bounded_closure_truncated":truncated,
            "dynamic_calls_or_tags_not_resolved":True,"purity_proven":False}

def parse(log,pack):
    # Reuse the expanded source join, but the focused run intentionally does
    # not retain unknown identity objects; their aggregate stays separate.
    head=re.findall(r"IR051_TRACE count=(\d+) overflow=(\d+)",log)
    assert len(head)==1 and log.count("IR050_END invalid=0")==1
    expected,overflow=map(int,head[0]);assert overflow==0
    site_rows={}
    pattern=r"IR050_SITE key=(\S+) calls=(\d+) returns=(\d+) outputs=(\d+) max=(\d+) predicates=(\d+) passes=(\d+) input64=(\S*) selector64=(\S*) adapter64=(\S*)"
    for m in re.finditer(pattern,log):
        key,*counts,input64,selector64,adapter64=m.groups()
        assert key not in site_rows
        calls,returns,outputs,maxout,predicates,passes=map(int,counts)
        assert calls==returns and passes<=predicates and outputs<=calls*maxout
        if not key.startswith("macro|"+FOCUS+":"):continue
        _,position,digest=key.split("|")
        fid,index,offset=position.rsplit(":",2);index=int(index);offset=int(offset)
        line,selector=map(expanded.decode,(input64,selector64))
        assert hashlib.sha256(line.encode()).hexdigest()==digest
        assert line[offset:offset+len(selector)]==selector
        assert expanded.template_match(pack.functions[fid][index],line),(key,line)
        if not selector.startswith("@e["):continue
        assert index in (0,1) and maxout<=1
        site_rows[key]={"index":index,"input":line,"selector":selector,"calls":calls,"outputs":outputs,"predicates":predicates}
    assert {r["index"] for r in site_rows.values()}=={0,1}
    rows=[]
    for ordinal,queue,key,n,result,source in re.findall(r"IR051_QUERY ordinal=(\d+) queue=(\d+) key=(\S+) predicates=(\d+) result=(\S+) source64=(\S+)",log):
        assert key in site_rows,key
        rows.append({"ordinal":int(ordinal),"queue":int(queue),"key":key,"index":site_rows[key]["index"],
                     "predicates":int(n),"result":result,"source":expanded.decode(source)})
    assert len(rows)==expected and [r["ordinal"] for r in rows]==list(range(1,expected+1))
    assert all(r["queue"]>0 for r in rows)
    assert all(a["queue"]<=b["queue"] for a,b in zip(rows,rows[1:]))
    assert sum(r["calls"] for r in site_rows.values())==len(rows)
    for k,s in site_rows.items():
        own=[r for r in rows if r["key"]==k]
        assert len(own)==s["calls"]
        assert sum(r["predicates"] for r in own)==s["predicates"]
        assert sum(r["result"]!="none" for r in own)==s["outputs"]
    return site_rows,rows

def analyze(sites,rows):
    by_index={}
    for index in (0,1):
        group=[r for r in rows if r["index"]==index]
        assert group
        costs=[r["predicates"] for r in group]
        cuts=[]
        for i in range(10):
            subset=costs[i*len(costs)//10:(i+1)*len(costs)//10]
            if subset:cuts.append({"calls":len(subset),"mean_predicates":statistics.mean(subset),"min":min(subset),"max":max(subset)})
        by_index[str(index)]={"calls":len(costs),"sum_predicates":sum(costs),"min":min(costs),
            "median":statistics.median(costs),"max":max(costs),"execution_order_deciles":cuts}
    pairs=[];reasons=Counter()
    for a,b in zip(rows,rows[1:]):
        if a["index"]!=1 or a["result"]=="none":continue
        if b["index"]!=0:reasons["next_not_selection"]+=1;continue
        same_selector=sites[a["key"]]["selector"]==sites[b["key"]]["selector"]
        same_source=a["source"]==b["source"]
        same_result=a["result"]==b["result"]
        pairs.append({"guard":a["ordinal"],"selection":b["ordinal"],"queue_delta":b["queue"]-a["queue"],
                      "same_selector_text":same_selector,"same_observed_context":same_source,"same_result_uuid":same_result,
                      "selection_predicates":b["predicates"]})
    matches=[p for p in pairs if p["same_selector_text"] and p["same_observed_context"] and p["same_result_uuid"]]
    return {"sites":by_index,"successful_guards":sum(r["index"]==1 and r["result"]!="none" for r in rows),
            "adjacent_trace_guard_selection_pairs":len(pairs),"matching_observed_pairs":len(matches),
            "other_pair_outcomes":dict(reasons),"queue_delta_histogram":dict(Counter(p["queue_delta"] for p in pairs)),
            "matching_selection_predicates":sum(p["selection_predicates"] for p in matches),
            "unique_successful_selection_uuids":len({r["result"] for r in rows if r["index"]==0 and r["result"]!="none"}),
            "pairs":pairs,"reuse_proven":False,
            "interpretation":"Matching observed UUID/context is not a legality proof; queue entries and callbacks can change selection state or macro bindings."}

def main():
    OUT.mkdir(parents=True,exist_ok=True);pub.OUT=OUT
    for key in list(os.environ):
        if key.startswith("FC_"):del os.environ[key]
    r={"status":"started","diagnostic_only":True,"production_promotion":False}
    try:
        r["mapped"]=mapped()
        r["publisher"]=pub.base.original_publisher()
        raw=census.CENSUS.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
        reference=json.loads(raw)["event"]["state"]
        pack=pub.Pack("blastback",pub.base.PACK,pub.base.PIN)
        r["source_review"]=source_review(pack)
        pub.save("results",r)
        pub.base.OUT=OUT
        pub.base.options=lambda _:pub.base.DISABLED_FLAGS | {
            "FC_WRAPPER_PROBE":"false","FC_TYPED_COMPILER_PROFILE":"","FC_TYPED_IR_MODE":"",
            "FC_IR050_CENSUS":"true","FC_IR050_EXPANDED":"true","FC_IR050_NAMESPACES":"erb",
            "FC_IR051_FOCUS":FOCUS,"FC_IR048_CENSUS":"false"}
        proc,client,log=pub.base.launch("ir051-native")
        try:
            assert "fixture_build=true" in client.command("functioncompiler status")
            r["event"]=pub.event(prior.Boundary(client),label="ir051-native",census=True)
            assert r["event"]["state"]==reference,"native restoration mismatch"
        finally:stop(proc,client,log)
        sites,rows=parse((OUT/"ir051-native.server.log").read_text(errors="replace"),pack)
        r["sites"]=sites;r["queries"]=rows;r["analysis"]=analyze(sites,rows)
        r["status"]="observed"
        print("IR051_SUMMARY "+json.dumps({k:v for k,v in r["analysis"].items() if k!="pairs"}),flush=True)
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:pub.save("results",r)

if __name__=="__main__":main()
