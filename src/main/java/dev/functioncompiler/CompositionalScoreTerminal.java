package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import dev.functioncompiler.mixin.CommandContextAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.resources.Identifier;
import net.minecraft.world.scores.ScoreAccess;
import net.minecraft.world.scores.ScoreHolder;
import java.util.concurrent.atomic.LongAdder;

/** Typed arithmetic leaf at the original deferred ExecuteCommand position.
 * The native executor owns quota, source callback, trace, profiler, errors,
 * frame and continuation. No parent-chain replay and no retained live scores. */
final class CompositionalScoreTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_STAGE_TERMINALS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            DIRECT=new LongAdder(), FALLBACK=new LongAdder(), MUTATION=new LongAdder(),
            BINARY=new LongAdder(), CALLBACK=new LongAdder(), ARITHMETIC=new LongAdder(),
            ERRORS=new LongAdder(), ALIASES=new LongAdder();
    private final TypedIROptimizer.Step step;
    private final TypedIRPreparedSteps.Prepared prepared;
    private final CommandContext<CommandSourceStack> original;
    private final boolean standalone;

    private CompositionalScoreTerminal(TypedScoreIR.Instruction instruction,
                                       CommandContext<CommandSourceStack> original, boolean standalone) {
        if (!(instruction instanceof TypedScoreIR.Mutation || instruction instanceof TypedScoreIR.Binary))
            throw new IllegalArgumentException("not an ordinary score terminal");
        this.step=TypedIROptimizer.classify(instruction);
        this.prepared=TypedIRPreparedSteps.prepare(instruction);
        this.original=original;
        this.standalone=standalone;
    }

    record Lowered(CommandContext<CommandSourceStack> context, TypedScoreIR.Effects effects) {}
    static Lowered lower(ParsedCommandPlan plan, Identifier owner) {
        return lower(plan,owner,false);
    }
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan, Identifier owner, boolean standalone) {
        if (!ENABLED) return null;
        var instruction=ScoreAddPrototype.lowerCompositionalTerminal(plan,owner);
        if (instruction==null) return null;
        var copy=plan.detachedTerminal();
        ((CommandContextAccessor<CommandSourceStack>) (Object) copy).functionCompiler$setCommand(
                new CompositionalScoreTerminal(instruction,plan.terminal(),standalone));
        if (DIAGNOSTICS) LOWERED.increment();
        return new Lowered(copy,instruction.effects());
    }

    private int fallback(CommandSourceStack source) throws CommandSyntaxException {
        if (DIAGNOSTICS) FALLBACK.increment();
        if (standalone) StandaloneScoreTerminal.leafFallback();
        // Native ExecuteCommand has already charged this terminal. Invoke
        // ONLY its untouched callback with the live transformed source.
        return original.getCommand().run(original.copyFor(source));
    }

    @Override public int run(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if (DIAGNOSTICS) ENTERED.increment();
        if (standalone) StandaloneScoreTerminal.leafEntered();
        var source=context.getSource();
        var board=source.getServer().getScoreboard();
        ScoreHolder target=prepared.targetSelf()?source.getEntity():prepared.targetHolder();
        var objective=board.getObjective(prepared.targetObjective());
        if (target==null || objective==null || objective.getCriteria().isReadOnly()) return fallback(source);
        boolean binary=prepared.binary()!=null;
        ScoreHolder operand=binary?(prepared.operandSelf()?source.getEntity():prepared.operandHolder()):null;
        var operandObjective=!binary?null:prepared.operandSharesTargetObjective()
                ?objective:board.getObjective(prepared.operandObjective());
        if (binary && (operand==null || operandObjective==null)) return fallback(source);
        if (DIAGNOSTICS) {
            DIRECT.increment();
            if (binary) BINARY.increment(); else MUTATION.increment();
            if (source.callback()!=net.minecraft.commands.CommandResultCallback.EMPTY) CALLBACK.increment();
            if (binary && prepared.operandSharesTargetObjective()) ALIASES.increment();
        }
        if (standalone) StandaloneScoreTerminal.leafDirect(binary);
        // No fallback after row creation: writes/listeners and failure effects
        // are observable. Resolve anew for every queued source invocation.
        ScoreAccess score=board.getOrCreatePlayerScore(target,objective);
        ScoreAccess other=binary?board.getOrCreatePlayerScore(operand,operandObjective):null;
        int updated;
        try {
            if (binary && prepared.binary().operation().nativeArithmetic()) {
                if (DIAGNOSTICS) ARITHMETIC.increment();
                prepared.binary().nativeOperation().apply(score,other);
                updated=score.get();
            } else {
                updated=TypedScoreIR.applyCanonicalArithmetic(step,score,other);
            }
            return TypedScoreIRRuntime.sendFeedback(prepared,source,target,objective,updated);
        } catch (CommandSyntaxException error) {
            if (DIAGNOSTICS) ERRORS.increment();
            if (standalone) StandaloneScoreTerminal.leafError();
            // Native runExecutable/ExecuteCommand owns error/failure callback,
            // including the cumulative fork bit. Never retry the mutation.
            throw error;
        }
    }

    static String diagnostics() {
        return " ir063_lowered="+LOWERED.sum()+" ir063_entered="+ENTERED.sum()
                +" ir063_direct="+DIRECT.sum()+" ir063_fallbacks="+FALLBACK.sum()
                +" ir063_mutations="+MUTATION.sum()+" ir063_binaries="+BINARY.sum()
                +" ir063_callbacks="+CALLBACK.sum()+" ir063_arithmetic="+ARITHMETIC.sum()
                +" ir063_errors="+ERRORS.sum()+" ir063_objective_aliases="+ALIASES.sum();
    }
}
