"""Explicit migration witnesses; never relabel legacy counters as common ones."""
import re
from ci_typed_ir013 import stat

G={
    "ir019_ir044_block":[0,1,2,4,5,6],
    "ir019_ir044_score":list(range(1,9)),
    "ir019_ir044_order":[2,3],
    "ir019_ir044_child":[0],
    "ir019_ir044_no_entity":[0,1],
}
T={
    "ir019_ir045_storage":[0,1,2,3,4,6],
    "ir019_ir045_order":[2,3],
    "ir019_ir045_pos":[0,1,2],
    "ir019_ir045_no_entity":[0,1],
    "ir019_ir045_copy":[0,1,3],
    "ir019_ir045_child":[0],
}
CALL=re.compile(r"function [a-z0-9_.-]+:[a-z0-9_./-]+$")
OLD=("ir043_lowered","ir043_entered","ir044_lowered","ir044_entered",
     "ir045_lowered","ir045_entered","ir048_lowered","ir048_entered")

def sites(suite,mod):
    if suite=="043":
        result={}
        for name,lines in (mod.INHERITED|mod.EXTRA).items():
            indices=[i for i,line in enumerate(lines)
                     if CALL.fullmatch(line) or
                     (line.startswith(("execute if score ","execute unless score "))
                      and " run " in line and CALL.fullmatch(line.split(" run ",1)[1]))]
            if indices:result[name]=indices
        for name,n in mod.LAYOUTS.items():
            assert len(result.get(name,[]))==n,(name,n,result.get(name))
        return result
    if suite in ("044","045"):
        result=G if suite=="044" else T
        for name,n in mod.LAYOUTS.items():assert len(result.get(name,[]))==n,(name,n)
        return result
    if suite=="048":return {name:[0] for name in mod.ROOTS if not name.endswith("_opaque")}
    return {}

def verify(c,suite,mod,row):
    expected=sites(suite,mod)
    row["migration_sites"]={}
    for name,indices in expected.items():
        layout=c.command("functioncompiler ir016 fc_ir:"+name)
        assert all(stat(layout,k)==0 for k in ("typed_calls","typed_guards","typed_stores","typed_context_calls")),layout
        assert stat(layout,"compositional")>=len(indices) and "direct_candidate=false" in layout,layout
        row["layouts"][name]=layout
        for i in indices:
            reply=c.command(f"functioncompiler coverage fc_ir:{name} {i}")
            assert "outcome=COMPOSITIONAL_PLAN" in reply,(name,i,reply)
            row["migration_sites"][f"{name}/{i}"]=reply
    opaque={
        "043":{"ir019_ir043_return":[0],"ir019_ir043_opaque":[1,2]},
        "044":{"ir019_ir044_return":[0]},
        "045":{"ir019_ir045_opaque":[3]},
        "048":{"ir019_ir048_opaque":[1]},
    }.get(suite,{})
    for name,indices in opaque.items():
        for i in indices:
            reply=c.command(f"functioncompiler coverage fc_ir:{name} {i}")
            assert "outcome=REPRESENTED_NATIVE" in reply or "outcome=OPAQUE" in reply,(name,i,reply)
            row["migration_sites"][f"{name}/{i}"]=reply
    diag=c.command("functioncompiler ir008");row["diagnostics"]=diag
    assert all(stat(diag,k)==0 for k in OLD),diag
    assert stat(diag,"direct_function_executed")==0,diag
    keys={
        "043":("ir064_call_lowered","ir064_call_entered","ir064_call_pass","ir064_call_skip",
               "ir064_call_fallbacks","ir064_call_reused","ir064_call_empty_debits","ir064_call_proofs"),
        "044":("ir061_lowered","ir061_entered","ir061_empty","ir061_ordinary","ir062_evaluated","ir063_direct"),
        "045":("ir061_lowered","ir061_entered","ir061_ordinary","ir064_store_callbacks","ir063_callbacks"),
        "048":("ir061_lowered","ir061_entered","ir061_empty","ir064_single","ir064_multi",
               "ir061_fallbacks","ir061_debits","ir061_empty_debits","ir061_modifiers",
               "ir061_multi_stages","ir061_custom","ir061_limit_errors"),
    }[suite]
    row["migration_counts"]={k:stat(diag,k) for k in keys}
    assert all(v>0 for v in row["migration_counts"].values()),row["migration_counts"]
    print("IR064_MIGRATION "+str(suite)+" sites="+str(len(expected))+
          " counters="+str(row["migration_counts"]),flush=True)
