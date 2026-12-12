from pathlib import Path
import ci_typed_ir078c0b as census

def prepare(root,src):
    arch=root/"tests/runtime/selector-architecture-agent"
    src.mkdir(parents=True,exist_ok=True)
    helper=(arch/"IR078SelectorCounters.java").read_text()
    helper=helper.replace('private static String phase="capture";','private static volatile String phase="capture";')
    helper=helper.replace('TRACES.add(enc(q.selector)+',r'TRACES.add(phase+"\t"+enc(q.selector)+')
    helper=helper.replace(r'new StringBuilder("selector_b64\tbox_b64',r'new StringBuilder("phase\tselector_b64\tbox_b64')
    helper=helper.replace(r'Files.writeString(root.resolve("query-trace.tsv"),"selector_b64\tbox_b64',r'Files.writeString(root.resolve("query-trace.tsv"),"phase\tselector_b64\tbox_b64')
    helper=helper.replace('SCOPES.get().pop();active--;','Active.queryEnd();SCOPES.get().pop();active--;')
    done=r'Files.writeString(root.resolve("capture-done"),"done\n");'
    if done not in helper: raise AssertionError("counter completion hook missing")
    helper=helper.replace(done,'Active.dump(root);\n                '+done)
    helper=helper.rstrip()
    if not helper.endswith("}"): raise AssertionError("counter class terminator missing")
    helper=helper[:-1]+(src/"Active.inc").read_text()+"\n}\n"

    agent=(arch/"IR078SelectorAgent.java").read_text()
    guard='                            if(!query&&!parse&&!routing&&!collection&&!nativeRoute&&!handler&&!section&&!walk&&!lifecycle)return mv;'
    if guard not in agent: raise AssertionError("agent method filter changed")
    flags="""                            boolean mapType=name.equals("net/minecraft/util/ClassInstanceMultiMap");
                            boolean mapExposure=mapType&&(method.equals("getAllInstances")||method.equals("lithium$getOrCreateAllOfTypeRaw")||method.equals("lithium$replaceCollectionAndGet"));
                            boolean mapHook=mapExposure;
                            boolean sectionMutation=name.equals(SECTION)&&((method.equals("add")&&desc.equals("(Lnet/minecraft/world/level/entity/EntityAccess;)V"))||(method.equals("remove")&&desc.equals("(Lnet/minecraft/world/level/entity/EntityAccess;)Z")));
"""
    agent=agent.replace(guard,flags+guard.replace("&&!lifecycle","&&!lifecycle&&!mapHook&&!sectionMutation"))

    # Inject the level-aware control hook before the existing selector scope begins.
    vc=agent.index("@Override public void visitCode()")
    qpos=agent.index("                                    if(query){",vc)
    agent=agent[:qpos]+"""                                    if(query){
                                        super.visitVarInsn(Opcodes.ALOAD,2);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","beforeQuery","(Ljava/lang/Object;)V",false);
                                    }
"""+agent[qpos:]

    old="""                                    if(section){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,SECTION,"size","()I",false);
                                        call("section","(I)V");
                                    }"""
    new="""                                    if(section){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,SECTION,"size","()I",false);
                                        call("section","(I)V");
                                        Label nativeSection=new Label();
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","tryReject","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Z",false);
                                        super.visitJumpInsn(Opcodes.IFEQ,nativeSection);
                                        super.visitFieldInsn(Opcodes.GETSTATIC,"net/minecraft/util/Continuation","CONTINUE","Lnet/minecraft/util/Continuation;");
                                        super.visitInsn(Opcodes.ARETURN);
                                        super.visitLabel(nativeSection);
                                        // The method keeps existing stack-map frames (COMPUTE_MAXS only).
                                        // This new target has the unchanged entry locals and an empty stack.
                                        super.visitFrame(Opcodes.F_SAME,0,null,0,null);
                                    }"""
    if old not in agent: raise AssertionError("typed section entry block missing")
    agent=agent.replace(old,new,1)

    walk="                                    if(walk)call("
    pos=agent.index(walk)
    map_code="""                                    if(mapHook){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","expose","(Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
                                    if(sectionMutation){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","beginMutation","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
"""
    agent=agent[:pos]+map_code+agent[pos:]

    insn=agent.index("@Override public void visitInsn(int opcode){")
    insn_end=insn+len("@Override public void visitInsn(int opcode){")
    mutation_code="""
                                    if(sectionMutation&&method.equals("add")&&opcode==Opcodes.RETURN){
                                        super.visitInsn(Opcodes.ICONST_1);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","endMutation","(ZLjava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
                                    if(sectionMutation&&method.equals("remove")&&opcode==Opcodes.IRETURN){
                                        super.visitInsn(Opcodes.DUP);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","endMutation","(ZLjava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
                                    if(sectionMutation&&opcode==Opcodes.ATHROW){
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","abortMutation","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
"""
    agent=agent[:insn_end]+mutation_code+agent[insn_end:]

    mi=agent.index("@Override public void visitMethodInsn")
    callpos=agent.index("                                    super.visitMethodInsn(opcode,owner,m,d,itf);",mi)
    callend=callpos+len("                                    super.visitMethodInsn(opcode,owner,m,d,itf);")
    native_code="""
                                    if(section&&owner.equals("net/minecraft/util/ClassInstanceMultiMap")&&m.equals("find")&&d.equals("(Ljava/lang/Class;)Ljava/util/Collection;")){
                                        super.visitInsn(Opcodes.DUP);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","observe","(Ljava/util/Collection;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V",false);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeFind","()V",false);
                                    }
                                    if(section&&owner.equals("net/minecraft/world/level/entity/EntityTypeTest")&&m.equals("tryCast"))super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeTryCast","()V",false);
                                    if(section&&owner.equals("net/minecraft/world/phys/AABB")&&m.equals("intersects")&&d.equals("(Lnet/minecraft/world/phys/AABB;)Z"))super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeAabb","()V",false);
                                    if(section&&owner.equals("net/minecraft/util/AbortableIterationConsumer")&&m.equals("accept"))super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeAccept","()V",false);
                                    if(section&&owner.equals("net/minecraft/util/Continuation")&&m.equals("shouldAbort"))super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeAbortCheck","()V",false);
                                    if(section&&owner.equals("java/util/Iterator")&&m.equals("next"))super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","nativeNext","()V",false);
"""
    agent=agent[:callend]+native_code+agent[callend:]
    (src/"IR078SelectorCounters.java").write_text(helper)
    (src/"IR078SelectorAgent.java").write_text(agent)
    return census.build_agent(root,src)
