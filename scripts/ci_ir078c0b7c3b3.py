#!/usr/bin/env python3
"""Independent-oracle qualification of the map-owned C3B3 candidate."""
import base64,csv,json,os,shutil,sys,tempfile
from pathlib import Path
import ci_ir078c0b7c3b2_active as legacy
from ir078c0b7c3b2_suite import run_selector
from ir078c0b7c3b3_agent import prepare

ROOT=legacy.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078C0B7C3B3"

def lifecycle(c,stack,window,dest):
    result=legacy.base_lifecycle(c,stack,window,dest)
    legacy.prior.switch(c,stack,"native")
    c.command("tick unfreeze")
    legacy.prior.setphase(window,"ownership_outside_campaign")
    run_selector(legacy.prior,c,"@e[type=minecraft:marker,x=0,y=64,z=0,dx=2,dy=2,dz=2]")
    sem=legacy.semantics(legacy.prior,c,window)
    mut=legacy.mutations(legacy.prior,c,window,sem)
    result["active"]={"pairs":sem["pairs"]+mut["pairs"],"semantics":sem,"mutations":mut}
    return result

def tsv(path):
    with Path(path).open(newline="") as f:return list(csv.DictReader(f,delimiter="\t"))

def verify(dest,report):
    h={r["metric"]:int(r["value"]) for r in tsv(dest/"candidate-health.tsv")}
    required=("materialized","live_add","live_remove","mutation_reconciled","query_oracle_checked",
        "actual_rejections","non_exact_fallback","fixture_cold_no_summary","fixture_same_id_cross_type_remove",
        "equal_id_distinct_operand","fixture_duplicate_failed_remove","fixture_exposure_before_query_outside_phase",
        "fixture_raw_same_size","fixture_array_replace","fixture_exception_replace","fixture_direct_bypass_restored",
        "deliberate_false_proposal_blocked","fixture_foreign_mutation","fixture_reentrant_entry",
        "fixture_building_invalidation","fixtures_complete","exposure_outside_legacy_phase",
        "fixture_pre_capture_exposure","exposure_before_capture","fixture_raw_iterator_remove",
        "fixture_live_noquery","fixture_native_implicit_exception","fixture_map_and_summary_collected")
    missing=[k for k in required if h.get(k,0)<=0]
    assert not missing,("missing candidate witnesses",missing,h)
    assert h.get("installed_mask")==3 and h.get("healthy")==1 and not h.get("errors",0),h
    assert h["actual_rejections"]>0 and h["oracle_absent"]>=h["actual_rejections"],h
    assert (dest/"candidate-errors.txt").read_text()==""
    legacy_health={r["metric"]:int(r["value"]) for r in tsv(dest/"active-health.tsv")}
    assert not legacy_health.get("errors",0),legacy_health
    assert legacy_health.get("bypass_injected")==legacy_health.get("bypass_restored")==1,legacy_health
    assert legacy_health.get("visibility_hidden",0)>0 and legacy_health.get("visibility_restored",0)>0,legacy_health
    assert legacy_health.get("no_query_control_pass",0)>0,legacy_health
    assert legacy_health.get("fake_player_created",0)>0 and legacy_health.get("fake_player_removed",0)>0,legacy_health
    assert legacy_health.get("weak_key_collected",0)>0,legacy_health
    assert legacy_health.get("custom_test_guard_pass",0)>0 and legacy_health.get("same_java_class_distinct_types",0)>0,legacy_health
    assert not legacy_health.get("fallback_oracle_mismatch",0),legacy_health
    assert int((dest/"trace-dropped.txt").read_text())==0
    traces={}
    for r in tsv(dest/"query-trace.tsv"):
        sel=base64.b64decode(r["selector_b64"]).decode()
        traces.setdefault((r["phase"],sel),[]).append(r)
    checked=[]
    pairs=report["lifecycle"]["active"]["pairs"]
    for p in pairs:
        assert p["native_count"]==p["active_count"],p
        if not p.get("trace_expected",True):continue
        n=traces.get((p["native_phase"],p["selector"]),[])
        a=traces.get((p["active_phase"],p["selector"]),[])
        assert n and len(n)==len(a),(p["name"],len(n),len(a))
        for x,y in zip(n,a):
            for f in ("returned_b64","candidates_b64","predicates","matched","returned","box_b64","native_spatial"):
                assert x[f]==y[f],(p["name"],f,x[f],y[f])
        checked.append({"name":p["name"],"rows":len(n)})
    rows={}
    for r in tsv(dest/"candidate-rows.tsv"):
        rows.setdefault((r["phase"],base64.b64decode(r["selector_b64"]).decode()),{})[r["metric"]]=int(r["value"])
    for (phase,sel),m in rows.items():
        if not phase.startswith("active_"):continue
        assert m.get("section_calls",0)==m.get("actual_rejections",0)+m.get("native_find",0),(phase,sel,m)
        assert m.get("actual_rejections",0)==m.get("oracle_absent",0),(phase,sel,m)
        if phase in ("active_negative_type","active_entity_type_tag","active_any_entity","active_nonspatial_exact","active_player_nonspatial","active_player_all","active_player_nearest"):
            assert not m.get("actual_rejections",0),(phase,m)
    absent=[m for (phase,sel),m in rows.items() if phase=="active_creeper_absent"]
    assert absent and sum(m.get("actual_rejections",0) for m in absent)>0,("no useful absent-type coverage",absent)
    mixed=[m for (phase,sel),m in rows.items() if phase=="active_marker_mixed"]
    assert mixed and sum(m.get("actual_rejections",0) for m in mixed)>0 and sum(m.get("native_find",0) for m in mixed)>0,("no mixed witness",mixed)
    # Keep conservative coverage explicit; do not require every section to be eligible.
    result={"status":"complete","health":h,"legacy_health":legacy_health,"paired_trace_checks":checked,
            "trace_disabled_pairs":[p["name"] for p in pairs if not p.get("trace_expected",True)],
            "absent_rows":absent,"mixed_rows":mixed,"active_rejection_authorized":False,"performance_claim":False}
    legacy.prior.write(dest/"candidate-verification.json",result)
    legacy.prior.write(dest/"report.json",{**report,"candidate_verification":result})
    print("C3B3",report["stack"],json.dumps(result,sort_keys=True),flush=True)

def run(stack):
    dest=OUT/stack;dest.mkdir(parents=True,exist_ok=True)
    src=Path(tempfile.mkdtemp(prefix="ir078c0b7c3b3-agent-"))
    (src/"Active.inc").write_text((ROOT/"tests/runtime/selector-active-agent/Active.inc").read_text())
    agent,helper=prepare(ROOT,src)
    legacy.lifecycle=lifecycle
    legacy.prior.lifecycle=lifecycle
    os.environ["FC_IR078C0B2_TRACE"]="true"
    runtime=ROOT/"build"/"ir078c0b7c3b3-agent-runtime"/stack
    shutil.rmtree(runtime,ignore_errors=True)
    base=legacy.prior.fixture.base
    start=base.start
    def start_with_precapture(*args,**kwargs):
        p,c,l=start(*args,**kwargs)
        try:
            pid=legacy.prior.find_server_thread(p.pid)[0]
            control=runtime/str(pid)
            assert control.is_dir(),control
            (control/"candidate-pre-capture").touch()
            c.command("execute if entity @e[type=minecraft:marker,x=0,y=64,z=0,dx=2,dy=2,dz=2]")
            assert (control/"candidate-pre-capture-done").read_text()=="ok\n"
        except Exception as e:
            # Always return the started server to the existing cleanup path.
            (dest/"pre-capture-probe-error.txt").write_text(repr(e)+"\n")
        return p,c,l
    base.start=start_with_precapture
    try:report=legacy.controlled(stack,dest,runtime,agent,helper)
    finally:base.start=start
    assert report["status"]=="complete"
    assert not (dest/"pre-capture-probe-error.txt").exists(),(dest/"pre-capture-probe-error.txt").read_text() if (dest/"pre-capture-probe-error.txt").exists() else ""
    verify(dest,report)

def summary(root):
    reports={}
    for p in Path(root).rglob("report.json"):
        r=json.loads(p.read_text())
        if "candidate_verification" in r:
            assert r["stack"] not in reports
            reports[r["stack"]]=r["candidate_verification"]
    assert set(reports)=={"lithium","lb113"},list(reports)
    assert all(r["status"]=="complete" and r["health"]["healthy"]==1 for r in reports.values())
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"summary.json").write_text(json.dumps({"status":"complete","stacks":reports,"active_rejection_authorized":False,"performance_claim":False},indent=2)+"\n")
    print("C3B3_SUMMARY",sorted(reports))

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="summary":summary(sys.argv[2])
    elif len(sys.argv)==2 and sys.argv[1] in ("lithium","lb113"):run(sys.argv[1])
    else:raise SystemExit("usage: ci_ir078c0b7c3b3.py lithium|lb113|summary raw")
