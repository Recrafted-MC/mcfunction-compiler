import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.function.Predicate;
import java.util.concurrent.ConcurrentHashMap;

/** Bootstrap-visible diagnostic helper; no Minecraft dependencies. */
public final class IR078SelectorCounters {
    private static final Map<Object,String> SHAPES=Collections.synchronizedMap(new WeakHashMap<>());
    private static final Map<Object,Integer> STARTS=Collections.synchronizedMap(new WeakHashMap<>());
    private static final Map<Class<?>,Field> READERS=new ConcurrentHashMap<>();
    private static final ThreadLocal<ArrayDeque<Query>> SCOPES=ThreadLocal.withInitial(ArrayDeque::new);
    private static final Map<Key,Totals> TOTALS=new HashMap<>();
    private static final boolean TRACE="true".equals(System.getenv("FC_IR078C0B2_TRACE"));
    private static final List<String> TRACES=new ArrayList<>();
    private static long traceDropped;
    private static String phase="capture";
    private static final Map<String,Map<String,Long>> LIFECYCLE=new TreeMap<>();
    private static volatile boolean enabled;
    private static volatile int active;
    private static long parserErrors,scopeErrors;
    private record Key(String selector,boolean spatial,String route){}
    private static final class Totals {
        long queries,predicates,matched,returned,collections,offered,visited,earlyStop,nativeCalls,maxOffered,maxPredicates,sections,sectionPopulation,storageWalks,classCollections,classOffered,nativeVisits,typeTests,typePassed,boxTests,boxPassed,consumerCalls,abortTests,aborts,cacheBuilds,cacheVisits,nativeEarlyStop;
        void add(Query q,int added){
            queries++;predicates+=q.predicates;matched+=q.matched;returned+=added;
            collections+=q.collections;offered+=q.offered;visited+=q.visited;nativeCalls+=q.nativeCalls;
            sections+=q.sections;sectionPopulation+=q.sectionPopulation;storageWalks+=q.storageWalks;
            classCollections+=q.classCollections;classOffered+=q.classOffered;nativeVisits+=q.nativeVisits;typeTests+=q.typeTests;typePassed+=q.typePassed;boxTests+=q.boxTests;boxPassed+=q.boxPassed;consumerCalls+=q.consumerCalls;abortTests+=q.abortTests;aborts+=q.aborts;cacheBuilds+=q.cacheBuilds;cacheVisits+=q.cacheVisits;
            if(q.visited<q.offered)earlyStop++;
            if(q.nativeVisits<q.classOffered&&q.aborts>0)nativeEarlyStop++;
            maxOffered=Math.max(maxOffered,q.offered);maxPredicates=Math.max(maxPredicates,q.predicates);
        }
    }
    private static final class Query implements Predicate<Object> {
        final Predicate<Object> delegate;final String selector;final boolean spatial;final int initial;
        long predicates,matched,collections,offered,visited,nativeCalls,indexRoutes,sections,sectionPopulation,storageWalks,classCollections,classOffered,nativeVisits,typeTests,typePassed,boxTests,boxPassed,consumerCalls,abortTests,aborts,cacheBuilds,cacheVisits;
        final String box; final List<String> detail=TRACE?new ArrayList<>():null;
        long spatialNative,spatialHandler;
        Query(Object selector,Object aabb,List<?> result,Predicate<Object> delegate){
            this.delegate=delegate;this.selector=SHAPES.getOrDefault(selector,"<unmapped>");
            spatial=aabb!=null;initial=result.size();box=TRACE?String.valueOf(aabb):"";
        }
        public boolean test(Object entity){predicates++;boolean ok=delegate.test(entity);if(ok)matched++;if(TRACE&&detail.size()<128)detail.add(entityInfo(entity)+" match="+ok);return ok;}
        String route(){return collections>0?"indexed-collection":indexRoutes>0?(nativeCalls>0?"indexed-native-fallback":"indexed-no-collection"):"unindexed";}
    }
    private static String entityInfo(Object entity){
        try{
            Class<?> type=entity.getClass();
            return type.getMethod("getUUID").invoke(entity)+" pos="+type.getMethod("getX").invoke(entity)+","+type.getMethod("getY").invoke(entity)+","+type.getMethod("getZ").invoke(entity);
        }catch(Exception e){return "reflection-error:"+e;}
    }
    private static String enc(String s){return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));}
    private static Object reader(Object parser)throws Exception{
        Field f=READERS.get(parser.getClass());
        if(f==null){
            for(Field candidate:parser.getClass().getDeclaredFields()){
                if(candidate.getType().getName().equals("com.mojang.brigadier.StringReader")){
                    candidate.setAccessible(true);READERS.put(parser.getClass(),candidate);f=candidate;break;
                }
            }
        }
        if(f==null)throw new IllegalStateException("reader field missing");
        return f.get(parser);
    }
    private static int cursor(Object r)throws Exception{return (Integer)r.getClass().getMethod("getCursor").invoke(r);}
    public static void parseBegin(Object parser){
        try{STARTS.put(parser,cursor(reader(parser)));}catch(Exception e){synchronized(TOTALS){parserErrors++;}}
    }
    public static void remember(Object selector,Object parser){
        try{
            Integer start=STARTS.remove(parser);Object r=reader(parser);
            if(start==null)throw new IllegalStateException("parse start missing");
            String source=(String)r.getClass().getMethod("getString").invoke(r);
            SHAPES.put(selector,source.substring(start,cursor(r)));
        }catch(Exception e){synchronized(TOTALS){parserErrors++;}}
    }
    @SuppressWarnings("unchecked")
    public static Predicate<?> begin(Object selector,Object aabb,List<?> result,Predicate<?> predicate){
        if(!enabled||!Thread.currentThread().getName().equals("Server thread"))return predicate;
        synchronized(TOTALS){
            if(!enabled)return predicate;
            Query q=new Query(selector,aabb,result,(Predicate<Object>)predicate);
            SCOPES.get().push(q);active++;return q;
        }
    }
    public static void end(List<?> result,Predicate<?> predicate){
        if(!(predicate instanceof Query q))return;
        synchronized(TOTALS){
            if(SCOPES.get().peek()!=q){scopeErrors++;return;}
            SCOPES.get().pop();active--;
            TOTALS.computeIfAbsent(new Key(q.selector,q.spatial,q.route()),k->new Totals()).add(q,result.size()-q.initial);
            if(TRACE){
                if(TRACES.size()<4096){
                    List<String> returned=new ArrayList<>();
                    for(int i=q.initial;i<result.size()&&returned.size()<128;i++)returned.add(entityInfo(result.get(i)));
                    TRACES.add(enc(q.selector)+"\t"+enc(q.box)+"\t"+q.route()+"\t"+q.spatialNative+"\t"+q.spatialHandler+"\t"+q.predicates+"\t"+q.matched+"\t"+(result.size()-q.initial)+"\t"+enc(String.join("\n",q.detail))+"\t"+enc(String.join("\n",returned)));
                }else traceDropped++;
            }
        }
    }
    private static Query current(){return Thread.currentThread().getName().equals("Server thread")?SCOPES.get().peek():null;}
    public static void spatialCall(boolean handler){if(TRACE){Query q=current();if(q!=null){if(handler)q.spatialHandler++;else q.spatialNative++;}}}
    public static void route(boolean index){Query q=current();if(q!=null){if(index)q.indexRoutes++;else q.nativeCalls++;}}
    public static void collection(Collection<?> c){Query q=current();if(q!=null){q.collections++;q.offered+=c.size();}}
    public static void visit(){Query q=current();if(q!=null)q.visited++;}
    // Section method-entry count and raw section size, not exact
    // pre-predicate visits or a cost-free pre-query density estimate.
    public static void section(int size){Query q=current();if(q!=null){q.sections++;q.sectionPopulation+=size;}}
    public static void storageWalk(){Query q=current();if(q!=null)q.storageWalks++;}
    public static void classCollection(Collection<?> c){Query q=current();if(q!=null){q.classCollections++;q.classOffered+=c.size();}}
    public static void nativeVisit(){Query q=current();if(q!=null)q.nativeVisits++;}
    public static void typeResult(Object value){Query q=current();if(q!=null){q.typeTests++;if(value!=null)q.typePassed++;}}
    public static void boxResult(boolean value){Query q=current();if(q!=null){q.boxTests++;if(value)q.boxPassed++;}}
    public static void nativeConsumer(){Query q=current();if(q!=null)q.consumerCalls++;}
    public static void abortResult(boolean value){Query q=current();if(q!=null){q.abortTests++;if(value)q.aborts++;}}
    public static void classCacheBuild(){Query q=current();if(q!=null)q.cacheBuilds++;}
    public static void classCacheVisit(){Query q=current();if(q!=null)q.cacheVisits++;}
    public static void lifecycle(String name){
        if(!enabled||!Thread.currentThread().getName().equals("Server thread"))return;
        synchronized(TOTALS){if(enabled)LIFECYCLE.computeIfAbsent(phase,k->new TreeMap<>()).merge(name,1L,Long::sum);}
    }
    public static void configure(String directory){
        Path root=Path.of(directory);
        Thread thread=new Thread(()->{
            try{
                Path marker=root.resolve("capture-on");
                while(!Files.exists(marker))Thread.sleep(50);
                synchronized(TOTALS){TOTALS.clear();enabled=true;}
                Files.writeString(root.resolve("capture-ready"),"ready\n");
                Path request=root.resolve("phase-request"),ack=root.resolve("phase-ack");
                while(Files.exists(marker)){
                    if(Files.exists(request)){
                        String value=Files.readString(request).trim();
                        if(!value.isEmpty()&&!value.equals(phase)){
                            synchronized(TOTALS){phase=value;}
                            Files.writeString(ack,value);
                        }
                    }
                    Thread.sleep(20);
                }
                synchronized(TOTALS){enabled=false;}
                for(int i=0;i<200&&active!=0;i++)Thread.sleep(25);
                synchronized(TOTALS){
                    StringBuilder b=new StringBuilder("selector_b64\tspatial\troute\tqueries\tpredicates\tmatched\treturned\tcollections\toffered\tvisited\tearly_stop_queries\tnative_lookup_calls\tmax_offered\tmax_predicates\tnative_sections\tsection_population_sum\tstorage_walks\tclass_collections\tclass_offered\tnative_visits\ttype_tests\ttype_passed\taabb_tests\taabb_passed\tconsumer_calls\tabort_tests\taborts\tclass_cache_builds\tclass_cache_visits\tnative_early_stop_queries\n");
                    for(var entry:TOTALS.entrySet()){
                        Key k=entry.getKey();Totals t=entry.getValue();
                        b.append(Base64.getEncoder().encodeToString(k.selector.getBytes(StandardCharsets.UTF_8))).append('\t')
                         .append(k.spatial).append('\t').append(k.route).append('\t').append(t.queries).append('\t')
                         .append(t.predicates).append('\t').append(t.matched).append('\t').append(t.returned).append('\t')
                         .append(t.collections).append('\t').append(t.offered).append('\t').append(t.visited).append('\t')
                         .append(t.earlyStop).append('\t').append(t.nativeCalls).append('\t').append(t.maxOffered).append('\t').append(t.maxPredicates).append('\t').append(t.sections).append('\t').append(t.sectionPopulation).append('\t').append(t.storageWalks).append('\t').append(t.classCollections).append('\t').append(t.classOffered).append('\t').append(t.nativeVisits).append('\t').append(t.typeTests).append('\t').append(t.typePassed).append('\t').append(t.boxTests).append('\t').append(t.boxPassed).append('\t').append(t.consumerCalls).append('\t').append(t.abortTests).append('\t').append(t.aborts).append('\t').append(t.cacheBuilds).append('\t').append(t.cacheVisits).append('\t').append(t.nativeEarlyStop).append('\n');
                    }
                    Files.writeString(root.resolve("queries.tsv"),b.toString());
                    StringBuilder life=new StringBuilder("phase\tmethod\tentries\n");
                    for(var p:LIFECYCLE.entrySet())for(var e:p.getValue().entrySet())
                        life.append(p.getKey()).append('\t').append(e.getKey()).append('\t').append(e.getValue()).append('\n');
                    Files.writeString(root.resolve("architecture-events.tsv"),life.toString());
                    if(TRACE){
                        Files.writeString(root.resolve("query-trace.tsv"),"selector_b64\tbox_b64\troute\tnative_spatial\thandler_spatial\tpredicates\tmatched\treturned\tcandidates_b64\treturned_b64\n"+String.join("\n",TRACES)+"\n");
                        Files.writeString(root.resolve("trace-dropped.txt"),Long.toString(traceDropped));
                    }
                    Files.writeString(root.resolve("counter-health.tsv"),"active\t"+active+"\nparser_errors\t"+parserErrors+"\nscope_errors\t"+scopeErrors+"\n");
                }
                Files.writeString(root.resolve("capture-done"),"done\n");
            }catch(Throwable e){try{Files.writeString(root.resolve("counter-error"),e.toString());}catch(Exception ignored){}}
        },"IR078 selector diagnostic control");
        thread.setDaemon(true);thread.start();
    }
}
