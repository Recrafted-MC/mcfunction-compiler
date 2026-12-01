package ir055;

import java.lang.invoke.*;
import java.util.concurrent.ConcurrentHashMap;

/** Bootstrap-visible diagnostic bridge. Never an effect certificate. */
public final class IR055Bootstrap {
    private static final ConcurrentHashMap<Class<?>,String> LINKS=new ConcurrentHashMap<>();
    private static final MethodHandle RECORD;
    static {
        try { RECORD=MethodHandles.lookup().findStatic(IR055Bootstrap.class,"record",
                MethodType.methodType(Object.class,Object.class,String.class)); }
        catch(ReflectiveOperationException e){throw new ExceptionInInitializerError(e);}
    }
    public static CallSite metafactory(MethodHandles.Lookup caller,String name,MethodType factory,
            MethodType sam,MethodHandle impl,MethodType instantiated,String site) throws LambdaConversionException {
        CallSite original=LambdaMetafactory.metafactory(caller,name,factory,sam,impl,instantiated);
        MethodHandleInfo info=caller.revealDirect(impl);
        String link=site+"|"+caller.lookupClass().getName()+"|"+name+"|"+
            factory.toMethodDescriptorString()+"|"+info.getReferenceKind()+"|"+
            info.getDeclaringClass().getName()+"|"+info.getName()+"|"+
            info.getMethodType().toMethodDescriptorString()+"|"+sam.toMethodDescriptorString()+"|"+
            instantiated.toMethodDescriptorString();
        if(!(original instanceof ConstantCallSite))throw new IllegalStateException("unexpected lambda callsite");
        Class<?> result=factory.returnType();
        MethodHandle filter=MethodHandles.insertArguments(RECORD,1,link).asType(MethodType.methodType(result,result));
        return new ConstantCallSite(MethodHandles.filterReturnValue(original.getTarget(),filter));
    }
    public static Object record(Object value,String link){
        String old=LINKS.putIfAbsent(value.getClass(),link);
        if(old!=null && !old.equals(link))throw new IllegalStateException("ambiguous lambda linkage");
        return value;
    }
    public static String describe(Object value){return LINKS.getOrDefault(value.getClass(),"unresolved");}
}
