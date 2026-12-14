import java.util.IdentityHashMap;
import java.util.Iterator;
import java.util.List;

/**
 * IR-078C0B7C3B3A research kernel, deliberately independent of Minecraft.
 * NOT a runtime adapter and NOT a production fast path.
 *
 * A map-owned slot is null until the first eligible native find, or DISABLED
 * after any mutable exposure. The adapter must never reset DISABLED and must
 * intercept exposures and all writes from construction, not a capture window.
 * Native section storage remains server-thread confined; synchronization
 * protects this state, not arbitrary concurrent mutation of vanilla lists.
 */
public final class T0PresenceState {
    private static final Object DISABLED = new Object();
    private final List<?> base, typed;
    private final Thread owner = Thread.currentThread();
    private final IdentityHashMap<Object, Integer> counts = new IdentityHashMap<>();
    private int population;
    private boolean valid = true, busy;
    private Object pendingType;
    private int direction;

    @FunctionalInterface
    public interface TypeResolver {
        /** Exact registered type identity, or null for unsupported entities. */
        Object typeOf(Object entity);
    }

    private T0PresenceState(List<?> base, List<?> typed) {
        this.base = base;
        this.typed = typed;
        this.population = base.size();
    }

    /** A map that exposed a mutable list before its first query must stay disabled. */
    public static Object expose(Object slot) {
        if (slot instanceof T0PresenceState s) s.invalidate();
        return DISABLED;
    }

    public static boolean disabled(Object slot) {
        return slot == DISABLED || slot instanceof T0PresenceState s && !s.isValid();
    }

    /** Only call after the actual native find for an eligible exact-type query.
     * Require an ordered identity match of all three collections, and a base
     * alias. This initial candidate declines even a legitimate non-Entity
     * element instead of assuming the base and typed populations coincide.
     */
    public static Object materialize(Object slot, List<?> base, Object baseAlias,
            List<?> typed, Iterable<?> actualFind, TypeResolver resolver) {
        if (slot != null) return slot;
        if (base == null || typed == null || baseAlias != base || actualFind == null)
            return DISABLED;
        if (base.size() != typed.size()) return DISABLED;
        try {
            T0PresenceState s = new T0PresenceState(base, typed);
            Iterator<?> b = base.iterator(), t = typed.iterator(), a = actualFind.iterator();
            while (b.hasNext()) {
                Object e = b.next();
                if (!t.hasNext() || t.next() != e || !a.hasNext() || a.next() != e)
                    return DISABLED;
                Object type = resolver.typeOf(e);
                if (type == null) return DISABLED;
                s.counts.merge(type, 1, Integer::sum);
            }
            return t.hasNext() || a.hasNext() ? DISABLED : s;
        } catch (RuntimeException unsupported) {
            return DISABLED;
        }
    }

    public static boolean mayReject(Object slot, Object exactRegisteredTest,
            List<?> base, Object baseAlias, List<?> typed) {
        return exactRegisteredTest != null && slot instanceof T0PresenceState s
            && s.reject(exactRegisteredTest, base, baseAlias, typed);
    }

    private synchronized boolean isValid() { return valid; }

    private synchronized void invalidate() {
        valid = false;
        busy = false;
        pendingType = null;
    }

    private boolean aliases(List<?> b, Object alias, List<?> t) {
        return b == base && alias == base && t == typed;
    }

    private boolean intact(List<?> b, Object alias, List<?> t) {
        return aliases(b, alias, t) && b.size() == population && t.size() == population;
    }

    private synchronized boolean reject(Object test, List<?> b, Object alias, List<?> t) {
        if (!valid || busy) return false;
        if (Thread.currentThread() != owner || !intact(b, alias, t)) {
            invalidate();
            return false;
        }
        return !counts.containsKey(test);
    }

    /** No materialization on mutation; hook the actual map operation, not the
     * void EntitySection.add wrapper. The actual boolean result must follow.
     * Resolver is invoked only for an already valid, initialized state.
     */
    public static void begin(Object slot, Object entity, boolean adding,
            List<?> b, Object alias, List<?> t, TypeResolver resolver) {
        if (slot instanceof T0PresenceState s) s.start(entity, adding, b, alias, t, resolver);
    }

    private synchronized void start(Object entity, boolean adding,
            List<?> b, Object alias, List<?> t, TypeResolver resolver) {
        if (!valid) return;
        if (busy || Thread.currentThread() != owner || !intact(b, alias, t)) {
            invalidate();
            return;
        }
        busy = true;
        direction = adding ? 1 : -1;
        try {
            Object type = resolver.typeOf(entity);
            if (!valid || type == null) invalidate();
            else pendingType = type;
        } catch (RuntimeException unsupported) {
            invalidate();
        }
    }

    /** A successful remove additionally requires an externally proven
     * removed-type witness (the actual removed entry has the requested type).
     * The kernel cannot infer that fact from List.remove/equals and size alone.
     */
    public static void finish(Object slot, boolean adding, boolean changed,
            boolean removedTypeProven, List<?> b, Object alias, List<?> t) {
        if (slot instanceof T0PresenceState s)
            s.end(adding, changed, removedTypeProven, b, alias, t);
    }

    private synchronized void end(boolean adding, boolean changed,
            boolean removedTypeProven, List<?> b, Object alias, List<?> t) {
        if (!valid) return;
        int expected = changed ? (adding ? 1 : -1) : 0;
        if (!busy || pendingType == null || direction != (adding ? 1 : -1)
                || Thread.currentThread() != owner || !aliases(b, alias, t)
                || (long)b.size() - population != expected
                || (long)t.size() - population != expected
                || (!adding && changed && !removedTypeProven)) {
            invalidate();
            return;
        }
        if (changed) {
            int old = counts.getOrDefault(pendingType, 0);
            if ((!adding && old == 0) || (adding && old == Integer.MAX_VALUE)) {
                invalidate();
                return;
            }
            int next = old + expected;
            if (next == 0) counts.remove(pendingType);
            else counts.put(pendingType, next);
            population += expected;
        }
        pendingType = null;
        busy = false;
    }

    /** An exceptional exit must not publish a partially updated summary.
     * If an adapter cannot intercept an implicit exception, the slot remains
     * busy and rejects nothing; a subsequent mutation invalidates it.
     */
    public static void abort(Object slot) {
        if (slot instanceof T0PresenceState s) s.invalidate();
    }
}
