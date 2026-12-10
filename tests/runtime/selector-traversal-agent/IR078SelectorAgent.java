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
    private static final String E="net/minecraft/world/level/entity/";
    private static final String SECTION=E+"EntitySection", STORAGE=E+"EntitySectionStorage";
    private static final String MANAGER=E+"PersistentEntitySectionManager", CALLBACK=MANAGER+"$Callback";
    private static final java.util.Set<String> AUDIT=java.util.Set.of(SECTION,STORAGE,MANAGER,CALLBACK,
        E+"LevelEntityGetterAdapter",E+"Visibility","net/minecraft/util/ClassInstanceMultiMap",
        "net/minecraft/server/level/ServerLevel","net/minecraft/world/entity/Entity",
        "net/minecraft/server/commands/TagCommand");
    public static void premain(String args,Instrumentation inst)throws Exception{
        String[] paths=args.split(";",2);
        Path root=Path.of(paths[0]).resolve(Long.toString(ProcessHandle.current().pid()));
        Files.createDirectories(root);
        inst.appendToBootstrapClassLoaderSearch(new JarFile(paths[1]));
        Class.forName(HELPER,true,null).getMethod("configure",String.class).invoke(null,root.toString());
        inst.addTransformer(new ClassFileTransformer(){
            @Override public byte[] transform(ClassLoader loader,String name,Class<?> redef,ProtectionDomain domain,byte[] bytes){
                if(!SELECTOR.equals(name)&&!PARSER.equals(name)&&!LOOKUP.equals(name)&&!AUDIT.contains(name))return null;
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
                            boolean section=SECTION.equals(name)&&method.equals("getEntities")&&desc.startsWith("(L"+E+"EntityTypeTest;Lnet/minecraft/world/phys/AABB;");
                            boolean walk=STORAGE.equals(name)&&method.equals("forEachAccessibleNonEmptySection")&&desc.startsWith("(Lnet/minecraft/world/phys/AABB;");
                            boolean lifecycle=(SECTION.equals(name)&&java.util.Set.of("add","remove","updateChunkStatus").contains(method))
                                ||(STORAGE.equals(name)&&java.util.Set.of("createSection","remove").contains(method))
                                ||(CALLBACK.equals(name)&&java.util.Set.of("onMove","onRemove","updateStatus").contains(method))
                                ||(LOOKUP.equals(name)&&java.util.Set.of("add","remove","bellows_addEntityToTagMap","bellows_removeEntityFromTagMap").contains(method));
                            boolean cacheBuild=name.equals("net/minecraft/util/ClassInstanceMultiMap")&&method.equals("createAllOfType")&&desc.equals("(Ljava/lang/Class;)Ljava/util/Collection;");
                            if(!query&&!parse&&!routing&&!collection&&!nativeRoute&&!handler&&!section&&!walk&&!lifecycle&&!cacheBuild)return mv;
                            report.append(name).append('\t').append(method).append('\t').append(desc).append('\n');
                            return new MethodVisitor(Opcodes.ASM9,mv){
                                void call(String method,String desc){super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER,method,desc,false);}
                                @Override public void visitCode(){
                                    super.visitCode();
                                    if(section){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,SECTION,"size","()I",false);
                                        call("section","(I)V");
                                    }
                                    if(walk)call("storageWalk","()V");
                                    if(cacheBuild)call("classCacheBuild","()V");
                                    if(lifecycle){
                                        super.visitLdcInsn(name.substring(name.lastIndexOf('/')+1)+"."+method);
                                        call("lifecycle","(Ljava/lang/String;)V");
                                    }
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
                                    if(section&&owner.equals("net/minecraft/util/ClassInstanceMultiMap")&&m.equals("find")&&d.equals("(Ljava/lang/Class;)Ljava/util/Collection;")){
                                        super.visitInsn(Opcodes.DUP);call("classCollection","(Ljava/util/Collection;)V");
                                        report.append(name).append("\ttyped-class-find\t").append(d).append('\n');
                                    }
                                    if((section||cacheBuild)&&owner.equals("java/util/Iterator")&&m.equals("next")&&d.equals("()Ljava/lang/Object;")){
                                        call(section?"nativeVisit":"classCacheVisit","()V");
                                        report.append(name).append(section?"\ttyped-iterator-next\t":"\tcache-iterator-next\t").append(d).append('\n');
                                    }
                                    if(section&&owner.equals(E+"EntityTypeTest")&&m.equals("tryCast")&&d.equals("(Ljava/lang/Object;)Ljava/lang/Object;")){
                                        super.visitInsn(Opcodes.DUP);call("typeResult","(Ljava/lang/Object;)V");
                                        report.append(name).append("\ttyped-type-test\t").append(d).append('\n');
                                    }
                                    if(section&&owner.equals("net/minecraft/world/phys/AABB")&&m.equals("intersects")&&d.equals("(Lnet/minecraft/world/phys/AABB;)Z")){
                                        super.visitInsn(Opcodes.DUP);call("boxResult","(Z)V");
                                        report.append(name).append("\ttyped-aabb-intersect\t").append(d).append('\n');
                                    }
                                    if(section&&owner.equals("net/minecraft/util/AbortableIterationConsumer")&&m.equals("accept")&&d.equals("(Ljava/lang/Object;)Lnet/minecraft/util/Continuation;")){
                                        call("nativeConsumer","()V");
                                        report.append(name).append("\ttyped-consumer\t").append(d).append('\n');
                                    }
                                    if(section&&owner.equals("net/minecraft/util/Continuation")&&m.equals("shouldAbort")&&d.equals("()Z")){
                                        super.visitInsn(Opcodes.DUP);call("abortResult","(Z)V");
                                        report.append(name).append("\ttyped-abort-test\t").append(d).append('\n');
                                    }
                                    if(collection&&m.equals("next")&&owner.equals("java/util/Iterator")&&d.equals("()Ljava/lang/Object;")){
                                        call("visit","()V");report.append(name).append("\tcollection-iterator-next\t").append(d).append('\n');
                                    }
                                }
                            };
                        }
                    },0);
                    byte[] result=report.length()==0?bytes:writer.toByteArray();
                    String basename=name.substring(name.lastIndexOf('/')+1);
                    Files.write(root.resolve(basename+".effective.class"),bytes);
                    Files.write(root.resolve(basename+".instrumented.class"),result);
                    Files.writeString(root.resolve("transforms.tsv"),report.toString(),StandardOpenOption.CREATE,StandardOpenOption.APPEND);
                    return report.length()==0?null:result;
                }catch(Throwable e){try{Files.writeString(root.resolve("transform-errors"),name+" "+e+"\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);}catch(Exception ignored){}return null;}
            }
        },false);
    }
}
