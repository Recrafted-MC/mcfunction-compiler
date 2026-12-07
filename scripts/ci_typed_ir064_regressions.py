#!/usr/bin/env python3
"""Four independent real-server arms per inherited suite.
Original state assertions retained; legacy layout/counters remain checked in control.
"""
import importlib
import json
import os
import sys
from ci_typed_ir013 import stat
from ir064_checks import OLD

def main(suite):
    assert suite in ("043","044","045","047","048")
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    mod=importlib.import_module("ci_typed_ir"+suite)
    base=mod.base
    out=base.ROOT/f"build/reports/COMPILER-IR-064-{suite}"
    out.mkdir(parents=True,exist_ok=True);mod.OUT=base.OUT=out
    if suite=="043":
        base.FUNCTIONS=mod.INHERITED|mod.EXTRA;base.fixture=mod.fixture
    elif suite=="044":
        base.FUNCTIONS=mod.ROOTS|mod.EXTRA;base.fixture=mod.fixture
    elif suite=="045":
        base.FUNCTIONS=mod.ROOTS|mod.EXTRA|{"ir019_ir064_store_callback":["execute store result score #result fc_ir run data get storage fc_ir:ir045 value 1"]};base.fixture=mod.ORIGINAL_FIXTURE
    elif suite=="047":base.FUNCTIONS=mod.ROOTS
    else:base.FUNCTIONS=mod.ROOTS|mod.CHILDREN
    result={"status":"started","suite":suite,"arms":[],"production_promotion":False}
    try:
        for arm,mode in (("native","native"),("legacy_control","bytecode"),
                         ("interpreter","interpreted"),("bytecode","bytecode")):
            active=arm in ("interpreter","bytecode")
            base.options=lambda m:mod.options(m)|{
                "FC_TYPED_IR_UNIFIED":str(m!="native").lower(),
                "FC_TYPED_IR_COVERAGE":"true",
                "FC_TYPED_IR_COMPOSITIONAL":str(active).lower(),
                "FC_TYPED_IR_STAGE_PREDICATES":str(active).lower(),
                "FC_TYPED_IR_STAGE_TERMINALS":str(active).lower(),
                "FC_TYPED_IR_CONSOLIDATED_BOUNDARIES":str(active).lower(),
                "FC_TYPED_IR_DIRECT_FUNCTION":str(suite=="047").lower(),
                "FC_IR064_STORE_HARNESS":str(suite=="045").lower(),
                **({"FC_TYPED_IR_DIRECT_FUNCTION_HARNESS":"true",
                    "FC_TYPED_IR_DIRECT_FUNCTION_TOGGLE":"true"} if suite=="047" else {}),
            }
            try:
                row=mod.run(mode) if suite=="047" else mod.run(mode,migration=active,**({"extra_callback":True} if suite=="045" else {}))
            finally:
                # Preserve raw logs and partial states before the repeated
                # bytecode mode uses the same historical filename.
                for suffix in (".json",".server.log"):
                    p=out/(mode+suffix)
                    if p.exists() and mode!=arm:p.replace(out/(arm+suffix))
            row["arm"]=arm;result["arms"].append(row)
            ref=result["arms"][0]["cases"]
            assert row["cases"]==ref,(suite,arm,[(k,v,row["cases"].get(k)) for k,v in ref.items() if row["cases"].get(k)!=v][:10])
            if suite=="047":
                frozen=json.loads((base.ROOT/"tests/fixtures/compiler/ir047-native.json").read_text())
                assert ref==frozen["arms"][0]["cases"],"fresh native differs from frozen reference"
            if arm!="native":
                d=row["diagnostics"]
                assert stat(d,"direct_function_executed")==0,d
                if suite=="047":assert " direct_function=false " in d,d
                if active:assert all(stat(d,k)==0 for k in OLD),d
                else:assert stat(d,"ir061_entered")==0 and stat(d,"ir064_call_entered")==0,d
                if active and suite=="043":
                    baseline=result["arms"][1]["diagnostics"]
                    # Exact preservation of the previously qualified scalar
                    # call algorithm, not merely positive optimization counts.
                    pairs={"lowered":"lowered","entered":"entered","calls":"pass","skipped":"skip",
                           "fallbacks":"fallbacks","reused":"reused","empty_debits":"empty_debits","proofs":"proofs"}
                    row["scalar_call_comparison"]={k:[stat(baseline,"ir043_"+k),stat(d,"ir064_call_"+v)] for k,v in pairs.items()}
                    assert all(a==b for a,b in row["scalar_call_comparison"].values()),row["scalar_call_comparison"]
                if active and suite=="047":
                    baseline=result["arms"][1]["counts"]
                    assert row["counts"]==baseline,(arm,row["counts"],baseline)
            print("IR064_ARM "+json.dumps({"suite":suite,"arm":arm,"cases":len(ref),
                   "migration_sites":len(row.get("migration_sites",{})),
                   "migration_counts":row.get("migration_counts"),"scalar_call_comparison":row.get("scalar_call_comparison")}),flush=True)
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:(out/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main(sys.argv[1])
