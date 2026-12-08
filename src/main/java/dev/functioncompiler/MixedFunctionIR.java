package dev.functioncompiler;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.UnboundEntryAction;
import net.minecraft.commands.functions.PlainTextFunction;
import net.minecraft.commands.execution.tasks.BuildContexts;
import dev.functioncompiler.mixin.BuildContextsAccessor;
import net.minecraft.resources.Identifier;
import net.minecraft.network.chat.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

/**
 * COMPILER-IR-016: immutable, source-positioned mixed function IR.
 *
 * The semantic unit is an original Minecraft function entry, not a scoreboard
 * write. A typed region may replace 2..64 consecutive validated entries; an
 * opaque barrier retains the EXACT original UnboundEntryAction at that source
 * position. No optimizer can legally move across an opaque barrier, including
 * /function, /return, forked execute, macro or modded commands.
 *
 * The initial backend materializes these nodes to native queue entries: it
 * deliberately does NOT schedule opaque actions from a custom direct cursor.
 * The only direct-scheduler admission remains an all-bytecode program.
 */
final class MixedFunctionIR {
    private static final boolean DIAGNOSTICS =
            Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final int MAX_LEDGER_FUNCTIONS = 2048;
    private static final int MAX_LAYOUT_NODES = 24;
    private static final ConcurrentHashMap<String, String> LEDGER =
            new ConcurrentHashMap<>();
    private static final LongAdder VISITED = new LongAdder();
    private static final LongAdder MIXED = new LongAdder();
    private static final LongAdder TYPED_NODES = new LongAdder();
    private static final LongAdder TYPED_LINES = new LongAdder();
    private static final LongAdder OPAQUE_NODES = new LongAdder();
    private static final LongAdder SINGLETON_NODES = new LongAdder();
    private static final LongAdder DISPATCH_BARRIERS = new LongAdder();
    // IR-018 audit classification only. Conditional function calls retain
    // their original EntryAction; no child-frame semantics are synthesized.
    private static final java.util.regex.Pattern DISPATCH_SOURCE =
            java.util.regex.Pattern.compile(
                    "^execute (?:if|unless) score .+ run function .+$");

    private MixedFunctionIR() {}

    sealed interface Node permits TypedRegion, OpaqueBarrier, TypedCallBoundary, TypedGuardBoundary, TypedStoreBoundary, TypedContextCallBoundary, CompositionalBoundary {
        int firstSourceIndex();
        int sourceCount();
        UnboundEntryAction<CommandSourceStack> action();
    }

    record TypedRegion(
            int firstSourceIndex,
            TypedScoreIR.Program typed,
            UnboundEntryAction<CommandSourceStack> action,
            boolean bytecode
    ) implements Node {
        TypedRegion {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(typed);
            java.util.Objects.requireNonNull(action);
        }

        @Override
        public int sourceCount() { return typed.instructions().size(); }
    }

    // A typed control-flow node, not a straight-line score region. It owns
    // exactly one original source position and never crosses a child call.
    record TypedCallBoundary(int firstSourceIndex, TypedFunctionDispatch.Plan plan,
            UnboundEntryAction<CommandSourceStack> action) implements Node {
        TypedCallBoundary {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(plan);
            java.util.Objects.requireNonNull(action);
        }
        @Override public int sourceCount() { return 1; }
    }

    /** IR044: one prevalidated conditional native terminal, one source slot. */
    record TypedGuardBoundary(int firstSourceIndex, TypedConditionalTerminal.Plan plan)
            implements Node {
        TypedGuardBoundary {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(plan);
        }
        @Override public int sourceCount() { return 1; }
        @Override public UnboundEntryAction<CommandSourceStack> action() { return plan; }
    }

    /** IR045: native score-store redirect and deferred ordinary terminal. */
    record TypedStoreBoundary(int firstSourceIndex, TypedNativeStore.Plan plan) implements Node {
        TypedStoreBoundary {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(plan);
        }
        @Override public int sourceCount() { return 1; }
        @Override public UnboundEntryAction<CommandSourceStack> action() { return plan; }
    }

    /** IR048: one source-transforming native custom-terminal boundary. */
    record TypedContextCallBoundary(int firstSourceIndex, TypedContextDispatch.Plan plan) implements Node {
        TypedContextCallBoundary {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(plan);
        }
        @Override public int sourceCount() { return 1; }
        @Override public UnboundEntryAction<CommandSourceStack> action() { return plan; }
    }

    record CompositionalBoundary(int firstSourceIndex, CompositionalCommandPlan.Plan plan) implements Node {
        CompositionalBoundary {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(plan);
        }
        @Override public int sourceCount() { return 1; }
        @Override public UnboundEntryAction<CommandSourceStack> action() { return plan; }
    }

    enum BarrierKind {
        UNSUPPORTED_OR_CONTROL, FUNCTION_DISPATCH, TYPED_SINGLETON
    }

    record OpaqueBarrier(
            int firstSourceIndex,
            UnboundEntryAction<CommandSourceStack> action,
            BarrierKind kind
    ) implements Node {
        OpaqueBarrier {
            if (firstSourceIndex < 0) throw new IllegalArgumentException("negative source index");
            java.util.Objects.requireNonNull(action);
            java.util.Objects.requireNonNull(kind);
        }

        @Override
        public int sourceCount() { return 1; }
    }

    record Program(Identifier id, int sourceCount, List<Node> nodes) {
        Program {
            java.util.Objects.requireNonNull(id);
            nodes = List.copyOf(nodes);
            if (sourceCount < 0 || sourceCount < nodes.size()) {
                throw new IllegalArgumentException("invalid original function size");
            }
            // This is a code-generation correctness assertion: every source
            // entry occurs once and in original order, with no holes or overlap.
            int expected = 0;
            for (Node node : nodes) {
                if (node.firstSourceIndex() != expected || node.sourceCount() <= 0) {
                    throw new IllegalArgumentException(
                            "IR016 source span gap or overlap at " + expected);
                }
                if (node instanceof TypedRegion region) {
                    if (region.sourceCount() < 2
                            || region.sourceCount() > TypedScoreIR.MAX_REGION_LENGTH) {
                        throw new IllegalArgumentException("invalid typed region length");
                    }
                    for (TypedScoreIR.Instruction instruction
                            : region.typed().instructions()) {
                        if (!instruction.effects().observableBoundary()) {
                            throw new IllegalArgumentException(
                                    "typed instruction has no effect boundary");
                        }
                    }
                }
                expected += node.sourceCount();
            }
            if (expected != sourceCount) {
                throw new IllegalArgumentException(
                        "IR016 original function entries were dropped or duplicated");
            }
        }

        int compositionalCount() {
            return (int) nodes.stream().filter(CompositionalBoundary.class::isInstance).count();
        }
        int typedCallCount() {
            return (int) nodes.stream().filter(TypedCallBoundary.class::isInstance).count();
        }

        int typedContextCallCount() {
            return (int) nodes.stream().filter(TypedContextCallBoundary.class::isInstance).count();
        }

        int typedStoreCount() {
            return (int) nodes.stream().filter(TypedStoreBoundary.class::isInstance).count();
        }

        int typedGuardCount() {
            return (int) nodes.stream().filter(TypedGuardBoundary.class::isInstance).count();
        }

        int typedRegionCount() {
            return (int) nodes.stream().filter(TypedRegion.class::isInstance).count();
        }

        int typedSourceCount() {
            return nodes.stream().filter(TypedRegion.class::isInstance)
                    .mapToInt(Node::sourceCount).sum();
        }

        int opaqueCount() {
            return (int) nodes.stream().filter(OpaqueBarrier.class::isInstance).count();
        }

        int singletonCount() {
            return (int) nodes.stream().filter(n -> n instanceof OpaqueBarrier b
                    && b.kind() == BarrierKind.TYPED_SINGLETON).count();
        }

        int dispatchBarrierCount() {
            return (int) nodes.stream().filter(n -> n instanceof OpaqueBarrier b
                    && b.kind() == BarrierKind.FUNCTION_DISPATCH).count();
        }

        List<UnboundEntryAction<CommandSourceStack>> executableEntries() {
            return List.copyOf(nodes.stream().map(Node::action).toList());
        }

        /**
         * This returns null unless EVERY node is generated JVM code.
         * Crucially, a call, return, macro, singleton or backend failure
         * cannot be sneaked into IR-012's no-child-frame direct cursor.
         */
        List<UnboundEntryAction<CommandSourceStack>> directBytecodeChunks() {
            if (sourceCount < 2 || sourceCount > 4096
                    || typedRegionCount() == 0 || typedSourceCount() != sourceCount
                    || nodes.stream().anyMatch(n -> !(n instanceof TypedRegion t)
                            || !t.bytecode())) {
                return null;
            }
            return executableEntries();
        }

        String summary() {
            StringBuilder layout = new StringBuilder();
            int count = 0;
            for (Node node : nodes) {
                if (count++ >= MAX_LAYOUT_NODES) {
                    layout.append(",...");
                    break;
                }
                if (!layout.isEmpty()) layout.append(',');
                layout.append(node instanceof TypedRegion t
                        ? (t.bytecode() ? "J" : "I")
                        : node instanceof TypedCallBoundary ? "D"
                        : node instanceof TypedGuardBoundary ? "G"
                        : node instanceof TypedStoreBoundary ? "T"
                        : node instanceof TypedContextCallBoundary ? "H"
                        : node instanceof CompositionalBoundary ? "C"

                        : node instanceof OpaqueBarrier b
                            && b.kind() == BarrierKind.TYPED_SINGLETON ? "S"
                        : node instanceof OpaqueBarrier b
                            && b.kind() == BarrierKind.FUNCTION_DISPATCH ? "F" : "V");
                layout.append(node.firstSourceIndex() + 1).append(':')
                        .append(node.sourceCount());
            }
            return "IR016 function=" + id + " source_lines=" + sourceCount
                    + " typed_lines=" + typedSourceCount()
                    + " typed_regions=" + typedRegionCount()
                    + " compositional=" + compositionalCount()
                    + " typed_calls=" + typedCallCount()
                    + " typed_context_calls=" + typedContextCallCount()
                    + " typed_guards=" + typedGuardCount()
                    + " typed_stores=" + typedStoreCount()
                    + " opaque_barriers=" + opaqueCount()
                    + " singleton_barriers=" + singletonCount()
                    + " dispatch_barriers=" + dispatchBarrierCount()



                    + " direct_candidate=" + (directBytecodeChunks() != null)
                    + " layout=" + layout;
        }
    }

    static Program lower(PlainTextFunction<CommandSourceStack> original) {
        return lower(original, original.id(), false);
    }

    static Program lower(PlainTextFunction<CommandSourceStack> original, Identifier owner, boolean detached) {
        List<Node> nodes = new ArrayList<>();
        List<TypedScoreIR.Instruction> pending = new ArrayList<>();
        List<UnboundEntryAction<CommandSourceStack>> entries = original.entries();
        List<ParsedCommandPlan> represented = detached && CompilerCoverageLedger.enabled()
                ? new ArrayList<>(entries.size()) : null;
        int first = 0;
        for (int index = 0; index < entries.size(); index++) {
            UnboundEntryAction<CommandSourceStack> entry = entries.get(index);
            ParsedCommandPlan shared = detached ? ParsedCommandPlan.capture(entry) : null;
            if (represented != null) represented.add(shared);
            boolean consolidated = detached && CompositionalCommandPlan.consolidatedFor(owner);
            TypedFunctionDispatch.Plan call = consolidated ? null : TypedFunctionDispatch.lower(entry, owner, shared);
            if (call != null) {
                flush(nodes, pending, first, owner, detached);
                nodes.add(new TypedCallBoundary(index, call, call));
                continue;
            }
            // Preserve optimized score regions and static call dataflow.
            // Otherwise migrate native-backed G/T/H shapes to a shared
            // compositional backend when independently enabled.
            TypedScoreIR.Instruction instruction = null;
            if (detached && CompositionalCommandPlan.enabled()) {
                instruction = ScoreAddPrototype.lowerCompound(entry, owner, shared);
                if (instruction == null) instruction = ScoreAddPrototype.lowerDetached(shared, owner);
                if (instruction == null) {
                    var compositional = CompositionalCommandPlan.lower(shared, owner);
                    if (compositional != null) {
                        flush(nodes, pending, first, owner, detached);
                        nodes.add(new CompositionalBoundary(index, compositional));
                        continue;
                    }
                }
            }
            TypedContextDispatch.Plan contextCall = consolidated ? null : TypedContextDispatch.lower(entry, owner, shared);
            if (contextCall != null) {
                flush(nodes, pending, first, owner, detached);
                nodes.add(new TypedContextCallBoundary(index, contextCall));
                continue;
            }
            TypedConditionalTerminal.Plan guard = consolidated ? null : TypedConditionalTerminal.lower(entry, owner, shared);
            if (guard != null) {
                flush(nodes, pending, first, owner, detached);
                nodes.add(new TypedGuardBoundary(index, guard));
                continue;
            }
            TypedNativeStore.Plan store = consolidated ? null : TypedNativeStore.lower(entry, owner, shared);
            if (store != null) {
                flush(nodes, pending, first, owner, detached);
                nodes.add(new TypedStoreBoundary(index, store));
                continue;
            }
            if (instruction == null) instruction = ScoreAddPrototype.lowerCompound(entry, owner, shared);
            if (instruction == null) instruction = detached
                    ? ScoreAddPrototype.lowerDetached(shared, owner)
                    : TypedScoreIR.lower(entry);
            if (instruction == null) {
                flush(nodes, pending, first, owner, detached);
                nodes.add(new OpaqueBarrier(index, entry,
                        isFunctionDispatch(entry) ? BarrierKind.FUNCTION_DISPATCH
                                : BarrierKind.UNSUPPORTED_OR_CONTROL));
            } else {
                if (pending.isEmpty()) first = index;
                if (pending.size() == TypedScoreIR.MAX_REGION_LENGTH) {
                    flush(nodes, pending, first, owner, detached);
                    first = index;
                }
                pending.add(instruction);
            }
        }
        flush(nodes, pending, first, owner, detached);
        Program program = new Program(original.id(), entries.size(), nodes);
        if (represented != null) CompilerCoverageLedger.record(owner, program, represented);
        if (PublisherCoverage.ENABLED) PublisherCoverage.lowered(owner,original,program);
        if (DIAGNOSTICS) {
            VISITED.increment();
            if (program.typedRegionCount() > 0 && program.opaqueCount() > 0) MIXED.increment();
            TYPED_NODES.add(program.typedRegionCount());
            TYPED_LINES.add(program.typedSourceCount());
            OPAQUE_NODES.add(program.opaqueCount());
            SINGLETON_NODES.add(program.singletonCount());
            DISPATCH_BARRIERS.add(program.dispatchBarrierCount());
            if (LEDGER.size() < MAX_LEDGER_FUNCTIONS) {
                LEDGER.put(program.id().toString(), program.summary());
            }
        }
        return program;
    }

    /**
     * Source-shape reporting ONLY: function calls are not typed instructions.
     * The exact original Minecraft BuildContexts action is preserved, even if
     * this deliberately broad classification matches more than one stage.
     */
    private static boolean isFunctionDispatch(
            UnboundEntryAction<CommandSourceStack> entry
    ) {
        if (!(entry instanceof BuildContexts.Unbound<?>)) return false;
        String source = ((BuildContextsAccessor<CommandSourceStack>) (Object) entry)
                .functionCompiler$getCommandInput();
        return source != null && DISPATCH_SOURCE.matcher(source).matches();
    }

    private static void flush(
            List<Node> nodes,
            List<TypedScoreIR.Instruction> pending,
            int first, Identifier functionId, boolean detached
    ) {
        if (pending.isEmpty()) return;
        if (pending.size() == 1) {
            // A singleton remains a separate native-queued source slot,
            // never a region or an all-bytecode direct-scheduler candidate.
            var terminal=detached?StandaloneScoreTerminal.lower(pending.getFirst(),functionId):null;
            if (terminal!=null) nodes.add(new CompositionalBoundary(first,terminal));
            else nodes.add(new OpaqueBarrier(first,
                    pending.getFirst().vanilla().original(), BarrierKind.TYPED_SINGLETON));
        } else {
            TypedScoreIR.Program typed = new TypedScoreIR.Program(pending);
            TypedScoreIR.EmittedRegion emitted = TypedScoreIR.emitRegion(typed, functionId);
            nodes.add(new TypedRegion(first, typed, emitted.action(), emitted.bytecode()));
        }
        pending.clear();
    }

    static String diagnostics() {
        return " ir016_visited=" + VISITED.sum()
                + " ir016_mixed_functions=" + MIXED.sum()
                + " ir016_typed_regions=" + TYPED_NODES.sum()
                + " ir016_typed_lines=" + TYPED_LINES.sum()
                + " ir016_opaque_barriers=" + OPAQUE_NODES.sum()
                + " ir016_singletons=" + SINGLETON_NODES.sum()
                + " ir018_dispatch_barriers=" + DISPATCH_BARRIERS.sum();
    }

    static int report(CommandSourceStack source, String id) {
        String result = DIAGNOSTICS ? LEDGER.get(id) : null;
        String message = result == null ? "IR016 no ledger entry for " + id : result;
        source.sendSuccess(() -> Component.literal(message), false);
        return 1;
    }
}
