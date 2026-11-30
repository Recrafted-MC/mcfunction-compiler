package dev.functioncompiler;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.execution.ExecutionContext;
import net.minecraft.commands.execution.Frame;
import net.minecraft.commands.functions.InstantiatedFunction;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.Entity;

/** Test-only observation of the actual recursive CallFunction boundary.
 * Optional perturbation is a negative control, not a runtime optimization. */
public final class IR052GuardWitness {
    private static final boolean ENABLED=Boolean.parseBoolean(System.getenv("FC_IR052_WITNESS"));
    private static final boolean PERTURB=Boolean.parseBoolean(System.getenv("FC_IR052_PERTURB"));
    private static Entity armed,guard;
    private static CommandSourceStack guardSource,callSource;
    private static long guardOrdinal,guardQueue,callQueue;
    private static int calls,depth;
    private static boolean tracer,emptyCallback,returnParent,mutated;
    private IR052GuardWitness(){}
    public static int arm(CommandSourceStack source){
        if(!PERTURB || source.getEntity()==null)return 0;
        armed=source.getEntity();
        source.sendSuccess(()->Component.literal("IR052 armed"),false);
        return 1;
    }
    public static void reset(){
        guard=null;guardSource=null;callSource=null;calls=0;guardOrdinal=guardQueue=callQueue=0;
        mutated=false;
    }
    public static void guard(long ordinal,long queue,CommandSourceStack source,Entity selected){
        if(!ENABLED)return;
        guard=selected;guardSource=source;guardOrdinal=ordinal;guardQueue=queue;
        calls=0;callSource=null;mutated=false;
    }
    public static void call(InstantiatedFunction<?> function,CommandSourceStack source,
                            ExecutionContext<?> context,Frame frame,CommandResultCallback callback,
                            boolean returning,long queue,boolean focus){
        if(!ENABLED || guard==null || !focus)return;
        calls++;callQueue=queue;callSource=source;depth=frame.depth();
        IR054PathWitness.call(function,source,context,callback);
        tracer=context.tracer()!=null;emptyCallback=callback==CommandResultCallback.EMPTY;
        returnParent=returning;
        if(PERTURB && armed!=null){
            // Re-admit a known earlier entity without touching the selected one.
            // Native selection still runs and provides the counterexample.
            mutated=armed.entityTags().remove("fc052_done");
            if(!mutated)throw new AssertionError("IR052 armed entity was not excluded");
            armed=null;
        }
    }
    public static void selection(long ordinal,long queue,CommandSourceStack source,Entity selected){
        if(!ENABLED || guard==null)return;
        FunctionCompilerMod.LOGGER.info("IR052_PAIR guard={} selection={} guardQueue={} callQueue={} selectionQueue={} calls={} depth={} tracer={} emptyCallback={} returnParent={} guardCallSourceSame={} callSelectionSourceSame={} resultSame={} mutated={}",
                guardOrdinal,ordinal,guardQueue,callQueue,queue,calls,depth,tracer,emptyCallback,returnParent,
                guardSource==callSource,callSource==source,guard==selected,mutated);
        guard=null;guardSource=null;callSource=null;
    }
}
