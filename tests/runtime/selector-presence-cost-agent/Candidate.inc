    /**
     * Qualification adapter. Candidate state lives exclusively in the transformed
     * map, not in the legacy diagnostic weak map. All exposure/mutation hooks
     * run from construction, including outside the capture window.
     */
    public static final class Candidate {
        static final String SLOT="fc$ir078$presence", BUSY="fc$ir078$mutating";
        static final Object BUILDING=new Object();
        static volatile int installed;
        static volatile boolean healthy=true;
        static boolean fixtureDone, fixtureMode, preCaptureDone;
        static volatile Path controlRoot;
        static java.lang.ref.WeakReference<Object> lifetimeMap,lifetimeSummary;
        public static void configureRoot(Path root){controlRoot=root;}
        static final Map<String,Long> totals=new TreeMap<>();
        static final Map<String,Map<String,Long>> rows=new TreeMap<>();
        static final List<String> failures=new ArrayList<>();
        static final ClassValue<Field[]> OWN=new ClassValue<>(){
            protected Field[] computeValue(Class<?> c){
                try{
                    Field[] f={c.getDeclaredField(SLOT),c.getDeclaredField(BUSY)};
                    for(Field x:f)x.setAccessible(true);
                    return f;
                }catch(Exception e){throw new IllegalStateException(e);}
            }
        };
        record View(List<?> base,Object alias,List<?> typed){}
        public static synchronized void installed(int bit){installed|=bit;}
        static synchronized void metric(String key){
            totals.merge(key,1L,Long::sum);
            Query q=current();
            if(q!=null)rows.computeIfAbsent(phase+"\t"+enc(q.selector),k->new TreeMap<>()).merge(key,1L,Long::sum);
        }
        static synchronized void error(String where,Throwable e){
            healthy=false;
            metric("errors");
            if(failures.size()<64)failures.add(where+": "+e);
        }
        static Object slot(Object map)throws Exception{return OWN.get(map.getClass())[0].get(map);}
        static void slot(Object map,Object value)throws Exception{OWN.get(map.getClass())[0].set(map,value);}
        static boolean busy(Object map)throws Exception{return OWN.get(map.getClass())[1].getBoolean(map);}
        static void busy(Object map,boolean value)throws Exception{OWN.get(map.getClass())[1].setBoolean(map,value);}
        static void disable(Object map)throws Exception{slot(map,T0PresenceState.expose(slot(map)));}
        static void failMap(Object map,String where,Throwable e){
            try{disable(map);}catch(Throwable ignored){}
            error(where,e);
        }
        static View view(Object map)throws Exception{
            List<?> b=Active.base(map);
            Class<?> ec=Active.entityClass(map.getClass().getClassLoader());
            List<?> t=Active.typedRaw(map,ec);
            // Require exact ArrayList semantics, not arbitrary List implementations.
            if(b==null||t==null||b.getClass()!=ArrayList.class||t.getClass()!=ArrayList.class)return null;
            return new View(b,Active.byClass(map).get(Active.baseClass(map)),t);
        }
        static final ClassValue<Boolean> ENTITY_CONTRACT=new ClassValue<>(){
            protected Boolean computeValue(Class<?> c){
                try{
                    Class<?> base=Active.entityClass(c.getClassLoader());
                    return base.isAssignableFrom(c)
                        && c.getMethod("getType").getDeclaringClass()==base
                        && c.getMethod("getId").getDeclaringClass()==base
                        && c.getMethod("equals",Object.class).getDeclaringClass()==base;
                }catch(Exception e){return false;}
            }
        };
        static Object typeOf(Object e){
            try{
                if(e==null||!ENTITY_CONTRACT.get(e.getClass()))return null;
                return Active.type(e);
            }catch(UnsupportedOperationException unsupported){return null;}
            catch(Exception e1){throw new IllegalStateException(e1);}
        }
        static boolean valid(Object s){return s instanceof T0PresenceState x&&x.valid&&!x.busy;}
        static boolean reconcile(T0PresenceState s,View v)throws Exception{
            if(v==null||v.alias!=v.base||s.base!=v.base||s.typed!=v.typed
                ||!Active.sameOrder(v.base,v.typed)||s.population!=v.base.size())return false;
            return Active.equal(s.counts,Active.count(v.typed));
        }
        public static void expose(Object map,String method){
            synchronized(map){
                try{
                    disable(map);
                    metric("exposure_"+method);
                    if(!enabled)metric("exposure_before_capture");
                    if(!Active.campaignPhase())metric("exposure_outside_legacy_phase");
                }catch(Throwable e){failMap(map,"expose "+method,e);}
            }
        }
        public static void entry(Object map){
            synchronized(map){
                try{
                    if(busy(map)||slot(map)==BUILDING){
                        disable(map);metric("reentrant_or_abandoned");
                    }else if(slot(map) instanceof T0PresenceState s&&s.owner!=Thread.currentThread()){
                        disable(map);metric("foreign_mutation");
                    }
                    busy(map,true);
                }catch(Throwable e){failMap(map,"entry",e);}
            }
        }
        /** Called after Lithium's localvar hook and ASTORE 1. */
        public static void operand(Object map,Object entity,boolean adding){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(s==null||T0PresenceState.disabled(s))return;
                    if(!(s instanceof T0PresenceState)||!busy(map)){
                        disable(map);metric("unpaired_operand");return;
                    }
                    View v=view(map);
                    if(v==null||typeOf(entity)==null){disable(map);metric("unsupported_mutation");return;}
                    Object actual=entity;
                    if(!adding){
                        // ArrayList.remove(Object) uses the argument's equals;
                        // verify the *first* matching entry in each actual list.
                        int bi,ti;
                        try{bi=v.base.indexOf(entity);ti=v.typed.indexOf(entity);}
                        catch(RuntimeException e){disable(map);metric("unproven_remove");return;}
                        if((bi<0)!=(ti<0)||(bi>=0&&v.base.get(bi)!=v.typed.get(ti))){
                            disable(map);metric("unproven_remove");return;
                        }
                        if(bi>=0){
                            actual=v.base.get(bi);
                            if(actual!=entity)metric("equal_id_distinct_operand");
                            if(typeOf(actual)==null){disable(map);metric("unproven_remove");return;}
                        }
                    }
                    T0PresenceState.begin(s,actual,adding,v.base,v.alias,v.typed,Candidate::typeOf);
                    if(T0PresenceState.disabled(s))metric("mutation_begin_invalidated");
                }catch(Throwable e){failMap(map,"operand",e);}
            }
        }
        public static void finish(boolean changed,Object map,boolean adding){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(s instanceof T0PresenceState x&&!T0PresenceState.disabled(s)){
                        View v=view(map);
                        if(v==null||!busy(map)){disable(map);metric("finish_invalidated");}
                        else{
                            // A successful remove is accepted only after operand's
                            // independent matching-entry witness; otherwise slot
                            // has already been disabled or kernel is unpaired.
                            T0PresenceState.finish(s,adding,changed,true,v.base,v.alias,v.typed);
                            if(valid(s)){
                                if(!reconcile(x,v)){
                                    disable(map);error("mutation census",new AssertionError("incremental counts diverged"));
                                }else{
                                    metric("mutation_reconciled");
                                    if(!fixtureMode)metric(changed?(adding?"live_add":"live_remove"):"live_noop");
                                }
                            }else metric("finish_invalidated");
                        }
                    }else if(s==null)metric("cold_mutation");
                    busy(map,false);
                }catch(Throwable e){failMap(map,"finish",e);}
            }
        }
        public static void abort(Object map){
            synchronized(map){
                try{disable(map);busy(map,false);metric("explicit_exception");}
                catch(Throwable e){failMap(map,"abort",e);}
            }
        }
        static void materialize(Object map,Collection<?> actual)throws Exception{
            if(slot(map)!=null||busy(map))return;
            View v=view(map);
            if(v==null){disable(map);metric("unsupported_collection");return;}
            slot(map,BUILDING);
            Object result=T0PresenceState.materialize(null,v.base,v.alias,v.typed,actual,Candidate::typeOf);
            if(slot(map)!=BUILDING||busy(map)){disable(map);metric("build_invalidated");return;}
            slot(map,result);
            if(valid(result))metric("materialized");
            else metric("build_unsupported");
        }
        public static void observe(Collection<?> actual,Object map,Object test){
            Query q=current();
            if(q==null||!q.spatial||installed!=3||!healthy)return;
            if(phase.startsWith("active_"))metric("native_find");
            synchronized(map){
                try{
                    if(!Active.exactTest(test))return;
                    if(slot(map)==null&&!busy(map))materialize(map,actual);
                    Object s=slot(map);
                    if(valid(s)&&!busy(map)&&!reconcile((T0PresenceState)s,view(map))){
                        disable(map);
                        // C3B2's deliberate raw corruption is confined to a
                        // single query, restored by its query-end hook.
                        if(phase.equals("active_bypass_typed")&&Active.bypassMap!=null&&Active.bypassMap.get()==map)
                            metric("legacy_bypass_detected_on_find");
                        else error("native find census",new AssertionError("candidate state diverged"));
                    }
                }catch(Throwable e){failMap(map,"observe",e);}
            }
        }
        static boolean decide(Object map,Object test,boolean deliberate)throws Exception{
            Object s=slot(map);
            if(!valid(s)||busy(map))return false;
            View v=view(map);
            T0PresenceState x=(T0PresenceState)s;
            boolean proposed=v!=null&&T0PresenceState.mayReject(s,test,v.base,v.alias,v.typed);
            // Qualification-only: independent census and native tryCast before
            // any actual early return. Not part of the proposed timing path.
            boolean reconciled=reconcile(x,v);
            int oracle=v==null?-1:Active.oracleCount(test,v.typed);
            metric("query_oracle_checked");
            if(proposed)metric("proposed_rejection");
            if(!reconciled||(proposed&&oracle!=0)){
                disable(map);
                if(deliberate){
                    metric("deliberate_bypass_detected");
                    if(proposed)metric("deliberate_false_proposal_blocked");
                }else error("query oracle",new AssertionError("count/order/oracle divergence, proposed="+proposed+", oracle="+oracle));
                return false;
            }
            if(proposed){metric("oracle_absent");return true;}
            metric("present_or_guard_fallback");
            return false;
        }
        public static boolean tryReject(Object section,Object map,Object test){
            // Retain C3B2's separate semantic fixture control, traces and
            // deliberately injected corruption. Its return value is NOT used.
            Active.tryReject(section,map,test);
            Query q=current();
            if(q==null||!q.spatial||!phase.startsWith("active_"))return false;
            metric("section_calls");
            if(installed!=3||!healthy){metric("inactive_guard");return false;}
            synchronized(map){
                try{
                    if(!Active.exactTest(test)){metric("non_exact_fallback");return false;}
                    boolean bypass=phase.equals("active_bypass_typed")&&Active.bypassMap!=null&&Active.bypassMap.get()==map;
                    if(decide(map,test,bypass)){metric("actual_rejections");return true;}
                    metric("native_fallback");return false;
                }catch(Throwable e){failMap(map,"tryReject",e);return false;}
            }
        }
        static void require(boolean ok,String message){if(!ok)throw new AssertionError(message);}
        static Object freshMap(ClassLoader loader)throws Exception{
            return Class.forName(Active.MULTI,false,loader)
                .getConstructor(Class.class).newInstance(Class.forName("net.minecraft.world.level.entity.EntityAccess",false,loader));
        }
        static Object newEntity(Object level,String field,int id)throws Exception{
            ClassLoader loader=level.getClass().getClassLoader();
            Object type=Class.forName("net.minecraft.world.entity.EntityTypes",false,loader).getField(field).get(null);
            Class<?> reasonClass=Class.forName("net.minecraft.world.entity.EntitySpawnReason",false,loader);
            Object reason=Enum.valueOf((Class)reasonClass,"COMMAND");
            Object e=Active.typeClass(loader).getMethod("create",Class.forName("net.minecraft.world.level.Level",false,loader),reasonClass)
                .invoke(type,level,reason);
            require(e!=null,"detached entity factory "+field);
            e.getClass().getMethod("setId",int.class).invoke(e,id);
            require(typeOf(e)==type,"unsupported fixture entity "+field);
            return e;
        }
        static boolean mutate(Object map,String method,Object entity)throws Exception{
            return (Boolean)map.getClass().getMethod(method,Object.class).invoke(map,entity);
        }
        static void build(Object map,Class<?> ec)throws Exception{
            Collection<?> actual=(Collection<?>)map.getClass().getMethod("find",Class.class).invoke(map,ec);
            synchronized(map){materialize(map,actual);}
        }
        static boolean probe(Object map,Object type)throws Exception{
            synchronized(map){return decide(map,type,false);}
        }
        static void beforeCapture(Object level){
            if(enabled||preCaptureDone||controlRoot==null||!Thread.currentThread().getName().equals("Server thread")
                ||!Files.exists(controlRoot.resolve("candidate-pre-capture")))return;
            preCaptureDone=true;fixtureMode=true;
            try{
                require(!enabled,"capture unexpectedly enabled");
                ClassLoader loader=level.getClass().getClassLoader();
                Class<?> ec=Active.entityClass(loader);
                Object a=newEntity(level,"MARKER",91234565);
                Object map=freshMap(loader);
                require(mutate(map,"add",a)&&slot(map)==null,"cold map before capture");
                List<?> raw=(List<?>)map.getClass().getMethod("getAllInstances").invoke(map);
                require(T0PresenceState.disabled(slot(map)),"raw accessor did not invalidate before capture");
                Iterator<?> it=raw.iterator();
                require(it.next()==a,"raw iterator fixture identity");
                it.remove();
                require(raw.isEmpty(),"raw iterator did not remove");
                build(map,ec);
                require(T0PresenceState.disabled(slot(map))&&!probe(map,typeOf(a)),"pre-capture exposure was reset");
                metric("fixture_pre_capture_exposure");
                metric("fixture_raw_iterator_remove");
                Files.writeString(controlRoot.resolve("candidate-pre-capture-done"),"ok\n");
            }catch(Throwable e){error("before capture fixture",e);}
            finally{fixtureMode=false;}
        }
        public static void beforeQuery(Object level){
            beforeCapture(level);
            if(phase.equals("native_noquery_probe")){
                try{
                    Object map=Active.noQueryMap==null?null:Active.noQueryMap.get();
                    require(map!=null,"live no-query map unavailable");
                    synchronized(map){
                        Object s=slot(map);
                        require(!(s instanceof T0PresenceState)&&s!=BUILDING,"live unqueried map materialized");
                        metric("fixture_live_noquery");
                        if(s!=null)metric("fixture_live_noquery_disabled");
                    }
                }catch(Throwable e){error("live no-query candidate witness",e);}
            }
            if(!phase.equals("ownership_outside_campaign")||fixtureDone)return;
            fixtureDone=true;fixtureMode=true;
            try{
                ClassLoader loader=level.getClass().getClassLoader();
                Class<?> ec=Active.entityClass(loader);
                Object a=newEntity(level,"MARKER",91234567), b=newEntity(level,"ARMOR_STAND",91234567);
                Object ta=typeOf(a),tb=typeOf(b);
                require(ta!=tb&&a!=b&&a.equals(b),"same ID distinct-type fixture");
                Object m=freshMap(loader);
                require(mutate(m,"add",a)&&slot(m)==null&&!busy(m),"cold add unexpectedly allocated");
                metric("fixture_cold_no_summary");
                build(m,ec);
                require(valid(slot(m))&&probe(m,tb)&&!probe(m,ta),"initial detached type counts");
                require(mutate(m,"remove",b),"same ID native remove failed");
                require(valid(slot(m))&&probe(m,ta)&&probe(m,tb),"removed argument type instead of actual entry");
                metric("fixture_same_id_cross_type_remove");
                require(mutate(m,"add",a)&&mutate(m,"add",a),"duplicate add");
                require(mutate(m,"remove",a)&&!probe(m,ta),"duplicate removal lost type");
                require(mutate(m,"remove",a)&&probe(m,ta)&&!mutate(m,"remove",a)&&valid(slot(m)),"last/failed removal");
                metric("fixture_duplicate_failed_remove");
                Object cold=freshMap(loader);mutate(cold,"add",a);
                cold.getClass().getMethod("getAllInstances").invoke(cold);
                build(cold,ec);
                require(T0PresenceState.disabled(slot(cold))&&!probe(cold,tb),"pre-query/out-of-phase exposure");
                metric("fixture_exposure_before_query_outside_phase");
                Object raw=freshMap(loader);mutate(raw,"add",a);build(raw,ec);
                List list=(List)raw.getClass().getMethod("lithium$getOrCreateAllOfTypeRaw",Class.class).invoke(raw,ec);
                list.set(0,b);
                require(T0PresenceState.disabled(slot(raw))&&!probe(raw,tb),"raw same-size typed replacement");
                metric("fixture_raw_same_size");
                Object repl=freshMap(loader);mutate(repl,"add",a);build(repl,ec);
                repl.getClass().getMethod("lithium$replaceCollectionAndGet",Class.class,ArrayList.class)
                    .invoke(repl,ec,new ArrayList<>(List.of(b)));
                require(T0PresenceState.disabled(slot(repl))&&!probe(repl,tb),"replacement fallback");
                metric("fixture_array_replace");
                Object throwing=freshMap(loader);mutate(throwing,"add",a);build(throwing,ec);
                try{
                    throwing.getClass().getMethod("lithium$replaceCollectionAndGet",Class.class,java.util.function.Function.class)
                        .invoke(throwing,ec,(java.util.function.Function<ArrayList,ArrayList>)old->{
                            try{require(T0PresenceState.disabled(slot(throwing)),"not disabled before callback");}
                            catch(Exception e){throw new IllegalStateException(e);}
                            old.set(0,b);throw new IllegalArgumentException("expected fixture exception");
                        });
                    throw new AssertionError("expected replacement exception");
                }catch(java.lang.reflect.InvocationTargetException e){
                    if(!(e.getCause() instanceof IllegalArgumentException))throw e;
                }
                require(T0PresenceState.disabled(slot(throwing))&&!probe(throwing,tb),"exceptional replacement");
                metric("fixture_exception_replace");
                Object direct=freshMap(loader);mutate(direct,"add",a);build(direct,ec);
                View v=view(direct);((List)v.typed).set(0,b);
                require(!decide(direct,tb,true)&&T0PresenceState.disabled(slot(direct)),"oracle failed to block direct corruption");
                ((List)v.typed).set(0,a);
                metric("fixture_direct_bypass_restored");
                Object foreign=freshMap(loader);mutate(foreign,"add",a);build(foreign,ec);
                Throwable[] ex={null};
                Thread worker=new Thread(()->{try{mutate(foreign,"add",b);}catch(Throwable e){ex[0]=e;}},"C3B3 foreign fixture");
                worker.start();worker.join();
                require(ex[0]==null&&T0PresenceState.disabled(slot(foreign))&&!probe(foreign,tb),"foreign mutation");
                metric("fixture_foreign_mutation");
                Object re=freshMap(loader);mutate(re,"add",a);build(re,ec);
                entry(re);entry(re);
                require(T0PresenceState.disabled(slot(re))&&!probe(re,tb),"reentrant entry");
                metric("fixture_reentrant_entry");
                Object building=freshMap(loader);mutate(building,"add",a);
                slot(building,BUILDING);expose(building,"fixture_building");
                require(T0PresenceState.disabled(slot(building)),"building exposure");
                metric("fixture_building_invalidation");
                // Native ArrayList.remove calls virtual Entity.equals/getId.
                // Force an implicit exception on a detached unassigned-ID argument.
                Object zero=newEntity(level,"MARKER",91234568);
                zero.getClass().getMethod("setId",int.class).invoke(zero,0);
                Object broken=freshMap(loader);mutate(broken,"add",a);build(broken,ec);
                try{
                    mutate(broken,"remove",zero);
                    throw new AssertionError("expected native remove exception");
                }catch(java.lang.reflect.InvocationTargetException e){
                    require(e.getCause() instanceof IllegalStateException,"wrong native remove exception "+e.getCause());
                }
                require(T0PresenceState.disabled(slot(broken))&&!probe(broken,tb),"implicit exception allowed rejection");
                mutate(broken,"add",a);
                require(T0PresenceState.disabled(slot(broken))&&!busy(broken),"exception recovery re-enabled summary");
                metric("fixture_native_implicit_exception");
                Object lifetime=freshMap(loader);mutate(lifetime,"add",a);build(lifetime,ec);
                require(valid(slot(lifetime)),"lifetime fixture not initialized");
                lifetimeMap=new java.lang.ref.WeakReference<>(lifetime);
                lifetimeSummary=new java.lang.ref.WeakReference<>(slot(lifetime));
                lifetime=null;
                metric("fixtures_complete");
            }catch(Throwable e){error("detached candidate fixtures",e);}
            finally{fixtureMode=false;}
        }
        public static synchronized void dump(Path root)throws Exception{
            if(lifetimeMap!=null&&lifetimeSummary!=null){
                for(int i=0;i<12&&(lifetimeMap.get()!=null||lifetimeSummary.get()!=null);i++){
                    System.gc();Thread.sleep(25);
                }
                if(lifetimeMap.get()==null&&lifetimeSummary.get()==null)metric("fixture_map_and_summary_collected");
                else metric("fixture_map_gc_inconclusive");
            }
            totals.put("installed_mask",(long)installed);
            totals.put("healthy",healthy?1L:0L);
            StringBuilder h=new StringBuilder("metric\tvalue\n");
            for(var e:totals.entrySet())h.append(e.getKey()).append('\t').append(e.getValue()).append('\n');
            Files.writeString(root.resolve("candidate-health.tsv"),h.toString());
            StringBuilder r=new StringBuilder("phase\tselector_b64\tmetric\tvalue\n");
            for(var e:rows.entrySet())for(var m:e.getValue().entrySet())
                r.append(e.getKey()).append('\t').append(m.getKey()).append('\t').append(m.getValue()).append('\n');
            Files.writeString(root.resolve("candidate-rows.tsv"),r.toString());
            Files.writeString(root.resolve("candidate-errors.txt"),String.join("\n",failures));
        }
    }
