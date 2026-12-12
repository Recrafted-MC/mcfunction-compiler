    public static final class Active {
        static final String MULTI="net.minecraft.util.ClassInstanceMultiMap";
        static final String ENTITY="net.minecraft.world.entity.Entity";
        static final String TYPE="net.minecraft.world.entity.EntityType";
        static final Map<Object,S> states=new WeakHashMap<>();
        static final Map<Class<?>,Field[]> fields=new HashMap<>();
        static final Map<Class<?>,java.lang.reflect.Method> methods=new HashMap<>();
        static final Set<Object> registry=Collections.newSetFromMap(new IdentityHashMap<>());
        static final Map<String,Long> metrics=new TreeMap<>();
        static final Map<String,Map<String,Long>> rows=new TreeMap<>();
        static final List<String> decisions=new ArrayList<>();
        static final List<String> errors=new ArrayList<>();
        static final Map<Object,java.lang.ref.WeakReference<Object>> samples=new IdentityHashMap<>();
        static long nextId;
        static boolean registryReady,identityScanDone,playerAttempted,playerCreated,detachedDone;
        static ClassLoader runtimeLoader;
        static java.lang.ref.WeakReference<Object> noQueryMap,bypassMap,bypassEntity;
        static java.lang.ref.WeakReference<Object> markerSample;
        static final List<String> mutations=new ArrayList<>();
        static final List<Object> sampleKeepAlive=new ArrayList<>();
        static Object fakePlayer,fakePlayerLevel,fakePlayerList;
        static java.util.List<?> fakePlayers;
        static java.util.List<?> fakeLevelPlayers;
        static final class S {
            final long id=++nextId;
            IdentityHashMap<Object,Integer> counts;
            java.lang.ref.WeakReference<Object> baseRef,typedRef,sectionRef,targetEntity;
            String visibilityOriginal;
            Thread owner;
            boolean exposed,dirty,busy;
            Object pendingEntity,pendingType;
            String pendingOp;
            int baseSize,typedSize,baseMultiplicity,typedMultiplicity;
        }
        static void metric(String key){
            metrics.merge(key,1L,Long::sum);
            Query q=current();
            if(q!=null)rows.computeIfAbsent(phase+"\t"+enc(q.selector),x->new TreeMap<>()).merge(key,1L,Long::sum);
        }
        static boolean campaignPhase(){return phase.startsWith("native_")||phase.startsWith("active_")||(phase.startsWith("move_")&&!phase.equals("move_across"))||phase.startsWith("unload_")||phase.equals("no_query_spawn");}
        static void metric(String key,long value){
            metrics.merge(key,value,Long::sum);
            Query q=current();
            if(q!=null)rows.computeIfAbsent(phase+"\t"+enc(q.selector),x->new TreeMap<>()).merge(key,value,Long::sum);
        }
        static void fail(String where,Throwable e){
            metric("errors");
            if(errors.size()<64)errors.add(where+": "+e);
        }
        static S state(Object map){return states.computeIfAbsent(map,x->new S());}
        static void dirty(S s,String reason){
            if(!s.dirty)metric("invalidated_"+reason);
            s.dirty=true;
        }
        static Field[] f(Object map)throws Exception{
            Field[] a=fields.get(map.getClass());
            if(a==null){
                Class<?> c=map.getClass();
                a=new Field[]{c.getDeclaredField("allInstances"),c.getDeclaredField("byClass"),c.getDeclaredField("baseClass")};
                for(Field x:a)x.setAccessible(true);
                fields.put(c,a);
            }
            return a;
        }
        static java.util.List<?> base(Object map)throws Exception{return (java.util.List<?>)f(map)[0].get(map);}
        static Map<?,?> byClass(Object map)throws Exception{return (Map<?,?>)f(map)[1].get(map);}
        static Class<?> baseClass(Object map)throws Exception{return (Class<?>)f(map)[2].get(map);}
        static Class<?> entityClass(ClassLoader loader)throws Exception{return Class.forName(ENTITY,false,loader);}
        static Class<?> typeClass(ClassLoader loader)throws Exception{return Class.forName(TYPE,false,loader);}
        static void initRegistry(ClassLoader loader)throws Exception{
            if(registryReady)return;
            Class<?> t=typeClass(loader);
            Object r=Class.forName("net.minecraft.core.registries.BuiltInRegistries",false,loader).getField("ENTITY_TYPE").get(null);
            for(Object x:(Iterable<?>)r)if(x.getClass()==t)registry.add(x);
            if(registry.isEmpty())throw new IllegalStateException("empty exact EntityType registry");
            registryReady=true;
            metrics.put("registry_exact_types",(long)registry.size());
            metric("registry_initialized");
        }
        static boolean registered(Object t)throws Exception{
            if(t==null)return false;
            Class<?> tc=typeClass(t.getClass().getClassLoader());
            if(t.getClass()!=tc)return false;
            initRegistry(t.getClass().getClassLoader());
            return registry.contains(t);
        }
        static boolean exactTest(Object test)throws Exception{
            if(test==null)return false;
            ClassLoader loader=test.getClass().getClassLoader();
            if(test.getClass()!=typeClass(loader)||!registered(test))return false;
            Object base=test.getClass().getMethod("getBaseClass").invoke(test);
            return base==entityClass(loader);
        }
        static Object entityTags(Object e)throws Exception{
            try{return e.getClass().getMethod("entityTags").invoke(e);}
            catch(NoSuchMethodException legacy){return e.getClass().getMethod("getTags").invoke(e);}
        }
        static Object type(Object entity)throws Exception{
            ClassLoader loader=entity.getClass().getClassLoader();
            Class<?> ec=entityClass(loader);
            if(!ec.isInstance(entity))throw new UnsupportedOperationException("non-Entity in typed collection");
            java.lang.reflect.Method m=methods.get(entity.getClass());
            if(m==null){m=entity.getClass().getMethod("getType");methods.put(entity.getClass(),m);}
            if(m.getDeclaringClass()!=ec)throw new UnsupportedOperationException("getType override: "+entity.getClass().getName());
            Object t=m.invoke(entity);
            if(!registered(t))throw new UnsupportedOperationException("unregistered/non-exact entity type");
            return t;
        }
        static IdentityHashMap<Object,Integer> count(Iterable<?> entities)throws Exception{
            IdentityHashMap<Object,Integer> out=new IdentityHashMap<>();
            for(Object e:entities)out.merge(type(e),1,Integer::sum);
            return out;
        }
        static boolean equal(Map<Object,Integer>a,Map<Object,Integer>b){
            if(a.size()!=b.size())return false;
            for(var e:a.entrySet())if(!Objects.equals(e.getValue(),b.get(e.getKey())))return false;
            return true;
        }
        static boolean sameOrder(Iterable<?> a,Iterable<?> b){
            var x=a.iterator();var y=b.iterator();
            while(x.hasNext()&&y.hasNext())if(x.next()!=y.next())return false;
            return !x.hasNext()&&!y.hasNext();
        }
        static java.util.List<Object> entityFilter(Iterable<?> all,Class<?> entityClass){
            java.util.ArrayList<Object> out=new java.util.ArrayList<>();
            for(Object e:all)if(entityClass.isInstance(e))out.add(e);
            return out;
        }
        @SuppressWarnings("unchecked")
        static java.util.List<?> typedRaw(Object map,Class<?> entityClass)throws Exception{
            Object x=byClass(map).get(entityClass);
            return x instanceof java.util.List<?> l?l:null;
        }
        static boolean validCollections(Object map,Collection<?> actual,S s)throws Exception{
            java.util.List<?> b=base(map);
            Map<?,?> bc=byClass(map);
            Class<?> baseClass=baseClass(map);
            if(bc.get(baseClass)!=b)return false;
            Class<?> ec=entityClass(map.getClass().getClassLoader());
            java.util.List<?> typed=typedRaw(map,ec);
            if(typed==null||!sameOrder(typed,actual)||!sameOrder(entityFilter(b,ec),actual))return false;
            if(s!=null){
                if(s.baseRef!=null&&s.baseRef.get()!=b)return false;
                if(s.typedRef!=null&&s.typedRef.get()!=typed)return false;
            }
            return true;
        }
        static int multiplicity(Iterable<?> list,Object target){
            int n=0;for(Object x:list)if(x==target)n++;return n;
        }
        public static synchronized void expose(Object map,String method){
            if(!campaignPhase())return;
            try{
                S s=state(map);s.exposed=true;dirty(s,"raw_exposure");
                metric("exposure_"+method);
            }catch(Throwable e){fail("expose",e);}
        }
        public static synchronized void beginMutation(Object map,Object entity,String op){
            if(!campaignPhase())return;
            try{
                S s=states.get(map);
                if(s==null){
                    metric("mutation_without_summary");
                    try{Object tags=entityTags(entity);if(tags instanceof Set<?> set&&set.contains("fc_c3b2_noquery")){noQueryMap=new java.lang.ref.WeakReference<>(map);metric("no_query_untracked_add");}}catch(Throwable ignored){}
                    return;
                }
                if(s.counts==null||s.exposed||s.dirty)return;
                if(s.busy||Thread.currentThread()!=s.owner){dirty(s,"thread_or_reentry");return;}
                java.util.List<?> b=base(map);
                Class<?> ec=entityClass(map.getClass().getClassLoader());
                java.util.List<?> typed=typedRaw(map,ec);
                if(typed==null||s.baseRef.get()!=b||s.typedRef.get()!=typed||byClass(map).get(baseClass(map))!=b){dirty(s,"mutation_alias");return;}
                Object t=ec.isInstance(entity)?type(entity):null;
                s.busy=true;s.pendingEntity=entity;s.pendingType=t;s.pendingOp=op;
                s.baseSize=b.size();s.typedSize=typed.size();
                s.baseMultiplicity=multiplicity(b,entity);s.typedMultiplicity=multiplicity(typed,entity);
            }catch(Throwable e){S s=states.get(map);if(s!=null)dirty(s,"mutation_begin_error");fail("beginMutation",e);}
        }
        public static synchronized void endMutation(boolean returned,Object map,Object entity,String op){
            if(!campaignPhase())return;
            try{
                S s=states.get(map);
                if(s==null||s.counts==null||s.exposed||s.dirty)return;
                if(!s.busy||s.pendingEntity!=entity||!Objects.equals(s.pendingOp,op)){dirty(s,"unpaired_mutation");return;}
                s.busy=false;
                java.util.List<?> b=base(map);
                Class<?> ec=entityClass(map.getClass().getClassLoader());
                java.util.List<?> typed=typedRaw(map,ec);
                if(typed==null||s.baseRef.get()!=b||s.typedRef.get()!=typed){dirty(s,"mutation_alias");return;}
                int bd=b.size()-s.baseSize,td=typed.size()-s.typedSize;
                int bm=multiplicity(b,entity)-s.baseMultiplicity;
                int tm=multiplicity(typed,entity)-s.typedMultiplicity;
                boolean isEntity=ec.isInstance(entity);
                int expected=(op.equals("add")?1:-1);
                if(bd!=bm||(bd!=0&&bd!=expected)||(!returned&&bd!=0)||(returned!=(bd!=0))||
                   (isEntity?td!=tm||td!=bd:td!=0)){
                    dirty(s,"mutation_delta");return;
                }
                metric("tracked_mutations");
                metric(op+"_returned_"+returned);
                if(isEntity&&td!=0){
                    Object t=s.pendingType;
                    if(t==null){dirty(s,"mutation_type");return;}
                    int n=s.counts.getOrDefault(t,0)+td;
                    if(n<0){dirty(s,"mutation_underflow");return;}
                    if(n==0)s.counts.remove(t);else s.counts.put(t,n);
                    metric(td>0?"tracked_add":"tracked_remove");
                }else metric("tracked_noop_or_nonentity");
                if(!equal(s.counts,count(typed))||!sameOrder(entityFilter(b,ec),typed)||byClass(map).get(baseClass(map))!=b)
                    dirty(s,"mutation_reconcile");
                mutations.add(phase+"\t"+s.id+"\t"+String.valueOf(s.pendingType)+"\t"+bd+"\t"+td+"\t"+returned+"\t"+(!s.dirty));
                s.pendingEntity=null;s.pendingType=null;s.pendingOp=null;
            }catch(Throwable e){S s=states.get(map);if(s!=null)dirty(s,"mutation_end_error");fail("endMutation",e);}
        }
        public static synchronized void abortMutation(Object map,Object entity,String op){
            if(!campaignPhase())return;
            S s=states.get(map);
            if(s!=null&&s.busy){s.busy=false;s.pendingEntity=null;s.pendingType=null;s.pendingOp=null;dirty(s,"mutation_exception");}
        }
        public static synchronized void observe(Collection<?> actual,Object section,Object map,Object test){
            if(!campaignPhase()||current()==null)return;
            try{
                runtimeLoader=map.getClass().getClassLoader();
                if(!exactTest(test)){metric("observe_non_exact");return;}
                S s=state(map);
                if(s.exposed||s.dirty||s.busy){metric("observe_invalid");return;}
                if(!validCollections(map,actual,s)){dirty(s,"collection_or_alias");metric("observe_invalid");return;}
                IdentityHashMap<Object,Integer> truth=count(actual);
                if(s.counts==null){
                    s.counts=truth;s.owner=Thread.currentThread();
                    s.baseRef=new java.lang.ref.WeakReference<>(base(map));
                    s.typedRef=new java.lang.ref.WeakReference<>(typedRaw(map,entityClass(map.getClass().getClassLoader())));
                    s.sectionRef=new java.lang.ref.WeakReference<>(section);
                    metric("materialized");
                }else if(!equal(s.counts,truth))dirty(s,"observe_count_mismatch");
                else{
                    if(s.owner!=Thread.currentThread())dirty(s,"observe_thread");
                    if(s.sectionRef==null||s.sectionRef.get()==null)s.sectionRef=new java.lang.ref.WeakReference<>(section);
                    metric("native_observe_valid");
                }
                if(s.counts!=null&&!s.dirty){
                    for(Object e:actual){Object t=type(e);samples.putIfAbsent(t,new java.lang.ref.WeakReference<>(e));
                        try{
                            Object tags=entityTags(e);
                            if(tags instanceof Set<?> set&&set.contains("fc_c3b2_target")){
                                s.targetEntity=new java.lang.ref.WeakReference<>(e);
                                markerSample=new java.lang.ref.WeakReference<>(e);
                            }
                        }catch(Throwable ignored){}
                    }
                }
            }catch(UnsupportedOperationException e){
                S s=states.get(map);if(s!=null)dirty(s,"unsupported_entity_type");
                metric("fallback_unsupported_entity_type");
            }catch(Throwable e){S s=states.get(map);if(s!=null)dirty(s,"observe_error");fail("observe",e);}
        }
        static int oracleCount(Object test,Iterable<?> actual)throws Exception{
            int n=0;
            java.lang.reflect.Method tryCast=null;
            for(java.lang.reflect.Method m:test.getClass().getMethods())
                if(m.getName().equals("tryCast")&&m.getParameterCount()==1&&m.getParameterTypes()[0]==Object.class){tryCast=m;break;}
            if(tryCast==null)throw new NoSuchMethodException("EntityType.tryCast(Object)");
            for(Object e:actual)if(tryCast.invoke(test,e)!=null)n++;
            return n;
        }
        static void recordDecision(S s,Object test,int maintained,int oracle,String result,String reason,int size){
            Query q=current();
            String selector=q==null?"":q.selector;
            decisions.add(phase+"\t"+(q==null?"":enc(selector))+"\t"+(s==null?0:s.id)+"\t"+String.valueOf(test)+"\t"+maintained+"\t"+oracle+"\t"+result+"\t"+reason+"\t"+size);
        }
        static boolean triggerExposure(Object map,String which){
            try{
                if(which.equals("all"))map.getClass().getMethod("getAllInstances").invoke(map);
                else{
                    Class<?> ec=entityClass(map.getClass().getClassLoader());
                    map.getClass().getMethod("lithium$getOrCreateAllOfTypeRaw",Class.class).invoke(map,ec);
                }
                metric("injected_live_exposure_"+which);return true;
            }catch(Throwable e){fail("triggerExposure_"+which,e);return false;}
        }
        public static synchronized boolean tryReject(Object section,Object map,Object test){
            if(!enabled||!phase.startsWith("active_"))return false;
            Query q=current();
            if(q==null)return false;
            metric("active_section_calls");
            try{
                if(phase.equals("active_expose_all")&&!metrics.containsKey("injected_live_exposure_all_done")){
                    metrics.put("injected_live_exposure_all_done",1L);triggerExposure(map,"all");
                }else if(phase.equals("active_expose_typed")&&!metrics.containsKey("injected_live_exposure_typed_done")){
                    metrics.put("injected_live_exposure_typed_done",1L);triggerExposure(map,"typed");
                }
                if(!exactTest(test)){metric("fallback_non_exact_test");recordDecision(states.get(map),test,-1,-1,"native","non_exact_test",-1);return false;}
                S s=states.get(map);
                if(s==null||s.counts==null){metric("fallback_uninitialized");recordDecision(s,test,-1,-1,"native","uninitialized",-1);return false;}
                if(s.exposed||s.dirty||s.busy){metric(s.exposed?"fallback_exposed":s.busy?"fallback_busy":"fallback_dirty");recordDecision(s,test,s.counts.getOrDefault(test,0),-1,"native",s.exposed?"exposed":s.busy?"busy":"dirty",-1);return false;}
                if(s.owner!=Thread.currentThread()){dirty(s,"query_thread");metric("fallback_thread");recordDecision(s,test,-1,-1,"native","thread",-1);return false;}
                java.util.List<?> b=base(map);
                Class<?> ec=entityClass(map.getClass().getClassLoader());
                java.util.List<?> typed=typedRaw(map,ec);
                if(phase.equals("active_bypass_typed")&&!metrics.containsKey("bypass_injected")&&typed!=null){
                    java.lang.ref.WeakReference<Object> ref=samples.get(test);
                    Object sample=ref==null?null:ref.get();
                    if(sample==null&&markerSample!=null)sample=markerSample.get();
                    if(sample!=null&&s.counts.getOrDefault(test,0)==0){
                        ((java.util.List)typed).add(sample);
                        bypassMap=new java.lang.ref.WeakReference<>(map);
                        bypassEntity=new java.lang.ref.WeakReference<>(sample);
                        metric("bypass_injected");
                    }
                }
                if(typed==null||s.baseRef.get()!=b||s.typedRef.get()!=typed||s.sectionRef!=null&&s.sectionRef.get()!=section||
                   byClass(map).get(baseClass(map))!=b){
                    dirty(s,"query_alias");metric("fallback_alias");recordDecision(s,test,-1,-1,"native","alias",-1);return false;
                }
                // Independent test-only oracle: verify maintained counts against the actual
                // native find(Entity.class) collection before permitting the early return.
                if(!sameOrder(entityFilter(b,ec),typed)){dirty(s,"query_order");metric("fallback_order");recordDecision(s,test,-1,-1,"native","order",typed.size());return false;}
                IdentityHashMap<Object,Integer> truth=count(typed);
                int maintained=s.counts.getOrDefault(test,0);
                if(!equal(s.counts,truth)){dirty(s,"query_count_mismatch");metric("fallback_count_mismatch");recordDecision(s,test,maintained,truth.getOrDefault(test,0),"native","count_mismatch",typed.size());return false;}
                int oracle=oracleCount(test,typed);
                if(maintained!=oracle){dirty(s,"query_oracle_mismatch");metric("fallback_oracle_mismatch");recordDecision(s,test,maintained,oracle,"native","oracle_mismatch",typed.size());return false;}
                metric("oracle_validated");
                if(oracle!=0){metric("native_present");recordDecision(s,test,maintained,oracle,"native","present",typed.size());return false;}
                metric("active_rejections");metric("oracle_absent");
                recordDecision(s,test,maintained,oracle,"CONTINUE","exact_absent",typed.size());
                return true;
            }catch(Throwable e){
                S s=states.get(map);if(s!=null)dirty(s,"decision_error");
                fail("tryReject",e);recordDecision(s,test,-1,-1,"native","exception",-1);return false;
            }
        }
        public static void nativeFind(){if(campaignPhase())metric("native_find_calls");}
        public static void nativeTryCast(){if(campaignPhase())metric("native_try_cast_calls");}
        public static void nativeAabb(){if(campaignPhase())metric("native_aabb_calls");}
        public static void nativeAccept(){if(campaignPhase())metric("native_consumer_calls");}
        public static void nativeAbortCheck(){if(campaignPhase())metric("native_abort_checks");}
        public static void nativeNext(){if(campaignPhase())metric("native_iterator_next");}
        public static void beforeQuery(Object level){
            if(!campaignPhase())return;
            runtimeLoader=level.getClass().getClassLoader();
            if(phase.equals("native_player_setup")&&!playerAttempted){
                playerAttempted=true;
                try{createFakePlayer(level);}catch(Throwable e){fail("createFakePlayer",e);}
            }
            if(phase.equals("active_player_cleanup"))removeFakePlayer();
            if(phase.equals("native_noquery_probe")){
                Object map=noQueryMap==null?null:noQueryMap.get();
                if(map!=null&&states.get(map)==null)metric("no_query_control_pass");else metric("no_query_control_fail");
            }
            if(phase.equals("native_identity_scan"))identityRegistryScan(level);
            if(phase.equals("native_detached_fixtures")&&!detachedDone){detachedDone=true;detachedFixtures(level);}
            if(phase.endsWith("visibility_hide"))setVisibility("HIDDEN");
            if(phase.endsWith("visibility_show"))visibilityControl();
        }
        static void createFakePlayer(Object level)throws Exception{
            ClassLoader loader=level.getClass().getClassLoader();
            Object server=level.getClass().getMethod("getServer").invoke(level);
            Class<?> sp=Class.forName("net.minecraft.server.level.ServerPlayer",false,loader);
            Class<?> gp=Class.forName("com.mojang.authlib.GameProfile",false,loader);
            Object profile=gp.getConstructor(java.util.UUID.class,String.class).newInstance(java.util.UUID.fromString("dcb2b3a1-078c-4b2a-9000-000000000001"),"fc-c3b2-probe");
            Class<?> ci=Class.forName("net.minecraft.server.level.ClientInformation",false,loader);
            Object info=null;
            for(java.lang.reflect.Method m:ci.getDeclaredMethods())if(java.lang.reflect.Modifier.isStatic(m.getModifiers())&&m.getParameterCount()==0&&ci.isAssignableFrom(m.getReturnType())){
                try{m.setAccessible(true);info=m.invoke(null);break;}catch(Throwable ignored){}
            }
            if(info==null)for(java.lang.reflect.Field f:ci.getDeclaredFields())if(java.lang.reflect.Modifier.isStatic(f.getModifiers())&&ci.isAssignableFrom(f.getType())){
                try{f.setAccessible(true);info=f.get(null);break;}catch(Throwable ignored){}
            }
            if(info==null)throw new IllegalStateException("ClientInformation default unavailable");
            Object p=null;
            for(java.lang.reflect.Constructor<?> c:sp.getDeclaredConstructors()){
                Class<?>[] a=c.getParameterTypes();
                if(a.length==4&&a[0].isInstance(server)&&a[1].isInstance(level)&&a[2].isInstance(profile)&&a[3].isInstance(info)){
                    c.setAccessible(true);p=c.newInstance(server,level,profile,info);break;
                }
            }
            if(p==null)throw new IllegalStateException("ServerPlayer constructor not found");
            p.getClass().getMethod("setPos",double.class,double.class,double.class).invoke(p,200.5,72.5,200.5);
            // Supply a real listener/Connection pair so Minecraft's PlayerList tick
            // never dereferences a null player.connection. The fixture remains out of
            // world tracking; player-only selectors enumerate PlayerList.
            Class<?> flowClass=Class.forName("net.minecraft.network.protocol.PacketFlow",false,loader);
            Object serverbound=Enum.valueOf((Class)flowClass,"SERVERBOUND");
            Class<?> connectionClass=Class.forName("net.minecraft.network.Connection",false,loader);
            Object connection=connectionClass.getConstructor(flowClass).newInstance(serverbound);
            Class<?> cookieClass=Class.forName("net.minecraft.server.network.CommonListenerCookie",false,loader);
            Object cookie=cookieClass.getMethod("createInitial",gp,boolean.class).invoke(null,profile,false);
            Class<?> serverClass=Class.forName("net.minecraft.server.MinecraftServer",false,loader);
            Class<?> listenerClass=Class.forName("net.minecraft.server.network.ServerGamePacketListenerImpl",false,loader);
            Object listener=listenerClass.getConstructor(serverClass,connectionClass,sp,cookieClass).newInstance(server,connection,p,cookie);
            try{connectionClass.getMethod("setListener",Class.forName("net.minecraft.network.PacketListener",false,loader)).invoke(connection,listener);}catch(NoSuchMethodException ignored){}
            java.lang.reflect.Field connectionField=p.getClass().getField("connection");
            connectionField.set(p,listener);
            Object pl=server.getClass().getMethod("getPlayerList").invoke(server);
            java.util.List<Object> mutable=null;
            Object list=pl.getClass().getMethod("getPlayers").invoke(pl);
            if(list instanceof java.util.List<?> returned){
                @SuppressWarnings("unchecked") java.util.List<Object> candidate=(java.util.List<Object>)returned;
                try{if(!candidate.contains(p))candidate.add(p);mutable=candidate;}catch(UnsupportedOperationException ignored){}
            }
            if(mutable==null){
                for(java.lang.reflect.Field field:pl.getClass().getDeclaredFields()){
                    if(!java.util.List.class.isAssignableFrom(field.getType()))continue;
                    if(!field.getGenericType().getTypeName().contains("ServerPlayer"))continue;
                    try{
                        field.setAccessible(true);
                        Object value=field.get(pl);
                        if(value instanceof java.util.List<?> raw){
                            @SuppressWarnings("unchecked") java.util.List<Object> candidate=(java.util.List<Object>)raw;
                            if(!candidate.contains(p))candidate.add(p);
                            mutable=candidate;break;
                        }
                    }catch(Throwable ignored){}
                }
            }
            if(mutable==null)throw new IllegalStateException("mutable PlayerList ServerPlayer collection unavailable");
            fakePlayer=p;fakePlayerLevel=level;fakePlayerList=pl;fakePlayers=mutable;playerCreated=true;
            Object levelList=level.getClass().getMethod("players").invoke(level);
            if(!(levelList instanceof java.util.List<?> rawLevelPlayers))throw new IllegalStateException("ServerLevel.players() is not mutable List");
            @SuppressWarnings("unchecked") java.util.List<Object> mutableLevelPlayers=(java.util.List<Object>)rawLevelPlayers;
            if(!mutableLevelPlayers.contains(p))mutableLevelPlayers.add(p);
            fakeLevelPlayers=mutableLevelPlayers;
            metric("fake_player_created");
        }
        static void removeFakePlayer(){
            if(!playerCreated)return;
            try{
                if(fakePlayers!=null)fakePlayers.remove(fakePlayer);
                if(fakeLevelPlayers!=null)fakeLevelPlayers.remove(fakePlayer);
                metric("fake_player_removed");
            }catch(Throwable e){fail("removeFakePlayer",e);}
            finally{fakePlayer=null;fakePlayerLevel=null;fakePlayerList=null;fakePlayers=null;fakeLevelPlayers=null;playerCreated=false;}
        }
        static void identityRegistryScan(Object level){
            if(identityScanDone)return;identityScanDone=true;
            try{
                ClassLoader loader=level.getClass().getClassLoader();initRegistry(loader);
                if(registry.size()<2)throw new IllegalStateException("fewer than two registry EntityTypes");
                Object[] pair=registry.toArray();
                IdentityHashMap<Object,Integer> probe=new IdentityHashMap<>();probe.put(pair[0],1);probe.put(pair[1],1);
                if(probe.size()!=2)throw new AssertionError("EntityType identity keys collapsed");
                metric("identity_key_pair_pass");
                Object reason=null;Class<?> er=Class.forName("net.minecraft.world.entity.EntitySpawnReason",false,loader);
                for(Object x:er.getEnumConstants())if(String.valueOf(x).equals("COMMAND"))reason=x;
                if(reason==null)reason=er.getEnumConstants()[0];
                Class<?> levelClass=Class.forName("net.minecraft.world.level.Level",false,loader);
                java.lang.reflect.Method create=typeClass(loader).getMethod("create",levelClass,er);
                Map<Class<?>,Object> first=new IdentityHashMap<>();
                int made=0;
                for(Object t:registry){
                    try{
                        Object e=create.invoke(t,level,reason);
                        if(e==null)continue;
                        made++;
                        Object actual=type(e);
                        if(actual!=t)throw new AssertionError("factory instance type identity mismatch");
                        samples.putIfAbsent(actual,new java.lang.ref.WeakReference<>(e));
                        sampleKeepAlive.add(e);
                        Object old=first.putIfAbsent(e.getClass(),t);
                        if(old!=null&&old!=t){metric("same_java_class_distinct_types");decisions.add("registry-same-class\t"+e.getClass().getName()+"\t"+String.valueOf(old)+"\t"+String.valueOf(t));break;}
                    }catch(Throwable ignored){}
                }
                metrics.put("registry_factory_instances_created",(long)made);
                if(!metrics.containsKey("same_java_class_distinct_types"))metric("same_java_class_pair_unavailable");
                Class<?> iface=Class.forName("net.minecraft.world.level.entity.EntityTypeTest",false,loader);
                Class<?> ec=entityClass(loader);
                Object proxy=java.lang.reflect.Proxy.newProxyInstance(loader,new Class[]{iface},(p,m,a)->{
                    if(m.getName().equals("getBaseClass"))return ec;
                    if(m.getName().equals("tryCast"))return a==null||a.length==0?null:a[0];
                    if(m.getName().equals("toString"))return "C3B2 custom EntityTypeTest";
                    return null;
                });
                if(exactTest(proxy))throw new AssertionError("custom EntityTypeTest passed exact gate");
                metric("custom_test_guard_pass");
            }catch(Throwable e){fail("identityRegistryScan",e);}
        }
        static void setVisibility(String name){
            try{
                for(S s:states.values()){
                    Object section=s.sectionRef==null?null:s.sectionRef.get();
                    Object target=s.targetEntity==null?null:s.targetEntity.get();
                    if(section==null||target==null)continue;
                    Object old=section.getClass().getMethod("getStatus").invoke(section);
                    if(name.equals("HIDDEN")){if(s.visibilityOriginal!=null)continue;s.visibilityOriginal=String.valueOf(old);}
                    Object next=Enum.valueOf((Class)old.getClass(),name);
                    section.getClass().getMethod("updateChunkStatus",old.getClass()).invoke(section,next);
                    metric("visibility_"+name.toLowerCase(Locale.ROOT));
                    return;
                }
                metric("visibility_section_unavailable");
            }catch(Throwable e){fail("setVisibility",e);}
        }
        static void visibilityControl(){
            if(phase.endsWith("visibility_show")){
                for(S s:states.values()){
                    Object section=s.sectionRef==null?null:s.sectionRef.get();
                    if(section==null||s.visibilityOriginal==null)continue;
                    try{
                        String old=s.visibilityOriginal;
                        Object current=section.getClass().getMethod("getStatus").invoke(section);
                        Object next=Enum.valueOf((Class)current.getClass(),old);
                        section.getClass().getMethod("updateChunkStatus",current.getClass()).invoke(section,next);
                        s.visibilityOriginal=null;metric("visibility_restored");break;
                    }catch(Throwable e){fail("restoreVisibility",e);}
                }
            }
        }
        static boolean mutateDetached(Object map,Object entity,String op,java.lang.reflect.Method method)throws Exception{
            beginMutation(map,entity,op);
            boolean returned=(Boolean)method.invoke(map,entity);
            endMutation(returned,map,entity,op);
            return returned;
        }
        static void detachedFixtures(Object level){
            try{
                if(samples.size()<2){metric("detached_fixture_skipped");return;}
                Object[] types=samples.keySet().toArray();
                Object a=samples.get(types[0]).get(),b=samples.get(types[1]).get();
                if(a==null||b==null){metric("detached_fixture_skipped");return;}
                ClassLoader loader=level.getClass().getClassLoader();
                Class<?> multi=Class.forName(MULTI,false,loader);
                Class<?> entityAccess=Class.forName("net.minecraft.world.level.entity.EntityAccess",false,loader);
                java.lang.reflect.Constructor<?> ctor=multi.getConstructor(Class.class);
                java.lang.reflect.Method add=multi.getMethod("add",Object.class),remove=multi.getMethod("remove",Object.class);
                java.lang.reflect.Method find=multi.getMethod("find",Class.class);
                Class<?> ec=entityClass(loader);
                Object m=ctor.newInstance(entityAccess);add.invoke(m,a);add.invoke(m,b);add.invoke(m,a);
                Collection<?> actual=(Collection<?>)find.invoke(m,ec);
                S s=state(m);s.counts=count(actual);s.owner=Thread.currentThread();s.baseRef=new java.lang.ref.WeakReference<>(base(m));s.typedRef=new java.lang.ref.WeakReference<>(typedRaw(m,ec));
                mutateDetached(m,a,"add",add);if(s.counts.getOrDefault(type(a),0)!=3)throw new AssertionError("duplicate add not counted");
                mutateDetached(m,a,"remove",remove);if(s.counts.getOrDefault(type(a),0)!=2)throw new AssertionError("remove not counted");
                mutateDetached(m,a,"remove",remove);mutateDetached(m,a,"remove",remove);
                boolean failed=mutateDetached(m,a,"remove",remove);
                mutateDetached(m,b,"remove",remove);
                if(failed||!s.counts.isEmpty()||s.dirty)throw new AssertionError("failed remove/underflow");
                metric("detached_duplicate_and_failed_remove");
                states.remove(m);
                // Same-size raw substitution must invalidate before returning the mutable list.
                Object r=ctor.newInstance(entityAccess);add.invoke(r,a);add.invoke(r,b);Collection<?> ra=(Collection<?>)find.invoke(r,ec);
                S rs=state(r);rs.counts=count(ra);rs.owner=Thread.currentThread();rs.baseRef=new java.lang.ref.WeakReference<>(base(r));rs.typedRef=new java.lang.ref.WeakReference<>(typedRaw(r,ec));
                r.getClass().getMethod("getAllInstances").invoke(r);
                java.util.List raw=base(r);raw.set(0,b);
                if(!rs.exposed||!rs.dirty)throw new AssertionError("raw same-size exposure not invalidated");
                metric("detached_raw_same_size_fallback");states.remove(r);
                Object rt=ctor.newInstance(entityAccess);add.invoke(rt,a);Collection<?> rta=(Collection<?>)find.invoke(rt,ec);
                S rts=state(rt);rts.counts=count(rta);rts.owner=Thread.currentThread();rts.baseRef=new java.lang.ref.WeakReference<>(base(rt));rts.typedRef=new java.lang.ref.WeakReference<>(typedRaw(rt,ec));
                rt.getClass().getMethod("lithium$getOrCreateAllOfTypeRaw",Class.class).invoke(rt,ec);
                if(!rts.exposed||!rts.dirty)throw new AssertionError("raw typed exposure not invalidated");
                metric("detached_raw_typed_fallback");states.remove(rt);
                Object ar=ctor.newInstance(entityAccess);add.invoke(ar,a);Collection<?> ara=(Collection<?>)find.invoke(ar,ec);
                S ars=state(ar);ars.counts=count(ara);ars.owner=Thread.currentThread();ars.baseRef=new java.lang.ref.WeakReference<>(base(ar));ars.typedRef=new java.lang.ref.WeakReference<>(typedRaw(ar,ec));
                ar.getClass().getMethod("lithium$replaceCollectionAndGet",Class.class,java.util.ArrayList.class).invoke(ar,ec,new java.util.ArrayList<>(java.util.List.of(b)));
                if(!ars.exposed||!ars.dirty)throw new AssertionError("array replacement not invalidated");
                metric("detached_array_replace_fallback");states.remove(ar);
                Object fn=ctor.newInstance(entityAccess);add.invoke(fn,a);Collection<?> fna=(Collection<?>)find.invoke(fn,ec);
                S fns=state(fn);fns.counts=count(fna);fns.owner=Thread.currentThread();fns.baseRef=new java.lang.ref.WeakReference<>(base(fn));fns.typedRef=new java.lang.ref.WeakReference<>(typedRaw(fn,ec));
                try{
                    fn.getClass().getMethod("lithium$replaceCollectionAndGet",Class.class,java.util.function.Function.class).invoke(fn,ec,(java.util.function.Function<java.util.ArrayList,java.util.ArrayList>)old->{old.set(0,b);throw new IllegalStateException("fixture");});
                    throw new AssertionError("expected replacement exception");
                }catch(java.lang.reflect.InvocationTargetException ex){if(!(ex.getCause() instanceof IllegalStateException))throw ex;}
                if(!fns.exposed||!fns.dirty)throw new AssertionError("exception replacement not invalidated");
                metric("detached_exception_replace_fallback");states.remove(fn);
                Object tm=ctor.newInstance(entityAccess);add.invoke(tm,a);Collection<?> tma=(Collection<?>)find.invoke(tm,ec);
                S tms=state(tm);tms.counts=count(tma);tms.owner=Thread.currentThread();tms.baseRef=new java.lang.ref.WeakReference<>(base(tm));tms.typedRef=new java.lang.ref.WeakReference<>(typedRaw(tm,ec));
                Thread worker=new Thread(()->{try{mutateDetached(tm,b,"add",add);}catch(Throwable ex){fail("offThreadAdd",ex);}},"C3B2 unsupported mutation thread");
                worker.start();worker.join();
                if(!tms.dirty)throw new AssertionError("off-thread mutation did not invalidate");
                metric("detached_off_thread_fallback");states.remove(tm);
                Object rm=ctor.newInstance(entityAccess);add.invoke(rm,a);Collection<?> rma=(Collection<?>)find.invoke(rm,ec);
                S rms=state(rm);rms.counts=count(rma);rms.owner=Thread.currentThread();rms.baseRef=new java.lang.ref.WeakReference<>(base(rm));rms.typedRef=new java.lang.ref.WeakReference<>(typedRaw(rm,ec));
                beginMutation(rm,a,"add");beginMutation(rm,b,"add");
                if(!rms.dirty)throw new AssertionError("reentrant mutation did not invalidate");
                metric("detached_reentrant_fallback");states.remove(rm);
                metric("detached_fixtures_complete");
            }catch(Throwable e){fail("detachedFixtures",e);}
        }
        static void weakKeyFixture(ClassLoader loader){
            try{
                Class<?> multi=Class.forName(MULTI,false,loader);
                Class<?> access=Class.forName("net.minecraft.world.level.entity.EntityAccess",false,loader);
                Object map=multi.getConstructor(Class.class).newInstance(access);
                S s=state(map);s.counts=new IdentityHashMap<>();s.owner=Thread.currentThread();
                java.lang.ref.WeakReference<Object> ref=new java.lang.ref.WeakReference<>(map);
                map=null;s=null;
                for(int i=0;i<12&&ref.get()!=null;i++){System.gc();System.runFinalization();Thread.sleep(25);states.size();}
                if(ref.get()==null)metric("weak_key_collected");else metric("weak_key_gc_inconclusive");
            }catch(Throwable e){fail("weakKeyFixture",e);}
        }
        public static synchronized void queryEnd(){
            if(bypassMap==null)return;
            try{
                Object map=bypassMap==null?null:bypassMap.get();
                Object entity=bypassEntity==null?null:bypassEntity.get();
                if(map!=null&&entity!=null){
                    java.util.List<?> typed=typedRaw(map,entityClass(map.getClass().getClassLoader()));
                    if(typed!=null)((java.util.List)typed).remove(entity);
                    metric("bypass_restored");
                }
            }catch(Throwable e){fail("bypassRestore",e);}
            finally{bypassMap=null;bypassEntity=null;}
        }
        public static synchronized void dump(Path root)throws Exception{
            removeFakePlayer();
            if(runtimeLoader!=null)weakKeyFixture(runtimeLoader);
            if(!identityScanDone)metric("identity_scan_not_run");
            StringBuilder h=new StringBuilder("metric\tvalue\n");
            for(var e:metrics.entrySet())h.append(e.getKey()).append('\t').append(e.getValue()).append('\n');
            Files.writeString(root.resolve("active-health.tsv"),h.toString());
            StringBuilder r=new StringBuilder("phase\tselector_b64\tmetric\tvalue\n");
            for(var x:rows.entrySet())for(var e:x.getValue().entrySet()){
                int i=x.getKey().indexOf('\t');
                r.append(x.getKey(),0,i).append('\t').append(x.getKey().substring(i+1)).append('\t').append(e.getKey()).append('\t').append(e.getValue()).append('\n');
            }
            Files.writeString(root.resolve("active-rows.tsv"),r.toString());
            Files.writeString(root.resolve("active-decisions.tsv"),"phase\tselector_b64\tstorage_id\ttype\tmaintained\toracle\tdecision\treason\tcollection_size\n"+String.join("\n",decisions)+"\n");
            Files.writeString(root.resolve("active-mutations.tsv"),"phase\tstorage_id\ttype\tbase_delta\ttyped_delta\treturned\tvalid\n"+String.join("\n",mutations)+"\n");
            Files.writeString(root.resolve("active-errors.txt"),String.join("\n",errors));
        }
    }
