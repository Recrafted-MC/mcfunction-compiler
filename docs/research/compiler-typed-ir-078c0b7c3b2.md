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

Implementation and CI results pending. Preserve both passing and failing originals, including complete runtime reports, query traces, active decisions, mutation events, helper health, and the final two-stack summary.
