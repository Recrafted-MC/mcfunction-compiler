# IR-078C0B7C3B2 — active type-presence rejection qualification

## Purpose

C3B1A closed the live mutation-coverage gap for a section-local EntityType count summary. C3B2 tests the next, materially different claim: whether a disposable runtime agent can safely return Continuation.CONTINUE from the typed EntitySection.getEntities(EntityTypeTest, ...) method when the exact registered EntityType is absent from that section.

This is a research-only Java agent. It does not change production sources, mixins, the published compiler JAR, or the default selector path. The agent is enabled only for the two controlled CI stacks: Lithium and Lithium + Bellows 1.1.3.

## Proposed decision invariant

A section may be skipped only when all of the following hold:

1. The incoming test is the exact runtime EntityType class, and the object is the identical instance in the pinned BuiltInRegistries.ENTITY_TYPE registry.
2. Its EntityTypeTest base class is the vanilla Entity base class.
3. A summary exists for the exact ClassInstanceMultiMap object belonging to the current EntitySection.
4. The summary is owned by the current server thread and is neither busy, dirty, exposed, nor otherwise invalidated.
5. The base collection alias and cached typed Entity collection are still the exact objects originally observed.
6. The typed collection still matches the ordered Entity projection of the base collection.
7. The maintained identity-keyed type counts reconcile with the current typed collection.
8. A separate test-only EntityType.tryCast(Object) oracle confirms that the requested type has zero matches.

Only then does the agent return Continuation.CONTINUE, meaning “continue with the next section.” A positive count, unsupported selector test, unknown type, invalidated state, or any uncertainty runs the original native method.

The independent oracle is deliberately present in this qualification build to detect false rejection. It scans the collection and is not part of a proposed production fast path. Consequently, this experiment makes no performance claim.

## Runtime coverage

### Selector semantics and native work

- Exact present and exact absent registered types.
- Mixed sections where an absent section precedes a section containing the requested type.
- limit=1, nearest and furthest ordering, and returned entity identity/order.
- Negative type, entity-type tag, and ANY selectors; all must fall back.
- Non-spatial @e, @a, and @p paths; they must not enter the section hook.
- Spatial player selection using a synthetic ServerPlayer inserted into both the level entity manager and PlayerList. This exercises section, EntityLookup, and player-list selection without a network login.
- Native find, type-test, AABB, consumer, iterator, and abort-check counters.

### Summary ownership and invalidation

- Live add/remove accounting through same-section movement and section crossings on positive and negative X, Y, and Z.
- Cross-dimension movement in both directions with separately materialized Overworld and Nether section maps.
- Duplicate UUID insertion: the first entity remains, the duplicate must not enter section storage.
- Raw getAllInstances and raw typed-list access, including direct same-size typed-list substitution.
- Both Lithium collection replacement overloads and an exception thrown during replacement.
- Duplicate add, successful remove, failed remove, off-thread mutation, and reentrant mutation.
- A deliberate raw typed-list bypass during a query. The maintained summary must detect the divergence, refuse rejection, execute the native method, and restore the test mutation after the query.
- A mutation in a fresh section without a selector query. No summary may be materialized until a later query.
- Weak-key collection for a detached section map.

### Lifecycle and visibility

- Direct section visibility hide/show injection, with native and active result parity on both sides of the transition.
- Remote chunk unload/reload with the same entity UUID. The reloaded section must receive a distinct storage identity rather than inheriting a stale summary.

### Type identity

- Enumerate the exact built-in registry EntityType instances and exercise identity-key separation.
- Scan constructible registered types for distinct types sharing a concrete Java class. If no such pair exists in the pinned built-in registry, record that limitation rather than inventing a witness.
- A custom EntityTypeTest proxy must be rejected by the exact-test gate and remain on the native path.

## Acceptance criteria

- Both controlled stacks complete all inherited C3B1A lifecycle and closure checks.
- Every paired native/active query has identical returned entities, ordering, predicate/match counts, and query geometry.
- For the exact absent-type fixture, every visited section is rejected and the native find/type/AABB/consumer/abort path is not entered.
- Negative, tag, ANY, and non-spatial/player-list paths are never actively rejected.
- For every active section call, exactly one of safe rejection or native find occurs.
- All live mutation events reconcile; same-section movement produces no membership delta.
- Raw exposure, direct bypass, thread ownership, reentrancy, and replacement paths conservatively fall back.
- Visibility restoration and same-UUID reload preserve native/active parity.
- No helper errors, oracle mismatches, or unexplained query-result differences.

## Explicit limitations

- The synthetic player has no client connection; it is a controlled witness for server-side selection paths, not a complete login/logout/network lifecycle test.
- Visibility is injected by changing the captured section status directly. It verifies section-storage accessibility behavior but is not a substitute for a full chunk ticket lifecycle campaign.
- The same-concrete-class registry witness is conditional on the pinned built-in registry containing such a pair. The exact registry identity guard is tested regardless.
- The campaign does not establish behavior for arbitrary third-party registries or every modded EntityType implementation.
- The raw bypass fixture deliberately corrupts a cached typed collection and is restored at query completion; it is not a production mutation.
- The oracle scan exists only to validate correctness and prevents any inference about speedup.
- No production active rejection is authorized by this campaign alone. Any later performance pilot must remain separately gated and preserve a native fallback.

## Status

## Final disposition — run 49023586129

Status: PASS on both pinned controlled stacks (Lithium and Lithium + Bellows 1.1.3); all three workflow jobs, including the combined summary, passed. Source commit: f92e0b82a25784c98e95a20370eb2d377c681260.

Per stack:
- 142 active typed-section calls; 80 active rejections, all 80 independently confirmed absent by the separate EntityType.tryCast oracle; 116 oracle validations total (80 absent and 36 present).
- All 30 trace-enabled native/active query pairs matched returned entities/order, candidate identity sequences, predicate/match counts and query geometry. The nonspatial exact-type pair produced three rows on each side; all three matched. Four synthetic player cases were checked for native/active result parity but intentionally had trace capture disabled.
- The absent-creeper fixture rejected every visited section without entering native find, tryCast, AABB, consumer or abort-check work. Mixed-section, limit=1, nearest and furthest behavior passed. Negative-type, entity-type-tag, ANY, custom-test, nonspatial and player-list paths remained conservative.
- All 24 live mutation records reconciled. The detached duplicate/failed-remove, raw same-size substitution, raw typed-list exposure, both collection replacement, exception, off-thread and reentrant fallback witnesses passed.
- Registry identity covered 161 exact registered EntityTypes; a distinct-type/shared-Java-class pair was found; the custom EntityTypeTest guard passed. Weak-key collection, no-query materialization control and deliberate bypass injection/restoration also passed.
- Visibility hide and restore each recorded a successful witness. One additional attempt recorded visibility_section_unavailable; retain this diagnostic caveat rather than treating the metric as zero.
- Chunk unload was confirmed and the same entity UUID was present after reload. Both stacks allocated a new storage identity (19 before, 20 after), so the conditional reused-storage stale-count case was not exercised.

The helper reported no errors; active counter health, parser errors and scope errors were zero. The expected conservative fallbacks were observed for uninitialized summaries, non-exact tests, exposed collections, unsupported entity types and the deliberately injected count mismatch.

This closes the C3B2 correctness qualification for the pinned controlled stacks only. It does not authorize production active rejection: the report explicitly records active_rejection_authorized=false. The independent oracle remains in this campaign, and performance_claim=false. No production sources, mixins, published JAR or default selector path changed.

### Remaining gates

1. Run the separately specified uninstrumented C3B cost/performance gate: paired native versus opt-in T0, ordinary no-query control, dense absent/present workloads, CPU and allocation, and real Blastback restoration. Keep correctness witnesses and actual avoided work separate from timing.
2. Keep C3C spatial indexing deferred until its exact AABB geometry, boundaries, section spill, ordering, mutation and lifecycle proof is independently complete.

All 32 C3B2 workflow attempts are accounted for. Fifty-seven uploaded artifacts were registered for evidence preservation; four attempts emitted no artifacts. Two accidental oversized uploads from run 49012204056 (684,512,101 and 255,616,702 bytes; broad 88,345/38,782-file uploads) are recorded by digest but excluded from the Git evidence archive because they exceed the repository's per-file limit. The remaining 55 artifacts, including the final two-stack outputs and combined summary, are scheduled for durable archival.
