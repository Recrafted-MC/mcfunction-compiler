# IR-051 — Selector-aware recursive audit loop legality

**Status:** Targeted diagnostic implemented; native trace pending. No optimization.

IR050 Phase B identified two selectors in erb:restore/audit_loop_macro totaling 65,570,182 of 135,967,242 tag predicate evaluations (48.225%). The audit child mutates erb.audit_done, so reusing the selection across the child is invalid. The guard and next selection are a distinct candidate. IR050 evidence is permanently archived (88/88).

Phase A preregistration: exact pinned publisher, native execution and frozen restoration oracle, production/fixture JAR audits. Inspect actual Loom classpath with javap and hash each class: EntitySelector, EntitySelectorOptions, ServerLevel, EntityLookup, LevelEntityGetterAdapter, BuildContexts, CallFunction, ExecutionContext, CommandQueueEntry, MacroFunction, ExecuteCommand, FunctionCommand. Retain mapped output only in raw evidence. Record full normalized source bodies and a bounded static callee closure (128 functions); unresolved dynamic calls and tags remain opaque. Review traversal, arbitrary limit/early termination, native queue order, macro expansion and command semantics. No engine hooks in production.

Focused fixture observer registers actual macro identity only for the selected function. At each @e query collect source dimension, position, rotation, source entity UUID, actual result UUID or empty, tag predicate count and monotonically increasing native queue-entry ordinal. Retain at most 30,000 query records, zero overflow. No selector modification, snapshots, index or cache. Require trace count and per-site aggregate conservation, exact expanded-source digest and normalized template correspondence, successful exact restoration, balanced scopes. Same selector text, observed source and returned UUID between consecutive successful guard and next selection constitute only a trace agreement, not causal pairing or safety proof. Record queue ordinal differences and per-site cost range/order deciles to distinguish repeated complete scans from progressive traversal. Diagnostic only, not timing.

A guard-result reuse proposal requires proof that the native schedule, quota and original command boundaries remain, macro job binding does not change, selectors are observationally equivalent including arbitrary ordering, and all intervening mutation/reentrant callbacks are accounted for. Cursor/candidate-sequence reuse requires a substantially stronger invalidation/order proof across audit_one and its transitive effects. A matching trace cannot prove either. If no compiler-local proof, stop or propose separately scoped architecture; no implicit general tag index. No production/main changes.

## Launch

[46339665650](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/46339665650) at 1ccce24. Manual-only trigger restored. Native results pending; no transformation approved.
