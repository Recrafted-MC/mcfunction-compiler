package dev.functioncompiler;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.*;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR070: ordered effectful native context redirects and explicit execute/run
 * transitions. No entity creation or native continuation is synthesized. */
final class ContextTransferStages {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_CONTEXT_TRANSFER");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            FALLBACKS=new LongAdder(), NESTED=new LongAdder(), SUMMON_ATTEMPTS=new LongAdder(),
            SUMMON_SOURCES=new LongAdder(), SUMMON_ERRORS=new LongAdder(),
            SUMMON_EMPTY=new LongAdder(), SKIPS=new LongAdder(), CUSTOM=new LongAdder(), ORDINARY=new LongAdder();
    private ContextTransferStages() {}
    record Shape(int summons,int nestedRuns) {}
    @SuppressWarnings("unchecked")
    static CompositionalCommandPlan.Plan lower(ParsedCommandPlan plan,Identifier owner) {
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || plan.stages().isEmpty())return null;
        var prefix=new ArrayList<CompositionalCommandPlan.Stage>();
        boolean forked=false, expectExecute=true;
        int summons=0,nested=0;
        for(int i=0;i<plan.stages().size();i++) {
            var stage=plan.stages().get(i);
            var c=stage.parsed();
            var names=stage.nodes();
            if(names.isEmpty())return null;
            // A run redirects to the dispatcher root. The next execute must
            // be explicit, rather than assuming the original execute node.
            int start=expectExecute?1:0;
            if(expectExecute && !names.getFirst().equals("execute"))return null;
            if(names.size()<=start)return null;
            var tail=names.subList(start,names.size());
            if(tail.equals(List.of("run")) && c.getRedirectModifier()==null && !c.isForked()) {
                if(i!=plan.stages().size()-1)nested++;
                else if(expectExecute)nested++; // execute run <terminal>
                expectExecute=true;
                continue;
            }
            if(!CompositionalCommandPlan.nativeRedirect(c))return null;
            boolean summon=tail.equals(List.of("summon","entity")) && !c.isForked()
                    && c.getNodes().getLast().getNode() instanceof com.mojang.brigadier.tree.ArgumentCommandNode<?,?> arg
                    && arg.getType() instanceof net.minecraft.commands.arguments.ResourceArgument<?>;
            if(!summon && !List.of("if","unless","store","as","at","positioned","rotated","anchored","in","align","facing","on").contains(tail.getFirst()))return null;
            if(summon)summons++;
            forked|=c.isForked();
            prefix.add(new CompositionalCommandPlan.Stage(c,forked,summon));
            expectExecute=false;
        }
        // Must finish at a root run transition, and actually extend the
        // previously admitted shape; do not steal existing fast paths.
        if(!expectExecute || (summons==0 && nested==0))return null;
        var terminal=plan.terminal();
        var callback=terminal.getCommand();
        if(callback==null || terminal.isForked())return null;
        var mods=forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT;
        var chain=plan.terminalChain();
        CustomCommandExecutor<CommandSourceStack> custom=null;
        ExecuteCommand<CommandSourceStack> ordinary=null;
        TypedScoreIR.Effects effects=null;
        TagMutationTerminal.Kind tagMutation=null;
        GeneralScoreTerminal.Kind generalScore=null;
        DataTerminal.Kind dataTerminal=null;
        ScheduleTerminal.Kind scheduleTerminal=null;
        EffectTerminal.Kind effectTerminal=null;
        GeneralFunctionDispatch.Call dispatch=null;
        if(callback instanceof CustomCommandExecutor<?> executor) {
            if(callback.getClass().getNestHost()!=net.minecraft.server.commands.FunctionCommand.class)return null;
            if(GeneralFunctionDispatch.enabledFor(owner))dispatch=GeneralFunctionDispatch.recognize(plan,true);
            if(dispatch==null && !ScoreAddPrototype.nodeNames(terminal).equals(List.of("function","name")))return null;
            custom=(CustomCommandExecutor<CommandSourceStack>)executor;
        } else {
            if(!plan.ordinaryTerminal() || !callback.getClass().isSynthetic()
                    || !callback.getClass().getNestHost().getName().startsWith("net.minecraft.server.commands."))return null;
            var leaf=CompositionalScoreTerminal.lower(plan,owner);
            if(leaf!=null){terminal=leaf.context();effects=leaf.effects();}
            if(leaf==null){
                var generalLeaf=GeneralScoreTerminal.lower(plan,owner);
                if(generalLeaf!=null){terminal=generalLeaf.context();generalScore=generalLeaf.kind();}
            }
            var tag=TagMutationTerminal.lower(plan,owner);
            if(tag!=null){terminal=tag.context();tagMutation=tag.kind();}
            var data=DataTerminal.lower(plan,owner);
            if(data!=null){terminal=data.context();dataTerminal=data.kind();}
            var schedule=ScheduleTerminal.lower(plan,owner);
            if(schedule!=null){terminal=schedule.context();scheduleTerminal=schedule.kind();}
            var effect=EffectTerminal.lower(plan,owner);
            if(effect!=null){terminal=effect.context();effectTerminal=effect.kind();}
            ordinary=new ExecuteCommand<>(plan.input(),mods,terminal);
        }
        var prepared=CompositionalPredicateStages.prepare(prefix,owner);
        if(DIAGNOSTICS)LOWERED.increment();
        // The native function callback remains authoritative. Count provider
        // invocations in IR069 as well when its descriptor is present.
        return new CompositionalCommandPlan.Plan(plan,prepared,chain,mods,ordinary,custom,
                (int)prepared.stream().filter(s->s.typed()!=null).count(),effects,null,false,null,false,
                dispatch,new Shape(summons,nested),tagMutation,generalScore,dataTerminal,scheduleTerminal,effectTerminal);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void nested(int n){if(DIAGNOSTICS)NESTED.add(n);}
    static void summonAttempt(){if(DIAGNOSTICS)SUMMON_ATTEMPTS.increment();}
    static void summonResult(int n){if(DIAGNOSTICS)SUMMON_SOURCES.add(n);}
    static void summonError(){if(DIAGNOSTICS)SUMMON_ERRORS.increment();}
    static void summonEmpty(){if(DIAGNOSTICS)SUMMON_EMPTY.increment();}
    static void skipped(){if(DIAGNOSTICS)SKIPS.increment();}
    static void custom(int n){if(DIAGNOSTICS)CUSTOM.add(n);}
    static void ordinary(int n){if(DIAGNOSTICS)ORDINARY.add(n);}
    static String diagnostics(){
        return " ir070_lowered="+LOWERED.sum()+" ir070_entered="+ENTERED.sum()
                +" ir070_fallbacks="+FALLBACKS.sum()+" ir070_nested="+NESTED.sum()
                +" ir070_summon_attempts="+SUMMON_ATTEMPTS.sum()+" ir070_summon_sources="+SUMMON_SOURCES.sum()
                +" ir070_summon_errors="+SUMMON_ERRORS.sum()+" ir070_summon_empty="+SUMMON_EMPTY.sum()
                +" ir070_skipped="+SKIPS.sum()+" ir070_custom="+CUSTOM.sum()+" ir070_ordinary="+ORDINARY.sum();
    }
}
