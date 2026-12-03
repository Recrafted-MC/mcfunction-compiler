# IR-059 — First unified compiler implementation slice

**Status:** Initial campaign failed macro activation coverage; corrected macro builder admission committed and retry requested. No default enablement, main merge, legacy removal or performance claim.

## Decision

User approved architecture-led typed coverage and consolidation. Preserve qualified selective macro argument extraction as shared front-end argument acquisition, not a competing execution engine. Migrate useful legacy mechanisms to the typed compiler with exact native fallbacks; retire legacy engines only after coverage, correctness, configuration migration and performance qualification. IR049–056 selector knowledge informs ordered native-backed context/condition stages and effect boundaries, not a revival of uncertified forwarding. Do not select architecture by profiling one publisher.

## Implemented first slice

Explicit startup flag FC_TYPED_IR_UNIFIED=true alongside existing namespace-scoped typed profile. No change to profile defaults. Refuse unified selection when legacy specialization/fusion/bytecode, callback metrics or legacy direct-scheduler modes conflict.

* ParsedCommandPlan captures actual parsed stages (context, condition, store, run, opaque), terminal and original native entry. Immutable descriptor lists, borrowed native contexts; no purity assertion and no authority to skip/reorder native callbacks. Generic stage execution is not implemented yet.
* Existing scoreboard adapters validate detached terminal contexts, so the unified path need not mutate native Brigadier callbacks before admission. Reuse canonical typed instruction families, compound predicate lowerer, existing mixed IR, interpreter and ASM. Single guarded fallback with a still-native redirect chain returns through native queue plus remaining typed tail before effects; no replay. Preserve existing D/G/T/H lowering and opaque entries.
* Native MacroFunction.instantiate remains authoritative on every invocation. Compile the actual PlainTextFunction result through the same typed front end, with template owner ID for namespace/function filter/admission and expanded native ID for identity/trace. Cache compiled derivatives by native object identity, bounded eight entries per template wrapper (clear on capacity). No text tuple cache in unified path, no macro parser or substitution shortcut, no change to vanilla error paths. Reload owns new wrapper/cache. Legacy paths outside unified selection are not removed.
* Existing selective extraction hook remains unchanged, including its original config and fallback. It supplies the native arguments that the unified macro path consumes. No claim of new provider coverage or an additional speedup.
* Existing region length 2–64 and single-entry/native fallback rules remain. New plan does not yet broaden arbitrary execute chain execution, selector semantics, all score holders, singleton regions, general calls/returns, or general interprocedural effects. Some legacy validation helpers are still shared; removing old engine classes is a later migration.

## Qualification

[47171045390](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/47171045390) at f91cb36. Production JAR build/audit; inherited structural checks and IR053 reference; four fresh real-server arms (native, existing validated, unified interpreter, unified ASM). No diagnostic fixture JAR. Compare score and storage witnesses over 14 quota settings, ordinary/positive/negative/missing-objective macro paths, twelve tuples plus repeat churn, storage-selected arguments, missing/invalid arguments and changed template with same tuple after reload. Require actual typed step deltas for ordinary and expanded macro regions in unified arms, positive selective macro use and typed steps in the same storage invocation, old validated macro step control zero. Test harness uses native state oracle, not full trace or exhaustive mod compatibility proof. No timing. Preserve every attempt.

Further gates: exact fallback/trace/feedback and reentrant matrix, filter/exclusions and provider combinations, failed/overlapping reload, bounded retained memory and compile cost, legacy configuration migration, prior native/publisher regressions, multi-workload executed coverage and performance. No default promotion or legacy deletion from this pilot alone.

## Next milestones

1. Qualify this slice and expand common normalized plan validation/coverage ledger. Migrate native dispatch/guard/store adapters incrementally to one plan contract.
2. General compositional execution lowering using native modifier and terminal callbacks; use IR048 ordered cardinality/queue findings and IR051–056 selector purity limits. Preserve fork, quota, callback, return, trace, source and error semantics. No effect authority inferred from callback names.
3. Fill typed score, singleton, macro-provider and control-flow gaps systematically, extend local analyses and then consider broader safe dataflow.
4. Migrate qualified legacy features and retire duplicated execution paths/config only after parity, measured benefit and migration review.
5. Keep Blastback, Vein Miner, Spawn Animations (after qualification) and other valid publishers as independent validation corpus. Measure static representability, actual lowering, dynamic execution, work removed and cost separately; no more single-pack hotspot-driven architecture.

All 96 preceding artifacts permanently archived. No main changes.


## Initial attempt — 47171045390

Inherited tests and production build/JAR audit passed. Native and existing validated arms each completed 76 state cases, identical to one another. Validated plain executed seven typed steps, macro zero as expected. Unified interpreter plain-step assertion passed; macro step delta zero failed at line 107 before full arm state comparison; bytecode arm not reached. No qualified unified parity or performance claim. Root cause: FunctionBuilderMixin.build RETURN wraps macro templates only when legacy score/timing/metrics flags are enabled, excluding the new independently opted-in typed route. Fixed by adding TypedCompilerConfiguration.unifiedFor(id) to macro admission; no weakening of the coverage assertions or changes to default behavior. Correction commits 51737485 and 5dca5ea5. Diagnostic harness also retains native log under separate name and emits activation witness before assertion (49e72ec2). Initial native log was overwritten by subsequent arm and failing arm states not persisted; remaining raw artifact 15757722429, 91895 bytes, SHA256 d9779ea0e24216f3f901bf2684a44d2e7ac67ba28a1cdde244ecd44247a35125, verified ZIP SHA and CRC. Archive plan 97 artifacts. Retry workflow commit 6780f775; full original gate remains required.

Corrected campaign [47172200937](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/47172200937), head 6780f775. Manual-only trigger restored.
