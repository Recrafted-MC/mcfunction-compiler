#!/usr/bin/env python3
"""Run inherited native semantic matrices against unified interpreter/ASM.
Each suite is isolated in its own CI job/process. Keep original case assertions.
"""
import importlib
import json
import os
import sys

def main(suite):
    assert suite in ("043","044","045","047","048"),suite
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    mod=importlib.import_module("ci_typed_ir"+suite)
    base=mod.base
    out=base.ROOT/f"build/reports/COMPILER-IR-060-REGRESSION-{suite}"
    out.mkdir(parents=True,exist_ok=True)
    mod.OUT=base.OUT=out
    if suite=="043":
        base.FUNCTIONS=mod.INHERITED|mod.EXTRA
        base.fixture=mod.fixture
    elif suite=="044":
        base.FUNCTIONS=mod.ROOTS|mod.EXTRA
        base.fixture=mod.fixture
    elif suite=="045":
        base.FUNCTIONS=mod.ROOTS|mod.EXTRA
        base.fixture=mod.ORIGINAL_FIXTURE
    elif suite=="047":
        base.FUNCTIONS=mod.ROOTS
    else:
        base.FUNCTIONS=mod.ROOTS|mod.CHILDREN
    base.options=lambda mode: mod.options(mode)|{
        "FC_TYPED_IR_UNIFIED":str(mode!="native").lower(),
        "FC_TYPED_IR_COVERAGE":"true",
        "FC_TYPED_IR_DIRECT_FUNCTION":str(suite=="047").lower(),
        **({"FC_TYPED_IR_DIRECT_FUNCTION_HARNESS":"true",
            "FC_TYPED_IR_DIRECT_FUNCTION_TOGGLE":"true"} if suite=="047" else {}),
    }
    # Preserve all original fixture assertions. Additional H stage witness
    # verifies that second-stage node names are normalized in the common plan.
    start=base.start
    coverage={}
    def checked_start(mode):
        p,c,l=start(mode)
        try:
            if mode!="native":
                if suite=="047":
                    d=c.command("functioncompiler ir008")
                    assert " direct_function=false " in d and " direct_function_executed=0 " in d,d
                summary=c.command("functioncompiler coverage")
                assert "IR060 cumulative" in summary and "source_lines=0 " not in summary,summary
                coverage[mode]={"summary":summary}
                if suite=="048":
                    checks={"at":"CONTEXT,CONTEXT,RUN","before":"CONDITION,CONTEXT,CONTEXT,RUN",
                            "after":"CONTEXT,CONDITION,RUN"}
                    for name,stages in checks.items():
                        reply=c.command(f"functioncompiler coverage fc_ir:{mod.P}{name} 0")
                        assert f"stages={stages} " in reply and "outcome=NATIVE_CONTEXT_PLAN" in reply,reply
                        coverage[mode][name]=reply
            return p,c,l
        except BaseException:
            base.stop(p,c,l)
            raise
    base.start=checked_start
    result={"status":"started","suite":suite,"arms":[],"coverage":coverage,"production_promotion":False}
    try:
        for mode in ("native","interpreted","bytecode"):
            row=mod.run(mode);result["arms"].append(row)
            if suite=="047" and mode!="native":
                d=row["diagnostics"]
                assert " direct_function=false " in d and " direct_function_executed=0 " in d,d
            ref=result["arms"][0]["cases"]
            diffs={k:{"native":v,"actual":row["cases"].get(k)} for k,v in ref.items() if row["cases"].get(k)!=v}
            assert row["cases"]==ref,(suite,mode,list(diffs.items())[:10])
            if suite=="047":
                frozen=json.loads((base.ROOT/"tests/fixtures/compiler/ir047-native.json").read_text())
                assert ref==frozen["arms"][0]["cases"],"fresh reference differs from frozen IR047"
            print("IR060_REGRESSION "+json.dumps({"suite":suite,"mode":mode,"cases":len(ref)}),flush=True)
        result["status"]="accepted"
    except BaseException as e:
        result.update(status="invalid",error=repr(e));raise
    finally:
        (out/"results.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main(sys.argv[1])
