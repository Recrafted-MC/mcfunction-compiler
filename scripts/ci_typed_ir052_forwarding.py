#!/usr/bin/env python3
"""IR052: native forwarding boundary witness and adversarial controls; no cache."""
from __future__ import annotations
import hashlib,json,os,re,time
from collections import Counter
from types import SimpleNamespace
import ci_typed_ir051_audit_loop as loop
import ci_typed_ir050_selectors as prior
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
import ci_typed_ir013 as synthetic

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-052-FORWARDING"
ORIGINAL=loop.FOCUS
FIXTURE="fc_ir:ir052_loop"
SELECTOR="@e[type=minecraft:marker,tag=fc052_pool,tag=!fc052_done,scores={fc052_job=$(job)},limit=1]"
FUNCTIONS={
    "ir052_loop":[
        "$execute if score #budget fc_ir matches 1.. as "+SELECTOR+" at @s run function fc_ir:ir052_one",
        "$execute if score #budget fc_ir matches 1.. if entity "+SELECTOR+" run function fc_ir:ir052_loop with storage fc_ir:ir052 ctx"],
    "ir052_one":["scoreboard players remove #budget fc_ir 1","tag @s add fc052_done","scoreboard players add @s fc_ir 1"]
}
PATTERN=r"IR052_PAIR guard=(\d+) selection=(\d+) guardQueue=(\d+) callQueue=(\d+) selectionQueue=(\d+) calls=(\d+) depth=(\d+) tracer=(true|false) emptyCallback=(true|false) returnParent=(true|false) guardCallSourceSame=(true|false) callSelectionSourceSame=(true|false) resultSame=(true|false) mutated=(true|false)"

def witness(log,rows):
    queries={r["ordinal"]:r for r in rows}
    pairs=[]
    for m in re.finditer(PATTERN,log):
        vals=m.groups()
        p=dict(zip(("guard","selection","guard_queue","call_queue","selection_queue","calls","depth"),map(int,vals[:7])))
        p.update(zip(("tracer","empty_callback","return_parent","guard_call_source_same","call_selection_source_same","result_same","mutated"),(v=="true" for v in vals[7:])))
        a,b=queries[p["guard"]],queries[p["selection"]]
        assert a["index"]==1 and a["result"]!="none" and b["index"]==0
        assert p["guard_queue"]==a["queue"] and p["selection_queue"]==b["queue"]
        assert p["result_same"]==(a["result"]==b["result"])
        p["guard_result"]=a["result"];p["selection_result"]=b["result"]
        pairs.append(p)
    assert len(pairs)==len({p["guard"] for p in pairs})==sum(r["index"]==1 and r["result"]!="none" for r in rows)
    assert all(p["calls"]==1 and p["call_queue"]==p["guard_queue"]+1 and p["selection_queue"]==p["call_queue"]+1 for p in pairs)
    return pairs

def options(focus,perturb):
    return pub.base.DISABLED_FLAGS | {
        "FC_WRAPPER_PROBE":"false","FC_TYPED_COMPILER_PROFILE":"","FC_TYPED_IR_MODE":"",
        "FC_IR050_CENSUS":"true","FC_IR050_EXPANDED":"true","FC_IR050_NAMESPACES":focus.split(":")[0],
        "FC_IR051_FOCUS":focus,"FC_IR052_WITNESS":"true","FC_IR052_PERTURB":str(perturb).lower(),
        "FC_IR048_CENSUS":"false"}

def original():
    pub.OUT=OUT;pub.base.OUT=OUT;loop.FOCUS=ORIGINAL
    raw=census.CENSUS.read_bytes();assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
    pack=pub.Pack("blastback",pub.base.PACK,pub.base.PIN)
    review=loop.source_review(pack)
    # Keep the exact loop and audit child even if the bounded closure truncates.
    source={fid:pack.functions[fid] for fid in (ORIGINAL,"erb:restore/audit_one")}
    pub.base.options=lambda _:options(ORIGINAL,False)
    proc,client,log=pub.base.launch("ir052-original")
    try:
        status=client.command("functioncompiler status")
        assert "fixture_build=true" in status,status
        event=pub.event(prior.Boundary(client),label="ir052-original",census=True)
        assert event["state"]==json.loads(raw)["event"]["state"]
    finally:synthetic.stop(proc,client,log)
    text=(OUT/"ir052-original.server.log").read_text(errors="replace")
    sites,rows=loop.parse(text,pack);pairs=witness(text,rows)
    assert pairs and all(p["result_same"] and not p["mutated"] for p in pairs)
    flags=("tracer","empty_callback","return_parent","guard_call_source_same","call_selection_source_same")
    summary={"pairs":len(pairs),"flags_true":{k:sum(p[k] for p in pairs) for k in flags},
             "depth_range":[min(p["depth"] for p in pairs),max(p["depth"] for p in pairs)],
             "queue_delta_histogram":dict(Counter(p["selection_queue"]-p["guard_queue"] for p in pairs))}
    print("IR052_ORIGINAL "+json.dumps(summary),flush=True)
    return {"runtime_status":status,"event":event,"source":source,"source_review":review,"sites":sites,"queries":rows,"witnesses":pairs,"summary":summary}

def target(tag):
    return "@e[type=minecraft:marker,tag="+tag+",limit=1]"

def fixture():
    loop.FOCUS=FIXTURE;synthetic.OUT=OUT
    synthetic.FUNCTIONS=FUNCTIONS
    synthetic.options=lambda _:options(FIXTURE,True)
    pack=SimpleNamespace(functions={"fc_ir:"+k:[l.lstrip("$") for l in v] for k,v in FUNCTIONS.items()})
    proc,client,log=synthetic.start("ir052-fixture")
    def cmd(s):return client.command(s)
    def score(h):return synthetic.scalar(client,h)
    def count(selector):
        cmd("scoreboard players set #count fc_ir 0")
        cmd("execute as "+selector+" run scoreboard players add #count fc_ir 1")
        return score("#count")
    cases={}
    try:
        assert "fixture_build=true" in cmd("functioncompiler status")
        cmd("scoreboard objectives add fc052_job dummy")
        cmd("forceload add 0 0")
        deadline=time.monotonic()+40
        while count("@e[type=minecraft:marker,tag=fc052_pool]")<3:
            n=count("@e[type=minecraft:marker,tag=fc052_pool]")
            for _ in range(3-n):cmd('summon minecraft:marker 0 80 0 {Tags:["fc052_pool"]}')
            if time.monotonic()>deadline:raise AssertionError("marker fixture unavailable")
            time.sleep(.15)
        assert count("@e[type=minecraft:marker,tag=fc052_pool]")==3
        cmd("tag "+target("fc052_pool")+" add fc052_first")
        cmd("tag @e[type=minecraft:marker,tag=fc052_pool,tag=!fc052_first,limit=1] add fc052_earlier")
        cmd("tag @e[type=minecraft:marker,tag=fc052_pool,tag=!fc052_first,tag=!fc052_earlier] add fc052_later")
        for name in ("first","earlier","later"):assert count(target("fc052_"+name))==1
        for mode in ("stable","macro_binding_changed","earlier_becomes_eligible"):
            cmd("tag @e[type=minecraft:marker,tag=fc052_pool] remove fc052_done")
            cmd("scoreboard players set @e[type=minecraft:marker,tag=fc052_pool] fc_ir 0")
            cmd("scoreboard players set @e[type=minecraft:marker,tag=fc052_pool] fc052_job 1")
            cmd("scoreboard players set #budget fc_ir 2")
            if mode=="macro_binding_changed":
                cmd("scoreboard players set "+target("fc052_earlier")+" fc052_job 2")
                cmd("data modify storage fc_ir:ir052 ctx set value {job:2}")
            else:
                cmd("tag "+target("fc052_earlier")+" add fc052_done")
                cmd("data modify storage fc_ir:ir052 ctx set value {job:1}")
            if mode=="earlier_becomes_eligible":
                reply=cmd("execute as "+target("fc052_earlier")+" run fc_ir052_arm")
                assert "IR052 armed" in reply,reply
            assert "FC_EXEC started" in cmd("fc_ir050_census start")
            reply=cmd("function fc_ir:ir052_loop {job:1}")
            end=cmd("fc_ir050_census stop");assert "overflow=0" in end,end
            state={name:score(target("fc052_"+name)) for name in ("first","earlier","later")}
            state["budget"]=score("#budget")
            assert state==({"first":1,"earlier":0,"later":1,"budget":0} if mode=="stable" else
                           {"first":1,"earlier":1,"later":0,"budget":0}),(mode,state,reply)
            cases[mode]={"state":state,"reply":reply}
            if mode=="earlier_becomes_eligible":
                # Old guard entity remains a live, unaudited, job=1 candidate.
                assert count("@e[type=minecraft:marker,tag=fc052_later,tag=!fc052_done,scores={fc052_job=1}]")==1
    finally:synthetic.stop(proc,client,log)
    text=(OUT/"ir052-fixture.server.log").read_text(errors="replace")
    # Each census emits its own aggregate and trace records; witness lines
    # are emitted during execution, before the census report.
    segments=re.split(r"IR050_END invalid=0",text)
    assert len(segments)==len(cases)+1
    for (mode,case),segment in zip(cases.items(),segments):
        sites,rows=loop.parse(segment+"IR050_END invalid=0",pack)
        pairs=witness(segment,rows);assert len(pairs)==1,(mode,pairs)
        pair=pairs[0]
        assert pair["result_same"]==(mode=="stable"),(mode,pair)
        assert pair["mutated"]==(mode=="earlier_becomes_eligible"),(mode,pair)
        sel=loop.analyze(sites,rows)
        assert sel["matching_observed_pairs"]==int(mode=="stable")
        case.update(sites=sites,queries=rows,witness=pair)
    print("IR052_FIXTURES "+json.dumps({k:{"state":v["state"],"witness":v["witness"]} for k,v in cases.items()}),flush=True)
    return cases

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for key in list(os.environ):
        if key.startswith("FC_"):del os.environ[key]
    r={"status":"started","diagnostic_only":True,"production_promotion":False,"forwarding_proven":False}
    try:
        r["publisher"]=pub.base.original_publisher()
        r["original"]=original()
        pub.save("results",r)
        r["fixture"]=fixture()
        r["status"]="observed"
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:pub.save("results",r)

if __name__=="__main__":main()
