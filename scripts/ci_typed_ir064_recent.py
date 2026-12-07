#!/usr/bin/env python3
"""Keep all accepted IR063 matrices, enable consolidation in active arms."""
import sys
suite=sys.argv[1]
assert suite in ("terminals","inherited","reentrant")
if suite=="inherited":
    import ci_typed_ir063_inherited as harness
    mod=harness.prior
elif suite=="reentrant":
    import ci_typed_ir063_reentrant as mod
else:
    import ci_typed_ir063_terminals as mod
option_owner=mod.term if suite=="reentrant" else mod
original=option_owner.options
option_owner.options=lambda arm:original(arm)|{
    "FC_TYPED_IR_CONSOLIDATED_BOUNDARIES":str(arm in ("interpreter","bytecode")).lower()
}
mod.OUT=mod.base.ROOT/f"build/reports/COMPILER-IR-064-{suite.upper()}"
if __name__=="__main__":mod.main()
