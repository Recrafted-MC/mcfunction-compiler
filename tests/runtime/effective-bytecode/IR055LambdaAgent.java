import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.jar.JarFile;
import jdk.internal.org.objectweb.asm.*;

/** Diagnostic-only: intercept selected standard LambdaMetafactory links.
 * Preserve original implementation handle and returned object; add an identity witness. */
public final class IR055LambdaAgent {
    public static void premain(String helper,Instrumentation inst) throws Exception {
        inst.appendToBootstrapClassLoaderSearch(new JarFile(helper));
        Class.forName("ir055.IR055Bootstrap",true,null);
        inst.addTransformer(new ClassFileTransformer(){
            @Override public byte[] transform(ClassLoader loader,String name,Class<?> redef,ProtectionDomain domain,byte[] bytes){
                if(name==null || !wanted(name))return null;
                ClassReader reader=new ClassReader(bytes);
                ClassWriter writer=new ClassWriter(reader,0);
                final int[] changes={0};
                reader.accept(new ClassVisitor(Opcodes.ASM9,writer){
                    @Override public MethodVisitor visitMethod(int access,String method,String desc,String sig,String[] exceptions){
                        MethodVisitor mv=super.visitMethod(access,method,desc,sig,exceptions);
                        return new MethodVisitor(Opcodes.ASM9,mv){
                            int ordinal;
                            @Override public void visitInvokeDynamicInsn(String n,String d,Handle bsm,Object... args){
                                int i=ordinal++;
                                if(bsm.getOwner().equals("java/lang/invoke/LambdaMetafactory") &&
                                   bsm.getName().equals("metafactory") && args.length==3){
                                    String bd=bsm.getDesc().replace(")Ljava/lang/invoke/CallSite;","Ljava/lang/String;)Ljava/lang/invoke/CallSite;");
                                    Handle h=new Handle(Opcodes.H_INVOKESTATIC,"ir055/IR055Bootstrap","metafactory",bd,false);
                                    Object[] next={args[0],args[1],args[2],name+"#"+method+desc+"@"+i};
                                    changes[0]++;
                                    super.visitInvokeDynamicInsn(n,d,h,next);
                                }else super.visitInvokeDynamicInsn(n,d,bsm,args);
                            }
                        };
                    }
                },0);
                return changes[0]==0?null:writer.toByteArray();
            }
        });
    }
    private static boolean wanted(String n){
        return n.startsWith("net/minecraft/server/commands/") ||
               n.startsWith("net/minecraft/commands/arguments/") ||
               n.equals("net/minecraft/util/Util") ||
               n.equals("net/minecraft/Util") ||
               n.startsWith("net/minecraft/server/permissions/");
    }
}
