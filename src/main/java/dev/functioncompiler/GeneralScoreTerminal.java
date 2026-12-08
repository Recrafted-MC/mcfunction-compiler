package dev.functioncompiler;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.ScoreboardCommandAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.ObjectiveArgument;
import net.minecraft.commands.arguments.OperationArgument;
import net.minecraft.commands.arguments.ScoreHolderArgument;
import net.minecraft.commands.execution.ChainModifiers;
import net.minecraft.commands.execution.tasks.ExecuteCommand;
import net.minecraft.resources.Identifier;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.CommandResponseTracker.ElementType;
import net.minecraft.server.commands.ScoreboardCommand;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.ScoreHolder;
import net.minecraft.world.scores.Scoreboard;
import net.minecraft.world.scores.criteria.ObjectiveCriteria;

import java.util.Collection;
import java.util.List;
import java.util.concurrent.atomic.LongAdder;

/** IR072: prebound native holder resolvers and arithmetic, with native
 * argument resolution order and score lifecycle at the deferred leaf.
 * Never cache live entities, objective identities, score rows or values. */
final class GeneralScoreTerminal implements Command<CommandSourceStack> {
    private static final boolean ENABLED=TypedCompilerConfiguration.flag("FC_TYPED_IR_GENERAL_SCORE");
    private static final boolean DIAGNOSTICS=Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder LOWERED=new LongAdder(),ENTERED=new LongAdder(),FALLBACKS=new LongAdder(),
            QUEUED=new LongAdder(),SKIPPED=new LongAdder(),LEAF=new LongAdder(),SUCCESS=new LongAdder(),ERRORS=new LongAdder(),
            SET=new LongAdder(),ADD=new LongAdder(),REMOVE=new LongAdder(),OPERATION=new LongAdder(),
            RESET=new LongAdder(),RESET_ALL=new LongAdder(),ENABLE=new LongAdder(),
            RESOLVED=new LongAdder(),SINGLE=new LongAdder(),MULTI=new LongAdder(),
            TARGETS=new LongAdder(),OPERANDS=new LongAdder(),APPLIED=new LongAdder(),
            UNLOCKED=new LongAdder(),ELIDED=new LongAdder(),TRACKERS=new LongAdder();
    enum Kind { SET, ADD, REMOVE, OPERATION, RESET, RESET_ALL, ENABLE }
    record Lowered(CommandContext<CommandSourceStack> context,Kind kind) {}
    private final Kind kind;
    private final ScoreHolderArgument.Result targets,operands;
    private final OperationArgument.Operation operation;
    private final int amount;
    private GeneralScoreTerminal(Kind kind,ScoreHolderArgument.Result targets,
            ScoreHolderArgument.Result operands,OperationArgument.Operation operation,int amount) {
        this.kind=kind;this.targets=targets;this.operands=operands;this.operation=operation;this.amount=amount;
    }
    private static boolean argument(CommandContext<CommandSourceStack> c,int i,Class<?> type) {
        return c.getNodes().get(i).getNode() instanceof ArgumentCommandNode<?,?> arg
                && arg.getType().getClass()==type;
    }
    @SuppressWarnings("unchecked")
    static Lowered lower(ParsedCommandPlan plan,Identifier owner) {
        if(!ENABLED || !CompositionalCommandPlan.consolidatedFor(owner) || !plan.ordinaryTerminal())return null;
        var c=plan.terminal();
        var callback=c.getCommand();
        if(callback==null || !callback.getClass().isSynthetic() || callback.getClass().getNestHost()!=ScoreboardCommand.class)return null;
        var n=ScoreAddPrototype.nodeNames(c);
        if(n.size()<4 || !n.subList(0,2).equals(List.of("scoreboard","players")) ||
                !n.get(3).equals("targets") || !argument(c,3,ScoreHolderArgument.class))return null;
        Kind kind=null;
        if(n.equals(List.of("scoreboard","players","operation","targets","targetObjective","operation","source","sourceObjective"))
                && argument(c,4,ObjectiveArgument.class) && argument(c,5,OperationArgument.class)
                && argument(c,6,ScoreHolderArgument.class) && argument(c,7,ObjectiveArgument.class))kind=Kind.OPERATION;
        else if(n.equals(List.of("scoreboard","players","reset","targets")))kind=Kind.RESET_ALL;
        else if(n.size()==5 && n.get(4).equals("objective") && argument(c,4,ObjectiveArgument.class))
            kind=switch(n.get(2)){case "reset"->Kind.RESET;case "enable"->Kind.ENABLE;default->null;};
        else if(n.size()==6 && n.get(4).equals("objective") && n.get(5).equals("score")
                && argument(c,4,ObjectiveArgument.class) && argument(c,5,IntegerArgumentType.class))
            kind=switch(n.get(2)){case "set"->Kind.SET;case "add"->Kind.ADD;case "remove"->Kind.REMOVE;default->null;};
        if(kind==null)return null;
        try {
            var targets=c.getArgument("targets",ScoreHolderArgument.Result.class);
            var operands=kind==Kind.OPERATION?c.getArgument("source",ScoreHolderArgument.Result.class):null;
            var op=kind==Kind.OPERATION?c.getArgument("operation",OperationArgument.Operation.class):null;
            int amount=kind==Kind.SET||kind==Kind.ADD||kind==Kind.REMOVE?c.getArgument("score",Integer.class):0;
            var copy=plan.detachedTerminal();
            ((CommandContextAccessor<CommandSourceStack>)(Object)copy).functionCompiler$setCommand(
                    new GeneralScoreTerminal(kind,targets,operands,op,amount));
            if(DIAGNOSTICS)LOWERED.increment();
            return new Lowered(copy,kind);
        } catch(IllegalArgumentException invalid){return null;}
    }
    static CompositionalCommandPlan.Plan lowerBare(ParsedCommandPlan plan,Identifier owner) {
        if(!plan.stages().isEmpty())return null;
        var leaf=lower(plan,owner);
        if(leaf==null)return null;
        return new CompositionalCommandPlan.Plan(plan,List.of(),plan.terminalChain(),ChainModifiers.DEFAULT,
                new ExecuteCommand<>(plan.input(),ChainModifiers.DEFAULT,leaf.context()),null,0,null,null,
                true,null,false,null,null,null,leaf.kind());
    }
    private static Collection<ScoreHolder> resolve(ScoreHolderArgument.Result result,CommandSourceStack source)
            throws CommandSyntaxException {
        // Native getNamesWithDefaultWildcard, with parsed Result prebound.
        var names=result.getNames(source,source.getServer().getScoreboard()::getTrackedPlayers);
        if(names.isEmpty())throw EntityArgument.NO_ENTITIES_FOUND.create();
        return names;
    }
    @Override public int run(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if(DIAGNOSTICS){
            LEAF.increment();
            switch(kind){case SET->SET.increment();case ADD->ADD.increment();case REMOVE->REMOVE.increment();
                case OPERATION->OPERATION.increment();case RESET->RESET.increment();case RESET_ALL->RESET_ALL.increment();case ENABLE->ENABLE.increment();}
        }
        try {
            int result=execute(context);
            if(DIAGNOSTICS)SUCCESS.increment();
            return result;
        } catch(CommandSyntaxException error){
            if(DIAGNOSTICS)ERRORS.increment();
            throw error;
        }
    }
    private int execute(CommandContext<CommandSourceStack> c) throws CommandSyntaxException {
        var source=c.getSource();
        var names=resolve(targets,source);
        // Native resolution order: targets, writable target objective,
        // operation, source holders, readable source objective. Reset and
        // enable accept readable objectives; enable checks trigger criteria.
        var objective=switch(kind){
            case RESET_ALL->null;
            case RESET,ENABLE->ObjectiveArgument.getObjective(c,"objective");
            case OPERATION->ObjectiveArgument.getWritableObjective(c,"targetObjective");
            default->ObjectiveArgument.getWritableObjective(c,"objective");
        };
        Collection<ScoreHolder> others=kind==Kind.OPERATION?resolve(operands,source):List.of();
        Objective otherObjective=kind==Kind.OPERATION?ObjectiveArgument.getObjective(c,"sourceObjective"):null;
        if(kind==Kind.ENABLE && objective.getCriteria()!=ObjectiveCriteria.TRIGGER)
            throw ScoreboardCommandAccessor.functionCompiler$getNotTriggerError().create();
        var board=source.getServer().getScoreboard();
        boolean single=names.size()==1;
        if(DIAGNOSTICS){RESOLVED.increment();if(single)SINGLE.increment();else MULTI.increment();TARGETS.add(names.size());OPERANDS.add(others.size());}
        if(single) {
            var holder=names.iterator().next();
            int value=apply(board,holder,objective,others,otherObjective);
            // SET uses native default NON_ZERO dispatch; zero is deliberately
            // kept in the original tracker path (not replayed). All other
            // singleton results either use ANY or count one successful event.
            if((kind!=Kind.SET && kind!=Kind.ENABLE) || value!=0)
                return singleton(source,holder,objective,value);
            var tracker=tracker();
            if(kind!=Kind.ENABLE)tracker.track(holder,value);
            return feedback(tracker,source,objective);
        }
        var tracker=tracker();
        for(var holder:names){
            int value=apply(board,holder,objective,others,otherObjective);
            if(kind!=Kind.ENABLE || value!=0)tracker.track(holder,value);
        }
        return feedback(tracker,source,objective);
    }
    private static CommandResponseTracker<ScoreHolder> tracker(){
        if(DIAGNOSTICS)TRACKERS.increment();
        return CommandResponseTracker.create();
    }
    private int apply(Scoreboard board,ScoreHolder holder,Objective objective,
            Collection<ScoreHolder> others,Objective otherObjective) throws CommandSyntaxException {
        if(DIAGNOSTICS)APPLIED.increment();
        if(kind==Kind.RESET_ALL){board.resetAllPlayerScores(holder);return 1;}
        if(kind==Kind.RESET){board.resetSinglePlayerScore(holder,objective);return 1;}
        var score=board.getOrCreatePlayerScore(holder,objective);
        switch(kind){
            case SET:score.set(amount);return amount;
            case ADD:score.set(score.get()+amount);return score.get();
            case REMOVE:score.set(score.get()-amount);return score.get();
            case ENABLE:
                if(!score.locked())return 0;
                score.unlock();if(DIAGNOSTICS)UNLOCKED.increment();return 1;
            case OPERATION:
                for(var other:others){
                    var operand=board.getOrCreatePlayerScore(other,otherObjective);
                    operation.apply(score,operand);
                }
                return score.get();
            default:throw new AssertionError(kind);
        }
    }
    private CommandResponseTracker.MessagesWithArgs<ScoreHolder,Objective,Integer> mutationMessage(){
        return switch(kind){
            case SET->ScoreboardCommandAccessor.functionCompiler$getScoreSetResponse();
            case ADD->ScoreboardCommandAccessor.functionCompiler$getScoreAddResponse();
            case REMOVE->ScoreboardCommandAccessor.functionCompiler$getScoreRemoveResponse();
            default->throw new AssertionError(kind);
        };
    }
    private CommandResponseTracker.MessagesWithArg<ScoreHolder,Objective> objectiveMessage(){
        return switch(kind){
            case RESET->ScoreboardCommandAccessor.functionCompiler$getScoreResetResponse();
            case ENABLE->ScoreboardCommandAccessor.functionCompiler$getEnableResponse();
            case OPERATION->ScoreboardCommandAccessor.functionCompiler$getScoreOperationResponse();
            default->throw new AssertionError(kind);
        };
    }
    private int singleton(CommandSourceStack source,ScoreHolder holder,Objective objective,int value)
            throws CommandSyntaxException {
        if(DIAGNOSTICS)ELIDED.increment();
        if(kind==Kind.RESET_ALL){
            var msg=ScoreboardCommandAccessor.functionCompiler$getScoreResetAllResponse();
            msg.throwIfZero(1);
            source.sendSuccess(()->msg.onSuccess().onSingle().create(holder,value),true);
        }else if(kind==Kind.RESET||kind==Kind.ENABLE||kind==Kind.OPERATION){
            var msg=objectiveMessage();
            msg.throwIfZero(1,objective);
            source.sendSuccess(()->msg.onSuccess().onSingle().create(holder,value,objective),true);
        }else{
            var msg=mutationMessage();
            msg.throwIfZero(1,objective,amount);
            source.sendSuccess(()->msg.onSuccess().onSingle().create(holder,value,objective,amount),true);
        }
        return value;
    }
    private int feedback(CommandResponseTracker<ScoreHolder> tracker,CommandSourceStack source,Objective objective)
            throws CommandSyntaxException {
        return switch(kind){
            case RESET_ALL->tracker.sendFeedback(source,true,ScoreboardCommandAccessor.functionCompiler$getScoreResetAllResponse());
            case RESET,ENABLE->tracker.sendFeedback(source,true,objectiveMessage(),objective);
            case OPERATION->tracker.sendFeedback(source,true,ElementType.ANY,objectiveMessage(),objective);
            case SET->tracker.sendFeedback(source,true,mutationMessage(),objective,amount);
            case ADD,REMOVE->tracker.sendFeedback(source,true,ElementType.ANY,mutationMessage(),objective,amount);
        };
    }
    static void entered(){if(DIAGNOSTICS)ENTERED.increment();}
    static void fallback(){if(DIAGNOSTICS)FALLBACKS.increment();}
    static void queued(int n){if(DIAGNOSTICS)QUEUED.add(n);}
    static void skipped(){if(DIAGNOSTICS)SKIPPED.increment();}
    static String diagnostics(){
        return " ir072_lowered="+LOWERED.sum()+" ir072_entered="+ENTERED.sum()+" ir072_fallbacks="+FALLBACKS.sum()
                +" ir072_queued="+QUEUED.sum()+" ir072_skipped="+SKIPPED.sum()+" ir072_leaf="+LEAF.sum()
                +" ir072_success="+SUCCESS.sum()+" ir072_errors="+ERRORS.sum()+" ir072_set="+SET.sum()
                +" ir072_add="+ADD.sum()+" ir072_remove="+REMOVE.sum()+" ir072_operation="+OPERATION.sum()
                +" ir072_reset="+RESET.sum()+" ir072_reset_all="+RESET_ALL.sum()+" ir072_enable="+ENABLE.sum()
                +" ir072_resolved="+RESOLVED.sum()+" ir072_single="+SINGLE.sum()+" ir072_multi="+MULTI.sum()
                +" ir072_targets="+TARGETS.sum()+" ir072_operands="+OPERANDS.sum()+" ir072_applied="+APPLIED.sum()
                +" ir072_unlocked="+UNLOCKED.sum()+" ir072_elided="+ELIDED.sum()+" ir072_trackers="+TRACKERS.sum();
    }
}
