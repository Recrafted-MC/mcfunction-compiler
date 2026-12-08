package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.TagCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.selector.EntitySelector;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.TagCommand;
import net.minecraft.world.entity.Entity;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR071: prebound tag mutation at the original native deferred terminal.
 * Live native selector resolution and entity APIs, exact native message
 * descriptors, no cached target sets or replay of effects. */
final class TagMutationTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_TAG_MUTATIONS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(), ENTERED=new LongAdder(),
            FALLBACKS=new LongAdder(), QUEUED=new LongAdder(), SKIPPED=new LongAdder(),
            LEAF=new LongAdder(), ADD=new LongAdder(), REMOVE=new LongAdder(),
            SINGLE=new LongAdder(), MULTI=new LongAdder(), EMPTY=new LongAdder(),
            SELECTOR_ERRORS=new LongAdder(), ATTEMPTED=new LongAdder(), CHANGED=new LongAdder(),
            NO_CHANGE=new LongAdder(), SUCCESS=new LongAdder(), ERRORS=new LongAdder(),
            SELF=new LongAdder();
    enum Kind { ADD, REMOVE }
    private final Kind kind;
    private final EntitySelector selector;
    private final String tag;
    private final boolean self;
    private TagMutationTerminal(Kind kind,EntitySelector selector,String tag,boolean self) {
        this.kind=kind;this.selector=selector;this.tag=tag;this.self=self;
    }
    record Lowered(CommandContext<CommandSourceStack> context,Kind kind) {}
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan,Identifier owner) {
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var terminal=plan.terminal();
        var command=terminal.getCommand();
        if(!command.getClass().isSynthetic() || command.getClass().getNestHost()!=TagCommand.class)return null;
        var names=ScoreAddPrototype.nodeNames(terminal);
        Kind kind=names.equals(List.of("tag","targets","add","name"))?Kind.ADD:
                names.equals(List.of("tag","targets","remove","name"))?Kind.REMOVE:null;
        if(kind==null)return null;
        if(!(terminal.getNodes().get(1).getNode() instanceof ArgumentCommandNode<?,?> target)
                || target.getType().getClass()!=EntityArgument.class
                || !(terminal.getNodes().getLast().getNode() instanceof ArgumentCommandNode<?,?> name)
                || !(name.getType() instanceof StringArgumentType string)
                || string.getType()!=StringArgumentType.StringType.SINGLE_WORD)return null;
        EntitySelector selector;
        String tag;
        try {
            selector=terminal.getArgument("targets",EntitySelector.class);
            tag=StringArgumentType.getString(terminal,"name");
        } catch(IllegalArgumentException invalid){return null;}
        if(selector==null || tag==null)return null;
        // Self is an exposure label, not a bypass of the selector's native
        // permission, filter, alive/entity identity or failure semantics.
        boolean self="@s".equals(ScoreAddPrototype.extractNodeText(terminal,"targets"));
        var copy=plan.detachedTerminal();
        ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(
                new TagMutationTerminal(kind,selector,tag,self));
        if(DIAGNOSTICS)LOWERED.increment();
        return new Lowered(copy,kind);
    }
    static CompositionalCommandPlan.Plan lowerBare(ParsedCommandPlan plan,Identifier owner) {
        if(!plan.stages().isEmpty())return null;
        var leaf=lower(plan,owner);
        if(leaf==null)return null;
        return new CompositionalCommandPlan.Plan(plan,List.of(),plan.terminalChain(),ChainModifiers.DEFAULT,
                new ExecuteCommand<>(plan.input(),ChainModifiers.DEFAULT,leaf.context()),null,0,null,null,
                true,null,false,null,null,leaf.kind());
    }
    private boolean mutate(Entity entity) {
        return kind==Kind.ADD?entity.addTag(tag):entity.removeTag(tag);
    }
    @Override public int run(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if(DIAGNOSTICS){LEAF.increment();if(kind==Kind.ADD)ADD.increment();else REMOVE.increment();if(self)SELF.increment();}
        var source=context.getSource();
        List<? extends Entity> targets;
        try {
            // Exact native EntityArgument.getOptionalEntities leaf, with
            // the already validated EntitySelector bound at construction.
            targets=selector.findEntities(source);
        } catch(CommandSyntaxException error) {
            if(DIAGNOSTICS){SELECTOR_ERRORS.increment();ERRORS.increment();}
            throw error;
        }
        if(targets.isEmpty()) {
            if(DIAGNOSTICS){EMPTY.increment();ERRORS.increment();}
            throw EntityArgument.NO_ENTITIES_FOUND.create();
        }
        var message=kind==Kind.ADD?TagCommandAccessor.functionCompiler$getAddResponse():
                TagCommandAccessor.functionCompiler$getRemoveResponse();
        if(targets.size()==1) {
            // Audited tracker NON_ZERO specialization: one successful
            // mutation -> native onSingle(entity,1,tag), zero -> native
            // throwIfZero. No tracker object or generic target iterator.
            if(DIAGNOSTICS){SINGLE.increment();ATTEMPTED.increment();}
            Entity entity=targets.getFirst();
            int changed=mutate(entity)?1:0;
            if(DIAGNOSTICS){CHANGED.add(changed);if(changed==0){NO_CHANGE.increment();ERRORS.increment();}else SUCCESS.increment();}
            message.throwIfZero(changed,tag);
            source.sendSuccess(()->message.onSuccess().onSingle().create(entity,changed,tag),true);
            return changed;
        }
        // Native ordering, exact NON_ZERO aggregation and feedback; no
        // target filtering, early exit, precheck or second mutation pass.
        if(DIAGNOSTICS)MULTI.increment();
        CommandResponseTracker<Entity> tracker=CommandResponseTracker.create();
        int changed=0;
        for(Entity entity:targets) {
            if(DIAGNOSTICS)ATTEMPTED.increment();
            boolean updated=mutate(entity);
            tracker.track(entity,updated);
            if(updated)changed++;
        }
        if(DIAGNOSTICS){CHANGED.add(changed);if(changed==0){NO_CHANGE.increment();ERRORS.increment();}else SUCCESS.increment();}
        return tracker.sendFeedback(source,true,message,tag);
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir071_lowered="+LOWERED.sum()+" ir071_entered="+ENTERED.sum()+" ir071_fallbacks="+FALLBACKS.sum()
                +" ir071_queued="+QUEUED.sum()+" ir071_skipped="+SKIPPED.sum()
                +" ir071_leaf="+LEAF.sum()+" ir071_add="+ADD.sum()+" ir071_remove="+REMOVE.sum()
                +" ir071_single="+SINGLE.sum()+" ir071_multi="+MULTI.sum()+" ir071_empty="+EMPTY.sum()
                +" ir071_selector_errors="+SELECTOR_ERRORS.sum()+" ir071_attempted="+ATTEMPTED.sum()+" ir071_changed="+CHANGED.sum()
                +" ir071_no_change="+NO_CHANGE.sum()+" ir071_success="+SUCCESS.sum()+" ir071_errors="+ERRORS.sum()
                +" ir071_self="+SELF.sum();
    }
}
