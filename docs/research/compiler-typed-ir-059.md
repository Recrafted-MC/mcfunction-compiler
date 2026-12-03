# IR-059 — First unified compiler implementation slice

**Status:** Implementation committed; qualification pending. No default enablement, main merge, legacy removal or performance claim.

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
