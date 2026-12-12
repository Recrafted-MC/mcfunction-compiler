    // Research-only observer. No native return values or collections are changed.
    public static final class Shadow {
        static final String ENTITY="net.minecraft.world.entity.Entity", TYPE="net.minecraft.world.entity.EntityType";
        static final Map<Object,S> states=new WeakHashMap<>();
        static final Map<String,Long> metrics=new TreeMap<>();
        static final Map<String,Map<String,Long>> rows=new TreeMap<>();
        static final List<String> errors=new ArrayList<>();
        static final Map<Class<?>,Field[]> fields=new HashMap<>();
        static final Map<Class<?>,java.lang.reflect.Method> methods=new HashMap<>();
        static java.lang.ref.WeakReference<Object> sample=new java.lang.ref.WeakReference<>(null);
        static boolean fixtureDone,inFixture,exposedLive;
        static long nextId;
        static final Set<Object> registry=Collections.newSetFromMap(new IdentityHashMap<>());
        static final List<String> changes=new ArrayList<>();
        static final class S {
            final long id=++nextId;
            IdentityHashMap<Object,Integer> counts;
            boolean exposed,dirty,busy;
            int size,multiplicity;
        }
        static void inc(String k){metrics.merge(k,1L,Long::sum);}
        static void partition(String k){inc((inFixture?"detached_":"live_")+k);}
        static boolean registered(Object t)throws Exception{
            if(t==null||!t.getClass().getName().equals(TYPE))return false;
            if(registry.isEmpty()){
                ClassLoader loader=t.getClass().getClassLoader();
                if(t.getClass()!=Class.forName(TYPE,false,loader))return false;
                Object reg=Class.forName("net.minecraft.core.registries.BuiltInRegistries",false,loader).getField("ENTITY_TYPE").get(null);
                for(Object candidate:(Iterable<?>)reg)if(candidate.getClass()==t.getClass())registry.add(candidate);
                if(registry.isEmpty())throw new AssertionError("empty registry");
                inc("registry_initialized");metrics.put("registry_exact_types",(long)registry.size());
            }
            return registry.contains(t);
        }
        static String key(Object t)throws Exception{return String.valueOf(t.getClass().getMethod("getKey",t.getClass()).invoke(null,t));}
        // Same decision function for live and detached queries. Independent oracle follows.
        static String decision(Object m,S s,Object t)throws Exception{
            if(s.counts==null||s.exposed||s.dirty||s.busy||!alias(m)||!registered(t))return "fallback";
            return s.counts.containsKey(t)?"present":"reject";
        }
        static void fallbackWitness(Object m,S s,Object t,String label)throws Exception{
            Collection<?> actual=(Collection<?>)m.getClass().getMethod("find",Class.class).invoke(m,bc(m));
            if(!decision(m,s,t).equals("fallback"))throw new AssertionError("missing fallback "+label);
            // The typed collection must still be readable and evaluated by independent oracle.
            count(actual);inc("fixture_fallback_"+label);
        }
        static void metric(String k,long v){metrics.merge(k,v,Long::sum);Query q=current();if(q!=null)rows.computeIfAbsent(phase+"\t"+enc(q.selector),x->new TreeMap<>()).merge(k,v,Long::sum);}
        static void fail(String where,Throwable e){inc("errors");if(errors.size()<32)errors.add(where+": "+e);}
        static Field[] f(Object m)throws Exception{
            Field[] a=fields.get(m.getClass());if(a==null){Class<?> c=m.getClass();a=new Field[]{c.getDeclaredField("allInstances"),c.getDeclaredField("byClass"),c.getDeclaredField("baseClass")};for(Field x:a)x.setAccessible(true);fields.put(c,a);}return a;
        }
        static List<?> base(Object m)throws Exception{return (List<?>)f(m)[0].get(m);}
        static Class<?> bc(Object m)throws Exception{return (Class<?>)f(m)[2].get(m);}
        static Object typed(Object m)throws Exception{return ((Map<?,?>)f(m)[1].get(m)).get(bc(m));}
        static boolean alias(Object m)throws Exception{return base(m)==typed(m);}
        static Object type(Object e)throws Exception{
            var m=methods.get(e.getClass());if(m==null){m=e.getClass().getMethod("getType");methods.put(e.getClass(),m);}
            if(!m.getDeclaringClass().getName().equals(ENTITY))throw new UnsupportedOperationException("getType override");
            Object t=m.invoke(e);if(!registered(t))throw new UnsupportedOperationException("unregistered/non-exact type");return t;
        }
        static IdentityHashMap<Object,Integer> count(Iterable<?> l)throws Exception{var c=new IdentityHashMap<Object,Integer>();for(Object e:l)c.merge(type(e),1,Integer::sum);return c;}
        static boolean equal(Map<Object,Integer>a,Map<Object,Integer>b){if(a.size()!=b.size())return false;for(var e:a.entrySet())if(!Objects.equals(e.getValue(),b.get(e.getKey())))return false;return true;}
        static boolean order(Iterable<?>a,Iterable<?>b){var x=a.iterator();var y=b.iterator();while(x.hasNext()&&y.hasNext())if(x.next()!=y.next())return false;return !x.hasNext()&&!y.hasNext();}
        static int mult(List<?>l,Object e){int n=0;for(Object x:l)if(x==e)n++;return n;}
        static S state(Object m){return states.computeIfAbsent(m,x->new S());}
        static void dirty(S s,String reason){s.dirty=true;inc("invalidated_"+reason);}
        static void build(Object m,S s)throws Exception{s.counts=count(base(m));inc("materialized");partition("materialized");if(!alias(m))dirty(s,"alias");}
        public static synchronized void expose(Object m,String method){
            try{S s=state(m);if(!s.exposed)inc("first_exposure");s.exposed=true;inc("exposure_"+method);partition("exposure_"+method);if(s.counts!=null)inc("materialized_exposure");}
            catch(Throwable e){fail("expose",e);}
        }
        public static synchronized void beginMutation(Object m,Object e){
            try{S s=states.get(m);if(s==null||s.counts==null)return;if(s.busy||!Thread.currentThread().getName().equals("Server thread")){dirty(s,"thread_or_reentry");return;}s.busy=true;s.size=base(m).size();s.multiplicity=mult(base(m),e);}
            catch(Throwable x){S s=states.get(m);if(s!=null)dirty(s,"begin_error");fail("beginMutation",x);}
        }
        public static synchronized void endMutation(boolean returned,Object m,Object e,String op){
            try{
                S s=states.get(m);if(s==null||s.counts==null)return;
                if(!s.busy){dirty(s,"unpaired_return");return;}s.busy=false;
                int d=base(m).size()-s.size,md=mult(base(m),e)-s.multiplicity;
                inc("tracked_mutations");partition("tracked_mutations");inc(op+"_returned_"+returned);
                if(d!=md||(d!=0&&d!=(op.equals("add")?1:-1))||(!returned&&d!=0)){
                    if(!s.exposed&&!s.dirty)inc("valid_mutation_mismatch");dirty(s,"delta");return;
                }
                if(d==0){inc("base_noop");partition("base_noop");if(returned)inc("true_base_noop");}
                else{inc(d>0?"base_add":"base_remove");partition(d>0?"base_add":"base_remove");Object t=type(e);int previous=s.counts.getOrDefault(t,0);int n=previous+d;
                    if(!inFixture&&phase.startsWith("closure_"))changes.add(phase+"\t"+s.id+"\t"+key(t)+"\t"+d+"\t"+previous+"\t"+n+"\t"+(!s.exposed&&!s.dirty&&!s.busy&&alias(m)));if(n<0){if(!s.exposed&&!s.dirty)inc("valid_mutation_mismatch");dirty(s,"underflow");}else if(n==0)s.counts.remove(t);else s.counts.put(t,n);}
                if(!equal(s.counts,count(base(m)))){inc(!s.exposed&&!s.dirty?"valid_mutation_mismatch":"invalid_mutation_mismatch");dirty(s,"counts");}
                if(!alias(m))dirty(s,"alias");
            }catch(UnsupportedOperationException x){S s=states.get(m);if(s!=null)dirty(s,"unsupported_type");}
            catch(Throwable x){S s=states.get(m);if(s!=null)dirty(s,"end_error");fail("endMutation",x);}
        }
        public static synchronized void observe(Collection<?> actual,Object m,Object test){
            if(current()==null)return;
            try{
                metric("typed_sections",1);
                if(!registered(test)||!bc(m).getName().equals(ENTITY)){metric("unsupported_test",1);return;}
                metric("exact_sections",1);S s=state(m);IdentityHashMap<Object,Integer> truth;
                try{truth=count(actual);if(s.counts==null)build(m,s);}catch(UnsupportedOperationException e){dirty(s,"unsupported_type");metric("unsupported_entity",1);return;}
                boolean absent=!truth.containsKey(test);if(absent){metric("oracle_absent",1);metric("oracle_absent_offered",actual.size());}
                // Explicit read-only exposure on source after all live addition/migration checks.
                if(phase.equals("closure_expose")&&!exposedLive&&current().selector.contains("tag=fc_t0a_src")&&key(test).equals("minecraft:marker")){
                    m.getClass().getMethod("getAllInstances").invoke(m);
                    exposedLive=true;inc("injected_live_exposure");
                }
                boolean aliased=alias(m);String chosen=decision(m,s,test);boolean valid=!chosen.equals("fallback");
                if(phase.startsWith("closure_")){
                    metric("probe_storage_id",s.id);metric("probe_maintained_count",s.counts.getOrDefault(test,0));metric("probe_oracle_count",truth.getOrDefault(test,0));metric("probe_decision_"+chosen,1);
                }
                boolean agrees=equal(s.counts,truth)&&order(base(m),actual);
                if(valid){
                    metric("valid_sections",1);boolean predicted=chosen.equals("reject");
                    if(predicted&&!absent)metric("false_rejection",1);
                    if(!agrees){inc("valid_query_mismatch");dirty(s,"query");}
                    else if(predicted){metric("safe_rejections",1);metric("safe_rejected_offered",actual.size());}
                }else{
                    metric("fallback_sections",1);if(s.exposed)metric("fallback_exposed",1);if(!aliased)metric("fallback_alias",1);if(!agrees)inc("invalid_query_mismatch");
                }
                if(!fixtureDone){for(Object e:actual){Object a=sample.get();if(a==null){sample=new java.lang.ref.WeakReference<>(e);continue;}if(type(a)!=type(e)){inFixture=true;try{detached(m,a,e);fixtureDone=true;sample.clear();}finally{inFixture=false;}break;}}}
            }catch(Throwable e){fail("observe",e);}
        }
        @SuppressWarnings({"unchecked","rawtypes"})
        static void detached(Object live,Object a,Object b)throws Exception{
            Class<?> c=live.getClass(),entity=bc(live);var ctor=c.getConstructor(Class.class);var add=c.getMethod("add",Object.class);var remove=c.getMethod("remove",Object.class);
            var raw=c.getMethod("getAllInstances");var rt=c.getMethod("lithium$getOrCreateAllOfTypeRaw",Class.class);
            var replace=c.getMethod("lithium$replaceCollectionAndGet",Class.class,ArrayList.class);
            var fn=c.getMethod("lithium$replaceCollectionAndGet",Class.class,java.util.function.Function.class);
            Object m=ctor.newInstance(entity);S s=state(m);build(m,s);
            add.invoke(m,a);add.invoke(m,a);remove.invoke(m,a);remove.invoke(m,a);
            if((Boolean)remove.invoke(m,a)||!s.counts.isEmpty()||s.dirty)throw new AssertionError("duplicate/failed remove");
            inc("fixture_duplicate_failed_remove");
            add.invoke(m,a);List l=(List)raw.invoke(m);if(!s.exposed)throw new AssertionError("raw exposure");
            l.set(0,b);if(equal(s.counts,count(base(m))))throw new AssertionError("same-size substitution");inc("fixture_raw_same_size");fallbackWitness(m,s,type(b),"same_size");
            Object n=ctor.newInstance(entity);S ns=state(n);build(n,ns);add.invoke(n,a);rt.invoke(n,entity);if(!ns.exposed)throw new AssertionError("raw typed");inc("fixture_raw_typed");fallbackWitness(n,ns,type(b),"raw_typed");
            Object r=ctor.newInstance(entity);S rs=state(r);build(r,rs);add.invoke(r,a);replace.invoke(r,entity,new ArrayList<>(List.of(b)));if(!rs.exposed||alias(r)||order(base(r),(Iterable<?>)typed(r)))throw new AssertionError("array replacement");inc("fixture_array_replace");fallbackWitness(r,rs,type(b),"array");
            Object z=ctor.newInstance(entity);S zs=state(z);build(z,zs);add.invoke(z,a);fn.invoke(z,entity,(java.util.function.Function<ArrayList,ArrayList>)old->new ArrayList<>(List.of(b)));if(!zs.exposed||alias(z))throw new AssertionError("function replacement");inc("fixture_function_replace");fallbackWitness(z,zs,type(b),"function");
            Object x=ctor.newInstance(entity);S xs=state(x);build(x,xs);add.invoke(x,a);
            try{fn.invoke(x,entity,(java.util.function.Function<ArrayList,ArrayList>)old->{old.set(0,b);throw new IllegalStateException("fixture");});throw new AssertionError("expected throw");}
            catch(java.lang.reflect.InvocationTargetException ex){if(!(ex.getCause() instanceof IllegalStateException)||!xs.exposed)throw new AssertionError("exception invalidation",ex);}
            inc("fixture_exception_replace");fallbackWitness(x,xs,type(b),"exception");
            Object p=ctor.newInstance(entity);raw.invoke(p);S ps=state(p);build(p,ps);fallbackWitness(p,ps,type(b),"pre_materialization");
            for(Object o:List.of(m,n,r,z,x,p))states.remove(o);
        }
        public static synchronized void dump(Path root)throws Exception{
            Files.writeString(root.resolve("shadow-mutations.tsv"),"phase\tstorage_id\ttype\tdelta\tbefore\tafter\tvalid\n"+String.join("\n",changes)+"\n");
            metrics.put("fixture_complete",fixtureDone?1L:0L);metrics.put("weak_states_at_end",(long)states.size());
            StringBuilder b=new StringBuilder("metric\tvalue\n");for(var e:metrics.entrySet())b.append(e.getKey()).append('\t').append(e.getValue()).append('\n');Files.writeString(root.resolve("shadow-health.tsv"),b.toString());
            StringBuilder r=new StringBuilder("phase\tselector_b64\tmetric\tvalue\n");for(var x:rows.entrySet())for(var e:x.getValue().entrySet())r.append(x.getKey()).append('\t').append(e.getKey()).append('\t').append(e.getValue()).append('\n');Files.writeString(root.resolve("shadow-rows.tsv"),r.toString());Files.writeString(root.resolve("shadow-errors.txt"),String.join("\n",errors));
        }
    }
