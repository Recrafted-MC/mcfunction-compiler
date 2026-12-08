# IR-068 — Standalone typed terminal execution

**Status:** Accepted within native differential, reentrant and pinned publisher coverage/lifecycle scope. Default off, no CPU or promotion claim. Default off, no merge or CPU claim.

## Motivation and scope

IR067 residual census: Blastback 47282 typed singleton attempts of 108547 native residual, Vein Miner 1817/7029. IR065 Spawn Animations had 1586 singleton attempts. These are observed exposure, not savings. Extend the already validated singleton islands and 65th-instruction tails; do not lower unsupported new scoreboard operations.

At MixedFunctionIR.flush, a pending singleton in detached unified/consolidated lowering can be admitted as an existing CompositionalBoundary by StandaloneScoreTerminal.lower. A separate startup opt-in FC_TYPED_IR_STANDALONE_TERMINALS is required along with stage terminals and existing namespace/backend flags. Re-capture the original parsed entry and independently validate the native ScoreboardCommand terminal via the shared IR063 adapter, not the region wrapper. For conditional and compound singleton descriptors, allow only existing native score-condition prefix callbacks, reusing ordered typed predicates and native fallback. Unadmitted singletons remain original S barriers. No change to 2..64 TypedScoreIR.Program invariant or all-bytecode direct-scheduler eligibility. Native callback provenance and mod support are scoped as in IR063/067.

For bare terminals, verified the effective IR054 BuildContexts and ContinuationTask bytecode: without modifiers, the original path does not enter the redirect profiler or fork-limit loop; native singleton scheduling queues one bound ExecuteCommand. New bare plan queues the same native terminal action using a detached typed callback, with original source and frame, no synthetic debit, trace fallback before effects. Native ExecuteCommand owns terminal quota, feedback, result callback, errors and continuation. Guarded plans use the existing compositional stage engine and pre-effect callback/fork-limit fallback. Live operand/objective resolution and native leaf fallback retained, never replay effects. No value caching across commands.

IR068 counters distinguish admission (bare/guarded), boundary entry, whole-boundary fallback, queued leaves, entered leaves, actual typed direct mutations/binaries, leaf-local fallback and arithmetic errors. Leaf=direct+leaf_fallbacks; direct=mutations+binaries. Queued leaf count may exceed executed leaf count under quota. IR065 C attribution and ir061_entered include these boundaries, IR060 records standalone=true. A boundary attempt does not by itself establish actual score optimization or speedup.

## Qualification

Four arms: fresh native, IR067 consolidated control with singleton flag off, interpreted/bytecode active. Bare/guarded/compound, self/fake holders, arithmetic and errors, missing/read-only objectives, missing scores, macro expansion, mixed child/return/region/tail cases, objective recreation, guard skips, callback and trace, quota/fork limits. Native-state dictionary parity, positive typed-leaf and fallback witnesses, 65th instruction retains 64-region plus singleton boundary, direct rejection, exact three-attempt source census with two singleton boundaries and one native barrier. Separate fixture build exercises real IR013/014 reentrant listeners including removal/recreation, cascade, fanout. Inherited IR067 suite with new flag off.

Publisher pairs keep IR067 enabled and change only IR068 flag. Blastback pinned frozen restoration; Vein Miner original real mining with 63 affected blocks; Spawn Animations 24 identified actors, fixed 240-tick observer window, four players, each active 60 consecutive ticks and completed on next tick, first activation in previously established 3..5 tick control envelope. Record exact per-actor timing match separately; no claim of identical timing. Optional event census bracketed by RCON around observer window (may include extra ticks). Require positive IR068 entries and actual typed direct leaves, exact source attribution denominator, joined plain sources and runtime conservation. No inference of work eliminated or CPU speedup from unequal denominators.

Campaign [47970541406](https://github.com/Recrafted-MC/mcfunction-compiler/actions/runs/47970541406), tested head f9182acc. Both new semantic suites and inherited return regression gate publisher jobs. All 149 original evidence archives through IR067 preserved; final IR067 repeatability diagnostic separately registered. Qualification pending; no production defaults changed.

## Initial qualification results

All three prerequisite jobs in campaign 47970541406 passed. Independently downloaded and checked SHA-256, ZIP integrity and exact state dictionaries in each artifact:
- 16128032769, production singleton suite: 222 cases per arm, 666 non-native comparisons.
- 16127093535, actual listener suite: 65 cases per arm, 195 non-native comparisons.
- 16127697022, IR067 regression (singleton flag off): 184 cases per arm, 552 non-native comparisons.

All 1413 comparisons match native. Both active production arms have 36 admission observations (31 bare, 5 guarded), 263 entries, 3 whole-boundary fallbacks, 247 queued, 242 leaf attempts, 235 direct (204 mutations, 31 binaries), 7 leaf-local fallbacks, 20 native-propagated arithmetic errors. Reentrant arms each 116 entries/leaves, 108 direct, 8 leaf-local fallbacks. Exact source conservation: native/control three native entries, active one native and two standalone compositional boundaries, no ambiguous or replay entries. 65th tail and expanded macro ledger change S to standalone C with typed terminal; preceding region length unchanged. No direct scheduling. Qualification campaign still running publisher pairs at this observation. Workflow restored manual-only at 44e08a2. Final IR067 diagnostic independently checked SHA256 and CRC and registered (150 planned archives, 149 previously confirmed).

## Publisher qualification closure

All six campaign jobs passed. All six original artifacts independently SHA-256 and ZIP CRC verified, with the three differential case dictionaries compared exactly. Publisher pairs retain IR067 in both arms.

| Publisher | Control native / region / boundary / visits | Active native / region / boundary / visits | Coverage control -> active | IR068 entries / direct |
|---|---|---|---|---|
| Blastback | 108532 / 66874 / 534162 / 709568 | 61262 / 66875 / 581368 / 709505 | 84.7045% -> 91.3655% | 47278 / 45163 |
| Vein Miner | 7308 / 1781 / 20117 / 29206 | 5197 / 1847 / 21049 / 28093 | 74.9777% -> 81.5007% | 1808 / 1808 |
| Spawn Animations | 12725 / 6236 / 81597 / 100558 | 9657 / 6325 / 91153 / 107135 | 87.3456% -> 90.9861% | 3220 / 1741 |

All paired censuses have exact denominators, exact plain-source joins, zero ambiguous native entries/replay observations. No native S outcome attempts remain in any active arm (control S counts 47277, 2031, 3128 respectively). No observed IR068 fallback or arithmetic errors in publisher active events. Admission counters are event deltas, not total compiled sites; many admissions precede measurement. Actual typed direct leaves 45163/1808/1741 (48712 total). Guard skips explain why boundary entries exceed leaf execution; queue/leaf counts match in these events. Blastback restoration dictionaries equal and frozen native oracle passed; Vein Miner 63/63 affected blocks in both; Spawn Animations all 48 actor lifecycles pass, 21/24 exact paired records, three actors shift by one tick (a09 4->3, a15 4->5, a19 5->4), within prior 3..5 timing envelope, all retain 60 active ticks. Exact timing and general state equivalence are not claimed. Source attempt totals differ across runs; no CPU inference.

Active remaining native terminal families: Blastback tag 36291, function 19115, schedule 3022, data 2177, scoreboard 648, kill 5, summon 4; Vein Miner function 3457, data 965, targets 494, scoreboard 84, loot/setblock 63 each, tag 59, kill 12; Spawn Animations scoreboard 5239, effect 1953, data 1438, tag 880, if/schedule 49 each, targets 31, attribute 18. Terminal families are structural labels, not exact admission failure reasons. Proposed next investigation IR069: argument-bearing and tag function dispatch, with native argument provider/resolution/instantiation retained and no target caching or changed frame semantics. Investigate remaining bare scoreboard literal/reset/enable separately; native gameplay operations do not become optimized simply by representing them.

Publisher artifacts: 16127774327 Blastback (29547d48c25f2e41b565dcc81767c27cbc0246369c026a0e4fc7bb9edd02bfd0), 16127669270 Vein Miner (6685ef3a7a279d2d863502f0a27c2651d35675be6b456da7e093644bbaf0bcca), 16128325965 Spawn Animations (f972ca67c68a155a15153bb44157032515ba762b05578ffba2021f2172826e6d). All accepted within defined scope, no defaults or main changes. 
