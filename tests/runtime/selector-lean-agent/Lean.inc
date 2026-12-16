
    /** Shared by the diagnostic and timing builds. No counters or oracle here. */
    public interface MapAccess {
        Object fc$slot();
        void fc$slot(Object value);
        boolean fc$busy();
        void fc$busy(boolean value);
        java.util.List<?> fc$base();
        java.util.Map<?,?> fc$byClass();
        Class<?> fc$baseClass();
    }
    public static final class Lean {
        static final Object BUILDING=new Object();
        static volatile int installed;
        static volatile boolean healthy=true;
        static final boolean enabled="true".equals(System.getenv("FC_IR078_T0_LEAN"));
        static final ThreadLocal<Boolean> SPATIAL=ThreadLocal.withInitial(()->Boolean.FALSE);
        public static synchronized void installed(int bit){installed|=bit;}
        public static boolean enter(Object box){
            boolean old=SPATIAL.get();
            SPATIAL.set(box!=null&&Thread.currentThread().getName().equals("Server thread"));
            return old;
        }
        public static void exit(boolean old){SPATIAL.set(old);}
        public static boolean inScope(){return SPATIAL.get();}
        static MapAccess access(Object map){return (MapAccess)map;}
        static Object slot(Object map){return access(map).fc$slot();}
        static void slot(Object map,Object s){access(map).fc$slot(s);}
        static boolean busy(Object map){return access(map).fc$busy();}
        static void busy(Object map,boolean b){access(map).fc$busy(b);}
        static boolean valid(Object s){return s instanceof T0PresenceState x&&x.valid&&!x.busy;}
        static void disable(Object map){slot(map,T0PresenceState.expose(slot(map)));}
        static void fail(Object map,Throwable e){
            try{disable(map);}catch(Throwable ignored){}
            if(healthy){healthy=false;System.err.println("IR078_T0_LEAN_FAILURE "+e);}
        }

        static final ClassValue<Types> TYPES=new ClassValue<>(){
            @Override protected Types computeValue(Class<?> map){
                try{return new Types(map.getClassLoader());}
                catch(Exception e){throw new IllegalStateException("T0 runtime types",e);}
            }
        };
        static final class Types {
            final Class<?> entity, type, multi;
            final IdentityHashMap<Object,Boolean> registry=new IdentityHashMap<>();
            final java.lang.invoke.MethodHandle getType;
            final T0PresenceState.TypeResolver resolver=this::typeOf;
            final ClassValue<Boolean> supported=new ClassValue<>(){
                @Override protected Boolean computeValue(Class<?> c){
                    try{
                        return entity.isAssignableFrom(c)
                            &&c.getMethod("getType").getDeclaringClass()==entity
                            &&c.getMethod("getId").getDeclaringClass()==entity
                            &&c.getMethod("equals",Object.class).getDeclaringClass()==entity;
                    }catch(ReflectiveOperationException e){return false;}
                }
            };
            Types(ClassLoader loader)throws Exception{
                entity=Class.forName("net.minecraft.world.entity.Entity",false,loader);
                type=Class.forName("net.minecraft.world.entity.EntityType",false,loader);
                multi=Class.forName("net.minecraft.util.ClassInstanceMultiMap",false,loader);
                Object r=Class.forName("net.minecraft.core.registries.BuiltInRegistries",false,loader).getField("ENTITY_TYPE").get(null);
                var base=type.getMethod("getBaseClass");
                for(Object t:(Iterable<?>)r)
                    if(t.getClass()==type&&base.invoke(t)==entity)registry.put(t,Boolean.TRUE);
                if(registry.isEmpty())throw new IllegalStateException("empty exact EntityType registry");
                getType=java.lang.invoke.MethodHandles.publicLookup().unreflect(entity.getMethod("getType"))
                    .asType(java.lang.invoke.MethodType.methodType(Object.class,Object.class));
            }
            Object typeOf(Object e){
                if(e==null||!supported.get(e.getClass()))return null;
                try{
                    Object t=(Object)getType.invokeExact(e);
                    return registry.containsKey(t)?t:null;
                }catch(Throwable ex){throw new IllegalStateException("T0 type resolution",ex);}
            }
        }
        static Types types(Object map){return TYPES.get(map.getClass());}
        static Object typeOf(Object map,Object entity){return types(map).typeOf(entity);}
        static boolean eligible(Object map,Object test){
            if(test==null||!test.getClass().getName().equals("net.minecraft.world.entity.EntityType"))return false;
            Types t=types(map);
            return map.getClass()==t.multi&&test.getClass()==t.type&&t.registry.containsKey(test);
        }
        // The exact collection types are part of the qualified removal witness.
        static java.util.List<?> typed(MapAccess a,Types t){
            Object x=a.fc$byClass().get(t.entity);
            return x!=null&&x.getClass()==java.util.ArrayList.class?(java.util.List<?>)x:null;
        }
        static java.util.List<?> base(MapAccess a){
            java.util.List<?> b=a.fc$base();
            return b!=null&&b.getClass()==java.util.ArrayList.class?b:null;
        }
        static Object alias(MapAccess a){return a.fc$byClass().get(a.fc$baseClass());}
        public static void expose(Object map){
            synchronized(map){try{disable(map);}catch(Throwable e){fail(map,e);}}
        }
        public static void entry(Object map){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(busy(map)||s==BUILDING||(s instanceof T0PresenceState x&&x.owner!=Thread.currentThread()))disable(map);
                    busy(map,true);
                }catch(Throwable e){fail(map,e);}
            }
        }
        /** Return actual operand for diagnostic observation only; timing caller discards it. */
        public static Object operand(Object map,Object entity,boolean adding){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(s==null||T0PresenceState.disabled(s))return null;
                    if(!(s instanceof T0PresenceState)||!busy(map)){disable(map);return null;}
                    MapAccess a=access(map);Types t=types(map);
                    java.util.List<?> b=base(a),c=typed(a,t);
                    if(b==null||c==null||t.typeOf(entity)==null){disable(map);return null;}
                    Object actual=entity;
                    if(!adding){
                        int bi,ti;
                        try{bi=b.indexOf(entity);ti=c.indexOf(entity);}
                        catch(RuntimeException e){disable(map);return null;}
                        if((bi<0)!=(ti<0)||(bi>=0&&b.get(bi)!=c.get(ti))){disable(map);return null;}
                        if(bi>=0){
                            actual=b.get(bi);
                            if(t.typeOf(actual)==null){disable(map);return null;}
                        }
                    }
                    T0PresenceState.begin(s,actual,adding,b,alias(a),c,t.resolver);
                    return actual;
                }catch(Throwable e){fail(map,e);return null;}
            }
        }
        public static void finish(boolean changed,Object map,boolean adding){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(s instanceof T0PresenceState&&!T0PresenceState.disabled(s)){
                        MapAccess a=access(map);Types t=types(map);
                        java.util.List<?> b=base(a),c=typed(a,t);
                        if(b==null||c==null||!busy(map))disable(map);
                        else T0PresenceState.finish(s,adding,changed,true,b,alias(a),c);
                    }
                    busy(map,false);
                }catch(Throwable e){fail(map,e);}
            }
        }
        public static void abort(Object map){
            synchronized(map){try{disable(map);busy(map,false);}catch(Throwable e){fail(map,e);}}
        }
        static void materialize(Object map,java.util.Collection<?> actual){
            synchronized(map){
                try{
                    if(slot(map)!=null||busy(map))return;
                    MapAccess a=access(map);Types t=types(map);
                    java.util.List<?> b=base(a),c=typed(a,t);
                    if(b==null||c==null){disable(map);return;}
                    slot(map,BUILDING);
                    Object result=T0PresenceState.materialize(null,b,alias(a),c,actual,t.resolver);
                    if(slot(map)!=BUILDING||busy(map)){disable(map);return;}
                    slot(map,result);
                }catch(Throwable e){fail(map,e);}
            }
        }
        // Scope-independent proposal for the diagnostic fixtures; public
        // section entry also checks scope, installation and explicit opt-in.
        static boolean propose(Object map,Object test){
            synchronized(map){
                try{
                    Object s=slot(map);
                    if(!valid(s)||busy(map)||!eligible(map,test))return false;
                    MapAccess a=access(map);Types t=types(map);
                    java.util.List<?> b=base(a),c=typed(a,t);
                    if(b==null||c==null){disable(map);return false;}
                    return T0PresenceState.mayReject(s,test,b,alias(a),c);
                }catch(Throwable e){fail(map,e);return false;}
            }
        }
        public static boolean ready(){return installed==7&&healthy&&enabled;}
        public static boolean tryReject(Object map,Object test){
            return ready()&&inScope()&&propose(map,test);
        }
        public static void observe(java.util.Collection<?> actual,Object map,Object test){
            if(!ready()||!inScope())return;
            synchronized(map){
                try{
                    if(slot(map)==null&&!busy(map)&&eligible(map,test))materialize(map,actual);
                }catch(Throwable e){fail(map,e);}
            }
        }
    }
