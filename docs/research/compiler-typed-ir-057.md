# IR-057 — Residual compiler opportunity triage

**Status:** Offline raw-CPU reanalysis accepted; no residual candidate passes the selection gate. Recommend changing workload; no optimizer.

## Decision basis

IR056 closes recursive selector forwarding under the existing support contract. IR049 validated nearest-frame selector 45.97%, world/entity 26.38%, other Minecraft 10.72%, queue/function 6.38%, Brigadier 5.91%, score state 3.62%, execute command 0.43%, compiler 0.45%, remainder 0.13%. Selector ancestor presence about 74.4–74.5% overlaps these categories, queue ancestors >93% are not removable dispatch overhead. Do not add shares or treat nearest categories as independent causal savings. Even queue+Brigadier+execute+compiler combined 13.17% is a broad descriptive category sum, not avoidable cost. Need residual stack paths, not another synthetic score microbenchmark.

Earlier evidence constrains ranking:
* General cross-command state/selector caches rejected IR010/023/056.
* Generic fork scheduling IR025/028 and local H dispatch IR048: local wins, unqualified original publisher CPU. No tuning without new opportunity.
* IR042 generated restore/wrap already lowers J1:10, 17,245 regions, only two terminal steps. IR046/047 guard read/preflight reuse accepted in scoped fixtures; no repeat of same mechanism. IR041/042 ASM-vs-interpreter and direct scheduling incremental gains not established.
* Vein Miner selective macro argument extraction already promoted; generic ScoreAdd share tiny, native NBT writes required. No reimplementation or global NBT patch.
* Dynamic Lights movement IR032 failed twice; do not repeat unchanged.
* Spawn Animations original pinned release had a valid but short transient pilot (24 zombies, six active at start, zero at end), not comparable steady-state CPU. A new workload qualification is preferable to forcing a Blastback optimization if residual evidence is weak. First verify pinned source/license, exact actual animation/completion witnesses, deterministic event work and repeatability; then CPU attribution. Do not use unsupported packs or excluded licenses.

## Offline raw-recording gate

Reprocess all four accepted IR049 JDK25 recordings from the durable archive, independently verify original ZIP/each JFR digest, exact thread name/TID and prior quality/category counts; require zero truncated stacks. Partition disjointly: any selector ancestor first; otherwise nearest orchestration (queue/function, Brigadier, function/execute command, compiler), state (world/entity, scoreboard, NBT/codec, data/score command), other. Preserve per-boot and pooled denominators, cross-tab, all nonselector 20-frame prefixes, leaves and nearest command frames. This is descriptive, not exclusive cost or a bound on possible gain. No server, no new datapack, no runtime changes.

Selection gate: a new compiler mechanism requires a reproducible specific residual path in both validated recordings, concrete program-level operation and exact source/activation join, plausible whole-event benefit at existing 5% material screen and manageable correctness boundary. Rank by evidence and complexity, not source frequency or inclusive ancestors. Do not treat 5% aggregate orchestration share as sufficient or strict statistical bound. If no specific path meets evidence gate, change workload instead of further narrowing Blastback. No promotion or threshold relaxation. All prior 95 artifacts permanently archived.

## Launch

[46821053784](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/46821053784) at 8f912c1. Manual-only trigger restored. No runtime or optimizer changes; raw replay results pending.


## Accepted results — 46821053784

All tests, durable source ZIP verification, individual JFR fingerprints, JDK25 decoding, quality and original nearest category/selector ancestor conservation passed. Zero truncated samples, all 9175 accepted samples reproduced. Output artifact 15575836273, 74356 bytes, SHA256 9b7d5710e9e516f9a6b1a8b4666e175efb0ee6e05a13595e6f9a0850ec133208, independently verified SHA and CRC; inspected full JSON.

| Arm | Total | Selector ancestor | Nonselector orchestration nearest | Nonselector state nearest | Other nonselector |
|---|---:|---:|---:|---:|---:|
| Native 0 | 2323 | 1737 | 249 | 165 | 172 |
| Validated 1 | 2373 | 1768 | 323 | 150 | 132 |
| Validated 2 | 2263 | 1683 | 290 | 159 | 131 |
| Native 3 | 2216 | 1650 | 203 | 159 | 204 |
| Native pooled | 4539 | 3387 (74.62%) | 452 (9.96%) | 324 (7.14%) | 376 (8.28%) |
| Validated pooled | 4636 | 3451 (74.44%) | 613 (13.22%) | 309 (6.67%) | 263 (5.67%) |

The nonselector orchestration partition is a nearest-frame classification, not a removable-work upper bound or a speedup estimate. The larger validated fraction is not evidence of a causal regression (separate JVMs, descriptive proportions only). The original 13.17% rounded category sum and new 13.22% differ slightly in category scope; new partition includes function-command, and excludes any selector ancestor.

Pooled nonselector orchestration leaves (validated boot 1 / boot 2, total and % of all 4636): BuildContexts.execute 57/58 =115 (2.48%); HashMap.getNode 65/40 =105 (2.26%); ContextChain.getStage 24/24 =48 (1.04%); AbstractCollection.isEmpty 17/17 =34 (0.73%); CallFunction.lambda$execute$0 17/14 =31 (0.67%); ContinuationTask.execute 13/16 =29 (0.63%); ContextChain.runModifier 13/12 =25 (0.54%); CommandContext.getArgument 5/16 =21 (0.45%); ExecutionContext.pushNewCommands 13/6 =19 (0.41%). HashMap.getNode not a single semantic operation. Across retained 20-frame prefixes, 125 validated orchestration samples (2.70%) have CommandContext.getArgument, six (0.13%) have MacroFunction.instantiate; these are overlapping path observations, not additive with leaves or full-stack bounds. Native corresponding 120 and seven. 442/613 validated orchestration samples have no named server.commands frame in recorded stack. No precise source-index attribution from these stacks. Generic dispatch, lookup, collection and continuation costs are dispersed and overlap known IR042–048 mechanisms. No newly demonstrated compiler-removable mechanism meets the preregistered source/exposure/legality gate. Largest leaf alone is not a strict ceiling on any possible transformation; no inference of impossibility.

Disposition: stop further Blastback-specific optimization hunting for now; retain restoration as semantic regression workload. Prefer qualification of the existing pinned Spawn Animations 1.11.6 candidate (old 24-zombie burst only, not steady repeatable event). Before new native CPU investigation verify source and license, exact activation/completion and comparable event work; no unqualified source or optimization launch. This is workload selection, not user approval to change production runtime. No new Minecraft boot, production change, main merge or measured speedup. Archive plan 96 artifacts.
