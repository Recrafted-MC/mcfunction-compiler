# IR-049 — Original publisher Server-thread CPU attribution

**Status:** Descriptive attribution accepted; selector mechanism investigation eligible. No optimizer proposal or performance promotion.

## Rationale

IR048's accepted local gains do not establish publisher benefit. SCHED-COMP-022 found very low ScoreAdd CPU share; SCHED-ATTR-028 found required native NBT mutations behind apparent queue cost; IR029 used runnable execution samples, not CPU-time samples. IR032 movement-specific hypothesis stopped. Do not revisit those mechanisms without new evidence of removable cost.

## Preregistered protocol

Use production JAR, exact original Blastback SHA-pinned archive, established native 600-tick event and frozen IR042 reference state. Four independently booted JVMs native/validated/validated/native on one runner. Validated profile covers the full erb namespace (not erb_generated and not the previous five-function restriction); IR048 explicitly off, direct scheduler off, diagnostics and census off. Two warmup events per boot; one recorded event. All events must prove capture >=1000 and exact complete restoration; profiled event must pass host quality, 600–630 ticks and >=500ms Server-thread CPU. Broad namespace semantics are not presumed; fail on oracle mismatch. No inference of A/B performance from profiled totals.

Use JDK25 experimental jdk.CPUTimeSample at 5ms CPU period, disable jdk.ExecutionSample, start at existing event boundary after scene validation, stop after timing before final observation. Raw JFR and SHA256, host telemetry and original logs retained. Attach to actual Minecraft JVM, filter name plus exact OS TID. Inherit SCHED-COMP-021 gates: >=150 valid samples, <=10% failed/stackless, <=5% lost; report biased and truncated counts. Failed collection is invalid, never substitute wall-time samples.

Disjoint nearest identifiable Minecraft/Brigadier/compiler frame buckets, unknown Minecraft frames stay other-Minecraft instead of being attributed to ancestors; Java/runtime leaves assigned by nearest recognized owner. Preserve top leaf methods and stack prefixes, and separate overlapping ancestor presence counters. None equals exclusive method cost or removable cost. Candidate selection requires reproducible meaningful share in both validated boots, exact source/activation mapping and a concrete compiler-removable mechanism; no arbitrary engine patches. If costs are mostly required world/selector/NBT work, stop or move to different representative workload. No timing thresholds relaxed or selective retries.

This is a diagnostic, not a speedup study. Full erb namespace profile is a deliberate new scope relative to IR048; no claim for generated namespace, other datapacks or player-connected gameplay.

## Launch

[Run 46196092118](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/46196092118) at f05adf0. Manual-only workflow restored after launch. No native profile evidence yet. Same active research branch; no production runtime/default changes.

## Accepted attribution — 46196092118

Production JAR audit and static checks passed. All four recordings qualified, exact restoration state across all 12 events; sampled capture 5769 in every profiled event. Archive 15284047260 (1,237,342 bytes), SHA256 d2faa55deee505f79a6007aa3037bb3ea1fa13771df65c71c4662f82fa2b0887; independently checked ZIP CRC, SHA and all four individual JFR digests. Reviewed stored JSON summaries, not an independent JDK25 reprocessing of raw JFR (local JDK21). Sample quality: 2323/2373/2263/2216 valid, 25/22/16/27 lost, zero failed or truncated; 294/346/334/258 biased samples retained per protocol. All profiled host-quality gates pass. Profile windows 601–602 ticks. No causal A/B estimate.

Pooled disjoint nearest-frame category fractions (native 4539, validated 4636 samples): selector 47.72/45.97%; world/entity 24.74/26.38%; other MC 13.59/10.72%; queue/function 5.02/6.38%; Brigadier 3.72/5.91%; score state 3.64/3.62%; execute command 0.84/0.43%; compiler 0.35/0.45%; remainder 0.39/0.13%. Inclusive selector ancestor presence 74.77/74.50/74.37/74.46% in boot order; queue ancestor presence 93.23–95.74%, not exclusive overhead. These overlap and must not be summed. Most selector-context HashMap.getNode leaves trace through HashSet.contains and EntitySelectorOptions.lambda$bootStrap$43: top-prefix counts alone 714/713/695/720, about 30–32% per recording. Exact mapped bytecode must confirm which predicate this is; do not assume tag semantics solely from hash lookup. EntityType.tryCast and ServerLevel.getEntities callback also recurrent under selector queries. The evidence suggests repeated predicate/entity traversal, not yet a compiler-removable operation. No general cache/index, global engine hook or selector semantics change authorized. Next bounded study: map exact predicate and selector shapes, source-site execution exposure and candidate traversal redundancy; distinguish necessary checks from repeated compiler-removable work, including mutation and ordering barriers. If none, change workload or close rather than force optimization. Archive plan 86 artifacts.
