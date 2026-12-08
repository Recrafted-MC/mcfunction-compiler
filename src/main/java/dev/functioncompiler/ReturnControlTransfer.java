package dev.functioncompiler;

import com.mojang.brigadier.context.ContextChain;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.*;
import net.minecraft.resources.Identifier;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR067: an effect/continuation fence, never a straight-line score instruction.
 * Only a native ReturnCommand callback can authorize control transfer. The
 * untouched suffix of return-run remains owned by the actual native modifier.
 * No synthesized frame, result callback, return flag, or quota debit. */
final class ReturnControlTransfer {
    private static final boolean ENABLED = TypedCompilerConfiguration.flag("FC_TYPED_IR_RETURN_TRANSFER");
    private static final boolean DIAGNOSTICS = Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            FALLBACK=new LongAdder(), RUN=new LongAdder(), VALUE=new LongAdder(),
            FAIL=new LongAdder(), EMPTY_RUN=new LongAdder(), SOURCES=new LongAdder();
    private ReturnControlTransfer() {}
    enum Kind { VALUE, FAIL, RUN }
    record Transfer(Kind kind, ContextChain<CommandSourceStack> chain,
                    CustomModifierExecutor<CommandSourceStack> redirect,
                    CustomCommandExecutor<CommandSourceStack> terminal) {
        void runModifier(CommandSourceStack original, List<CommandSourceStack> sources,
                         ChainModifiers modifiers, ExecutionContext<CommandSourceStack> context, Frame frame) {
            if (DIAGNOSTICS) { RUN.increment(); SOURCES.add(sources.size()); if(sources.isEmpty()) EMPTY_RUN.increment(); }
            redirect.apply(original,sources,chain,modifiers,ExecutionControl.create(context,frame));
        }
        void runTerminal(CommandSourceStack single, List<CommandSourceStack> many,
                         ChainModifiers modifiers, ExecutionContext<CommandSourceStack> context, Frame frame) {
            var control=ExecutionControl.create(context,frame);
            if(many==null) invoke(single,modifiers,control);
            else for(var transformed:many) invoke(transformed,modifiers,control);
        }
        private void invoke(CommandSourceStack source,ChainModifiers modifiers,ExecutionControl<CommandSourceStack> control) {
            if(DIAGNOSTICS) { if(kind==Kind.VALUE) VALUE.increment(); else FAIL.increment(); SOURCES.increment(); }
            terminal.run(source,chain,modifiers,control);
        }
    }
    record Admission(List<CompositionalCommandPlan.Stage> prefix, ChainModifiers modifiers, Transfer transfer) {}
    private static boolean nativeReturn(Object callback) {
        return callback!=null && callback.getClass().getNestHost().getName()
                .equals("net.minecraft.server.commands.ReturnCommand");
    }
    @SuppressWarnings("unchecked")
    static Admission lower(ParsedCommandPlan plan, Identifier owner) {
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner))return null;
        var prefix=new ArrayList<CompositionalCommandPlan.Stage>();
        var chain=plan.chain();
        boolean forked=false;
        for(var stage:plan.stages()) {
            var ctx=stage.parsed();
            var callback=ctx.getRedirectModifier();
            forked|=ctx.isForked();
            if(stage.nodes().equals(List.of("return","run")) && callback instanceof CustomModifierExecutor<?> redirect
                    && nativeReturn(callback)) {
                if(chain.getStage()==ContextChain.Stage.EXECUTE || chain.getTopContext()!=ctx)return null;
                return admit(prefix,forked,new Transfer(Kind.RUN,chain,(CustomModifierExecutor<CommandSourceStack>)redirect,null));
            }
            // The null RUN transition has neither a modifier debit nor an effect.
            if(callback==null && !ctx.isForked() && (stage.nodes().equals(List.of("run"))
                    || stage.nodes().equals(List.of("execute","run")))) {
                chain=chain.nextStage();continue;
            }
            if(stage.kind()!=ParsedCommandPlan.Kind.CONTEXT && stage.kind()!=ParsedCommandPlan.Kind.CONDITION
                    && stage.kind()!=ParsedCommandPlan.Kind.STORE)return null;
            if(!CompositionalCommandPlan.nativeRedirect(ctx))return null;
            prefix.add(new CompositionalCommandPlan.Stage(ctx,forked));
            chain=chain.nextStage();
        }
        var ctx=plan.terminal();
        var callback=ctx.getCommand();
        if(ctx.isForked() || !(callback instanceof CustomCommandExecutor<?> terminal) || !nativeReturn(callback))return null;
        var nodes=ScoreAddPrototype.nodeNames(ctx);
        Kind kind=nodes.equals(List.of("return","value"))?Kind.VALUE:
                nodes.equals(List.of("return","fail"))?Kind.FAIL:null;
        if(kind==null || chain.getStage()!=ContextChain.Stage.EXECUTE || chain.getTopContext()!=ctx)return null;
        return admit(prefix,forked,new Transfer(kind,chain,null,(CustomCommandExecutor<CommandSourceStack>)terminal));
    }
    private static Admission admit(List<CompositionalCommandPlan.Stage> prefix,boolean forked,Transfer transfer) {
        if(DIAGNOSTICS)LOWERED.increment();
        return new Admission(List.copyOf(prefix),forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT,transfer);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACK.increment();}
    static String diagnostics(){
        return " ir067_lowered="+LOWERED.sum()+" ir067_entered="+ENTERED.sum()+" ir067_fallbacks="+FALLBACK.sum()
                +" ir067_run="+RUN.sum()+" ir067_value="+VALUE.sum()+" ir067_fail="+FAIL.sum()
                +" ir067_empty_run="+EMPTY_RUN.sum()+" ir067_sources="+SOURCES.sum();
    }
}
