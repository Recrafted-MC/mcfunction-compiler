# IR-066 — Residual coverage, control flow and per-actor oracle

**Status:** Accepted within residual structural/source-shape and fixed-window per-actor oracle scope. No production optimizer changes. All IR-065 archives permanently preserved.

## Inputs and controls

IR-065 consolidated arms of Blastback, Vein Miner, Spawn Animations. SHA-256 pinned original successful workflow ZIPs (see analyzer PINS); original publisher source bytes re-fetched by IR-065 source() and checked against pinned digests. Every plain residual command independently joined by function owner, source index, full function entry count and stripped input SHA-256. Macro expanded identities do not have an input hash; do not reconstruct their exact source from a template or guess an admission reason. No redistribution of publisher command bodies. All three arms' raw source-attempt sums and exact denominator checked. IR-066 is not a timing campaign.

## Results

| Category | Blastback | Vein Miner | Spawn Animations |
|---|---:|---:|---:|
| Opaque stage | 121122 | 1622 | 25 |
| Typed singleton | 47290 | 1784 | 1586 |
| Bare ordinary terminal | 42153 | 1239 | 5103 |
| Custom return terminal | 35974 | 1413 | 0 |
| Other custom terminal shape | 5769 | 0 | 0 |
| Bare custom terminal | 1808 | 3425 | 0 |
| Noncanonical stage shape | 0 | 0 | 17 |
| Total | 254116 | 9483 | 6731 |
| Reached residual sites | 9317 | 71 | 68 |
| Macro entries without exact input | 8305 | 998 | 0 |

Accepted artifact 16124287999, SHA256 d6532e8bbaf522c2e68603e345b8c52d35dc86374fc01b2e8441c38f72117939. Independent digest, CRC and residual sum checks passed. All plain residual source re-joins passed.

### Specific source evidence

- Blastback opaque stages: 120580 plain no-argument function terminals; 541 tag forms and one macro entry. Need distinguish actual opaque return/nested execute redirects from arbitrary callbacks. Custom return sites: 35793 plain literal returns and 181 macro observations. Bare custom: 1627 argument-bearing function calls, 181 macro entries. 5769 other custom terminal entries all macro observations, unresolved. Bare ordinary: 36290 plain tag commands; 3024 schedule function; 722 data remove; 605 scoreboard enable; other plain forms and macro observations. Typed singletons include 23232 remove, 21678 set, 1051 operation, 607 add, 722 macro.
- Vein Miner bare custom: 3235 argument-bearing calls and 190 function tags. All 1413 return custom entries are plain literal returns. Opaque: 506 plain no-argument function terminal, 468 targets, 118 kill and 530 macro observations. Bare ordinary: 495 data modify, 468 macro observations, 276 other plain entries.
- Spawn Animations bare scoreboard: 1224 operation, 732 set, 698 reset, 17 enable. Also 950 bare data modify, 841 tags, 620 effects. No macro entries. 1586 scoreboard singleton attempts. Noncanonical 17 store/if sites; inspect result-only native terminal semantics.

## Code interpretation and priority

MixedFunctionIR.flush retains a validated single instruction's exact original action. S is a direct known structural region constraint, not a failed opcode admission. IR016 deliberately used 2..64 and a singleton barrier; revisit only as a standalone deferred terminal sharing native queue, quota, tracing and callbacks, NOT by silently weakening region/direct scheduler contracts. Maximum newly covered share holding workload fixed: Blastback 6.66 pp, Vein Miner 6.44 pp, Spawn Animations 3.05 pp. Admission does not equal eliminated work.

ParsedCommandPlan.nativeRedirectsThenRun excludes OPAQUE, repeated RUN, absent final RUN, bare plans. CompositionalCommandPlan.lower permits static scalar dispatch first then only canonical modifier chain, and only a narrow native function custom terminal shape; ordinary terminals retain native ExecuteCommand. TypedFunctionDispatch requires exact namespace:id with no additional arguments/tags, and supported scalar predicate chain. These are verified structural exclusions, not a trace of the first internal rejecting branch on every entry. Native callback identity, argument binding, execution/frame transfer and effect authority must be established before extending these contracts.

Prioritized candidates, not authorizations:
1. Investigate native return-run/control-flow and nested execute representation (Blastback highest dynamic exposure). Keep native return frame unwinding, quota and callback semantics; explicit no flattening of return continuation until proven.
2. Qualify standalone typed score singleton, share deferred terminal path; no direct scheduler relaxation, bytecode region length unchanged. Cross-workload exposure and bounded semantic risk relative to control flow.
3. Argument-bearing/tag function dispatch via native resolution/macro instantiation; no caching function target or argument data without authority. Vein Miner dominant residual.
4. Bare scoreboard operations/operand types and zero-stage native-backed ordinary terminal representation; prioritize actual typed semantics (reset/get/enable or selector resolution) over just inflating admission. Separate tag/data/effect work. Need CPU attribution before choosing direct gameplay terminal replacements.

Retain IR065 per-site counts as fixed evidence; ranking is by exposure plus inferred implementation/correctness risk, not savings or proven speedup. Preserve inherited IR043–064 native differential tests. Future qualification includes reentrancy, fork limits, trace, errors, result stores, reload and live macro arguments. IR067 design should be evidence-driven after source detail and per-actor pilot.

## Stronger publisher oracle

Original IR065 Spawn Animations reference/validated/consolidated login locations differed, and sampled peak active was 18/18/12 with total entries 70053/70395/51933. These counts do not establish correctness or speedup. IR066 new fixture uses identical terrain, four deterministic player positions, 24 distinct actor identities and 240 observed game ticks. A fixture-only tick observer tracks each actor's exact presence, duplicate observations, first/last sampled active tick and a subsequent completion tick, active tick count, final state. Publisher ZIP unchanged; census disabled; observer excluded from compiler namespace. The gate requires each actor to remain unique and present, activate and finish during the window, with all players connected. All arms recorded even if one fails; native failure means invalid baseline, not optimizer defect. Per-tick observation cannot prove sub-tick transitions, visual equivalence or deterministic animation RNG. New arena differs from IR065; no direct coverage comparison. No CPU claims.

Campaign [47962918686](https://github.com/Recrafted-MC/mcfunction-compiler/actions/runs/47962918686), head 2774367: residual and preserve-ir065 passed; actor-oracle running at last observation. All 135 previous artifacts archived (manifest 16124516498 independently verified). Source-detail analyzer revision 5227ff2 and offline-only workflow a1ea4fd committed; results pending. No defaults or main changes.

## Qualification closure

Both campaigns 47962918686 and 47963231682 completed successfully. Source detail artifact 16124002595 and per-actor artifact 16123673854 independently SHA256/ZIP-verified.

| Opaque source shape | Blastback | Vein Miner | Spawn Animations |
|---|---:|---:|---:|
| return run | 109583 | 624 | 0 |
| execute summon | 5769 | 0 | 0 |
| nested execute + execute summon | 5769 | 0 | 0 |
| other | 0 | 468 | 25 |
| macro input unavailable | 1 | 530 | 0 |

Return-related control flow (opaque return-run + distinct custom return terminals) totals 145557 Blastback entries, 57.28% of residual and 20.51% of total consolidated attempts. Vein Miner bare custom calls break down into 3130 entity-provider calls, 105 storage-provider calls and 190 function tags. Blastback 1627 plain storage-provider calls. Spawn Animations bare scoreboard operation 732 fake += literal and 492 self -= literal; 732 literal-holder set, 524 fake reset, 174 self reset, 17 selector enable. Literal-holder identity is a source classification, not an authorization to substitute fake holders. Source classifier uses top-level token screening; it does not record callback provenance or guarantee runtime lowering.

Actor oracle passed 24/24 in every arm, four connected players, exactly 240 observer ticks, all actors present uniquely for the entire window. Independent record-by-record comparison confirms **all 24 complete actor records equal across the three arms** (48 non-native comparisons, zero mismatches). Ten actors first active tick 3 / last 62 / completion 63; ten first 4 / last 63 / completion 64; four first 5 / last 64 / completion 65. All active 60 observed ticks. This strengthens completion evidence for the new fixed fixture; it does not replace the original IR065 census or establish uninstrumented CPU improvements.

**Proposed IR067:** typed representation of native return/control-transfer boundaries, beginning with literal return, return fail and return-run preserving the native frame/custom executor semantics. Distinguish representable control transfer from actually optimized work; run adversarial result callback, nested frame, fanout, quota, macro, trace, error and reentrant cases before enabling any specialization. Do not flatten control transfer or change direct scheduler admission. Singleton deferred terminals and function argument-provider expansion follow separately. Source exposure is strong; performance and broader mod compatibility remain unqualified.
