#!/usr/bin/env python3
"""IR065 source identity census; not a timing campaign."""
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from ci_typed_ir015_fetch import fetch, fetch_bytes
from ci_typed_ir015_coverage import PINS
from run_specialization_inventory import Pack, PACKS
from ci_typed_ir013 import stop
import ci_typed_ir026_blastback as base

OUT=base.ROOT/"build/reports/COMPILER-IR-065"
ARMS=("native","validated","consolidated")
LOWERED=set("IJDGTHC")
FIELDS=("observations","predicates","native","native_lowered","native_ambiguous","region","boundary")
def flags(arm,ns):
    active=arm!="native"; new=arm=="consolidated"
    return base.DISABLED_FLAGS|{
        "FC_WRAPPER_PROBE":str(active).lower(),
        "FC_TYPED_COMPILER_PROFILE":"validated" if active else "",
        "FC_TYPED_IR_MODE":"bytecode" if active else "",
        "FC_TYPED_IR_NAMESPACE":ns if active else "",
        "FC_TYPED_IR_FUNCTION_FILTER":"",
        "FC_TYPED_IR_DIAGNOSTICS":str(active).lower(),
        "FC_TYPED_IR_CONTEXT_DISPATCH":"false",
        "FC_TYPED_IR_UNIFIED":str(new).lower(),
        "FC_TYPED_IR_COMPOSITIONAL":str(new).lower(),
        "FC_TYPED_IR_STAGE_PREDICATES":str(new).lower(),
        "FC_TYPED_IR_STAGE_TERMINALS":str(new).lower(),
        "FC_TYPED_IR_CONSOLIDATED_BOUNDARIES":str(new).lower(),
        "FC_SELECTIVE_MACRO_ARGUMENTS":"false",
        "FC_IR065_CENSUS":"true","FC_IR065_NAMESPACE":ns,
        "FC_TYPED_IR_DIRECT_FUNCTION":"false",
    }
def source(pack_name):
    spec=PACKS["spawn-animations"] if pack_name=="spawn-animations" else PINS[pack_name]
    path=Path(spec["path"])
    if pack_name=="spawn-animations":
        meta=json.loads(fetch_bytes("https://api.modrinth.com/v2/version/2Y1IwF8Y",maximum=2_000_000))
        candidates=[f for f in meta["files"] if f["filename"]==path.name]
        assert len(candidates)==1,candidates
        data=fetch_bytes(candidates[0]["url"],maximum=80_000_000)
        assert hashlib.sha256(data).hexdigest()==spec["sha256"],"Spawn Animations digest mismatch"
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    else:fetch(pack_name)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==spec["sha256"]
    return Pack(pack_name,path,spec["sha256"])
def parse(raw,ns,pack=None):
    assert raw.count("IR065_BEGIN namespace="+ns)==1
    assert raw.count("IR065_END overflow=0 conflicts=0 unsupported=0 unmapped_compiled=0")==1
    functions={};rows=[]
    for line in raw.splitlines():
        if "IR065_FUNCTION " in line:
            fields=dict(re.findall(r"(\w+)=(\S+)",line.split("IR065_FUNCTION ",1)[1]))
            assert fields["owner"] not in functions
            functions[fields["owner"]]=int(fields["entries"])
        if "IR065_SITE " in line:
            r=dict(re.findall(r"(\w+)=(\S+)",line.split("IR065_SITE ",1)[1]))
            for k in FIELDS+("index",):r[k]=int(r[k])
            r["macro"]=r["macro"]=="true";r["typed_terminal"]=r["typed_terminal"]=="true"
            r["visits"]=r["native"]+r["region"]+r["boundary"]
            rows.append(r)
    assert rows and functions
    plain=[r for r in rows if not r["macro"]]
    macro=[r for r in rows if r["macro"]]
    by_owner=Counter(r["owner"] for r in plain)
    assert all(by_owner[k]==n for k,n in functions.items()),(functions,by_owner)
    assert len({(r["owner"],r["index"]) for r in plain})==len(plain)
    assert all(r["owner"].startswith(ns+":") for r in rows)
    if pack is not None:
        # Exact owner and entry count join for plain functions; report
        # unjoined publisher templates, rather than counting them as native.
        joined=[r for r in plain if r["owner"] in pack.functions
                and len(pack.functions[r["owner"]])==functions[r["owner"]]
                and hashlib.sha256(pack.functions[r["owner"]][r["index"]].encode()).hexdigest()==r["input_sha"]]
        assert joined, "no publisher plain-source join"
    else:joined=plain
    def totals(group):
        keys=("native","native_lowered","native_ambiguous","region","boundary","visits")
        return {k:sum(r[k] for r in group) for k in keys}
    summary={"plain_source_sites":len(plain),"joined_plain_source_sites":len(joined),
             "plain_outcomes":dict(Counter(r["outcome"] for r in joined)),
             "plain_predicate_sites":sum(r["predicates"]>0 for r in joined),
             "plain_typed_terminal_sites":sum(r["typed_terminal"] for r in joined),
             "macro_position_groups":len(macro),
             "macro_identity_observations":sum(r["observations"] for r in macro),
             "macro_outcome_groups":dict(Counter(r["outcome"] for r in macro)),
             "dynamic":totals(rows),"plain_dynamic":totals(plain),"macro_dynamic":totals(macro),
             "remaining_native_by_terminal":dict(Counter({
                 root:sum(r["native"] for r in rows if r["root"]==root)
                 for root in sorted({r["root"] for r in rows})})),
             "hot_native_sites":sorted(rows,key=lambda r:-r["native"])[:40]}
    assert summary["dynamic"]["visits"]>0
    d=summary["dynamic"];numerator=d["region"]+d["boundary"]
    summary["lowered_entry_share_bounds"]=[numerator/(d["visits"]+d["native_ambiguous"]),numerator/d["visits"]]
    summary["exact_entry_denominator"]=(d["native_ambiguous"]==0)
    before=[l.split("IR065_COUNTERS_BEGIN ",1)[1] for l in raw.splitlines() if "IR065_COUNTERS_BEGIN " in l]
    after=[l.split("IR065_COUNTERS_END ",1)[1] for l in raw.splitlines() if "IR065_COUNTERS_END " in l]
    assert len(before)==len(after)==1
    return {"summary":summary,"functions":functions,"sites":rows,"runtime_deltas":deltas(before[0],after[0])}
class Boundary:
    def __init__(self,c,arm):
        self.c=c;self.arm=arm;self.before=None;self.after=None
    def command(self,command):
        if command=="functioncompiler exec-census-start":
            self.before=self.c.command("functioncompiler ir008") if self.arm!="native" else ""
            return self.c.command("fc_ir065 start")
        if command=="functioncompiler exec-census-stop":
            reply=self.c.command("fc_ir065 stop")
            self.after=self.c.command("functioncompiler ir008") if self.arm!="native" else ""
            return reply
        return self.c.command(command)
def deltas(before,after):
    a=dict(re.findall(r"\b([a-zA-Z0-9_]+)=(\d+)",before or ""))
    b=dict(re.findall(r"\b([a-zA-Z0-9_]+)=(\d+)",after or ""))
    return {k:int(b[k])-int(v) for k,v in a.items() if k in b}
def qualify(r,arm):
    r["runtime_deltas"]=r["census"]["runtime_deltas"]
    d=r["census"]["summary"]["dynamic"]
    assert d["visits"]>0
    if arm=="native":assert d["region"]==d["boundary"]==d["native_lowered"]==d["native_ambiguous"]==0,d
    else:
        m=r["runtime_deltas"]
        assert m["direct_function_executed"]==0,m
        # These counters measure executions, not CPU savings.
        keys=("ir043_entered","ir044_entered","ir045_entered","ir048_entered","ir061_entered")
        assert d["boundary"]==sum(m.get(k,0) for k in keys),(d,m)
        if arm=="consolidated":assert not any(m.get(k,0) for k in keys[:-1]),m
def blastback(pack,arm,ns):
    import ci_typed_ir042_publisher as pub
    import ci_typed_ir048_census as frozen
    base.OUT=OUT;pub.OUT=OUT;base.options=lambda _:flags(arm,ns)
    label="blastback-"+arm;p,c,l=base.launch(label)
    try:
        boundary=Boundary(c,arm)
        event=pub.event(boundary,label=label,census=True)
        assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest()==frozen.CENSUS_SHA
        assert event["state"]==json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
        r={"arm":arm,"event":event,"runtime_deltas":deltas(boundary.before,boundary.after)}
    finally:stop(p,c,l)
    r["census"]=parse((OUT/(label+".server.log")).read_text(errors="replace"),ns,pack)
    return r
def veinminer(pack,arm,ns):
    import run_veinminer_profile as vm
    import subprocess
    label="veinminer-"+arm
    dest=OUT/label;dest.mkdir(exist_ok=True)
    env=os.environ|{"FC_IR065_RUN_ARM":arm,"FC_IR065_OUTPUT":str(dest)}
    cmd=[sys.executable,str(base.ROOT/"scripts/run_veinminer_profile.py"),"--stack","fabric",
         "--compiler-mode","off","--side","4","--capture-timeout","150","--no-spark",
         "--setup-rcon-timeout-seconds","30","--startup-readiness-record",str(dest/"startup.json")]
    with (dest/"runner.log").open("w") as log:
        proc=subprocess.run(cmd,cwd=base.ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=750)
    assert proc.returncode==0, (dest/"runner.log").read_text()[-5000:]
    r=json.loads((dest/"results.json").read_text())
    assert r["valid_native_workload"] and r["work_after"]==r["work_expected"]==63
    return {"arm":arm,"event":r,"runtime_deltas":deltas(r["ir065_before"],r["ir065_after"]),
            "census":parse((dest/"server.log").read_text(errors="replace"),ns,pack)}
def main():
    name=sys.argv[1];assert name in ("blastback","veinminer","spawn-animations")
    global OUT
    OUT=OUT/name;OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pack=source(name)
    namespaces=Counter()
    for fid,lines in pack.functions.items():namespaces[fid.split(":")[0]]+=len(lines)
    ns={"blastback":"erb","veinminer":"vm"}.get(name)
    if ns is None:ns=max((n for n in namespaces if n!="minecraft"),key=namespaces.get)
    assert namespaces[ns]>0
    report={"status":"started","pack":name,"namespace":ns,"source_namespace_counts":dict(namespaces),
            "source_scope_lines":namespaces[ns],"arms":[],"performance_claim":False}
    try:
        for arm in ARMS:
            if name=="spawn-animations":
                from ci_typed_ir065_spawn import run
                r=run(pack,arm,ns,OUT,flags(arm,ns))
            else:r={"blastback":blastback,"veinminer":veinminer}[name](pack,arm,ns)
            qualify(r,arm);report["arms"].append(r)
            print("IR065_ARM "+json.dumps({"pack":name,"arm":arm,"summary":{k:v for k,v in r["census"]["summary"].items() if k!="hot_native_sites"},"runtime_deltas":r["runtime_deltas"]}),flush=True)
            (OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
        report["status"]="accepted"
    except BaseException as exc:
        report.update(status="invalid",error=repr(exc));raise
    finally:(OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
