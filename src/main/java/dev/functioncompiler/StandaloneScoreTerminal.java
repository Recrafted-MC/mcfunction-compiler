package dev.functioncompiler;

import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import java.util.ArrayList;
import java.util.concurrent.atomic.LongAdder;

/** IR068: one validated score instruction at a native deferred execution
 * boundary. Not a one-instruction region or a direct scheduler candidate. */
final class StandaloneScoreTerminal {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_STANDALONE_TERMINALS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), BARE=new LongAdder(), GUARDED=new LongAdder(),
            ENTERED=new LongAdder(), FALLBACK=new LongAdder(), QUEUED=new LongAdder(),
            LEAF=new LongAdder(), DIRECT=new LongAdder(), LEAF_FALLBACK=new LongAdder(),
            MUTATION=new LongAdder(), BINARY=new LongAdder(), ERROR=new LongAdder();
    private StandaloneScoreTerminal() {}

    static CompositionalCommandPlan.Plan lower(TypedScoreIR.Instruction instruction, Identifier owner) {
        if (!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner)) return null;
        // Reuse exact original parsed callback and independently validated
        // terminal admission. Never reuse the region's detached wrapper or
        // execute a region instruction through its region-specific quota path.
        var plan=ParsedCommandPlan.capture(instruction.vanilla().original());
        if (plan==null || !plan.ordinaryTerminal()) return null;
        boolean bare=plan.stages().isEmpty();
        if (!bare && !plan.nativeRedirectsThenRun()) return null;
        if (bare && !(instruction instanceof TypedScoreIR.Mutation || instruction instanceof TypedScoreIR.Binary))
            return null;
        if (!bare && !(instruction instanceof TypedScoreIR.Conditional || instruction instanceof TypedScoreIR.Compound))
            return null;
        var stages=new ArrayList<CompositionalCommandPlan.Stage>();
        boolean forked=false;
        if (!bare) for (var stage:plan.stages().subList(0,plan.stages().size()-1)) {
            // Only score-condition prefixes of an already validated typed
            // singleton. Any unsupported prefix retains the original action.
            if (stage.kind()!=ParsedCommandPlan.Kind.CONDITION
                    || !CompositionalCommandPlan.nativeRedirect(stage.parsed())) return null;
            forked|=stage.parsed().isForked();
            stages.add(new CompositionalCommandPlan.Stage(stage.parsed(),forked));
        }
        var leaf=CompositionalScoreTerminal.lower(plan,owner,true);
        if (leaf==null) return null;
        var prepared=CompositionalPredicateStages.prepare(stages,owner);
        var mods=forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT;
        var ordinary=new ExecuteCommand<>(plan.input(),mods,leaf.context());
        if (DIAGNOSTICS) { LOWERED.increment(); if (bare) BARE.increment(); else GUARDED.increment(); }
        return new CompositionalCommandPlan.Plan(plan,prepared,plan.terminalChain(),mods,
                ordinary,null,(int)prepared.stream().filter(s->s.typed()!=null).count(),
                leaf.effects(),null,bare,null,true);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACK.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void leafEntered(){if(DIAGNOSTICS)LEAF.increment();}
    static void leafFallback(){if(DIAGNOSTICS)LEAF_FALLBACK.increment();}
    static void leafDirect(boolean binary){if(DIAGNOSTICS){DIRECT.increment();if(binary)BINARY.increment();else MUTATION.increment();}}
    static void leafError(){if(DIAGNOSTICS)ERROR.increment();}
    static String diagnostics(){
        return " ir068_lowered="+LOWERED.sum()+" ir068_bare="+BARE.sum()+" ir068_guarded="+GUARDED.sum()
                +" ir068_entered="+ENTERED.sum()+" ir068_fallbacks="+FALLBACK.sum()+" ir068_queued="+QUEUED.sum()
                +" ir068_leaf="+LEAF.sum()+" ir068_direct="+DIRECT.sum()+" ir068_leaf_fallbacks="+LEAF_FALLBACK.sum()
                +" ir068_mutations="+MUTATION.sum()+" ir068_binaries="+BINARY.sum()+" ir068_errors="+ERROR.sum();
    }
}
