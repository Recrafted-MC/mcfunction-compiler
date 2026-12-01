package dev.functioncompiler;

import com.mojang.brigadier.context.CommandContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.execution.ExecutionContext;
import net.minecraft.commands.functions.InstantiatedFunction;
import net.minecraft.commands.arguments.selector.EntitySelector;
import java.util.*;

/** Diagnostic-only per-guard receiver and actual macro cache branch witness.
 * Neither receiver agreement nor the recorded branch constitutes an effect seal. */
public final class IR054PathWitness {
    private static final boolean ENABLED=Boolean.parseBoolean(System.getenv("FC_IR054_PATH"));
    private static final Map<Object,Integer> IDS=new IdentityHashMap<>();
    private static final Map<EntitySelector,String> CALLBACKS=new IdentityHashMap<>();
    private static long ordinal;
    private static int instantiations,misses,returns,providers,accessors;
    private static String provider="-",accessor="-",profiler="-",permission="-",callback="-",callee="-",arguments="-",tags="-";
    private static InstantiatedFunction<?> instantiated;
    private static boolean matchedCallee;
    private IR054PathWitness(){}
    private static String kind(Object o){
        if(o==null)return "null";
        // ID denotes actual object identity in this process, not identityHashCode.
        if(!IDS.containsKey(o) && IDS.size()>=100_000)throw new IllegalStateException("IR054 identity bound");
        return o.getClass().getName()+"#"+IDS.computeIfAbsent(o,k->IDS.size()+1);
    }
    public static boolean enabled(){return ENABLED;}
    public static boolean active(){return ENABLED && ordinal!=0;}
    public static void register(EntitySelector selector,List<? extends CommandContext<?>> contexts){
        if(!ENABLED)return;
        IR055Provenance.root("selector",kind(selector),selector);
        var names=new ArrayList<String>();
        for(var ctx:contexts){
            if(ctx.getRedirectModifier()!=null){names.add("modifier:"+kind(ctx.getRedirectModifier()));IR055Provenance.root("modifier",kind(ctx.getRedirectModifier()),ctx.getRedirectModifier());}
            if(ctx.getCommand()!=null){names.add("command:"+kind(ctx.getCommand()));IR055Provenance.root("command",kind(ctx.getCommand()),ctx.getCommand());}
        }
        CALLBACKS.put(selector,String.join(",",names));
    }
    private static String guardCallbacks="-";
    public static void reset(){
        ordinal=0;instantiations=misses=returns=providers=accessors=0;
        provider=accessor=profiler=permission=callback=callee=arguments=tags=guardCallbacks="-";
        instantiated=null;matchedCallee=false;
    }
    public static void guard(long n,EntitySelector selector,boolean success){
        if(!ENABLED)return;
        reset();
        if(success){ordinal=n;guardCallbacks=CALLBACKS.getOrDefault(selector,"missing");}
    }
    public static void provider(Object p){if(active()){providers++;provider=kind(p);IR055Provenance.root("provider",provider,p);}}
    public static void accessor(Object a){if(active()){accessors++;accessor=kind(a);}}
    public static void instantiate(Object args){
        if(active()){instantiations++;arguments=args==null?"null":args.getClass().getName();}
    }
    public static void miss(){if(active())misses++;}
    public static void stringify(Object tag){
        if(active())tags=tags.equals("-")?tag.getClass().getName():tags+","+tag.getClass().getName();
    }
    public static void returned(InstantiatedFunction<?> result){
        if(active()){returns++;instantiated=result;}
    }
    public static void call(InstantiatedFunction<?> function,CommandSourceStack source,ExecutionContext<?> context,CommandResultCallback cb){
        if(!active())return;
        profiler=kind(context.profiler());
        permission=kind(source.permissions());
        callback=kind(cb);callee=kind(function);
        matchedCallee=instantiated==function;
    }
    public static void selection(long n,EntitySelector selector){
        if(!active())return;
        FunctionCompilerMod.LOGGER.info("IR054_PATH guard={} selection={} instantiate={} miss={} returns={} providers={} accessors={} matchedCallee={} provider={} accessor={} profiler={} permission={} callback={} callee={} arguments={} tags={} guardCallbacks={} selectionCallbacks={}",
            ordinal,n,instantiations,misses,returns,providers,accessors,matchedCallee,
            provider,accessor,profiler,permission,callback,callee,arguments,tags,
            guardCallbacks,CALLBACKS.getOrDefault(selector,"missing"));
        reset();
    }
}
