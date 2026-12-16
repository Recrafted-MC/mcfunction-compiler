# Research

This directory holds maintained research findings. Record the target version,
source revision or artifact fingerprint, observed code path, limits of the
evidence, and follow-up questions. Keep conclusions separate from upstream
claims. Do not include decompiled Mojang source or copied third-party code.

| Review | Source and status |
|---|---|
| [Minecraft 26.3 internals](26.3-internals.md) | Exact official bundle and Loom classfile fingerprints; static review plus a wrapper identity and low-quota runtime prototype. |
| [MCFC](mcfc-audit.md) | Static review of GitLab snapshot `15ca1db`; MC 26.1.2 development branch, not a supported release. |
| [Mercury](mercury-audit.md) | Static review of GitHub snapshot `193d65b`; source targets Minecraft 1.21.4. |
| [Bellows](bellows-audit.md) | Static review of GitHub release `1.1.0`, Bellows 1.1.2 runtime probes, and pinned 1.1.3 follow-up; Lithium+Bellows 1.1.3 passes the native 6×6×6 fixture and screening comparisons, and Lithium+Bellows 1.1.3+Moonrise 1.2.0 passes the selected selector/NBT compatibility matrix. Native Moonrise workload checks remain open; Moonrise 1.2.1 fails Bellows mixin startup. |
| [PERF-010/011 profile evidence](real-world-profile-targets.md) | Pinned 26.3 datapack scenarios, Spark capture method, measured stack outcomes, compatibility findings, and eligible-workload compiler probes. |
| [Tick-heavy datapack candidates](tick-heavy-datapack-candidates.md) | Research shortlist for steady tick, entity-spawn burst, and player-triggered workloads, including exact archive screening, optimizer eligibility, and license limits. |
| [Implementation sanity audit](implementation-sanity-audit-2026-10.md) | Scope, design clarity, current command/backend coverage, and performance results reviewed on 2026-10-28. |
| [Follow-up implementation sanity audit](implementation-sanity-audit-2026-10-29.md) | Updated scope, command coverage, selective macro behavior, and three-stack performance evidence reviewed on 2026-10-29. |
| [Engineering Auditor review](engineering-auditor-review-2026-10-29.md) | Pinned EA v1.5.0 advisory scan, coverage limits, and individual review of production findings. |

[`source-versions.lock`](source-versions.lock) fingerprints Minecraft artifacts
used for bytecode inspection. [`toolchain.lock`](toolchain.lock) records the
project's verified development toolchain. [`reference-sources.lock`](reference-sources.lock)
pins the upstream repositories and revisions used for these reviews. Broader
runtime behavior and the candidate issues identified in the audits remain
unverified.

Versioned plans and their validation matrix live under [`../v1/`](../v1/).

## Compiler studies

[Compiler research record through IR-047](compiler-history.md) indexes the preserved accepted, rejected and descriptive studies. Historical source links are pinned; current runtime claims belong in the maintained reference.

[IR-048 — Context-transforming static function dispatch](compiler-typed-ir-048.md) is closed: bounded semantics and empty/singleton synthetic CPU accepted; fanout inconclusive and publisher CPU unqualified. Default-off, not promoted.

[IR-049 — Publisher Server-thread CPU attribution](compiler-typed-ir-049.md) investigates remaining compiler-owned opportunities with CPU-time samples; diagnostic only.

[IR-050 — Native selector predicate/source attribution](compiler-typed-ir-050.md) investigates the exact selector hotspot from IR-049; diagnostic only.

[IR-051 — Selector-aware recursive audit loop legality](compiler-typed-ir-051.md) examines the dominant macro loop from IR-050 with mapped bytecode and native query-order witnesses.

[IR-052 — Recursive selector forwarding legality boundary](compiler-typed-ir-052.md) tests exact native recursive dispatch and adversarial macro-binding and candidate-order controls before approving any forwarding.

[IR-053 — Proof-carrying one-shot selector forwarding contract](compiler-typed-ir-053.md) establishes a conditional first-match theorem and offline checks; production admission is blocked by missing effect authority.

[IR-054 — Effective runtime effect-fence feasibility](compiler-typed-ir-054.md) investigates a bounded compiler-local proof of guard-to-consumer stability against actual loaded definitions; no production authority.

[IR-055 — Linked callback provenance and bounded effect-closure gate](compiler-typed-ir-055.md) resolves actual linked callback targets and captured objects before evaluating the compiler-local effect proof.

[IR-056 — Finite effect-closure and certificate design](compiler-typed-ir-056.md) closes the current forwarding investigation with an explicit no-go under the existing support contract; reopening requires an enforceable runtime effect authority.

[IR-057 — Residual compiler opportunity triage](compiler-typed-ir-057.md) reprocesses original CPU recordings to select a concrete remaining opportunity or change workload.

[IR-058 — Compiler capability audit and architecture-led expansion](compiler-typed-ir-058.md) distinguishes maintained typed capabilities, legacy prototypes and missing general transformations; proposes a compositional coverage-first direction.

[IR-059 — First unified compiler implementation slice](compiler-typed-ir-059.md) introduces detached typed plan lowering and native-expanded typed macros as the first consolidation step.

[IR-060 — Common parsed-plan contract and coverage ledger](compiler-typed-ir-060.md) consolidates structural admission and records per-source emitted outcomes, with inherited native differential gates.

[IR-061 — Compositional native-backed execution](compiler-typed-ir-061.md) introduces one ordered native-backed execution boundary for context, condition, store and terminal composition while retaining typed arithmetic and call dataflow.

[IR-062 — Typed predicate stages and stage effect boundaries](compiler-typed-ir-062.md) reuses the shared predicate abstract interpreter within compositional execution, with native barriers, per-source proof and read witnesses.

[IR-063 — Typed terminal operations inside compositional execution](compiler-typed-ir-063.md) integrates canonical typed score operations and tracker feedback into native deferred terminal scheduling, with result callback and reentrant queue qualification.

[IR-064 — Consolidate specialized execution boundaries](compiler-typed-ir-064.md) routes D/G/T/H through the common compositional plan, retains scalar-call preflight and runs historical plus recent native differential gates.

[IR-065 — Pinned publisher coverage census](compiler-typed-ir-065.md) measures actual static admission and event-bounded source-entry coverage against pinned publisher workloads, with explicit macro ambiguity and fallback accounting.

[IR-066 — Residual coverage and per-actor oracle](compiler-typed-ir-066.md) reprocesses verified IR-065 source identities, identifies structural exclusions and source forms, and strengthens the Spawn Animations completion pilot before choosing further compiler extensions.

[IR-067 — General return and control-transfer lowering](compiler-typed-ir-067.md) extends the shared compositional execution plan with native-backed return value, failure and return-run continuation boundaries; accepted in scoped native/publisher qualification.

[IR-068 — Standalone typed terminal execution](compiler-typed-ir-068.md) admits validated singleton islands through native deferred typed score terminals without relaxing region or direct scheduler contracts; accepted in scoped native, reentrant and publisher qualification.

[IR-069 — General function dispatch and argument-provider lowering](compiler-typed-ir-069.md) extends native-backed function calls to tags and inline/whole/path argument providers, with live native resolution and macro/frame semantics retained; accepted in scoped native, reentrant and publisher qualification.

[IR-070 — General context transfer and nested execute lowering](compiler-typed-ir-070.md) admits native summon redirects and explicit nested execute/run transitions through the existing ordered stage engine; accepted in scoped native, reentrant and publisher qualification.

[IR-071 — Typed entity tag mutation terminals](compiler-typed-ir-071.md) prebinds native tag add/remove operands with live native selection and tracker-eliding singleton feedback; accepted in scoped native, reentrant, inherited and pinned publisher qualification; bounded exposed actor timing, no CPU claim.

[IR-072 — Generalized scoreboard operand and operation lowering](compiler-typed-ir-072.md) prebinds native score holder resolvers and typed mutation/reset/enable operations; accepted in scoped native, reentrant, inherited and pinned publisher qualification; no CPU claim.

[IR-073 — Typed data and NBT terminals](compiler-typed-ir-073.md) prebinds parsed paths and native providers with typed NBT mutation methods; accepted in scoped native, reentrant, inherited and pinned publisher qualification; strengthened literal isolation passed, no CPU claim.

[IR-074 — Typed scheduling terminals](compiler-typed-ir-074.md) binds native scheduling operands, preserves timer queue and callback semantics, and fixes wrapped macro rejection; accepted in scoped native, reentrant, inherited and pinned publisher qualification; no CPU claim.

[IR-075 — Typed effect terminals](compiler-typed-ir-075.md) prebinds effect operands with live native selection and singleton feedback; accepted in scoped native, reentrant, inherited and pinned publisher qualification; no CPU claim.

[IR-076 — Generalized target-selection terminals (typed teleport)](compiler-typed-ir-076.md) resolves the residual targets label to native tp alias and teleport forms; accepted in scoped native, reentrant, inherited and all pinned publisher qualification; no CPU claim.


[IR-078C — Optimization passes](compiler-typed-ir-078c.md) records the selector and custom-data research branches, with production changes gated independently.

[IR-078C0B7C — Spatial index architecture feasibility](compiler-typed-ir-078c0b7c.md) records the spatial candidate architectures, native traversal cost census and correctness boundaries.

[IR-078C0B7C3A — Effective-class and raw-access audit](compiler-typed-ir-078c0b7c3a.md) pins the runtime contracts and defines the C3B/C3C safety requirements.

[IR-078C0B7C3B1A — Live incremental mutation coverage](compiler-typed-ir-078c0b7c3b1a.md) closes the live mutation and invalidation coverage gap on the two controlled stacks.

[IR-078C0B7C3B2 — Active type-presence rejection qualification](compiler-typed-ir-078c0b7c3b2.md) passes controlled correctness qualification on Lithium and LB113, while explicitly withholding production authorization and performance claims.

[IR-078C0B7C3B3A — Cost-path ownership preflight](compiler-typed-ir-078c0b7c3b3a.md) introduces a standalone lazy count state machine, with an independent runtime adapter and cost campaign still required.

[IR-078C0B7C3B3 — Map-owned runtime candidate](compiler-typed-ir-078c0b7c3b3.md) adds lifetime exposure and map-level mutation hooks, independent candidate oracle qualification, and actual-runtime ownership witnesses; timing remains separately gated.

[IR-078C0B7C3B4 — Lean timing adapter equivalence](compiler-typed-ir-078c0b7c3b4.md) passes shared-core independent-oracle qualification, normalized compiled-method equivalence and actual diagnostic-free smoke on both pinned stacks; controlled CPU/allocation and publisher cost screen remain open.
