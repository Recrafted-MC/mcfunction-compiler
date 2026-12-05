#!/usr/bin/env python3
"""Full IR061 native matrix with typed predicate stages enabled in both new arms."""
import ci_typed_ir061_compositional as prior

original=prior.options
prior.options=lambda arm: original(arm)|{
    "FC_TYPED_IR_STAGE_PREDICATES":str(arm in ("interpreter","bytecode")).lower()
}
prior.OUT=prior.base.ROOT/"build/reports/COMPILER-IR-062-INHERITED"
if __name__=="__main__":prior.main()
