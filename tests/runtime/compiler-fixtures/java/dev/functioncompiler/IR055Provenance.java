package dev.functioncompiler;

import java.lang.reflect.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

/** Bounded graph of actual linked callback objects, not runtime authority. */
public final class IR055Provenance {
    private static final boolean ENABLED=Boolean.parseBoolean(System.getenv("FC_IR055_PROVENANCE"));
    private static final IdentityHashMap<Object,Integer> SEEN=new IdentityHashMap<>();
    private static Method describe;
    private IR055Provenance(){}
    private static String encode(String s){return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));}
    private static String linkage(Object o) throws ReflectiveOperationException {
        if(describe==null)describe=Class.forName("ir055.IR055Bootstrap",false,null).getMethod("describe",Object.class);
        return (String)describe.invoke(null,o);
    }
    public static synchronized void root(String role,String identity,Object o){
        if(!ENABLED || o==null)return;
        try {
            int id=walk(o,0);
            FunctionCompilerMod.LOGGER.info("IR055_ROOT role={} identity64={} object={}",role,encode(identity),id);
        }catch(ReflectiveOperationException e){throw new IllegalStateException("IR055 provenance",e);}
    }
    private static int walk(Object o,int depth) throws ReflectiveOperationException {
        if(o==null)return 0;
        Integer old=SEEN.get(o);if(old!=null)return old;
        if(SEEN.size()>=20000 || depth>12)throw new IllegalStateException("IR055 graph bound");
        int id=SEEN.size()+1;SEEN.put(o,id);
        Class<?> c=o.getClass();
        String link=linkage(o);
        FunctionCompilerMod.LOGGER.info("IR055_OBJECT id={} class64={} link64={}",id,encode(c.getName()),encode(link));
        // Inspect only captured fields of actual hidden objects, the provider's
        // delegate and selector constructor state; never evaluate predicates.
        boolean selector=c.getName().equals("net.minecraft.commands.arguments.selector.EntitySelector");
        boolean provider=c.getName().equals("net.minecraft.server.commands.ArgProvider$1");
        if(c.isHidden() || selector || provider){
            for(Field f:c.getDeclaredFields()){
                if(Modifier.isStatic(f.getModifiers()))continue;
                if(provider && !f.getName().equals("val$access"))continue;
                if(!f.trySetAccessible()){field(id,f.getName(),f.getType().getName(),0,"inaccessible");continue;}
                Object v=f.get(o);
                String literal="-";int child=0;
                if(v==null)literal="null";
                else if(v instanceof Enum<?> e)literal=e.name();
                else if(f.getType().isPrimitive() || v instanceof String)literal=String.valueOf(v);
                else if(v instanceof List<?> list && selector){
                    int index=0;
                    for(Object item:list){
                        int element=walk(item,depth+1);
                        field(id,f.getName()+"["+index+++"]",f.getType().getName(),element,"-");
                    }
                    literal="list-size:"+list.size();
                }else child=walk(v,depth+1);
                field(id,f.getName(),f.getType().getName(),child,literal);
            }
        }
        return id;
    }
    private static void field(int owner,String name,String type,int child,String literal){
        FunctionCompilerMod.LOGGER.info("IR055_FIELD owner={} name64={} type64={} child={} value64={}",owner,encode(name),encode(type),child,encode(literal));
    }
}
