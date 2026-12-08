package dev.functioncompiler;

import com.mojang.brigadier.context.ContextChain;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.*;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.FunctionCommand;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR069: native-backed function invocation, with independently typed prefix
 * stages. Native FunctionCommand owns lookup, argument access, instantiation,
 * result aggregation and child frame creation. No live argument/target cache. */
final class GeneralFunctionDispatch {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_GENERAL_DISPATCH");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            FALLBACK=new LongAdder(), INVOKED=new LongAdder(), SKIPPED=new LongAdder(),
            TAG=new LongAdder(), NONE=new LongAdder(), INLINE=new LongAdder(),
            STORAGE=new LongAdder(), ENTITY=new LongAdder(), BLOCK=new LongAdder(),
            PATH=new LongAdder(), WHOLE=new LongAdder();
    private GeneralFunctionDispatch() {}
    enum Provider { NONE, INLINE, STORAGE, ENTITY, BLOCK }
    record Call(Provider provider, boolean tag, boolean path,
                ContextChain<CommandSourceStack> chain,
                CustomCommandExecutor<CommandSourceStack> executor) {
        String label(){return (tag?"TAG_":"ID_")+provider.name()+(path?"_PATH":"");}
        void invoke(CommandSourceStack source, ChainModifiers mods, ExecutionControl<CommandSourceStack> control) {
            if(DIAGNOSTICS) {
                INVOKED.increment();
                if(tag)TAG.increment();
                switch(provider) {
                    case NONE -> NONE.increment();
                    case INLINE -> INLINE.increment();
                    case STORAGE -> STORAGE.increment();
                    case ENTITY -> ENTITY.increment();
                    case BLOCK -> BLOCK.increment();
                }
                if(provider==Provider.STORAGE || provider==Provider.ENTITY || provider==Provider.BLOCK) {
                    if(path)PATH.increment();else WHOLE.increment();
                }
            }
            // No synthetic result, quota debit, prefetch, or child frame.
            executor.run(source,chain,mods,control);
        }
    }
    @SuppressWarnings("unchecked")
    static Call recognize(ParsedCommandPlan plan, boolean allowContextId) {
        var terminal=plan.terminal();
        var callback=terminal.getCommand();
        if(terminal.isForked() || !(callback instanceof CustomCommandExecutor<?> custom)
                || callback.getClass().getNestHost()!=FunctionCommand.class)return null;
        var names=ScoreAddPrototype.nodeNames(terminal);
        if(names.size()<2 || !names.subList(0,2).equals(List.of("function","name")))return null;
        String target=ScoreAddPrototype.extractNodeText(terminal,"name");
        if(target==null || target.isEmpty())return null;
        boolean tag=target.startsWith("#");
        if(Identifier.tryParse(tag?target.substring(1):target)==null)return null;
        Provider provider;
        boolean path=false;
        String family=callback.getClass().getName();
        String host=FunctionCommand.class.getName();
        if(names.size()==2 && family.equals(host+"$3")) {
            provider=Provider.NONE;
            // Preserve the already admitted canonical ID context paths.
            // Bare implicit-namespace IDs and tags are new.
            if(!allowContextId && !tag && !plan.stages().isEmpty())return null;
        } else if(names.equals(List.of("function","name","arguments")) && family.equals(host+"$4")) {
            provider=Provider.INLINE;
        } else if((names.size()==5 || names.size()==6) && names.get(2).equals("with")
                && terminal.getNodes().get(4).getNode() instanceof ArgumentCommandNode<?,?>) {
            provider=switch(names.get(3)) {
                case "storage" -> Provider.STORAGE;
                case "entity" -> Provider.ENTITY;
                case "block" -> Provider.BLOCK;
                default -> null;
            };
            path=names.size()==6;
            if(provider==null || (path && !names.get(5).equals("path"))
                    || !family.equals(host+(path?"$2":"$1")))return null;
        } else return null;
        return new Call(provider,tag,path,plan.terminalChain(),(CustomCommandExecutor<CommandSourceStack>)custom);
    }
    static boolean enabledFor(Identifier owner) {
        return ENABLED && CompositionalCommandPlan.consolidatedFor(owner);
    }
    static CompositionalCommandPlan.Plan lower(ParsedCommandPlan plan, Identifier owner) {
        if(!enabledFor(owner))return null;
        var call=recognize(plan,false);
        if(call==null)return null;
        var stages=new ArrayList<CompositionalCommandPlan.Stage>();
        boolean forked=false;
        if(!plan.stages().isEmpty()) {
            if(!plan.nativeRedirectsThenRun())return null;
            for(var stage:plan.stages().subList(0,plan.stages().size()-1)) {
                if(!CompositionalCommandPlan.nativeRedirect(stage.parsed()))return null;
                forked|=stage.parsed().isForked();
                stages.add(new CompositionalCommandPlan.Stage(stage.parsed(),forked));
            }
        }
        var prepared=CompositionalPredicateStages.prepare(stages,owner);
        if(DIAGNOSTICS)LOWERED.increment();
        return new CompositionalCommandPlan.Plan(plan,prepared,call.chain(),
                forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT,
                null,call.executor(),(int)prepared.stream().filter(s->s.typed()!=null).count(),
                null,null,false,null,false,call);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACK.increment();}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir069_lowered="+LOWERED.sum()+" ir069_entered="+ENTERED.sum()
                +" ir069_fallbacks="+FALLBACK.sum()+" ir069_invoked="+INVOKED.sum()
                +" ir069_skipped="+SKIPPED.sum()+" ir069_tag="+TAG.sum()+" ir069_none="+NONE.sum()
                +" ir069_inline="+INLINE.sum()+" ir069_storage="+STORAGE.sum()
                +" ir069_entity="+ENTITY.sum()+" ir069_block="+BLOCK.sum()
                +" ir069_path="+PATH.sum()+" ir069_whole="+WHOLE.sum();
    }
}
