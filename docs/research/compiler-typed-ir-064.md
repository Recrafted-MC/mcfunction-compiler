# IR-064 — Consolidate specialized execution boundaries

**Status:** Implemented; qualification pending. Research branch work/compiler-ir048. Opt-in FC_TYPED_IR_CONSOLIDATED_BOUNDARIES=true requires unified composition. No defaults changed, no main merge.

## Audit and migration

- G (IR044) and H (IR048): original modifier/terminal ordering, fork errors, quota debit, native queue or custom terminal already covered by C. Consolidated route emits C only or exact native action if admission fails.
- T (IR045): preserve initial callback support for exactly one native store redirect and ordinary terminal, as historical T allowed. No blanket callback relaxation for arbitrary chains. Native store callback composition and deferred native ExecuteCommand remain authoritative.
- D (IR043): do not regress the pure scalar group preflight to per-stage repeated objective/holder lookup. Extract existing evaluator into CompositionalPredicateStages.evaluateScalarCall; both legacy D and common C use same allocation-free single-predicate case, whole-group preflight before effects, existing abstract proof/operand reuse and empty suffix debits. Null means pre-effect fallback. Reuse existing D parsed validation, with additional FunctionCommand native host check. Bare static call has zero redirects, no quota debit or profiler wrapper added; guarded call retains cumulative fork bit. Native custom terminal and live function resolution unchanged. Common C retains scalar predicate plan and reports typed stage count, separate scalar call counters (not conflated with general fanout predicate counters). D validator currently returns a transient Plan descriptor; no D executor emitted or executed in consolidated route.
- Preserve optimized score regions, guard-run/preflight reuse and native singleton fallback, including original source order. Unknown/custom control remains native. No replay after effects.
- Legacy D/G/T/H implementations retained for flag-off reference and compatibility, not physically deleted. No new competing compiler/scheduler. Stage effects conservative; no new cross-command effect inference.

## Qualification contract

Five independent fixture jobs (043,044,045,047,048). Four fresh arms each: native, previous unified legacy boundaries, consolidated interpreter, consolidated bytecode. Original case assertions unchanged; flag-off control still checks historical exact layouts and counters. New active-arm assertions check actual per-source C admission at old D/G/T/H sites, zero old lowering/execution counters, opaque return/tag/macro-control negative witnesses, no direct cursor; actual C execution witnesses and native fallback. IR043 exact equality of all eight old scalar call counters to new scalar call counterparts; IR047 exact original guard/preflight counts plus frozen native reference. IR048 actual trace/callback fallback deltas retained using common counter; new scalar/multi/empty/limit/terminal witnesses (common aggregate spans child plans too, not exclusive historical H partition). Every recorded state case must match native. Prior 2142 cases per arm =6426 non-native comparisons.

Three additional jobs rerun complete accepted IR063 terminal (1265), inherited predicate (766), and reentrant (70) matrices with consolidation enabled in active arms; 6303 comparisons. Combined planned 12729 non-native comparisons, 8486 active consolidated. Production and fixture JAR audits and inherited static contracts. Test-only mode adaptations for historical layout/counter assertions explicitly separated from semantics; no fake alias of old diagnostics.

## Limits and next gate

Full qualification pending. No broad effect authority or CPU performance measured; no removal of legacy compatibility classes. After acceptance, pinned publisher static/dynamic coverage census (Blastback, Vein Miner, Spawn Animations as applicable), separate workload completion and CPU comparisons, and broader typed coverage. Full trace/feedback equivalence, arbitrary mod compatibility, predicate-stage reentrancy remain outstanding. Archive all attempts.

All 118 prior artifacts permanently archived. Campaign [47907279710](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/47907279710), head 15b58cdf. Manual-only trigger restored. Qualification pending.
