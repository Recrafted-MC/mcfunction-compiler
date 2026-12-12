import base64,csv,json
from pathlib import Path
from ci_ir078c0b7c3b1a_shadow import write

def tsv(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def verify(dest,report):
    dest=Path(dest)
    health={r["metric"]:int(r["value"]) for r in tsv(dest/"active-health.tsv")}
    required=[
        "active_rejections","oracle_absent","oracle_validated","fallback_non_exact_test",
        "fallback_exposed","injected_live_exposure_all","injected_live_exposure_typed",
        "detached_duplicate_and_failed_remove","detached_raw_same_size_fallback",
        "detached_raw_typed_fallback","detached_array_replace_fallback",
        "detached_exception_replace_fallback","detached_off_thread_fallback","detached_reentrant_fallback",
        "detached_fixtures_complete","custom_test_guard_pass","identity_key_pair_pass",
        "weak_key_collected","no_query_control_pass","bypass_injected","bypass_restored",
        "visibility_hidden","visibility_restored","fake_player_created","fake_player_removed"
    ]
    missing=[k for k in required if health.get(k,0)<=0]
    if missing: raise AssertionError("missing active witnesses: "+repr(missing))
    if health.get("errors",0): raise AssertionError("active helper errors: "+str(health["errors"]))
    if health.get("fallback_oracle_mismatch",0):
        raise AssertionError("unsafe oracle mismatch: fallback_oracle_mismatch")
    decisions=tsv(dest/"active-decisions.tsv")
    before={x["storage_id"] for x in decisions if x["phase"]=="active_unload_before"}
    after_active={x["storage_id"] for x in decisions if x["phase"]=="active_unload_after"}
    after_native={x["storage_id"] for x in decisions if x["phase"]=="native_unload_after"}
    after=after_active|after_native
    if not before or not after:
        raise AssertionError("unload/reload did not expose section storage identity")
    storage_reused=before==after
    count_mismatch=[d for d in decisions if d["reason"]=="count_mismatch"]
    count_mismatch_n=health.get("fallback_count_mismatch",0)
    expected_mismatch_phases={"active_bypass_typed"}
    if storage_reused:
        expected_mismatch_phases.add("active_unload_after")
        unload_mismatch=[d for d in count_mismatch if d["phase"]=="active_unload_after"]
        if len(unload_mismatch)!=1 or unload_mismatch[0]["storage_id"] not in before:
            raise AssertionError("reused section storage did not safely detect the stale post-reload count")
    elif any(d["phase"]=="active_unload_after" for d in count_mismatch):
        raise AssertionError("new section storage unexpectedly reported stale pre-unload counts")
    if (count_mismatch_n!=len(expected_mismatch_phases) or
        len(count_mismatch)!=len(expected_mismatch_phases) or
        {d["phase"] for d in count_mismatch}!=expected_mismatch_phases or
        health.get("bypass_injected",0)!=1 or health.get("bypass_restored",0)!=1):
        raise AssertionError("unexpected count mismatch outside the bypass and conditional reused-storage reload fixtures")
    order_mismatch=[d for d in decisions if d["reason"]=="order"]
    if health.get("fallback_order",0) and not (
        health.get("fallback_order",0)==len(order_mismatch) and
        all(d["phase"]=="active_bypass_typed" for d in order_mismatch) and
        health.get("bypass_injected",0)==1 and health.get("bypass_restored",0)==1
    ):
        raise AssertionError("unexpected order mismatch outside the injected-and-restored bypass fixture")
    if health["active_rejections"]!=health["oracle_absent"]:
        raise AssertionError("active rejection not independently proven absent")
    traces=tsv(dest/"query-trace.tsv")
    by_phase={}
    for r in traces:
        try: selector=base64.b64decode(r["selector_b64"]).decode()
        except Exception: selector=""
        by_phase.setdefault((r["phase"],selector),[]).append(r)
    pairs=report["lifecycle"]["active"]["pairs"]
    trace_checks=[]
    for p in pairs:
        if not p.get("trace_expected",True): continue
        n=by_phase.get((p["native_phase"],p["selector"]),[])
        a=by_phase.get((p["active_phase"],p["selector"]),[])
        if not n or len(n)!=len(a):
            raise AssertionError(f"{p['name']}: trace cardinality {len(n)}/{len(a)}")
        for index,(native_row,active_row) in enumerate(zip(n,a)):
            for field in ("returned_b64","candidates_b64","predicates","matched","returned","box_b64","native_spatial"):
                if native_row.get(field)!=active_row.get(field):
                    raise AssertionError(f"{p['name']} trace {index}: native/active mismatch {field}")
        trace_checks.append({"name":p["name"],"trace_rows":len(n)})
    rows=tsv(dest/"active-rows.tsv")
    rowmap={}
    for r in rows:
        selector=base64.b64decode(r["selector_b64"]).decode()
        rowmap.setdefault((r["phase"],selector),{})[r["metric"]]=int(r["value"])
    for (phase,selector),m in rowmap.items():
        if phase.startswith("active_"):
            calls=m.get("active_section_calls",0)
            if calls and calls!=m.get("active_rejections",0)+m.get("native_find_calls",0):
                raise AssertionError(f"{phase}: section decision accounting mismatch {m}")
    absent=[m for (ph,sel),m in rowmap.items() if ph=="active_creeper_absent"]
    if not absent: raise AssertionError("absent-type active trace missing")
    m=absent[0]
    if m.get("active_rejections",0)!=m.get("active_section_calls",0):
        raise AssertionError("not every absent-type section was skipped")
    for k in ("native_find_calls","native_try_cast_calls","native_aabb_calls","native_consumer_calls","native_abort_checks"):
        if m.get(k,0): raise AssertionError("absent type executed native work: "+k)
    for phase in ("active_negative_type","active_entity_type_tag","active_any_entity"):
        rows_for_phase=[m for (ph,sel),m in rowmap.items() if ph==phase]
        if not rows_for_phase or sum(x.get("active_rejections",0) for x in rows_for_phase):
            raise AssertionError("unsupported selector was actively rejected: "+phase)
    marker_sel=next(p["selector"] for p in pairs if p["name"]=="marker_mixed")
    native_marker=rowmap.get(("native_marker_mixed",marker_sel),{})
    active_marker=rowmap.get(("active_marker_mixed",marker_sel),{})
    if active_marker.get("active_rejections",0)<1 or active_marker.get("native_find_calls",0)<1:
        raise AssertionError("mixed-section query did not both reject absent and traverse present section")
    if native_marker.get("native_consumer_calls",0)!=active_marker.get("native_consumer_calls",0):
        raise AssertionError("active rejection changed matching consumer invocations")
    limit_sel=next(p["selector"] for p in pairs if p["name"]=="marker_limit1")
    limit_decisions=[]
    for d in tsv(dest/"active-decisions.tsv"):
        if d["phase"]=="active_marker_limit1" and base64.b64decode(d["selector_b64"]).decode()==limit_sel:
            limit_decisions.append(d["reason"])
    if "exact_absent" not in limit_decisions or "present" not in limit_decisions or limit_decisions.index("exact_absent")>limit_decisions.index("present"):
        raise AssertionError("limit=1 did not continue from an absent section to the later present section: "+repr(limit_decisions))
    for phase in ("active_nonspatial_exact","active_player_nonspatial","active_player_all","active_player_nearest"):
        rows_for_phase=[m for (ph,sel),m in rowmap.items() if ph==phase]
        if sum(x.get("active_section_calls",0) for x in rows_for_phase):
            raise AssertionError("nonspatial/player list path entered section hook: "+phase)
    mutations=tsv(dest/"active-mutations.tsv")
    for phase in ("move_x_pos","move_y_pos","move_z_pos","move_x_neg","move_y_neg","move_z_neg","move_dimension_to_nether","move_dimension_to_overworld"):
        mm=[x for x in mutations if x["phase"]==phase and "marker" in x["type"]]
        if not any(int(x["base_delta"])<0 for x in mm) or not any(int(x["base_delta"])>0 for x in mm):
            raise AssertionError(f"{phase}: expected paired remove/add: {mm}")
        if any(x["valid"]!="true" for x in mm):
            raise AssertionError(f"{phase}: mutation reconciliation invalid: {mm}")
    if [x for x in mutations if x["phase"]=="move_same" and "marker" in x["type"]]:
        raise AssertionError("same-section motion unexpectedly changed membership")
    report["active_verification"]={
        "health":health,"paired_trace_checks":trace_checks,
        "active_rows":len(rows),"mutation_rows":len(mutations),
        "storage_ids_before_reload":sorted(before),"storage_ids_after_reload":sorted(after),
        "storage_reused_across_reload":storage_reused,
        "stale_count_fallback_on_reused_storage":storage_reused
    }
    write(dest/"active-verification.json",report["active_verification"])
    write(dest/"report.json",report)
    return report
