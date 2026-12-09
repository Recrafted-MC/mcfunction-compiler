import java.lang.instrument.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.jar.JarFile;
import ir0.selectorx.asm.*;

/** Transform only actual post-loader definitions, preserve original frame layout. */
public final class IR078SelectorAgent {
    private static final String HELPER="IR078SelectorCounters";
    private static final String SELECTOR="net/minecraft/commands/arguments/selector/EntitySelector";
    private static final String PARSER=SELECTOR+"Parser";
    private static final String LOOKUP="net/minecraft/world/level/entity/EntityLookup";
    public static void premain(String args,Instrumentation inst)throws Exception{
        String[] paths=args.split(";",2);
        Path root=Path.of(paths[0]).resolve(Long.toString(ProcessHandle.current().pid()));
        Files.createDirectories(root);
        inst.appendToBootstrapClassLoaderSearch(new JarFile(paths[1]));
        Class.forName(HELPER,true,null).getMethod("configure",String.class).invoke(null,root.toString());
        inst.addTransformer(new ClassFileTransformer(){
            @Override public byte[] transform(ClassLoader loader,String name,Class<?> redef,ProtectionDomain domain,byte[] bytes){
                if(!SELECTOR.equals(name)&&!PARSER.equals(name)&&!LOOKUP.equals(name))return null;
                try{
                    var reader=new ClassReader(bytes);var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
                    StringBuilder report=new StringBuilder();
                    reader.accept(new ClassVisitor(Opcodes.ASM9,writer){
                        @Override public MethodVisitor visitMethod(int access,String method,String desc,String sig,String[] exceptions){
                            MethodVisitor mv=super.visitMethod(access,method,desc,sig,exceptions);
                            boolean query=SELECTOR.equals(name)&&method.equals("addEntities")&&desc.equals("(Ljava/util/List;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/world/phys/AABB;Ljava/util/function/Predicate;)V");
                            boolean parse=PARSER.equals(name)&&method.equals("parse")&&desc.equals("()L"+SELECTOR+";");
                            boolean routing=LOOKUP.equals(name)&&method.equals("bellows_getTaggedEntities");
                            boolean collection=LOOKUP.equals(name)&&method.equals("bellows_getEntities")&&desc.startsWith("(Ljava/util/Collection;");
                            boolean nativeRoute=LOOKUP.equals(name)&&method.equals("getEntities")&&desc.endsWith(")V");
                            boolean handler=SELECTOR.equals(name)&&method.contains("bellows")&&method.endsWith("$addEntities");
                            if(!query&&!parse&&!routing&&!collection&&!nativeRoute&&!handler)return mv;
                            report.append(name).append('\t').append(method).append('\t').append(desc).append('\n');
                            return new MethodVisitor(Opcodes.ASM9,mv){
                                void call(String method,String desc){super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER,method,desc,false);}
                                @Override public void visitCode(){
                                    super.visitCode();
                                    if(query){
                                        super.visitVarInsn(Opcodes.ALOAD,0);super.visitVarInsn(Opcodes.ALOAD,3);
                                        super.visitVarInsn(Opcodes.ALOAD,1);super.visitVarInsn(Opcodes.ALOAD,4);
                                        call("begin","(Ljava/lang/Object;Ljava/lang/Object;Ljava/util/List;Ljava/util/function/Predicate;)Ljava/util/function/Predicate;");
                                        super.visitVarInsn(Opcodes.ASTORE,4);
                                    }
                                    if(parse){super.visitVarInsn(Opcodes.ALOAD,0);call("parseBegin","(Ljava/lang/Object;)V");}
                                    if(routing||nativeRoute){super.visitInsn(routing?Opcodes.ICONST_1:Opcodes.ICONST_0);call("route","(Z)V");}
                                    if(collection){super.visitVarInsn(Opcodes.ALOAD,1);call("collection","(Ljava/util/Collection;)V");}
                                }
                                @Override public void visitInsn(int opcode){
                                    if(query&&opcode==Opcodes.RETURN){
                                        super.visitVarInsn(Opcodes.ALOAD,1);super.visitVarInsn(Opcodes.ALOAD,4);
                                        call("end","(Ljava/util/List;Ljava/util/function/Predicate;)V");
                                    }
                                    if(parse&&opcode==Opcodes.ARETURN){
                                        super.visitInsn(Opcodes.DUP);super.visitVarInsn(Opcodes.ALOAD,0);
                                        call("remember","(Ljava/lang/Object;Ljava/lang/Object;)V");
                                    }
                                    super.visitInsn(opcode);
                                }
                                @Override public void visitMethodInsn(int opcode,String owner,String m,String d,boolean itf){
                                    if((query||handler)&&owner.equals("net/minecraft/server/level/ServerLevel")&&m.equals("getEntities")&&d.contains("Lnet/minecraft/world/phys/AABB;")){
                                        super.visitInsn(handler?Opcodes.ICONST_1:Opcodes.ICONST_0);call("spatialCall","(Z)V");
                                        report.append(name).append("\tspatial-callsite\t").append(method).append('\n');
                                    }
                                    super.visitMethodInsn(opcode,owner,m,d,itf);
                                    if(collection&&m.equals("next")&&owner.equals("java/util/Iterator")&&d.equals("()Ljava/lang/Object;")){
                                        call("visit","()V");report.append(name).append("\tcollection-iterator-next\t").append(d).append('\n');
                                    }
                                }
                            };
                        }
                    },0);
                    byte[] result=writer.toByteArray();
                    String basename=name.substring(name.lastIndexOf('/')+1);
                    Files.write(root.resolve(basename+".effective.class"),bytes);
                    Files.write(root.resolve(basename+".instrumented.class"),result);
                    Files.writeString(root.resolve("transforms.tsv"),report.toString(),StandardOpenOption.CREATE,StandardOpenOption.APPEND);
                    return result;
                }catch(Throwable e){try{Files.writeString(root.resolve("transform-errors"),name+" "+e+"\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);}catch(Exception ignored){}return null;}
            }
        },false);
    }
}
