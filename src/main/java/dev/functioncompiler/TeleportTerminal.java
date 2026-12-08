package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.TeleportCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.coordinates.Coordinates;
import net.minecraft.commands.arguments.coordinates.LocalCoordinates;
import net.minecraft.commands.arguments.coordinates.RotationArgument;
import net.minecraft.commands.arguments.coordinates.Vec3Argument;
import net.minecraft.commands.arguments.coordinates.WorldCoordinates;
import net.minecraft.commands.arguments.selector.EntitySelector;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.TeleportCommand;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Relative;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.Vec2;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR076: typed teleport selection/coordinates and direct native relocation.
 * Preserve the original native teleport helper, including failed relocation
 * return handling, motion, navigation, passenger and dimension semantics. */
final class TeleportTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_TELEPORT_TERMINALS");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(),ENTERED=new LongAdder(),FALLBACKS=new LongAdder(),
        QUEUED=new LongAdder(),SKIPPED=new LongAdder(),LEAF=new LongAdder(),SUCCESS=new LongAdder(),ERRORS=new LongAdder(),
        POSITION=new LongAdder(),ENTITY=new LongAdder(),ALIAS=new LongAdder(),IMPLICIT=new LongAdder(),
        RESOLVED=new LongAdder(),TARGETS=new LongAdder(),SINGLE=new LongAdder(),MULTI=new LongAdder(),
        ATTEMPTED=new LongAdder(),COMPLETED=new LongAdder(),ELIDED=new LongAdder(),TRACKERS=new LongAdder(),
        LOCAL=new LongAdder(),RELATIVE=new LongAdder(),ROTATION=new LongAdder(),DESTINATIONS=new LongAdder();
    enum Kind { POSITION, ENTITY }
    private final Kind kind;
    private final EntitySelector targets,destination;
    private final Coordinates position,rotation;
    private final boolean alias;
    private TeleportTerminal(Kind kind,EntitySelector targets,EntitySelector destination,
            Coordinates position,Coordinates rotation,boolean alias){
        this.kind=kind;this.targets=targets;this.destination=destination;this.position=position;this.rotation=rotation;this.alias=alias;
    }
    private static boolean argument(CommandContext<CommandSourceStack> c,int i,Class<?> type){
        return c.getNodes().get(i).getNode() instanceof ArgumentCommandNode<?,?> a && a.getType().getClass()==type;
    }
    private static boolean coordinates(Coordinates c){return c!=null && (c.getClass()==WorldCoordinates.class || c.getClass()==LocalCoordinates.class);}
    @SuppressWarnings("unchecked")
    static CompositionalCommandPlan.Plan lower(ParsedCommandPlan plan,Identifier owner){
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var terminal=plan.terminal();
        var callback=terminal.getCommand();
        if(callback==null || !callback.getClass().isSynthetic() || callback.getClass().getNestHost()!=TeleportCommand.class)return null;
        // Parse the exact redirect path. The native tp alias redirects to
        // the teleport node, not to the dispatcher root. Null redirects
        // consume no modifier debit and do not trigger a fork limit check.
        boolean root=true,alias=false,forked=false;
        var prefix=new ArrayList<CompositionalCommandPlan.Stage>();
        for(int i=0;i<plan.stages().size();i++){
            var stage=plan.stages().get(i);
            var c=stage.parsed();
            var names=stage.nodes();
            if(root && names.equals(List.of("tp")) && i==plan.stages().size()-1
                    && c.getRedirectModifier()==null && !c.isForked()
                    && c.getNodes().getFirst().getNode().getRedirect()==terminal.getRootNode()
                    && terminal.getRootNode().getName().equals("teleport")){
                alias=true;break;
            }
            int start=root?1:0;
            if(names.size()<=start || (root && !names.getFirst().equals("execute")))return null;
            var tail=names.subList(start,names.size());
            if(tail.equals(List.of("run")) && c.getRedirectModifier()==null && !c.isForked()){
                root=true;continue;
            }
            if(!CompositionalCommandPlan.nativeRedirect(c))return null;
            boolean summon=tail.equals(List.of("summon","entity")) && !c.isForked()
                    && c.getNodes().getLast().getNode() instanceof ArgumentCommandNode<?,?> a
                    && a.getType() instanceof net.minecraft.commands.arguments.ResourceArgument<?>;
            if(!summon && !List.of("if","unless","store","as","at","positioned","rotated","anchored","in","align","facing","on").contains(tail.getFirst()))return null;
            // Keep the native summon as an opaque effect barrier, without
            // claiming IR070-specific counters for this independent plan.
            forked|=c.isForked();prefix.add(new CompositionalCommandPlan.Stage(c,forked));root=false;
        }
        if(!root)return null;
        var n=ScoreAddPrototype.nodeNames(terminal);
        int i=0;
        if(!alias){
            if(n.isEmpty() || !n.getFirst().equals("teleport"))return null;
            i=1;
        }
        EntitySelector targets=null,dest=null;
        Coordinates pos=null,rot=null;
        Kind kind;
        try{
            if(i<n.size() && n.get(i).equals("targets") && argument(terminal,i,EntityArgument.class)){
                targets=terminal.getArgument("targets",EntitySelector.class);i++;
            }
            if(i>=n.size())return null;
            if(n.get(i).equals("destination") && argument(terminal,i,EntityArgument.class) && i+1==n.size()){
                kind=Kind.ENTITY;dest=terminal.getArgument("destination",EntitySelector.class);
            }else if(n.get(i).equals("location") && argument(terminal,i,Vec3Argument.class)){
                kind=Kind.POSITION;pos=terminal.getArgument("location",Coordinates.class);i++;
                if(i<n.size() && targets!=null && n.get(i).equals("rotation") && argument(terminal,i,RotationArgument.class)){
                    rot=terminal.getArgument("rotation",Coordinates.class);i++;
                }
                // Facing requires a separate LookAt descriptor; leave native.
                if(i!=n.size() || !coordinates(pos) || (rot!=null && !coordinates(rot)))return null;
            }else return null;
            var copy=plan.detachedTerminal();
            ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(
                new TeleportTerminal(kind,targets,dest,pos,rot,alias));
            var mods=forked?ChainModifiers.DEFAULT.setForked():ChainModifiers.DEFAULT;
            var prepared=CompositionalPredicateStages.prepare(prefix,owner);
            if(DIAGNOSTICS)LOWERED.increment();
            return new CompositionalCommandPlan.Plan(plan,prepared,plan.terminalChain(),mods,
                new ExecuteCommand<>(plan.input(),mods,copy),null,(int)prepared.stream().filter(s->s.typed()!=null).count(),
                null,null,prefix.isEmpty() || (prefix.size()==1 && plan.stages().getFirst().kind()==ParsedCommandPlan.Kind.STORE),
                null,false,null,null,null,null,null,null,null,kind);
        }catch(IllegalArgumentException invalid){return null;}
    }
    @Override public int run(CommandContext<CommandSourceStack> c) throws CommandSyntaxException{
        if(DIAGNOSTICS){
            LEAF.increment();if(kind==Kind.POSITION)POSITION.increment();else ENTITY.increment();
            if(alias)ALIAS.increment();if(targets==null)IMPLICIT.increment();
        }
        try{int result=execute(c.getSource());if(DIAGNOSTICS)SUCCESS.increment();return result;}
        catch(CommandSyntaxException error){if(DIAGNOSTICS)ERRORS.increment();throw error;}
    }
    private int execute(CommandSourceStack source) throws CommandSyntaxException{
        List<? extends Entity> selected=targets==null?List.of(source.getEntityOrException()):targets.findEntities(source);
        if(selected.isEmpty())throw EntityArgument.NO_ENTITIES_FOUND.create();
        // Destination resolution occurs AFTER the targets and before the
        // first relocation. Do not retain live target or destination state.
        Entity dest=destination==null?null:destination.findSingleEntity(source);
        ServerLevel level=kind==Kind.POSITION?source.getLevel():null;
        Vec3 pos=position==null?null:position.getPosition(source);
        Vec2 rot=rotation==null?null:rotation.getRotation(source);
        if(DIAGNOSTICS){
            RESOLVED.increment();TARGETS.add(selected.size());if(dest!=null)DESTINATIONS.increment();
            if(position instanceof LocalCoordinates)LOCAL.increment();
            if(position!=null && (position.isXRelative()||position.isYRelative()||position.isZRelative()))RELATIVE.increment();
            if(rotation!=null)ROTATION.increment();
        }
        if(selected.size()==1){
            if(DIAGNOSTICS){SINGLE.increment();ELIDED.increment();}
            Entity target=selected.getFirst();
            relocate(source,target,dest,level,pos,rot);
            // Native tracker tracks every completed helper call (even when
            // teleportTo internally returns false). NOT a changed-state count.
            if(kind==Kind.POSITION){
                var msg=TeleportCommandAccessor.functionCompiler$positionResponse();
                msg.throwIfZero(1,pos);
                source.sendSuccess(()->msg.onSuccess().onSingle().create(target,1,pos),true);
            }else{
                var msg=TeleportCommandAccessor.functionCompiler$entityResponse();
                msg.throwIfZero(1,dest);
                source.sendSuccess(()->msg.onSuccess().onSingle().create(target,1,dest),true);
            }
            return 1;
        }
        if(DIAGNOSTICS){MULTI.increment();TRACKERS.increment();}
        CommandResponseTracker<Entity> tracker=CommandResponseTracker.create();
        for(Entity target:selected){relocate(source,target,dest,level,pos,rot);tracker.track(target);}
        return kind==Kind.POSITION?tracker.sendFeedback(source,true,TeleportCommandAccessor.functionCompiler$positionResponse(),pos):
            tracker.sendFeedback(source,true,TeleportCommandAccessor.functionCompiler$entityResponse(),dest);
    }
    private void relocate(CommandSourceStack source,Entity target,Entity dest,ServerLevel level,Vec3 pos,Vec2 rot)
            throws CommandSyntaxException {
        if(DIAGNOSTICS)ATTEMPTED.increment();
        if(kind==Kind.ENTITY){
            // Native destination getters are re-read for EACH target, not
            // snapshotted across potentially reentrant entity mutations.
            TeleportCommandAccessor.functionCompiler$relocate(source,target,(ServerLevel)dest.level(),
                dest.getX(),dest.getY(),dest.getZ(),EnumSet.noneOf(Relative.class),dest.getYRot(),dest.getXRot(),null);
        }else{
            var flags=TeleportCommandAccessor.functionCompiler$relatives(position,rotation,target.level().dimension()==level.dimension());
            TeleportCommandAccessor.functionCompiler$relocate(source,target,level,pos.x,pos.y,pos.z,flags,
                rot==null?target.getYRot():rot.y,rot==null?target.getXRot():rot.x,null);
        }
        if(DIAGNOSTICS)COMPLETED.increment();
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir076_lowered="+LOWERED.sum()+" ir076_entered="+ENTERED.sum()+" ir076_fallbacks="+FALLBACKS.sum()
            +" ir076_queued="+QUEUED.sum()+" ir076_skipped="+SKIPPED.sum()+" ir076_leaf="+LEAF.sum()
            +" ir076_success="+SUCCESS.sum()+" ir076_errors="+ERRORS.sum()+" ir076_position="+POSITION.sum()
            +" ir076_entity="+ENTITY.sum()+" ir076_alias="+ALIAS.sum()+" ir076_implicit="+IMPLICIT.sum()
            +" ir076_resolved="+RESOLVED.sum()+" ir076_targets="+TARGETS.sum()+" ir076_single="+SINGLE.sum()
            +" ir076_multi="+MULTI.sum()+" ir076_attempted="+ATTEMPTED.sum()+" ir076_completed="+COMPLETED.sum()
            +" ir076_elided="+ELIDED.sum()+" ir076_trackers="+TRACKERS.sum()+" ir076_local="+LOCAL.sum()
            +" ir076_relative="+RELATIVE.sum()+" ir076_rotation="+ROTATION.sum()+" ir076_destinations="+DESTINATIONS.sum();
    }
}
