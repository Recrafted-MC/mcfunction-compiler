package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.BoolArgumentType;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.EffectCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.ResourceArgument;
import net.minecraft.commands.arguments.selector.EntitySelector;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.core.Holder;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.EffectCommands;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;

import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR075: prebound selector and duration operands, native live target resolution
 * and effect lifecycle. Never retain live entities or mutable effect instances. */
final class EffectTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_EFFECT_TERMINALS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(),ENTERED=new LongAdder(),FALLBACKS=new LongAdder(),
        QUEUED=new LongAdder(),SKIPPED=new LongAdder(),LEAF=new LongAdder(),SUCCESS=new LongAdder(),ERRORS=new LongAdder(),
        GIVE=new LongAdder(),CLEAR=new LongAdder(),CLEAR_ALL=new LongAdder(),RESOLVED=new LongAdder(),TARGETS=new LongAdder(),
        SINGLE=new LongAdder(),MULTI=new LongAdder(),LIVING=new LongAdder(),NONLIVING=new LongAdder(),CHANGED=new LongAdder(),
        INSTANCES=new LongAdder(),ELIDED=new LongAdder(),TRACKERS=new LongAdder(),INSTANT=new LongAdder(),INFINITE=new LongAdder(),
        DEFAULT_DURATION=new LongAdder(),HIDDEN=new LongAdder();
    enum Kind { GIVE, CLEAR, CLEAR_ALL }
    record Lowered(CommandContext<CommandSourceStack> context,Kind kind) {}
    private final Kind kind;
    private final EntitySelector selector;
    private final Integer seconds;
    private final int amplifier;
    private final boolean visible;
    private EffectTerminal(Kind kind,EntitySelector selector,Integer seconds,int amplifier,boolean visible){
        this.kind=kind;this.selector=selector;this.seconds=seconds;this.amplifier=amplifier;this.visible=visible;
    }
    private static boolean argument(CommandContext<CommandSourceStack> c,int i,Class<?> type){
        return c.getNodes().get(i).getNode() instanceof ArgumentCommandNode<?,?> a && a.getType().getClass()==type;
    }
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan,Identifier owner){
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var c=plan.terminal();
        var callback=c.getCommand();
        if(callback==null || !callback.getClass().isSynthetic() || callback.getClass().getNestHost()!=EffectCommands.class)return null;
        var n=ScoreAddPrototype.nodeNames(c);
        Kind kind;
        EntitySelector selector=null;
        Integer seconds=null;
        int amplifier=0;
        boolean visible=true;
        try{
            if(n.equals(List.of("effect","clear")))kind=Kind.CLEAR_ALL;
            else{
                if(n.size()<3 || !n.getFirst().equals("effect") || !n.get(2).equals("targets") || !argument(c,2,EntityArgument.class))return null;
                selector=c.getArgument("targets",EntitySelector.class);
                if(n.equals(List.of("effect","clear","targets")))kind=Kind.CLEAR_ALL;
                else{
                    if(n.size()<4 || !n.get(3).equals("effect") || !argument(c,3,ResourceArgument.class))return null;
                    if(n.get(1).equals("clear") && n.size()==4)kind=Kind.CLEAR;
                    else if(n.get(1).equals("give") && n.size()<=7){
                        kind=Kind.GIVE;
                        if(n.size()>=5){
                            if(n.get(4).equals("infinite"))seconds=-1;
                            else if(n.get(4).equals("seconds") && argument(c,4,IntegerArgumentType.class))seconds=c.getArgument("seconds",Integer.class);
                            else return null;
                        }
                        if(n.size()>=6){
                            if(!n.get(5).equals("amplifier") || !argument(c,5,IntegerArgumentType.class))return null;
                            amplifier=c.getArgument("amplifier",Integer.class);
                        }
                        if(n.size()==7){
                            if(!n.get(6).equals("hideParticles") || !argument(c,6,BoolArgumentType.class))return null;
                            visible=!c.getArgument("hideParticles",Boolean.class);
                        }
                    }else return null;
                }
            }
            var copy=plan.detachedTerminal();
            ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(new EffectTerminal(kind,selector,seconds,amplifier,visible));
            if(DIAGNOSTICS)LOWERED.increment();
            return new Lowered(copy,kind);
        }catch(IllegalArgumentException invalid){return null;}
    }
    static CompositionalCommandPlan.Plan lowerBare(ParsedCommandPlan plan,Identifier owner){
        if(!plan.stages().isEmpty())return null;
        var leaf=lower(plan,owner);if(leaf==null)return null;
        return new CompositionalCommandPlan.Plan(plan,List.of(),plan.terminalChain(),ChainModifiers.DEFAULT,
            new ExecuteCommand<>(plan.input(),ChainModifiers.DEFAULT,leaf.context()),null,0,null,null,
            true,null,false,null,null,null,null,null,null,leaf.kind());
    }
    @Override public int run(CommandContext<CommandSourceStack> c) throws CommandSyntaxException{
        if(DIAGNOSTICS){
            LEAF.increment();
            switch(kind){case GIVE->GIVE.increment();case CLEAR->CLEAR.increment();case CLEAR_ALL->CLEAR_ALL.increment();}
        }
        try{int result=execute(c);if(DIAGNOSTICS)SUCCESS.increment();return result;}
        catch(CommandSyntaxException error){if(DIAGNOSTICS)ERRORS.increment();throw error;}
    }
    private int execute(CommandContext<CommandSourceStack> c) throws CommandSyntaxException{
        var source=c.getSource();
        // Exact native getEntities contract. Never prefetch or cache results.
        List<? extends Entity> targets=selector==null?List.of(source.getEntityOrException()):selector.findEntities(source);
        if(targets.isEmpty())throw EntityArgument.NO_ENTITIES_FOUND.create();
        Holder<MobEffect> effect=kind==Kind.CLEAR_ALL?null:ResourceArgument.getMobEffect(c,"effect");
        MobEffect value=effect==null?null:effect.value();
        int duration=0;
        if(kind==Kind.GIVE){
            // Same order and units as native computeDurationInTicks.
            boolean instant=value.isInstantaneous();
            duration=seconds==null?(instant?1:600):(instant || seconds==-1?seconds:seconds*20);
            if(DIAGNOSTICS){
                if(instant)INSTANT.increment();
                if(seconds==null)DEFAULT_DURATION.increment();
                if(duration==-1)INFINITE.increment();
                if(!visible)HIDDEN.increment();
            }
        }
        boolean single=targets.size()==1;
        if(DIAGNOSTICS){RESOLVED.increment();TARGETS.add(targets.size());if(single)SINGLE.increment();else MULTI.increment();}
        if(single){
            Entity entity=targets.getFirst();
            LivingEntity living=entity instanceof LivingEntity l?l:null;
            int count=apply(entity,effect,duration,source)?1:0;
            if(DIAGNOSTICS)ELIDED.increment();
            // Native NON_ZERO dispatch: boolean tracking gives either 1
            // successful entity or zero, and zero throws the same descriptor.
            return singleton(source,living,value,duration,count);
        }
        if(DIAGNOSTICS)TRACKERS.increment();
        CommandResponseTracker<LivingEntity> tracker=CommandResponseTracker.create();
        for(Entity entity:targets){
            boolean changed=apply(entity,effect,duration,source);
            if(entity instanceof LivingEntity living)tracker.track(living,changed);
        }
        return switch(kind){
            case GIVE->tracker.sendFeedback(source,true,EffectCommandAccessor.functionCompiler$give(),value,duration);
            case CLEAR->tracker.sendFeedback(source,true,EffectCommandAccessor.functionCompiler$clearSingle(),value);
            case CLEAR_ALL->tracker.sendFeedback(source,true,EffectCommandAccessor.functionCompiler$clearAll());
        };
    }
    private boolean apply(Entity entity,Holder<MobEffect> effect,int duration,CommandSourceStack source){
        if(!(entity instanceof LivingEntity living)){
            if(DIAGNOSTICS)NONLIVING.increment();
            return false;
        }
        if(DIAGNOSTICS)LIVING.increment();
        boolean changed=switch(kind){
            case GIVE->{
                if(DIAGNOSTICS)INSTANCES.increment();
                yield living.addEffect(new MobEffectInstance(effect,duration,amplifier,false,visible),source.getEntity());
            }
            case CLEAR->living.removeEffect(effect);
            case CLEAR_ALL->living.removeAllEffects();
        };
        if(DIAGNOSTICS && changed)CHANGED.increment();
        return changed;
    }
    private int singleton(CommandSourceStack source,LivingEntity target,MobEffect value,int duration,int count) throws CommandSyntaxException{
        switch(kind){
            case GIVE->{
                var msg=EffectCommandAccessor.functionCompiler$give();
                msg.throwIfZero(count,value,duration);
                source.sendSuccess(()->msg.onSuccess().onSingle().create(target,count,value,duration),true);
            }
            case CLEAR->{
                var msg=EffectCommandAccessor.functionCompiler$clearSingle();
                msg.throwIfZero(count,value);
                source.sendSuccess(()->msg.onSuccess().onSingle().create(target,count,value),true);
            }
            case CLEAR_ALL->{
                var msg=EffectCommandAccessor.functionCompiler$clearAll();
                msg.throwIfZero(count);
                source.sendSuccess(()->msg.onSuccess().onSingle().create(target,count),true);
            }
        }
        return count;
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir075_lowered="+LOWERED.sum()+" ir075_entered="+ENTERED.sum()+" ir075_fallbacks="+FALLBACKS.sum()
            +" ir075_queued="+QUEUED.sum()+" ir075_skipped="+SKIPPED.sum()+" ir075_leaf="+LEAF.sum()
            +" ir075_success="+SUCCESS.sum()+" ir075_errors="+ERRORS.sum()+" ir075_give="+GIVE.sum()
            +" ir075_clear="+CLEAR.sum()+" ir075_clear_all="+CLEAR_ALL.sum()+" ir075_resolved="+RESOLVED.sum()
            +" ir075_targets="+TARGETS.sum()+" ir075_single="+SINGLE.sum()+" ir075_multi="+MULTI.sum()
            +" ir075_living="+LIVING.sum()+" ir075_nonliving="+NONLIVING.sum()+" ir075_changed="+CHANGED.sum()
            +" ir075_instances="+INSTANCES.sum()+" ir075_elided="+ELIDED.sum()+" ir075_trackers="+TRACKERS.sum()
            +" ir075_instant="+INSTANT.sum()+" ir075_infinite="+INFINITE.sum()+" ir075_default_duration="+DEFAULT_DURATION.sum()
            +" ir075_hidden="+HIDDEN.sum();
    }
}
