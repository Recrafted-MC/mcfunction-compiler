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
import java.lang.reflect.Field;
import java.security.MessageDigest;
import net.minecraft.commands.functions.InstantiatedFunction;

 /** Fixture-only native selector identity and predicate-call census. */
public final class IR050SelectorCensus {
    private static final String FOCUS=System.getenv().getOrDefault("FC_IR051_FOCUS","");
    private static final int MAX_TRACE=30_000;
    private static final List<String> TRACE=new ArrayList<>();
    private static long queueOrdinal,traceOrdinal;
    private static final boolean EXPANDED=Boolean.parseBoolean(System.getenv("FC_IR050_EXPANDED"));
    private static final int MAX_IDENTITIES=500_000;
    private static final Set<PlainTextFunction<?>> MACROS=Collections.newSetFromMap(new IdentityHashMap<>());
    private static final Map<EntitySelector,Site> UNRESOLVED=new IdentityHashMap<>();
    private static final Map<String,List<Field>> ADAPTER_FIELDS=new HashMap<>();
    private static final Set<String> NAMESPACES=new HashSet<>(Arrays.asList(System.getenv().getOrDefault("FC_IR050_NAMESPACES","erb").split(",")));
    private static long overflow;
    private static final Map<EntitySelector,Site> SITES=new IdentityHashMap<>();
    private static final Map<String,Site> KEYS=new LinkedHashMap<>();
    private static final ThreadLocal<ArrayDeque<Scope>> SCOPES=ThreadLocal.withInitial(ArrayDeque::new);
    private static final Site UNKNOWN=new Site("unattributed","","");
    private static volatile boolean active;
    private static long invalid, outside;
    private record Scope(EntitySelector selector,Site site,long before,long ordinal,long queue,String source,CommandSourceStack actualSource) {}
    private static final class Site {
        final String key,input,selector;
        String firstPredicateStack="",adapter="";
        long calls,returns,outputs,maxOutputs,predicates,passes;
        Site(String key,String input,String selector){this.key=key;this.input=input;this.selector=selector;}
        void reset(){calls=returns=outputs=maxOutputs=predicates=passes=0;}
    }
    private IR050SelectorCensus(){}
    private static EntitySelector unwrap(Object value){
        if(value instanceof EntitySelector selector)return selector;
        if(!EXPANDED || value==null)return null;
        Class<?> type=value.getClass();
        if(!type.getName().startsWith("net.minecraft.commands.arguments."))return null;
        var fields=ADAPTER_FIELDS.computeIfAbsent(type.getName(),key->{
            var matches=new ArrayList<Field>();
            for(Field f:type.getDeclaredFields()){
                if(f.getType()==EntitySelector.class && !java.lang.reflect.Modifier.isStatic(f.getModifiers())
                        && f.trySetAccessible())matches.add(f);
            }
            return List.copyOf(matches);
        });
        if(fields.size()!=1)return null;
        try{return (EntitySelector)fields.getFirst().get(value);}
        catch(IllegalAccessException ignored){return null;}
    }
    private static String digest(String text){
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8)));}
        catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
    public static synchronized void register(Identifier id,CommandFunction<?> built){
        if (!(built instanceof PlainTextFunction<?> plain))return;
        if(active){invalid++;return;}
        registerEntries(id,plain,false);
    }
    public static synchronized void registerMacro(Identifier id,InstantiatedFunction<?> built){
        if(!EXPANDED || !(built instanceof PlainTextFunction<?> plain)
                || (!FOCUS.isEmpty() && !FOCUS.equals(id.toString())))return;
        if(MACROS.contains(plain))return;
        if(MACROS.size()>=MAX_IDENTITIES){overflow++;return;}
        MACROS.add(plain);
        registerEntries(id,plain,true);
    }
    private static void registerEntries(Identifier id,PlainTextFunction<?> plain,boolean macro){
        if (!NAMESPACES.contains(id.getNamespace()) || (!FOCUS.isEmpty() && !FOCUS.equals(id.toString())))return;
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
                    Object value;
                    try{value=context.getArgument(name,Object.class);}
                    catch(IllegalArgumentException ignored){continue;}
                    EntitySelector selector=unwrap(value);
                    if(selector==null)continue;
                    String text=context.getInput().substring(node.getRange().getStart(),node.getRange().getEnd());
                    if(!text.startsWith("@"))continue;
                    String input=access.functionCompiler$getCommandInput();
                    String base=id+":"+i+":"+node.getRange().getStart();
                    Site previous=SITES.get(selector);
                    if(previous!=null){
                        if(!previous.input.equals(input) || !previous.selector.equals(text) ||
                           !(previous.key.equals(base) || previous.key.startsWith("macro|"+base+"|")))invalid++;
                        continue;
                    }
                    if(SITES.size()>=MAX_IDENTITIES){overflow++;continue;}
                    String key=macro?"macro|"+base+"|"+digest(input):base;
                    Site site=KEYS.computeIfAbsent(key,k->new Site(k,input,text));
                    if(!site.input.equals(input) || !site.selector.equals(text)){invalid++;continue;}
                    site.adapter=value instanceof EntitySelector?"direct":value.getClass().getName().split("/")[0].split("\\$\\$Lambda")[0];
                    SITES.put(selector,site);
                    if(!FOCUS.isEmpty())IR054PathWitness.register(selector,contexts);
                }
            }
        }
    }
    public static synchronized int start(CommandSourceStack source){
        if(active || (KEYS.isEmpty() && FOCUS.isEmpty()) || invalid!=0)return 0;
        SCOPES.remove();UNKNOWN.reset();UNRESOLVED.clear();outside=0;KEYS.values().forEach(Site::reset);
        TRACE.clear();queueOrdinal=traceOrdinal=0;
        IR052GuardWitness.reset();
        IR054PathWitness.reset();
        active=true;
        source.sendSuccess(()->Component.literal("FC_EXEC started ir050"),false);
        return 1;
    }
    public static boolean focusActive(){return active && !FOCUS.isEmpty();}
    public static long queueOrdinal(){return queueOrdinal;}
    public static boolean focusFunction(InstantiatedFunction<?> function){return MACROS.contains(function);}
    public static void queueEntry(){
        if(active && !FOCUS.isEmpty())queueOrdinal++;
    }
    private static boolean traceSite(Site site){
        return !FOCUS.isEmpty() && site!=UNKNOWN && site.selector.startsWith("@e[")
                && site.key.startsWith("macro|"+FOCUS+":");
    }
    public static void enter(EntitySelector selector,CommandSourceStack source){
        if(!active)return;
        Site site=SITES.get(selector);
        if(site==null){
            site=UNKNOWN;
            if(EXPANDED && FOCUS.isEmpty()){
                Site known=UNRESOLVED.get(selector);
                if(known!=null)site=known;
                else if(UNRESOLVED.size()<MAX_IDENTITIES){site=new Site("unattributed","","");UNRESOLVED.put(selector,site);}
                else overflow++;
            }
        }
        boolean trace=traceSite(site);
        String context=trace?source.getLevel().dimension()+"|"+source.getPosition()+"|"+source.getRotation()+"|"+
                (source.getEntity()==null?"none":source.getEntity().getUUID().toString()):"";
        SCOPES.get().push(new Scope(selector,site,trace?site.predicates:0,
                trace?++traceOrdinal:0,trace?queueOrdinal:0,context,trace?source:null));site.calls++;
    }
    public static void exit(EntitySelector selector,List<?> result){
        if(!active)return;
        var stack=SCOPES.get();Scope scope=stack.poll();
        if(scope==null || scope.selector!=selector || result==null){invalid++;return;}
        Site s=scope.site;s.returns++;s.outputs+=result.size();s.maxOutputs=Math.max(s.maxOutputs,result.size());
        if(scope.ordinal>0){
            if(TRACE.size()>=MAX_TRACE || result.size()>1)overflow++;
            else{
                String selected=result.isEmpty()?"none":((net.minecraft.world.entity.Entity)result.getFirst()).getUUID().toString();
                var entity=result.isEmpty()?null:(net.minecraft.world.entity.Entity)result.getFirst();
                if(s.key.startsWith("macro|"+FOCUS+":1:")){
                    IR052GuardWitness.guard(scope.ordinal,scope.queue,scope.actualSource,entity);
                    IR054PathWitness.guard(scope.ordinal,selector,entity!=null);
                }
                else if(s.key.startsWith("macro|"+FOCUS+":0:")){
                    IR052GuardWitness.selection(scope.ordinal,scope.queue,scope.actualSource,entity);
                    IR054PathWitness.selection(scope.ordinal,selector);
                }
                TRACE.add("IR051_QUERY ordinal="+scope.ordinal+" queue="+scope.queue+" key="+s.key+
                        " predicates="+(s.predicates-scope.before)+" result="+selected+" source64="+encoded(scope.source));
            }
        }
        if(stack.isEmpty())SCOPES.remove();
    }
    public static void predicate(boolean passed){
        if(!active)return;
        Scope scope=SCOPES.get().peek();
        if(scope==null){outside++;return;}
        Site site=scope.site;
        site.predicates++;if(passed)site.passes++;
        if(EXPANDED && site!=UNKNOWN && site.key.equals("unattributed") && site.firstPredicateStack.isEmpty()){
            site.firstPredicateStack=StackWalker.getInstance().walk(frames->frames
                    .filter(f->!f.getClassName().startsWith("dev.functioncompiler."))
                    .limit(24).map(f->f.getClassName()+"."+f.getMethodName())
                    .collect(java.util.stream.Collectors.joining(";")));
        }
    }
    private static String encoded(String s){return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));}
    private static void report(Site s){
        FunctionCompilerMod.LOGGER.info("IR050_SITE key={} calls={} returns={} outputs={} max={} predicates={} passes={} input64={} selector64={} adapter64={}",
          s.key,s.calls,s.returns,s.outputs,s.maxOutputs,s.predicates,s.passes,encoded(s.input),encoded(s.selector),encoded(s.adapter));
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
        if(EXPANDED){
            Map<String,Long> origins=new LinkedHashMap<>();
            for(Site s:UNRESOLVED.values()){
                UNKNOWN.calls+=s.calls;UNKNOWN.returns+=s.returns;UNKNOWN.outputs+=s.outputs;
                UNKNOWN.maxOutputs=Math.max(UNKNOWN.maxOutputs,s.maxOutputs);
                UNKNOWN.predicates+=s.predicates;UNKNOWN.passes+=s.passes;
                if(s.predicates>0)origins.merge(s.firstPredicateStack,s.predicates,Long::sum);
            }
            for(var e:origins.entrySet())FunctionCompilerMod.LOGGER.info("IR050_UNKNOWN_ORIGIN predicates={} firstStack64={}",e.getValue(),encoded(e.getKey()));
            FunctionCompilerMod.LOGGER.info("IR050_EXPANDED overflow={} unknownObjects={}",overflow,UNRESOLVED.size());
        }
        if(UNKNOWN.calls!=UNKNOWN.returns)invalid++;
        if(!FOCUS.isEmpty()){
            FunctionCompilerMod.LOGGER.info("IR051_TRACE count={} overflow={}",TRACE.size(),overflow);
            for(String line:TRACE)FunctionCompilerMod.LOGGER.info("{}",line);
        }
        report(UNKNOWN);
        FunctionCompilerMod.LOGGER.info("IR050_END invalid={}",invalid);
        source.sendSuccess(()->Component.literal("FC_EXEC ended ir050 overflow="+invalid),false);
        return invalid==0?1:0;
    }
}
