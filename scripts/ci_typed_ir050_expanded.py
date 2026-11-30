#!/usr/bin/env python3
"""IR050 Phase B: broaden source attribution; screen shared traversal, no optimization."""
from __future__ import annotations
import base64, hashlib, json, os, re
from collections import Counter, defaultdict
import ci_typed_ir050_selectors as prior
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir013 import stop

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-050-EXPANDED"

def decode(s):return base64.b64decode(s,validate=True).decode()

def template_match(template,expanded):
    # Matching an instantiated input at the original index is evidence of
    # source correspondence, not a reconstructed macro parameter binding.
    # Pack.command_lines normalizes away the leading macro marker.
    if template.startswith("$") and not template.startswith("$("):
        template=template[1:].lstrip()
    parts=re.split(r"\$\([^)]+\)",template)
    if len(parts)<2:return template==expanded
    return re.fullmatch(".*".join(map(re.escape,parts)),expanded) is not None

def parse(log,pack):
    begin=re.findall(r"IR050_BEGIN registered=(\d+) objects=(\d+) outside=(\d+)",log)
    expanded=re.findall(r"IR050_EXPANDED overflow=(\d+) unknownObjects=(\d+)",log)
    assert len(begin)==len(expanded)==1 and log.count("IR050_END invalid=0")==1
    registered,objects,outside=map(int,begin[0])
    overflow,unknown_objects=map(int,expanded[0])
    assert overflow==0,"identity retention cap exceeded"
    seen=set();rows=[];unknown=None
    pattern=r"IR050_SITE key=(\S+) calls=(\d+) returns=(\d+) outputs=(\d+) max=(\d+) predicates=(\d+) passes=(\d+) input64=(\S*) selector64=(\S*) adapter64=(\S*)"
    for m in re.finditer(pattern,log):
        key,*counts,input64,selector64,adapter64=m.groups()
        assert key not in seen;seen.add(key)
        row=dict(zip(("calls","returns","outputs","max_outputs","predicates","passes"),map(int,counts)))
        assert row["calls"]==row["returns"] and row["passes"]<=row["predicates"]
        assert row["outputs"]<=row["returns"]*row["max_outputs"]
        if key=="unattributed":
            unknown=row
            continue
        macro=key.startswith("macro|")
        if macro:
            _,keypos,digest=key.split("|")
        else:keypos=key
        fid,index,offset=keypos.rsplit(":",2);index=int(index);offset=int(offset)
        line,selector,adapter=map(decode,(input64,selector64,adapter64))
        assert fid in pack.functions and line[offset:offset+len(selector)]==selector,(key,line)
        source=pack.functions[fid]
        template=source[index] if index<len(source) else None
        exact=template is not None and template_match(template,line)
        if macro:assert hashlib.sha256(line.encode()).hexdigest()==digest,key
        else:assert exact,(key,template,line)
        rows.append(row|{"key":key,"function":fid,"index":index,"offset":offset,
            "input":line,"selector":selector,"adapter":adapter,"origin":"macro" if macro else "static",
            "template_at_index":template,"template_position_matches":exact})
    assert unknown is not None and registered>0 and len(rows)<=registered
    origins=[{"predicates":int(n),"first_observed_stack":decode(s)}
             for n,s in re.findall(r"IR050_UNKNOWN_ORIGIN predicates=(\d+) firstStack64=(\S*)",log)]
    assert sum(r["predicates"] for r in origins)==unknown["predicates"]
    total=sum(r["predicates"] for r in rows)+unknown["predicates"]+outside
    assert total>0
    groups=Counter();adapters=Counter();functions=Counter();macro_unmatched=0
    for row in rows:
        n=row["predicates"]
        groups[(row["function"].split(":")[0],row["origin"])]+=n
        adapters[row["adapter"]]+=n
        functions[row["function"]]+=n
        if row["origin"]=="macro" and not row["template_position_matches"]:macro_unmatched+=n
    return {"registered":registered,"objects":objects,"unknown_objects":unknown_objects,
            "total_predicates":total,"outside_predicates":outside,"unattributed":unknown,
            "attributed_predicates":sum(r["predicates"] for r in rows),
            "macro_predicates_without_template_index_match":macro_unmatched,
            "by_namespace_origin":[{"namespace":k[0],"origin":k[1],"predicates":v} for k,v in groups.most_common()],
            "by_adapter":dict(adapters.most_common()),"top_functions":functions.most_common(20),
            "unknown_first_stack_groups":sorted(origins,key=lambda r:-r["predicates"]),
            "rows":sorted(rows,key=lambda r:-r["predicates"])}

# Broad global marker scan candidate. Decline positional/sort/limit etc.
# This is a lexical candidate screen, not a semantic proof.
def marker_selector(selector):
    match=re.fullmatch(r"@e\[type=minecraft:marker,tag=([A-Za-z0-9_.+-]+)(?:,tag=!?[A-Za-z0-9_.+-]+)*(?:,scores=\{[^{}]+\})?\]",selector)
    return match.group(1) if match else None

def barrier(line):
    if "$(" in line or line.startswith("$"):return "macro"
    if re.search(r"\b(?:function|return|schedule)\b",line):return "opaque-call-or-control"
    if re.search(r"(?:^| run )(?:tag|summon|kill|tp|teleport|ride|data|execute|setblock|fill|clone)\b",line):
        return "entity-world-or-context-effect"
    if re.search(r"(?:^| run )scoreboard\b",line):return "score-write-feedback-reentrancy"
    return "unclassified-observable-boundary"

def screen(rows,pack):
    totals=Counter();calls=Counter()
    for r in rows:
        if r["origin"]!="static" or not r["predicates"] or not marker_selector(r["selector"]):continue
        k=(r["function"],r["index"],r["selector"])
        totals[k]+=r["predicates"];calls[k]+=r["calls"]
    grouped=defaultdict(list)
    for k in totals:grouped[k[0]].append(k)
    pairs=[]
    for fid,keys in grouped.items():
        keys.sort(key=lambda k:(k[1],k[2]))
        for a,b in zip(keys,keys[1:]):
            if a[1]==b[1] or a[2]==b[2] or marker_selector(a[2])==marker_selector(b[2]):continue
            interval=pack.functions[fid][a[1]:b[1]+1]
            pairs.append({"function":fid,"first_index":a[1],"second_index":b[1],
                "first_selector":a[2],"second_selector":b[2],
                "first_predicates":totals[a],"second_predicates":totals[b],
                "first_calls":calls[a],"second_calls":calls[b],
                "source_interval":interval,"barriers":[barrier(line) for line in interval[:-1]],
                "paired_predicate_exposure":min(totals[a],totals[b]),"reuse_proven":False})
    pairs.sort(key=lambda r:-r["paired_predicate_exposure"])
    return {"candidate_sites":len(totals),"distinct_tag_pairs":len(pairs),
            "sum_pair_min_predicates_not_savings":sum(r["paired_predicate_exposure"] for r in pairs),
            "pairs":pairs,"lexical_only":True,
            "interpretation":"Counts do not prove shared candidate sets, dynamic pairing, or removable CPU; all command boundaries observable."}

def main():
    OUT.mkdir(parents=True,exist_ok=True);pub.OUT=OUT;prior.OUT=OUT
    for key in list(os.environ):
        if key.startswith("FC_"):del os.environ[key]
    r={"status":"started","diagnostic_only":True,"production_promotion":False}
    try:
        r["mapped"]=prior.mapped()
        assert r["mapped"]["tag_membership_confirmed"]
        r["publisher"]=pub.base.original_publisher()
        raw=census.CENSUS.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
        reference=json.loads(raw)["event"]["state"]
        pack=pub.Pack("blastback",pub.base.PACK,pub.base.PIN)
        namespaces=sorted({fid.split(":")[0] for fid in pack.functions})
        r["namespaces"]=namespaces
        pub.save("results",r)
        pub.base.OUT=OUT
        pub.base.options=lambda _:pub.base.DISABLED_FLAGS | {
            "FC_WRAPPER_PROBE":"false","FC_TYPED_COMPILER_PROFILE":"","FC_TYPED_IR_MODE":"",
            "FC_IR050_CENSUS":"true","FC_IR050_EXPANDED":"true","FC_IR050_NAMESPACES":",".join(namespaces),
            "FC_IR048_CENSUS":"false"}
        proc,client,log=pub.base.launch("ir050-expanded-native")
        try:
            assert "fixture_build=true" in client.command("functioncompiler status")
            r["event"]=pub.event(prior.Boundary(client),label="ir050-expanded-native",census=True)
            assert r["event"]["state"]==reference,"native restoration mismatch"
        finally:stop(proc,client,log)
        r["census"]=parse((OUT/"ir050-expanded-native.server.log").read_text(errors="replace"),pack)
        r["shared_traversal_screen"]=screen(r["census"]["rows"],pack)
        r["status"]="observed"
        print("IR050_EXPANDED_SUMMARY "+json.dumps({k:v for k,v in r["census"].items() if k not in ("rows","unknown_first_stack_groups")}|{"top_sites":r["census"]["rows"][:12],"top_unknown_origins":r["census"]["unknown_first_stack_groups"][:5]}),flush=True)
        print("IR050_TRAVERSAL_SCREEN "+json.dumps({k:v for k,v in r["shared_traversal_screen"].items() if k!="pairs"}|{"top_pairs":r["shared_traversal_screen"]["pairs"][:8]}),flush=True)
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:pub.save("results",r)

if __name__=="__main__":main()
