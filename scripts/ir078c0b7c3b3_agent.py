"""Build C3B3 from the existing diagnostic harness without modifying C3B2."""
from pathlib import Path
import ci_typed_ir078c0b as census
import ir078c0b7c3b2_agent as legacy

def replace_once(text, old, new):
    assert text.count(old)==1, ("anchor",old,text.count(old))
    return text.replace(old,new,1)

def prepare(root,src):
    original=census.build_agent
    def build(root,src):
        src=Path(src)
        helper=(src/"IR078SelectorCounters.java").read_text().rstrip()
        kernel=(census.ROOT/"tests/runtime/selector-presence-cost-agent/T0PresenceState.java").read_text()
        kernel=kernel[kernel.index("public final class T0PresenceState"):]
        kernel=replace_once(kernel,"public final class T0PresenceState","public static final class T0PresenceState")
        helper=replace_once(helper,"Active.dump(root);","Active.dump(root);\n                Candidate.dump(root);")
        helper=replace_once(helper,"Path root=Path.of(directory);","Path root=Path.of(directory);\n        Candidate.configureRoot(root);")
        assert helper.endswith("}")
        helper=helper[:-1]+kernel+"\n"+(census.ROOT/"tests/runtime/selector-presence-cost-agent/Candidate.inc").read_text()+"\n}\n"
        (src/"IR078SelectorCounters.java").write_text(helper)

        a=(src/"IR078SelectorAgent.java").read_text()
        a=replace_once(a,"StringBuilder report=new StringBuilder();","StringBuilder report=new StringBuilder();\n                    int[] sites=new int[8];")
        a=replace_once(a,"                        @Override public MethodVisitor visitMethod",'''                        @Override public void visitEnd(){
                            if(name.equals("net/minecraft/util/ClassInstanceMultiMap")){
                                super.visitField(Opcodes.ACC_PUBLIC|Opcodes.ACC_SYNTHETIC|Opcodes.ACC_VOLATILE,"fc$ir078$presence","Ljava/lang/Object;",null,null).visitEnd();
                                super.visitField(Opcodes.ACC_PUBLIC|Opcodes.ACC_SYNTHETIC|Opcodes.ACC_VOLATILE,"fc$ir078$mutating","Z",null,null).visitEnd();
                            }
                            super.visitEnd();
                        }
                        @Override public MethodVisitor visitMethod''')
        a=replace_once(a,"boolean mapHook=mapExposure;",'''boolean mapHook=mapExposure;
                            boolean candidateExposure=mapType&&(mapExposure||method.equals("lithium$getAllOfGroupType"));
                            boolean candidateMutation=mapType&&(method.equals("add")||method.equals("remove"))&&desc.equals("(Ljava/lang/Object;)Z");
                            if(candidateExposure)sites[0]++;
                            if(candidateMutation)sites[method.equals("add")?1:2]++;
                            if(section)sites[3]++;''')
        a=replace_once(a,"&&!mapHook&&!sectionMutation)return mv;","&&!mapHook&&!sectionMutation&&!candidateExposure&&!candidateMutation)return mv;")
        a=replace_once(a,"void call(String method,String desc){",'''boolean rewriteSeen=false;
                                void candidate(String method,String desc){super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Candidate",method,desc,false);}
                                void adding(){super.visitInsn(method.equals("add")?Opcodes.ICONST_1:Opcodes.ICONST_0);}
                                @Override public void visitVarInsn(int opcode,int var){
                                    super.visitVarInsn(opcode,var);
                                    if(candidateMutation&&opcode==Opcodes.ASTORE&&var==1){
                                        if(!rewriteSeen)throw new IllegalStateException("unexpected mutation operand store");
                                        rewriteSeen=false;
                                        sites[method.equals("add")?4:5]++;
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        adding();candidate("operand","(Ljava/lang/Object;Ljava/lang/Object;Z)V");
                                    }
                                }
                                void call(String method,String desc){''')
        a=replace_once(a,"                                    super.visitCode();",'''                                    super.visitCode();
                                    if(candidateExposure){
                                        super.visitVarInsn(Opcodes.ALOAD,0);super.visitLdcInsn(method);
                                        candidate("expose","(Ljava/lang/Object;Ljava/lang/String;)V");
                                    }
                                    if(candidateMutation){
                                        super.visitVarInsn(Opcodes.ALOAD,0);candidate("entry","(Ljava/lang/Object;)V");
                                    }''')
        a=replace_once(a,'HELPER+"$Active","tryReject"','HELPER+"$Candidate","tryReject"')
        anchor='super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","beforeQuery","(Ljava/lang/Object;)V",false);'
        a=replace_once(a,anchor,anchor+'\n                                        super.visitVarInsn(Opcodes.ALOAD,2);candidate("beforeQuery","(Ljava/lang/Object;)V");')
        a=replace_once(a,"@Override public void visitInsn(int opcode){",'''@Override public void visitInsn(int opcode){
                                    if(candidateMutation&&opcode==Opcodes.IRETURN){
                                        sites[method.equals("add")?6:7]++;
                                        super.visitInsn(Opcodes.DUP);super.visitVarInsn(Opcodes.ALOAD,0);
                                        adding();candidate("finish","(ZLjava/lang/Object;Z)V");
                                    }
                                    if(candidateMutation&&opcode==Opcodes.ATHROW){
                                        super.visitVarInsn(Opcodes.ALOAD,0);candidate("abort","(Ljava/lang/Object;)V");
                                    }''')
        anchor="                                    super.visitMethodInsn(opcode,owner,m,d,itf);"
        a=replace_once(a,anchor,'''                                    if(candidateMutation&&owner.equals(name)&&m.startsWith("localvar$")&&m.endsWith("$"+method)&&d.equals("(Ljava/lang/Object;)Ljava/lang/Object;"))
                                        rewriteSeen=true;
'''+anchor)
        anchor='super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Active","observe","(Ljava/util/Collection;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V",false);'
        a=replace_once(a,anchor,anchor+'''
                                        super.visitInsn(Opcodes.DUP);
                                        super.visitVarInsn(Opcodes.ALOAD,0);
                                        super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");
                                        super.visitVarInsn(Opcodes.ALOAD,1);
                                        candidate("observe","(Ljava/util/Collection;Ljava/lang/Object;Ljava/lang/Object;)V");''')
        a=replace_once(a,"                    byte[] result=report.length()==0?bytes:writer.toByteArray();",'''                    boolean cm=name.equals("net/minecraft/util/ClassInstanceMultiMap");
                    boolean cs=name.equals(SECTION);
                    if(cm&&(sites[0]!=5||sites[1]!=1||sites[2]!=1||sites[4]!=1||sites[5]!=1||sites[6]!=1||sites[7]!=1))
                        throw new IllegalStateException("C3B3 map hook contract "+java.util.Arrays.toString(sites));
                    if(cs&&sites[3]!=1)throw new IllegalStateException("C3B3 typed section contract "+java.util.Arrays.toString(sites));
                    byte[] result=report.length()==0?bytes:writer.toByteArray();
                    if(cm||cs){
                        Files.writeString(root.resolve("candidate-transforms.tsv"),name+"\\t"+java.util.Arrays.toString(sites)+"\\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);
                        Class.forName(HELPER+"$Candidate",true,null).getMethod("installed",int.class).invoke(null,cm?1:2);
                    }''')
        (src/"IR078SelectorAgent.java").write_text(a)
        return original(root,src)
    census.build_agent=build
    try:return legacy.prepare(root,src)
    finally:census.build_agent=original
