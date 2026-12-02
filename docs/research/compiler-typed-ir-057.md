# IR-057 — Residual compiler opportunity triage

**Status:** Preregistered offline raw-CPU reanalysis; no new optimizer.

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
