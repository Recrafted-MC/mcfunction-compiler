package dev.functioncompiler;

import com.mojang.brigadier.context.ContextChain;
import dev.functioncompiler.mixin.BuildContextsAccessor;
import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.CustomCommandExecutor;
import net.minecraft.commands.execution.ExecutionContext;
import net.minecraft.commands.execution.ExecutionControl;
import net.minecraft.commands.execution.Frame;
import net.minecraft.commands.execution.UnboundEntryAction;
import net.minecraft.commands.execution.tasks.BuildContexts;
import net.minecraft.resources.Identifier;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.ScoreHolder;
import net.minecraft.world.scores.Scoreboard;

import java.util.List;
import java.util.concurrent.atomic.LongAdder;
import java.util.regex.Pattern;

/**
 * IR043: typed static-call control-flow boundary. Compile only pure score
 * modifiers; delegate the parsed terminal CustomCommandExecutor with its
 * original execution chain, native frame and live function resolution.
 */
final class TypedFunctionDispatch {
    private static final boolean ENABLED =
            TypedCompilerConfiguration.flag("FC_TYPED_IR_DISPATCH");
    private static final boolean DIAGNOSTICS =
            Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final Pattern TARGET = Pattern.compile("^function ([a-z0-9_.-]+:[a-z0-9_./-]+)$");
    private static final LongAdder LOWERED = new LongAdder(), ENTERED = new LongAdder(),
            CALLS = new LongAdder(), SKIPPED = new LongAdder(), FALLBACK = new LongAdder(),
            REUSED = new LongAdder(), EMPTY_DEBITS = new LongAdder(), PROOFS = new LongAdder();
    private TypedFunctionDispatch() {}

    record Plan(UnboundEntryAction<CommandSourceStack> original, String input, Identifier target,
                ContextChain<CommandSourceStack> terminal,
                CustomCommandExecutor<CommandSourceStack> executor,
                CompoundScoreIR.Plan predicates) implements UnboundEntryAction<CommandSourceStack> {
        @Override public void execute(CommandSourceStack source, ExecutionContext<CommandSourceStack> context,
                                      Frame frame) {
            if (PublisherCoverage.ENABLED) PublisherCoverage.boundaryEntry(original);
            if (DIAGNOSTICS) ENTERED.increment();
            // Delegate before any debit or effect. Trace and arbitrary result
            // callbacks retain the exact full native BuildContexts action.
            if (context.tracer() != null || source.callback() != CommandResultCallback.EMPTY
                    || (!predicates.stages().isEmpty() && context.forkLimit() <= 1)) {
                fallback(source, context, frame);
                return;
            }
            if (predicates.stages().isEmpty()) {
                invoke(source, context, frame, ChainModifiers.DEFAULT);
                return;
            }
            Boolean pass = CompositionalPredicateStages.evaluateScalarCall(
                    predicates, input, source, context, REUSED, EMPTY_DEBITS, PROOFS);
            if (pass == null) { fallback(source, context, frame); return; }
            if (pass) invoke(source, context, frame, ChainModifiers.DEFAULT.setForked());
            else if (DIAGNOSTICS) SKIPPED.increment();
        }
        private void invoke(CommandSourceStack source, ExecutionContext<CommandSourceStack> context,
                            Frame frame, ChainModifiers modifiers) {
            if (DIAGNOSTICS) CALLS.increment();
            // Native BuildContexts invokes custom terminals immediately even
            // after the modifier budget reaches zero. Do not charge an
            // ExecuteCommand debit or synthesize a child CallFunction task.
            executor.run(source, terminal, modifiers, ExecutionControl.create(context, frame));
        }
        private void fallback(CommandSourceStack source, ExecutionContext<CommandSourceStack> context, Frame frame) {
            if (DIAGNOSTICS) FALLBACK.increment();
            original.execute(source, context, frame);
        }
    }

    @SuppressWarnings("unchecked")
    static Plan lower(UnboundEntryAction<CommandSourceStack> original, Identifier functionId) {
        return lower(original, functionId, null);
    }

    @SuppressWarnings("unchecked")
    static Plan lower(UnboundEntryAction<CommandSourceStack> original, Identifier functionId, ParsedCommandPlan shared) {
        return lower(original, functionId, shared, true);
    }

    @SuppressWarnings("unchecked")
    static Plan lower(UnboundEntryAction<CommandSourceStack> original, Identifier functionId,
                      ParsedCommandPlan shared, boolean recordLegacyAdmission) {
        if (!ENABLED || !TypedScoreIR.enabledFor(functionId)
                || ProbeConfiguration.scoreAddPrototypeEnabled()
                || ProbeConfiguration.scoreAddTimingEnabled()
                || ProbeConfiguration.fusedRegionPrototypeEnabled()
                || ProbeConfiguration.bytecodeRegionPrototypeEnabled()
                || !(original instanceof BuildContexts.Unbound<?> unbound)) return null;
        var access = (BuildContextsAccessor<CommandSourceStack>) (Object) unbound;
        String input = shared == null ? access.functionCompiler$getCommandInput() : shared.input();
        if (input == null) return null;
        String terminalText = input;
        String[] parts = new String[0];
        if (input.startsWith("execute ")) {
            String[] halves = input.substring(8).split(" run ", -1);
            if (halves.length != 2) return null;
            terminalText = halves[1];
            parts = halves[0].split(" (?=(?:if|unless) score )", -1);
            if (parts.length > CompoundScoreIR.MAX_PREDICATES) return null;
            if (parts.length > 1 && !CompoundScoreIR.enabled()) return null;
        }
        if (shared != null && !shared.conditionsThenRun(parts.length)) return null;
        var matcher = TARGET.matcher(terminalText);
        if (!matcher.matches()) return null;
        Identifier target = Identifier.tryParse(matcher.group(1));
        if (target == null) return null;
        var chain = shared == null ? access.functionCompiler$getCommand() : shared.chain();
        if ((chain.getStage() == ContextChain.Stage.EXECUTE) != (parts.length == 0)) return null;
        List<CompoundScoreIR.Predicate> predicates = parts.length == 0 ? List.of()
                : ScoreAddPrototype.parseDispatchPredicates(chain, parts);
        if (predicates == null) return null;
        if (shared != null) chain = shared.terminalChain();
        else while (chain.getStage() != ContextChain.Stage.EXECUTE) chain = chain.nextStage();
        var terminal = shared == null ? chain.getTopContext() : shared.terminal();
        if (!ScoreAddPrototype.nodeNames(terminal).equals(List.of("function", "name"))
                || !matcher.group(1).equals(ScoreAddPrototype.extractNodeText(terminal, "name"))
                || terminal.isForked()
                || !(terminal.getCommand() instanceof CustomCommandExecutor<?> custom)) return null;
        var plan = CompoundScoreIR.preparePredicates(predicates,
                CompoundScoreIR.dataflowEnabledFor(functionId), null, null);
        if (DIAGNOSTICS && recordLegacyAdmission) LOWERED.increment();
        return new Plan(original, input, target, chain,
                (CustomCommandExecutor<CommandSourceStack>) custom, plan);
    }

    static String diagnostics() {
        return " ir043_lowered=" + LOWERED.sum() + " ir043_entered=" + ENTERED.sum()
                + " ir043_calls=" + CALLS.sum() + " ir043_skipped=" + SKIPPED.sum()
                + " ir043_fallbacks=" + FALLBACK.sum() + " ir043_reused=" + REUSED.sum()
                + " ir043_empty_debits=" + EMPTY_DEBITS.sum() + " ir043_proofs=" + PROOFS.sum();
    }
}
