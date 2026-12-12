from pathlib import Path
import ci_typed_ir078c0b as census

def prepare(root, src):
    arch=root/"tests/runtime/selector-architecture-agent"
    src.mkdir(parents=True,exist_ok=True)
    helper=(arch/"IR078SelectorCounters.java").read_text()
    helper=helper.replace('private static String phase="capture";','private static volatile String phase="capture";')
    helper=helper.replace('TRACES.add(enc(q.selector)+','TRACES.add(phase+"\\\\t"+enc(q.selector)+')
    helper=helper.replace('new StringBuilder("selector_b64\\\\tspatial','new StringBuilder("phase\\\\tselector_b64\\\\tspatial')
    helper=helper.replace('SCOPES.get().pop();active--;','Active.queryEnd();SCOPES.get().pop();active--;')
    done='Files.writeString(root.resolve("capture-done"),"done\\\\n");'
    if done not in helper: raise AssertionError("counter completion hook missing")
    helper=helper.replace(done,'Active.dump(root);\\n                '+done)
    helper=helper.rstrip()
    if not helper.endswith("}"): raise AssertionError("counter class terminator missing")
    helper=helper[:-1]+(src/"Active.inc").read_text()+"\\n}\\n"

    agent=(arch/"IR078SelectorAgent.java").read_text()
    guard='                            if(!query&&!parse&&!routing&&!collection&&!nativeRoute&&!handler&&!section&&!walk&&!lifecycle)return mv;'
    if guard not in agent: raise AssertionError("agent filter changed")
    flags="""                            boolean mapType=name.equals("net/minecraft/util/ClassInstanceMultiMap");
                            boolean mapMutation=mapType&&(method.equals("add")||method.equals("remove"))&&desc.equals("(Ljava/lang/Object;)Z");
                            boolean mapExposure=mapType&&(method.equals("getAllInstances")||method.equals("lithium$getOrCreateAllOfTypeRaw")||method.equals("lithium$replaceCollectionAndGet"));
                            boolean mapHook=mapMutation||mapExposure;
"""
    agent=agent.replace(guard,flags+guard.replace("&&!lifecycle","&&!lifecycle&&!mapHook"))
    query_needle="                                if(query){\\n                                    super.visitVarInsn(ALOAD,0);"
    query_code="""                                if(query){
                                    super.visitVarInsn(ALOAD,2);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","beforeQuery","(Ljava/lang/Object;)V",false);
                                }
"""
    if query_needle not in agent: raise AssertionError("query entry hook missing")
    agent=agent.replace(query_needle,query_code+query_needle,1)
    section_old="""                                if(section){
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitMethodInsn(INVOKEVIRTUAL,SECTION,"size","()I",false);
                                    call("section","(I)V");
                                }"""
    section_new="""                                if(section){
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitMethodInsn(INVOKEVIRTUAL,SECTION,"size","()I",false);
                                    call("section","(I)V");
                                    Label nativeSection=new Label();
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitFieldInsn(GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                    super.visitVarInsn(ALOAD,1);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","tryReject","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Z",false);
                                    super.visitJumpInsn(IFEQ,nativeSection);
                                    super.visitFieldInsn(GETSTATIC,"net/minecraft/util/Continuation","CONTINUE","Lnet/minecraft/util/Continuation;");
                                    super.visitInsn(ARETURN);
                                    super.visitLabel(nativeSection);
                                }"""
    if section_old not in agent: raise AssertionError("typed section hook missing")
    agent=agent.replace(section_old,section_new,1)
    walk_needle="                                if(walk){"
    map_code="""                                if(mapHook){
                                    super.visitVarInsn(ALOAD,0);
                                    if(mapMutation){
                                        super.visitVarInsn(ALOAD,1);
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","beginMutation","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }else{
                                        super.visitLdcInsn(method);
                                        super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","expose","(Ljava/lang/Object;Ljava/lang/String;)V",false);
                                    }
                                }
"""
    if walk_needle not in agent: raise AssertionError("map entry hook missing")
    agent=agent.replace(walk_needle,map_code+walk_needle,1)
    insn_old="""                            @Override public void visitInsn(int opcode){
                                if(query&&(opcode==IRETURN||opcode==ARETURN))call("end","(Ljava/lang/Object;)V");"""
    insn_new="""                            @Override public void visitInsn(int opcode){
                                if(mapMutation&&opcode==IRETURN){
                                    super.visitInsn(DUP);
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitVarInsn(ALOAD,1);
                                    super.visitLdcInsn(method);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","endMutation","(ZLjava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                }
                                if(mapMutation&&opcode==ATHROW){
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitVarInsn(ALOAD,1);
                                    super.visitLdcInsn(method);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","abortMutation","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V",false);
                                }
                                if(query&&(opcode==IRETURN||opcode==ARETURN))call("end","(Ljava/lang/Object;)V");"""
    if insn_old not in agent: raise AssertionError("mutation return hook missing")
    agent=agent.replace(insn_old,insn_new,1)
    method_needle='                                super.visitMethodInsn(opcode,owner,m,d,itf);\\n                                if(collection&&m.equals("next")'
    method_code="""                                super.visitMethodInsn(opcode,owner,m,d,itf);
                                if(section&&owner.equals("net/minecraft/util/ClassInstanceMultiMap")&&m.equals("find")&&d.equals("(Ljava/lang/Class;)Ljava/util/Collection;")){
                                    super.visitInsn(DUP);
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitFieldInsn(GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                    super.visitVarInsn(ALOAD,1);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","observe","(Ljava/util/Collection;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V",false);
                                    super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeFind","()V",false);
                                }
                                if(section&&owner.equals("net/minecraft/world/level/entity/EntityTypeTest")&&m.equals("tryCast"))super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeTryCast","()V",false);
                                if(section&&owner.equals("net/minecraft/world/phys/AABB")&&m.equals("intersects")&&d.equals("(Lnet/minecraft/world/phys/AABB;)Z"))super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeAabb","()V",false);
                                if(section&&owner.equals("net/minecraft/util/AbortableIterationConsumer")&&m.equals("accept"))super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeAccept","()V",false);
                                if(section&&owner.equals("net/minecraft/util/Continuation")&&m.equals("shouldAbort"))super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeAbortCheck","()V",false);
                                if(section&&owner.equals("java/util/Iterator")&&m.equals("next"))super.visitMethodInsn(INVOKESTATIC,HELPER+"$Active","nativeNext","()V",false);
                                if(collection&&m.equals("next")"""
    if method_needle not in agent: raise AssertionError("native method counters hook missing")
    agent=agent.replace(method_needle,method_code,1)
    (src/"IR078SelectorCounters.java").write_text(helper)
    (src/"IR078SelectorAgent.java").write_text(agent)
    return census.build_agent(root,src)
