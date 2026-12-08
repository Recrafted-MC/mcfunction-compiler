package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.ScheduleCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.IdentifierArgument;
import net.minecraft.commands.arguments.TimeArgument;
import net.minecraft.commands.arguments.item.FunctionArgument;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.commands.functions.MacroFunction;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.ScheduleCommand;
import net.minecraft.world.level.timers.FunctionCallback;
import net.minecraft.world.level.timers.FunctionTagCallback;

import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR074: typed schedule operands, native live lookup and timer queue.
 * No function bodies, due times, queue state or callbacks cached. */
final class ScheduleTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_SCHEDULE_TERMINALS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(),ENTERED=new LongAdder(),FALLBACKS=new LongAdder(),
        QUEUED=new LongAdder(),SKIPPED=new LongAdder(),LEAF=new LongAdder(),SUCCESS=new LongAdder(),ERRORS=new LongAdder(),
        REPLACE=new LongAdder(),APPEND=new LongAdder(),CLEAR=new LongAdder(),LOOKUPS=new LongAdder(),
        IDS=new LongAdder(),TAGS=new LongAdder(),SUBMITTED=new LongAdder(),REPLACED=new LongAdder(),
        CLEARED=new LongAdder(),ZERO=new LongAdder(),MACRO=new LongAdder(),MISSING_CLEAR=new LongAdder();
    enum Kind { REPLACE, APPEND, CLEAR }
    record Lowered(CommandContext<CommandSourceStack> context,Kind kind) {}
    private final Kind kind;
    private final int delay;
    private final Identifier clearId;
    private ScheduleTerminal(Kind kind,int delay,Identifier clearId){
        this.kind=kind;this.delay=delay;this.clearId=clearId;
    }
    private static boolean argument(CommandContext<CommandSourceStack> c,int i,Class<?> type){
        return c.getNodes().get(i).getNode() instanceof ArgumentCommandNode<?,?> a && a.getType().getClass()==type;
    }
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan,Identifier owner){
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var c=plan.terminal();
        var callback=c.getCommand();
        if(callback==null || !callback.getClass().isSynthetic() || callback.getClass().getNestHost()!=ScheduleCommand.class)return null;
        var n=ScoreAddPrototype.nodeNames(c);
        Kind kind;
        int delay=0;
        Identifier clearId=null;
        try{
            if(n.equals(List.of("schedule","clear","function")) && argument(c,2,IdentifierArgument.class)){
                kind=Kind.CLEAR;clearId=IdentifierArgument.getId(c,"function");
            }else if((n.size()==4 || n.size()==5) && n.subList(0,4).equals(List.of("schedule","function","function","time"))
                    && argument(c,2,FunctionArgument.class) && argument(c,3,TimeArgument.class)){
                if(n.size()==4 || n.get(4).equals("replace"))kind=Kind.REPLACE;
                else if(n.get(4).equals("append"))kind=Kind.APPEND;
                else return null;
                delay=c.getArgument("time",Integer.class);
            }else return null;
        }catch(IllegalArgumentException invalid){return null;}
        var copy=plan.detachedTerminal();
        ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(new ScheduleTerminal(kind,delay,clearId));
        if(DIAGNOSTICS)LOWERED.increment();
        return new Lowered(copy,kind);
    }
    static CompositionalCommandPlan.Plan lowerBare(ParsedCommandPlan plan,Identifier owner){
        if(!plan.stages().isEmpty())return null;
        var leaf=lower(plan,owner);if(leaf==null)return null;
        return new CompositionalCommandPlan.Plan(plan,List.of(),plan.terminalChain(),ChainModifiers.DEFAULT,
            new ExecuteCommand<>(plan.input(),ChainModifiers.DEFAULT,leaf.context()),null,0,null,null,
            true,null,false,null,null,null,null,null,leaf.kind());
    }
    @Override public int run(CommandContext<CommandSourceStack> c) throws CommandSyntaxException{
        if(DIAGNOSTICS){
            LEAF.increment();
            switch(kind){case REPLACE->REPLACE.increment();case APPEND->APPEND.increment();case CLEAR->CLEAR.increment();}
        }
        try{int result=execute(c);if(DIAGNOSTICS)SUCCESS.increment();return result;}
        catch(CommandSyntaxException error){if(DIAGNOSTICS)ERRORS.increment();throw error;}
    }
    private int execute(CommandContext<CommandSourceStack> c) throws CommandSyntaxException{
        var source=c.getSource();
        if(kind==Kind.CLEAR){
            String key=clearId.toString();
            int count=source.getServer().getScheduledEvents().remove(key);
            if(count==0){if(DIAGNOSTICS)MISSING_CLEAR.increment();throw ScheduleCommandAccessor.functionCompiler$cantRemove().create(key);}
            if(DIAGNOSTICS)CLEARED.add(count);
            source.sendSuccess(()->Component.translatable("commands.schedule.cleared.success",count,key),true);
            return count;
        }
        // Native function-or-tag lookup happens before zero-delay validation.
        // Keep the parsed resolver and exact live lookup/error contract.
        if(DIAGNOSTICS)LOOKUPS.increment();
        var resolved=FunctionArgument.getFunctionOrTag(c,"function");
        if(delay==0){if(DIAGNOSTICS)ZERO.increment();throw ScheduleCommandAccessor.functionCompiler$sameTick().create();}
        long due=source.getLevel().getGameTime()+(long)delay;
        var id=resolved.getFirst();
        var queue=source.getServer().getScheduledEvents();
        var function=resolved.getSecond().left();
        boolean tag=function.isEmpty();
        Object resolvedFunction=tag?null:function.get();
        if(resolvedFunction instanceof ProbeFunctionWrapper<?> wrapper)resolvedFunction=wrapper.delegate();
        if(!tag && resolvedFunction instanceof MacroFunction<?>){
            if(DIAGNOSTICS)MACRO.increment();
            throw ScheduleCommandAccessor.functionCompiler$macro().create();
        }
        String key=tag?"#"+id:id.toString();
        if(kind==Kind.REPLACE){
            int removed=queue.remove(key);
            if(DIAGNOSTICS)REPLACED.add(removed);
        }
        // The queue itself decides same-key/same-tick deduplication and order.
        // A submitted event is not necessarily a newly inserted event.
        if(tag)queue.schedule(key,due,new FunctionTagCallback(id));
        else queue.schedule(key,due,new FunctionCallback(id));
        if(DIAGNOSTICS){SUBMITTED.increment();if(tag)TAGS.increment();else IDS.increment();}
        source.sendSuccess(()->Component.translatable(tag?"commands.schedule.created.tag":"commands.schedule.created.function",
            Component.translationArg(id),delay,due),true);
        return Math.floorMod(due,Integer.MAX_VALUE);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir074_lowered="+LOWERED.sum()+" ir074_entered="+ENTERED.sum()+" ir074_fallbacks="+FALLBACKS.sum()
            +" ir074_queued="+QUEUED.sum()+" ir074_skipped="+SKIPPED.sum()+" ir074_leaf="+LEAF.sum()
            +" ir074_success="+SUCCESS.sum()+" ir074_errors="+ERRORS.sum()+" ir074_replace="+REPLACE.sum()
            +" ir074_append="+APPEND.sum()+" ir074_clear="+CLEAR.sum()+" ir074_lookups="+LOOKUPS.sum()
            +" ir074_ids="+IDS.sum()+" ir074_tags="+TAGS.sum()+" ir074_submitted="+SUBMITTED.sum()
            +" ir074_replaced="+REPLACED.sum()+" ir074_cleared="+CLEARED.sum()+" ir074_zero="+ZERO.sum()
            +" ir074_macro="+MACRO.sum()+" ir074_missing_clear="+MISSING_CLEAR.sum();
    }
}
