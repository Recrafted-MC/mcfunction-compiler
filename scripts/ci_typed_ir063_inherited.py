#!/usr/bin/env python3
"""Retain the complete accepted IR062 predicate witnesses and native matrix."""
import ci_typed_ir062_predicates as prior
from ci_typed_ir013 import stat

original=prior.options
prior.options=lambda arm: original(arm)|{
    "FC_TYPED_IR_STAGE_TERMINALS":str(arm in ("interpreter","bytecode")).lower()
}
run=prior.run
def checked(arm):
    row=run(arm)
    if arm!="native":
        count=stat(row["diagnostics"],"ir063_direct")
        assert (count>0)==(arm in ("interpreter","bytecode")),(arm,count)
    return row
prior.run=checked
prior.OUT=prior.base.ROOT/"build/reports/COMPILER-IR-063-INHERITED"
if __name__=="__main__":prior.main()
