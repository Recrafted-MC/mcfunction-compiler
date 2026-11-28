# IR-049 — Original publisher Server-thread CPU attribution

**Status:** Diagnostic implementation, native recording pending. No optimizer proposal or performance promotion.

## Rationale

IR048's accepted local gains do not establish publisher benefit. SCHED-COMP-022 found very low ScoreAdd CPU share; SCHED-ATTR-028 found required native NBT mutations behind apparent queue cost; IR029 used runnable execution samples, not CPU-time samples. IR032 movement-specific hypothesis stopped. Do not revisit those mechanisms without new evidence of removable cost.

## Preregistered protocol

Use production JAR, exact original Blastback SHA-pinned archive, established native 600-tick event and frozen IR042 reference state. Four independently booted JVMs native/validated/validated/native on one runner. Validated profile covers the full erb namespace (not erb_generated and not the previous five-function restriction); IR048 explicitly off, direct scheduler off, diagnostics and census off. Two warmup events per boot; one recorded event. All events must prove capture >=1000 and exact complete restoration; profiled event must pass host quality, 600–630 ticks and >=500ms Server-thread CPU. Broad namespace semantics are not presumed; fail on oracle mismatch. No inference of A/B performance from profiled totals.

Use JDK25 experimental jdk.CPUTimeSample at 5ms CPU period, disable jdk.ExecutionSample, start at existing event boundary after scene validation, stop after timing before final observation. Raw JFR and SHA256, host telemetry and original logs retained. Attach to actual Minecraft JVM, filter name plus exact OS TID. Inherit SCHED-COMP-021 gates: >=150 valid samples, <=10% failed/stackless, <=5% lost; report biased and truncated counts. Failed collection is invalid, never substitute wall-time samples.

Disjoint nearest identifiable Minecraft/Brigadier/compiler frame buckets, unknown Minecraft frames stay other-Minecraft instead of being attributed to ancestors; Java/runtime leaves assigned by nearest recognized owner. Preserve top leaf methods and stack prefixes, and separate overlapping ancestor presence counters. None equals exclusive method cost or removable cost. Candidate selection requires reproducible meaningful share in both validated boots, exact source/activation mapping and a concrete compiler-removable mechanism; no arbitrary engine patches. If costs are mostly required world/selector/NBT work, stop or move to different representative workload. No timing thresholds relaxed or selective retries.

This is a diagnostic, not a speedup study. Full erb namespace profile is a deliberate new scope relative to IR048; no claim for generated namespace, other datapacks or player-connected gameplay.

## Launch

[Run 46196092118](https://github.com/qwasdf-1/mcfunction-compiler/actions/runs/46196092118) at f05adf0. Manual-only workflow restored after launch. No native profile evidence yet. Same active research branch; no production runtime/default changes.
