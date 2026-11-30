package dev.functioncompiler;

import com.mojang.brigadier.context.ContextChain;
import dev.functioncompiler.mixin.BuildContextsAccessor;
import dev.functioncompiler.mixin.ContextChainAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.selector.EntitySelector;
import net.minecraft.commands.execution.tasks.BuildContexts;
import net.minecraft.commands.functions.CommandFunction;
import net.minecraft.commands.functions.PlainTextFunction;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import java.util.*;
import java.nio.charset.StandardCharsets;

 /** Fixture-only native selector identity and predicate-call census. */
public final class IR050SelectorCensus {
    private static final Map<EntitySelector,Site> SITES=new IdentityHashMap<>();
    private static final Map<String,Site> KEYS=new LinkedHashMap<>();
    private static final ThreadLocal<ArrayDeque<Scope>> SCOPES=ThreadLocal.withInitial(ArrayDeque::new);
    private static final Site UNKNOWN=new Site("unattributed","","");
    private static volatile boolean active;
    private static long invalid, outside;
    private record Scope(EntitySelector selector,Site site) {}
    private static final class Site {
        final String key,input,selector;
        long calls,returns,outputs,maxOutputs,predicates,passes;
        Site(String key,String input,String selector){this.key=key;this.input=input;this.selector=selector;}
        void reset(){calls=returns=outputs=maxOutputs=predicates=passes=0;}
    }
    private IR050SelectorCensus(){}
    public static synchronized void register(Identifier id,CommandFunction<?> built){
        if (!id.getNamespace().equals("erb") || !(built instanceof PlainTextFunction<?> plain))return;
        if(active){invalid++;return;}
        for(int i=0;i<plain.entries().size();i++){
            if(!(plain.entries().get(i) instanceof BuildContexts.Unbound<?> entry))continue;
            var access=(BuildContextsAccessor<?>)entry;
            var chain=access.functionCompiler$getCommand();
            var parts=(ContextChainAccessor<?>) (Object) chain;
            var contexts=new ArrayList<com.mojang.brigadier.context.CommandContext<?>>();
            contexts.addAll(parts.functionCompiler$getModifiers());
            contexts.add(parts.functionCompiler$getExecutable());
            for(var context:contexts){
                for(var node:context.getNodes()){
                    String name=node.getNode().getName();
                    EntitySelector selector;
                    try{selector=context.getArgument(name,EntitySelector.class);}
                    catch(IllegalArgumentException ignored){continue;}
                    if(selector==null)continue;
                    String text=context.getInput().substring(node.getRange().getStart(),node.getRange().getEnd());
                    if(!text.startsWith("@"))continue;
                    String key=id+":"+i+":"+node.getRange().getStart();
                    Site site=KEYS.computeIfAbsent(key,k->new Site(k,access.functionCompiler$getCommandInput(),text));
                    if(!site.input.equals(access.functionCompiler$getCommandInput()) || !site.selector.equals(text)){invalid++;continue;}
                    Site previous=SITES.put(selector,site);
                    if(previous!=null && previous!=site)invalid++;
                }
            }
        }
    }
    public static synchronized int start(CommandSourceStack source){
        if(active || KEYS.isEmpty() || invalid!=0)return 0;
        SCOPES.remove();UNKNOWN.reset();outside=0;KEYS.values().forEach(Site::reset);
        active=true;
        source.sendSuccess(()->Component.literal("FC_EXEC started ir050"),false);
        return 1;
    }
    public static void enter(EntitySelector selector){
        if(!active)return;
        Site site=SITES.getOrDefault(selector,UNKNOWN);
        SCOPES.get().push(new Scope(selector,site));site.calls++;
    }
    public static void exit(EntitySelector selector,List<?> result){
        if(!active)return;
        var stack=SCOPES.get();Scope scope=stack.poll();
        if(scope==null || scope.selector!=selector || result==null){invalid++;return;}
        Site s=scope.site;s.returns++;s.outputs+=result.size();s.maxOutputs=Math.max(s.maxOutputs,result.size());
        if(stack.isEmpty())SCOPES.remove();
    }
    public static void predicate(boolean passed){
        if(!active)return;
        Scope scope=SCOPES.get().peek();
        if(scope==null){outside++;return;}
        scope.site.predicates++;if(passed)scope.site.passes++;
    }
    private static String encoded(String s){return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));}
    private static void report(Site s){
        FunctionCompilerMod.LOGGER.info("IR050_SITE key={} calls={} returns={} outputs={} max={} predicates={} passes={} input64={} selector64={}",
          s.key,s.calls,s.returns,s.outputs,s.maxOutputs,s.predicates,s.passes,encoded(s.input),encoded(s.selector));
    }
    public static synchronized int stop(CommandSourceStack source){
        if(!active)return 0;
        active=false;
        if(!SCOPES.get().isEmpty())invalid++;
        SCOPES.remove();
        FunctionCompilerMod.LOGGER.info("IR050_BEGIN registered={} objects={} outside={}",KEYS.size(),SITES.size(),outside);
        for(Site s:KEYS.values()){
            if(s.calls!=s.returns)invalid++;
            if(s.calls>0)report(s);
        }
        if(UNKNOWN.calls!=UNKNOWN.returns)invalid++;
        report(UNKNOWN);
        FunctionCompilerMod.LOGGER.info("IR050_END invalid={}",invalid);
        source.sendSuccess(()->Component.literal("FC_EXEC ended ir050 overflow="+invalid),false);
        return invalid==0?1:0;
    }
}
