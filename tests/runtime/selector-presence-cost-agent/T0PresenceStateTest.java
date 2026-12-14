import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class T0PresenceStateTest {
    static final Object A = new String("same"), B = new String("same"), C = new Object();
    record Entry(Object type) {}
    static final T0PresenceState.TypeResolver TYPE = e -> e instanceof Entry x ? x.type() : null;

    static void check(boolean p, String message) {
        if (!p) throw new AssertionError(message);
    }

    static final class Fixture {
        final List<Object> base = new ArrayList<>(), typed = new ArrayList<>();
        Object slot;
        final AtomicInteger calls = new AtomicInteger();
        Object resolve(Object e) { calls.incrementAndGet(); return TYPE.typeOf(e); }
        Fixture(Object... entries) { for (Object e : entries) { base.add(e); typed.add(e); } }
        void init() { slot = T0PresenceState.materialize(slot, base, base, typed, typed, this::resolve); }
        boolean reject(Object t) { return T0PresenceState.mayReject(slot, t, base, base, typed); }
        void begin(Object e, boolean add) { T0PresenceState.begin(slot, e, add, base, base, typed, this::resolve); }
        void end(boolean add, boolean changed, boolean proven) {
            T0PresenceState.finish(slot, add, changed, proven, base, base, typed);
        }
        void add(Object e) { begin(e, true); base.add(e); typed.add(e); end(true, true, true); }
        void remove(int i, boolean proven) {
            Object e = base.get(i); begin(e, false); base.remove(i); typed.remove(i); end(false, true, proven);
        }
    }

    public static void main(String[] args) throws Exception {
        Entry a = new Entry(A), b = new Entry(B);
        Fixture f = new Fixture(a, a, b);
        check(!f.reject(C), "uninitialized fallback");
        f.init();
        check(f.calls.get() == 3 && !f.reject(A) && !f.reject(B) && f.reject(C), "identity keys / materialization");
        for (int i = 0; i < 1000; i++) check(f.reject(C), "steady absence");
        check(f.calls.get() == 3, "steady query must not resolve entity types");
        f.remove(0, true);
        check(!f.reject(A), "duplicate removal retains type");
        f.remove(0, true);
        check(f.reject(A) && !f.reject(B), "last removal");
        f.add(a);
        check(!f.reject(A), "reintroduced type");
        f.begin(a, false); f.end(false, false, false);
        check(!f.reject(A) && f.reject(C), "failed remove no-op");
        check(f.calls.get() == 7, "exactly one type lookup per tracked mutation");

        Fixture cold = new Fixture(a);
        cold.add(b);
        check(cold.slot == null && cold.calls.get() == 0, "no-query mutation must not allocate or resolve");
        cold.slot = T0PresenceState.expose(cold.slot);
        cold.init();
        check(T0PresenceState.disabled(cold.slot) && !cold.reject(C) && cold.calls.get() == 0,
              "pre-query raw exposure permanently disqualifies");

        Fixture exposed = new Fixture(a);
        exposed.init();
        exposed.slot = T0PresenceState.expose(exposed.slot);
        exposed.typed.set(0, b);
        check(!exposed.reject(B) && T0PresenceState.disabled(exposed.slot), "same-size exposed substitution");

        Fixture replacement = new Fixture(a);
        replacement.init();
        check(!T0PresenceState.mayReject(replacement.slot, C, replacement.base,
            replacement.base, new ArrayList<>(replacement.typed)), "typed list replacement");
        check(T0PresenceState.disabled(replacement.slot), "alias change permanently disqualifies");

        Fixture wrongOrder = new Fixture(a, b);
        wrongOrder.typed.set(0, b); wrongOrder.typed.set(1, a); wrongOrder.init();
        check(T0PresenceState.disabled(wrongOrder.slot), "ordered projection mismatch");
        Fixture wrongActual = new Fixture(a);
        wrongActual.slot = T0PresenceState.materialize(null, wrongActual.base, wrongActual.base,
            wrongActual.typed, List.of(b), TYPE);
        check(T0PresenceState.disabled(wrongActual.slot), "actual native find mismatch");
        Fixture wrongAlias = new Fixture(a);
        wrongAlias.slot = T0PresenceState.materialize(null, wrongAlias.base, List.of(a),
            wrongAlias.typed, wrongAlias.typed, TYPE);
        check(T0PresenceState.disabled(wrongAlias.slot), "base alias mismatch");
        Fixture unknown = new Fixture(new Object());
        unknown.init();
        check(T0PresenceState.disabled(unknown.slot), "unsupported element");
        Fixture unknownAdd = new Fixture(a);
        unknownAdd.init(); unknownAdd.add(new Object());
        check(T0PresenceState.disabled(unknownAdd.slot), "unsupported new entity");

        Fixture busy = new Fixture(a);
        busy.init(); busy.begin(b, true);
        check(!busy.reject(C), "busy fallback");
        busy.begin(b, true);
        check(T0PresenceState.disabled(busy.slot), "reentrant mutation invalidates");
        Fixture exception = new Fixture(a);
        exception.init(); exception.begin(b, true); T0PresenceState.abort(exception.slot);
        check(!exception.reject(C), "exception invalidates");
        Fixture implicit = new Fixture(a);
        implicit.init(); implicit.begin(b, true);
        check(!implicit.reject(C), "implicit exceptional exit remains busy");
        implicit.begin(b, true);
        check(T0PresenceState.disabled(implicit.slot), "next mutation invalidates abandoned operation");

        Fixture unproven = new Fixture(a, b);
        unproven.init(); unproven.remove(0, false);
        check(T0PresenceState.disabled(unproven.slot), "cannot infer removed identity/type from size");
        Fixture delta = new Fixture(a);
        delta.init(); delta.begin(b, true); delta.base.add(b); delta.end(true, true, true);
        check(T0PresenceState.disabled(delta.slot), "mismatched collection deltas");
        Fixture unpaired = new Fixture(a);
        unpaired.init(); unpaired.end(true, true, true);
        check(T0PresenceState.disabled(unpaired.slot), "unpaired completion");

        Fixture thread = new Fixture(a);
        thread.init();
        AtomicBoolean rejected = new AtomicBoolean(true);
        Thread other = new Thread(() -> rejected.set(thread.reject(C)));
        other.start(); other.join();
        check(!rejected.get() && T0PresenceState.disabled(thread.slot), "foreign query invalidates");
        Fixture mutationThread = new Fixture(a);
        mutationThread.init();
        Thread writer = new Thread(() -> mutationThread.begin(b, true));
        writer.start(); writer.join();
        check(T0PresenceState.disabled(mutationThread.slot), "foreign mutation invalidates");

        System.out.println("C3B3A standalone state-machine witnesses passed (not runtime qualification)");
    }
}
