package dev.functioncompiler;

import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.context.ContextChain;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.*;
import net.minecraft.commands.execution.tasks.BuildContexts;
import net.minecraft.commands.execution.tasks.ContinuationTask;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** One ordered native-backed execution plan, with independently admitted typed
 * score predicate stages. Native callbacks, selector order and terminal scheduling remain native.
 * Unknown custom modifiers and terminals remain opaque; IR067 admits only native return transfer. */
final class CompositionalCommandPlan {
    private static final boolean ENABLED = TypedCompilerConfiguration.flag("FC_TYPED_IR_COMPOSITIONAL");
    private static final boolean CONSOLIDATED = TypedCompilerConfiguration.flag("FC_TYPED_IR_CONSOLIDATED_BOUNDARIES");
    private static final LongAdder CALL_LOWERED=new LongAdder(), CALL_ENTERED=new LongAdder(),
            CALL_PASS=new LongAdder(), CALL_SKIP=new LongAdder(), CALL_FALLBACK=new LongAdder(),
            CALL_REUSED=new LongAdder(), CALL_EMPTY_DEBITS=new LongAdder(), CALL_PROOFS=new LongAdder(),
            STORE_CALLBACK=new LongAdder(), SINGLE=new LongAdder(), MULTI=new LongAdder();
    static boolean consolidatedFor(Identifier owner) {
        return ENABLED && CONSOLIDATED && TypedCompilerConfiguration.unifiedFor(owner);
    }
    private static final boolean DIAGNOSTICS = Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            FALLBACK=new LongAdder(), DEBITS=new LongAdder(), EMPTY_DEBITS=new LongAdder(),
            MODIFIERS=new LongAdder(), MULTI_STAGES=new LongAdder(), ERRORS=new LongAdder(),
            LIMIT_ERRORS=new LongAdder(), EMPTY=new LongAdder(), ORDINARY=new LongAdder(),
            CUSTOM=new LongAdder(), SOURCES=new LongAdder();
    private CompositionalCommandPlan() {}
    static boolean enabled() { return ENABLED; }
    record Stage(CommandContext<CommandSourceStack> parsed, boolean forked,
                 CompositionalPredicateStages.Effects effects,
                 CompositionalPredicateStages.Typed typed, boolean summon) {
        Stage(CommandContext<CommandSourceStack> parsed,boolean forked,
              CompositionalPredicateStages.Effects effects,CompositionalPredicateStages.Typed typed) {
            this(parsed,forked,effects,typed,false);
        }
        Stage(CommandContext<CommandSourceStack> parsed,boolean forked,boolean summon) {
            this(parsed,forked,CompositionalPredicateStages.Effects.nativeStage(),null,summon);
        }
        Stage(CommandContext<CommandSourceStack> parsed, boolean forked) {
            this(parsed,forked,CompositionalPredicateStages.Effects.nativeStage(),null);
        }
    }
    record Plan(ParsedCommandPlan original, List<Stage> stages, ContextChain<CommandSourceStack> terminalChain,
                ChainModifiers modifiers, ExecuteCommand<CommandSourceStack> ordinary,
                CustomCommandExecutor<CommandSourceStack> custom, int typedStageCount,
                TypedScoreIR.Effects terminalEffects, CompoundScoreIR.Plan scalarCall,
                boolean allowInitialCallback, ReturnControlTransfer.Transfer transfer, boolean standalone, GeneralFunctionDispatch.Call dispatch, ContextTransferStages.Shape contextTransfer, TagMutationTerminal.Kind tagMutation, GeneralScoreTerminal.Kind generalScore, DataTerminal.Kind dataTerminal, ScheduleTerminal.Kind scheduleTerminal, EffectTerminal.Kind effectTerminal, TeleportTerminal.Kind teleportTerminal)
            implements UnboundEntryAction<CommandSourceStack> {
        Plan { stages=List.copyOf(stages); }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,false);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer,TagMutationTerminal.Kind tagMutation) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,tagMutation,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer,TagMutationTerminal.Kind tagMutation,GeneralScoreTerminal.Kind generalScore) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,tagMutation,generalScore,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer,TagMutationTerminal.Kind tagMutation,GeneralScoreTerminal.Kind generalScore,DataTerminal.Kind dataTerminal) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,tagMutation,generalScore,dataTerminal,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer,TagMutationTerminal.Kind tagMutation,GeneralScoreTerminal.Kind generalScore,DataTerminal.Kind dataTerminal,ScheduleTerminal.Kind scheduleTerminal) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,tagMutation,generalScore,dataTerminal,scheduleTerminal,null);
        }
        Plan(ParsedCommandPlan original,List<Stage> stages,ContextChain<CommandSourceStack> terminalChain,
             ChainModifiers modifiers,ExecuteCommand<CommandSourceStack> ordinary,
             CustomCommandExecutor<CommandSourceStack> custom,int typedStageCount,
             TypedScoreIR.Effects terminalEffects,CompoundScoreIR.Plan scalarCall,boolean allowInitialCallback,
             ReturnControlTransfer.Transfer transfer,boolean standalone,GeneralFunctionDispatch.Call dispatch,
             ContextTransferStages.Shape contextTransfer,TagMutationTerminal.Kind tagMutation,GeneralScoreTerminal.Kind generalScore,DataTerminal.Kind dataTerminal,ScheduleTerminal.Kind scheduleTerminal,EffectTerminal.Kind effectTerminal) {
            this(original,stages,terminalChain,modifiers,ordinary,custom,typedStageCount,terminalEffects,scalarCall,allowInitialCallback,transfer,standalone,dispatch,contextTransfer,tagMutation,generalScore,dataTerminal,scheduleTerminal,effectTerminal,null);
        }
        @Override public void execute(CommandSourceStack source, ExecutionContext<CommandSourceStack> context, Frame frame) {
            if (PublisherCoverage.ENABLED) PublisherCoverage.boundaryEntry(original.original());
            if (DIAGNOSTICS) ENTERED.increment();
            if (transfer!=null) ReturnControlTransfer.entered();
            if (standalone) StandaloneScoreTerminal.entered();
            if (dispatch!=null) GeneralFunctionDispatch.entered();
            if (contextTransfer!=null) ContextTransferStages.entered();
            if (tagMutation!=null) TagMutationTerminal.entered();
            if (generalScore!=null) GeneralScoreTerminal.entered();
            if (dataTerminal!=null) DataTerminal.entered();
            if (scheduleTerminal!=null) ScheduleTerminal.entered();
            if (effectTerminal!=null) EffectTerminal.entered();
            if (teleportTerminal!=null) TeleportTerminal.entered();
            // Pre-effect fallback only. Store stages may create callbacks;
            // these must flow into subsequent stages and native terminals.
            if (scalarCall!=null && DIAGNOSTICS) CALL_ENTERED.increment();
            if (context.tracer()!=null || (!allowInitialCallback && source.callback()!=CommandResultCallback.EMPTY)
                    || (context.forkLimit()<=1 && ((transfer!=null || standalone || dispatch!=null || contextTransfer!=null || tagMutation!=null || generalScore!=null || dataTerminal!=null || scheduleTerminal!=null || effectTerminal!=null || teleportTerminal!=null) ? !stages.isEmpty() : scalarCall==null || !scalarCall.stages().isEmpty()))) {
                if (DIAGNOSTICS) { FALLBACK.increment(); if (scalarCall!=null) CALL_FALLBACK.increment(); }
                if (transfer!=null) ReturnControlTransfer.fallback();
                if (standalone) StandaloneScoreTerminal.fallback();
                if (dispatch!=null) GeneralFunctionDispatch.fallback();
                if (contextTransfer!=null) ContextTransferStages.fallback();
                if (tagMutation!=null) TagMutationTerminal.fallback();
                if (generalScore!=null) GeneralScoreTerminal.fallback();
                if (dataTerminal!=null) DataTerminal.fallback();
                if (scheduleTerminal!=null) ScheduleTerminal.fallback();
                if (effectTerminal!=null) EffectTerminal.fallback();
                if (teleportTerminal!=null) TeleportTerminal.fallback();
                original.original().execute(source,context,frame);
                return;
            }
            if (dispatch!=null && original.stages().isEmpty()) {
                // Native bare custom terminal does not enter the modifier loop.
                if (DIAGNOSTICS) { CUSTOM.increment(); SOURCES.increment(); SINGLE.increment(); }
                dispatch.invoke(source,modifiers,ExecutionControl.create(context,frame));
                return;
            }
            if ((standalone || tagMutation!=null || generalScore!=null || dataTerminal!=null || scheduleTerminal!=null || effectTerminal!=null || teleportTerminal!=null) && original.stages().isEmpty()) {
                // Native BuildContexts + ContinuationTask's one-source path:
                // no modifier profiler section, no fork check or extra debit.
                if (DIAGNOSTICS) { ORDINARY.increment(); SOURCES.increment(); SINGLE.increment(); }
                if(standalone) StandaloneScoreTerminal.queued(1);
                if(tagMutation!=null) TagMutationTerminal.queued(1);
                if(generalScore!=null) GeneralScoreTerminal.queued(1);
                if(dataTerminal!=null) DataTerminal.queued(1);
                if(scheduleTerminal!=null) ScheduleTerminal.queued(1);
                if(effectTerminal!=null) EffectTerminal.queued(1);
                if(teleportTerminal!=null) TeleportTerminal.queued(1);
                context.queueNext(new CommandQueueEntry<>(frame,ordinary.bind(source)));
                return;
            }
            if (transfer!=null && transfer.kind()!=ReturnControlTransfer.Kind.RUN && original.stages().isEmpty()) {
                // Native BuildContexts does not push a profiler section for a bare terminal.
                transfer.runTerminal(source,null,modifiers,context,frame);
                return;
            }
            if (scalarCall!=null) {
                Boolean pass=CompositionalPredicateStages.evaluateScalarCall(scalarCall,original.input(),
                        source,context,CALL_REUSED,CALL_EMPTY_DEBITS,CALL_PROOFS);
                if (pass==null) {
                    if (DIAGNOSTICS) { FALLBACK.increment(); CALL_FALLBACK.increment(); }
                    original.original().execute(source,context,frame);
                } else {
                    if (DIAGNOSTICS) DEBITS.add(scalarCall.stages().size());
                    if (pass) {
                        if (DIAGNOSTICS) { CALL_PASS.increment(); CUSTOM.increment(); SOURCES.increment(); SINGLE.increment(); }
                        custom.run(source,terminalChain,modifiers,ExecutionControl.create(context,frame));
                    } else if (DIAGNOSTICS) { CALL_SKIP.increment(); EMPTY.increment(); }
                }
                return;
            }
            if (DIAGNOSTICS && allowInitialCallback && source.callback()!=CommandResultCallback.EMPTY)
                STORE_CALLBACK.increment();
            if (contextTransfer!=null) ContextTransferStages.nested(contextTransfer.nestedRuns());
            CommandSourceStack single=source;
            List<CommandSourceStack> many=null;
            int limit=context.forkLimit();
            var predicates=typedStageCount()==0?null:new CompositionalPredicateStages.Session();
            context.profiler().push(() -> original.input());
            try {
                for (Stage stage:stages) {
                    context.incrementCost();
                    if (DIAGNOSTICS) DEBITS.increment();
                    if (single==null && many==null) {
                        if (DIAGNOSTICS) EMPTY_DEBITS.increment();
                        if (stage.summon()) ContextTransferStages.summonEmpty();
                        continue;
                    }
                    if (predicates!=null) predicates.begin(stage);
                    if (many==null) {
                        Collection<CommandSourceStack> out;
                        try {
                            out=run(stage,single,predicates,true);
                        } catch (CommandSyntaxException error) {
                            if (DIAGNOSTICS) ERRORS.increment();
                            single.handleError(error,stage.forked(),context.tracer());
                            if (!stage.forked()) return;
                            single=null;
                            continue;
                        }
                        if (out.size()>=limit) {
                            limitError(source,context,stage.forked(),limit);
                            return;
                        }
                        if (out.isEmpty()) single=null;
                        else if (out.size()==1) single=out.iterator().next();
                        else { many=new ArrayList<>(out); single=null; }
                    } else {
                        if (DIAGNOSTICS) MULTI_STAGES.increment();
                        var next=new ArrayList<CommandSourceStack>();
                        for (var transformed:many) {
                            Collection<CommandSourceStack> out;
                            try {
                                out=run(stage,transformed,predicates,false);
                            } catch (CommandSyntaxException error) {
                                if (DIAGNOSTICS) ERRORS.increment();
                                transformed.handleError(error,stage.forked(),context.tracer());
                                if (!stage.forked()) return;
                                continue;
                            }
                            if (next.size()+out.size()>=limit) {
                                limitError(source,context,stage.forked(),limit);
                                return;
                            }
                            next.addAll(out);
                        }
                        single=next.size()==1?next.getFirst():null;
                        many=next.size()>1?next:null;
                    }
                }
                if (transfer!=null && transfer.kind()==ReturnControlTransfer.Kind.RUN) {
                    // Native custom redirect executes inside the profiler section, even with zero sources.
                    // Retain its entire untouched suffix and its own return-mode/frame logic.
                    transfer.runModifier(source,many!=null?many:single!=null?List.of(single):List.of(),modifiers,context,frame);
                    return;
                }
            } finally { context.profiler().pop(); }
            if (single==null && many==null) {
                if (DIAGNOSTICS) EMPTY.increment();
                if (dispatch!=null) GeneralFunctionDispatch.skipped();
                if (contextTransfer!=null) ContextTransferStages.skipped();
                if (tagMutation!=null) TagMutationTerminal.skipped();
                if (generalScore!=null) GeneralScoreTerminal.skipped();
                if (dataTerminal!=null) DataTerminal.skipped();
                if (scheduleTerminal!=null) ScheduleTerminal.skipped();
                if (effectTerminal!=null) EffectTerminal.skipped();
                if (teleportTerminal!=null) TeleportTerminal.skipped();
                return;
            }
            if (DIAGNOSTICS) { SOURCES.add(many==null?1:many.size()); if (many==null) SINGLE.increment(); else MULTI.increment(); }
            if (contextTransfer!=null) {
                if(custom!=null) ContextTransferStages.custom(many==null?1:many.size());
                else ContextTransferStages.ordinary(many==null?1:many.size());
            }
            if (transfer!=null) {
                transfer.runTerminal(single,many,modifiers,context,frame);
            } else if (dispatch!=null) {
                if (DIAGNOSTICS) CUSTOM.increment();
                var control=ExecutionControl.create(context,frame);
                if (many==null) dispatch.invoke(single,modifiers,control);
                else for(var transformed:many) dispatch.invoke(transformed,modifiers,control);
            } else if (custom!=null) {
                if (DIAGNOSTICS) CUSTOM.increment();
                var control=ExecutionControl.create(context,frame);
                if (many==null) custom.run(single,terminalChain,modifiers,control);
                else for (var transformed:many) custom.run(transformed,terminalChain,modifiers,control);
            } else {
                if (DIAGNOSTICS) ORDINARY.increment();
                if (standalone) StandaloneScoreTerminal.queued(many==null?1:many.size());
                if (tagMutation!=null) TagMutationTerminal.queued(many==null?1:many.size());
                if (generalScore!=null) GeneralScoreTerminal.queued(many==null?1:many.size());
                if (dataTerminal!=null) DataTerminal.queued(many==null?1:many.size());
                if (scheduleTerminal!=null) ScheduleTerminal.queued(many==null?1:many.size());
                if (effectTerminal!=null) EffectTerminal.queued(many==null?1:many.size());
                if (teleportTerminal!=null) TeleportTerminal.queued(many==null?1:many.size());
                // Keep native deferred terminal quota, callbacks and errors.
                if (many==null) context.queueNext(new CommandQueueEntry<>(frame,ordinary.bind(single)));
                else ContinuationTask.schedule(context,frame,many,
                        (f,s)->new CommandQueueEntry<>(f,ordinary.bind(s)));
            }
        }
    }
    private static Collection<CommandSourceStack> run(Stage stage,CommandSourceStack source,
            CompositionalPredicateStages.Session predicates,boolean scalar)
            throws CommandSyntaxException {
        if (stage.typed()!=null && predicates!=null) {
            Boolean pass=predicates.evaluate(stage.typed(),source,scalar);
            if (pass!=null) return pass?List.of(source):List.of();
            // Only this modifier falls back, after its existing quota debit.
            // The session has already invalidated the prefix; no replay.
        }
        if (DIAGNOSTICS) MODIFIERS.increment();
        if (!stage.summon()) return ContextChain.runModifier(stage.parsed(),source,(c,s,r)->{},stage.forked());
        ContextTransferStages.summonAttempt();
        try {
            var result=ContextChain.runModifier(stage.parsed(),source,(c,s,r)->{},stage.forked());
            ContextTransferStages.summonResult(result.size());
            return result;
        } catch(CommandSyntaxException error) {
            ContextTransferStages.summonError();
            throw error;
        }
    }
    private static void limitError(CommandSourceStack source,ExecutionContext<CommandSourceStack> context,
                                   boolean forked,int limit) {
        if (DIAGNOSTICS) LIMIT_ERRORS.increment();
        source.handleError(BuildContexts.ERROR_FORK_LIMIT_REACHED.create(limit),forked,context.tracer());
    }
    static boolean nativeRedirect(CommandContext<CommandSourceStack> c) {
        var redirect=c.getRedirectModifier();
        if (redirect==null || redirect instanceof CustomModifierExecutor<?>
                || !redirect.getClass().isSynthetic()) return false;
        var host=redirect.getClass().getNestHost();
        return host==net.minecraft.server.commands.ExecuteCommand.class
                || (!c.isForked() && host==com.mojang.brigadier.builder.ArgumentBuilder.class);
    }
    @SuppressWarnings("unchecked")
    static Plan lower(ParsedCommandPlan plan,Identifier owner) {
        if (!ENABLED || !TypedCompilerConfiguration.unifiedFor(owner) || plan==null
                || plan.stages().size()>65) return null;
        var control=ReturnControlTransfer.lower(plan,owner);
        if (control!=null) {
            if (DIAGNOSTICS) LOWERED.increment();
            var prepared=CompositionalPredicateStages.prepare(control.prefix(),owner);
            return new Plan(plan,prepared,control.transfer().chain(),control.modifiers(),
                    null,null,(int)prepared.stream().filter(stage->stage.typed()!=null).count(),
                    null,null,false,control.transfer());
        }
        if (consolidatedFor(owner)) {
            var call=TypedFunctionDispatch.lower(plan.original(),owner,plan,false);
            if (call!=null && call.executor().getClass().getNestHost()==net.minecraft.server.commands.FunctionCommand.class) {
                if (DIAGNOSTICS) { LOWERED.increment(); CALL_LOWERED.increment(); }
                return new Plan(plan,List.of(),call.terminal(),
                        call.predicates().stages().isEmpty()?ChainModifiers.DEFAULT:ChainModifiers.DEFAULT.setForked(),
                        null,call.executor(),call.predicates().stages().size(),null,call.predicates(),false);
            }
        }
        var general=GeneralFunctionDispatch.lower(plan,owner);
        if(general!=null) { if(DIAGNOSTICS) LOWERED.increment(); return general; }
        var bareTag=TagMutationTerminal.lowerBare(plan,owner);
        if(bareTag!=null) { if(DIAGNOSTICS) LOWERED.increment(); return bareTag; }
        var bareScore=GeneralScoreTerminal.lowerBare(plan,owner);
        if(bareScore!=null) { if(DIAGNOSTICS) LOWERED.increment(); return bareScore; }
        var bareData=DataTerminal.lowerBare(plan,owner);
        if(bareData!=null) { if(DIAGNOSTICS) LOWERED.increment(); return bareData; }
        var bareSchedule=ScheduleTerminal.lowerBare(plan,owner);
        if(bareSchedule!=null) { if(DIAGNOSTICS) LOWERED.increment(); return bareSchedule; }
        var bareEffect=EffectTerminal.lowerBare(plan,owner);
        if(bareEffect!=null) { if(DIAGNOSTICS) LOWERED.increment(); return bareEffect; }
        var teleport=TeleportTerminal.lower(plan,owner);
        if(teleport!=null) { if(DIAGNOSTICS) LOWERED.increment(); return teleport; }
        var contextTransfer=ContextTransferStages.lower(plan,owner);
        if(contextTransfer!=null) { if(DIAGNOSTICS) LOWERED.increment(); return contextTransfer; }
        if (!plan.nativeRedirectsThenRun()) return null;
        var stages=new ArrayList<Stage>();
        boolean forked=false;
        for (var stage:plan.stages().subList(0,plan.stages().size()-1)) {
            var c=stage.parsed();
            if (!nativeRedirect(c)) return null;
            forked|=c.isForked();
            stages.add(new Stage(c,forked));
        }
        var terminal=plan.terminal();
        var callback=terminal.getCommand();
        if (callback==null || terminal.isForked()) return null;
        var mods=forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT;
        var chain=plan.terminalChain();
        CustomCommandExecutor<CommandSourceStack> custom=null;
        ExecuteCommand<CommandSourceStack> ordinary=null;
        TypedScoreIR.Effects terminalEffects=null;
        TagMutationTerminal.Kind tagMutation=null;
        GeneralScoreTerminal.Kind generalScore=null;
        DataTerminal.Kind dataTerminal=null;
        ScheduleTerminal.Kind scheduleTerminal=null;
        EffectTerminal.Kind effectTerminal=null;
        if (callback instanceof CustomCommandExecutor<?> executor) {
            if (callback.getClass().getNestHost()!=net.minecraft.server.commands.FunctionCommand.class
                    || !ScoreAddPrototype.nodeNames(terminal).equals(List.of("function","name"))) return null;
            custom=(CustomCommandExecutor<CommandSourceStack>)executor;
        } else {
            // Ordinary terminals retain native ExecuteCommand, including all
            // live argument resolution and gameplay effects. Decline unknown
            // callback families in this first scoped implementation.
            if (!plan.ordinaryTerminal() || !callback.getClass().isSynthetic()
                    || !callback.getClass().getNestHost().getName().startsWith("net.minecraft.server.commands.")) return null;
            var lowered=CompositionalScoreTerminal.lower(plan,owner);
            if (lowered!=null) {
                terminal=lowered.context();
                terminalEffects=lowered.effects();
            }
            if(lowered==null){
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
        if (DIAGNOSTICS) LOWERED.increment();
        var prepared=CompositionalPredicateStages.prepare(stages,owner);
        return new Plan(plan,prepared,chain,mods,ordinary,custom,
                (int) prepared.stream().filter(s -> s.typed()!=null).count(),terminalEffects,null,
                consolidatedFor(owner) && ordinary!=null
                        && plan.ordered(ParsedCommandPlan.Kind.STORE,ParsedCommandPlan.Kind.RUN),null,false,null,null,tagMutation,generalScore,dataTerminal,scheduleTerminal,effectTerminal);
    }
    static String diagnostics() {
        return " ir061_lowered="+LOWERED.sum()+" ir061_entered="+ENTERED.sum()
                +" ir061_fallbacks="+FALLBACK.sum()+" ir061_debits="+DEBITS.sum()
                +" ir061_empty_debits="+EMPTY_DEBITS.sum()+" ir061_modifiers="+MODIFIERS.sum()
                +" ir061_multi_stages="+MULTI_STAGES.sum()+" ir061_errors="+ERRORS.sum()
                +" ir061_limit_errors="+LIMIT_ERRORS.sum()+" ir061_empty="+EMPTY.sum()
                +" ir061_ordinary="+ORDINARY.sum()+" ir061_custom="+CUSTOM.sum()+" ir061_sources="+SOURCES.sum()
                +" ir064_call_lowered="+CALL_LOWERED.sum()+" ir064_call_entered="+CALL_ENTERED.sum()
                +" ir064_call_pass="+CALL_PASS.sum()+" ir064_call_skip="+CALL_SKIP.sum()
                +" ir064_call_fallbacks="+CALL_FALLBACK.sum()+" ir064_call_reused="+CALL_REUSED.sum()
                +" ir064_call_empty_debits="+CALL_EMPTY_DEBITS.sum()+" ir064_call_proofs="+CALL_PROOFS.sum()
                +" ir064_store_callbacks="+STORE_CALLBACK.sum()+" ir064_single="+SINGLE.sum()+" ir064_multi="+MULTI.sum()
                +ReturnControlTransfer.diagnostics()+StandaloneScoreTerminal.diagnostics()+GeneralFunctionDispatch.diagnostics()+ContextTransferStages.diagnostics()+TagMutationTerminal.diagnostics()+GeneralScoreTerminal.diagnostics()+DataTerminal.diagnostics()+ScheduleTerminal.diagnostics()+EffectTerminal.diagnostics()+TeleportTerminal.diagnostics();
    }
}
