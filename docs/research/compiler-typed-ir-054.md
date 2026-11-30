# IR-054 — Effective runtime effect-fence feasibility

**Status:** Bounded diagnostic implemented; effective-runtime evidence pending. No forwarding authority.

## Compiler boundary

IR053's first-match theorem is conditional on the query's ordered prefix and purity. IR052 observed 5,588 structural pairs and 32,257,642 potentially redundant predicates, but zero certified runtime pairs. The desired transformation is interprocedural common-subexpression/result forwarding across a particular recursive edge, not an engine-wide tag lookup accelerator. No global tag index, generic result cache, broad mutation hooks, selector rescan or user-asserted safety flag.

## Proposed low-cost mechanism

A local effect fence is a proof about the specific guard→native provider/instantiation→native CallFunction→first-entry budget test→selection interval. Audit the effective runtime once; associate proof with validated parsed selector/callback identities and exact runtime/reload generation, and check a one-shot token's activation, source, actual binding and certificate at consumption. Keep native permission, guard, quota, scheduling and callback semantics. Ideally constant-time checks plus fixed per-supported-runtime audit, independent of entity population; this is a design target, not measured cost. A valid seal must prove that no relevant predicate/order/permission mutation or skipped observable hook can occur, including every actual registered callback and dynamic dispatch. Guarding callback identity is useful only if that identity denotes an audited immutable behavior or a trustworthy invalidation mechanism. Same-thread, queue adjacency, empty result callback, no tracer and enqueue epoch alone are not a seal. Unknown/modifiable behavior fails closed. No global mutation tracking is proposed.

Alternative: compiler-controlled smaller effect region could be feasible if it preserves all original observable boundaries, including the Fabric wrappers. Simply eliminating the call or suppressing callbacks is not legal. Per-entity validation/prefix rescan and general indexing rejected for this milestone.

## Phase A preregistration: actual effective definitions

One production JAR native original publisher event, exact pinned input and frozen restoration oracle. No fixture observers, no optimizer, no timing claim. A separate diagnostic-only Java premain agent observes (returns null) the bytes supplied at class definition by the runtime class loader after loader transformations; retain SHA256 fingerprints, defining loader and disassembly for required classes and selected helper/event classes, not raw Minecraft class files. Distinguish Gradle subprocesses from server by required definitions; fail on missing/ambiguous server or selected class identity, capture error or restoration mismatch. No retransformation. Capture selected command execution, macro/storage, scoreboard, entity selection and Fabric event classes, plus compiler mixin-bearing targets. Invocation inventory lists opcode/target and enclosing method, identifies Fabric/Mixin/Compiler edges and dynamic dispatch; it is not a resolved call graph or proof of purity. Hidden classes, actual listener objects, later transformations and native/external effects remain explicit open obligations. The agent is outside production JAR, class definition output temporary. Preserve exact original event state, logs and selected javap text.

## Decision rule

After Phase A inspect the effective method slices and actual wrapper behavior. Identify whether dynamic callback fan-out and the relevant native path can be certified by a bounded closed-world proof; do not treat fingerprints, observed absence of mutation, or static absence of direct writes as sufficient. If required runtime callbacks cannot be authoritatively audited/guarded or the supported-runtime contract is impractical, stop this candidate under compiler-only constraints. A cheap effect fence may only be proposed after the proof is complete, and must pass negative controls (changed macro, earlier candidate eligible, reentrant queue, trace/callback, quota/permission/reload) before timing. Phase A is evidence acquisition, not a new forwarding prototype. No changes to main or production runtime behavior.

## Launch

[46502534594](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/46502534594) at 2096f22. Manual-only trigger restored. All 91 prior evidence artifacts permanently archived (IR053). Agent and effective capture still require native qualification; no effect certificate claimed.
