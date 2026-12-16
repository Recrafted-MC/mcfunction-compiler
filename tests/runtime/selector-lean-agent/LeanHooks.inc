
    private static final String MAP="net/minecraft/util/ClassInstanceMultiMap";
    private static final String QUERY_DESC="(Ljava/util/List;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/world/phys/AABB;Ljava/util/function/Predicate;)V";
    private static final String SCOPE_BODY="fc$ir078$selectorBody";
    private static final String LEAN=HELPER+"$Lean", ACCESS=HELPER+"$MapAccess";
    private static boolean scoped(String name,String method,String desc){
        return SELECTOR.equals(name)&&method.equals("addEntities")&&desc.equals(QUERY_DESC);
    }
    private static void callLean(MethodVisitor mv,String m,String d){
        mv.visitMethodInsn(Opcodes.INVOKESTATIC,LEAN,m,d,false);
    }
    private static void mapInterface(ClassVisitor cv,int version,int access,String name,String signature,String parent,String[] interfaces){
        String[] next=interfaces;
        if(MAP.equals(name)){
            next=java.util.Arrays.copyOf(interfaces,interfaces.length+1);
            next[interfaces.length]=ACCESS;
        }
        cv.visit(version,access,name,signature,parent,next);
    }
    private static void getter(ClassVisitor cv,String method,String field,String desc){
        MethodVisitor mv=cv.visitMethod(Opcodes.ACC_PUBLIC|Opcodes.ACC_FINAL|Opcodes.ACC_SYNTHETIC,method,"()"+desc,null,null);
        mv.visitCode();mv.visitVarInsn(Opcodes.ALOAD,0);mv.visitFieldInsn(Opcodes.GETFIELD,MAP,field,desc);
        mv.visitInsn(desc.equals("Z")?Opcodes.IRETURN:Opcodes.ARETURN);mv.visitMaxs(0,0);mv.visitEnd();
    }
    private static void setter(ClassVisitor cv,String method,String field,String desc){
        MethodVisitor mv=cv.visitMethod(Opcodes.ACC_PUBLIC|Opcodes.ACC_FINAL|Opcodes.ACC_SYNTHETIC,method,"("+desc+")V",null,null);
        mv.visitCode();mv.visitVarInsn(Opcodes.ALOAD,0);mv.visitVarInsn(desc.equals("Z")?Opcodes.ILOAD:Opcodes.ALOAD,1);
        mv.visitFieldInsn(Opcodes.PUTFIELD,MAP,field,desc);mv.visitInsn(Opcodes.RETURN);mv.visitMaxs(0,0);mv.visitEnd();
    }
    private static void mapMembers(ClassVisitor cv){
        cv.visitField(Opcodes.ACC_PRIVATE|Opcodes.ACC_SYNTHETIC|Opcodes.ACC_VOLATILE,"fc$ir078$presence","Ljava/lang/Object;",null,null).visitEnd();
        cv.visitField(Opcodes.ACC_PRIVATE|Opcodes.ACC_SYNTHETIC|Opcodes.ACC_VOLATILE,"fc$ir078$mutating","Z",null,null).visitEnd();
        getter(cv,"fc$slot","fc$ir078$presence","Ljava/lang/Object;");setter(cv,"fc$slot","fc$ir078$presence","Ljava/lang/Object;");
        getter(cv,"fc$busy","fc$ir078$mutating","Z");setter(cv,"fc$busy","fc$ir078$mutating","Z");
        getter(cv,"fc$base","allInstances","Ljava/util/List;");
        getter(cv,"fc$byClass","byClass","Ljava/util/Map;");
        getter(cv,"fc$baseClass","baseClass","Ljava/lang/Class;");
    }
    // The original method body is preserved under a private synthetic name.
    // The wrapper keeps its original call signature and restores nested scope
    // on every normal or exceptional return, without relying on ATHROW sites.
    private static void scopeWrapper(ClassVisitor cv,int access,String signature,String[] exceptions){
        if((access&(Opcodes.ACC_STATIC|Opcodes.ACC_NATIVE|Opcodes.ACC_ABSTRACT|Opcodes.ACC_SYNCHRONIZED))!=0)
            throw new IllegalStateException("unsupported selector scope method flags "+access);
        MethodVisitor mv=cv.visitMethod(access,"addEntities",QUERY_DESC,signature,exceptions);
        Label start=new Label(),end=new Label(),handler=new Label();
        mv.visitCode();
        mv.visitVarInsn(Opcodes.ALOAD,3);callLean(mv,"enter","(Ljava/lang/Object;)Z");mv.visitVarInsn(Opcodes.ISTORE,5);
        mv.visitTryCatchBlock(start,end,handler,null);
        mv.visitLabel(start);
        for(int i=0;i<=4;i++)mv.visitVarInsn(Opcodes.ALOAD,i);
        mv.visitMethodInsn(Opcodes.INVOKESPECIAL,SELECTOR,SCOPE_BODY,QUERY_DESC,false);
        mv.visitLabel(end);
        mv.visitVarInsn(Opcodes.ILOAD,5);callLean(mv,"exit","(Z)V");mv.visitInsn(Opcodes.RETURN);
        mv.visitLabel(handler);
        mv.visitFrame(Opcodes.F_FULL,6,new Object[]{SELECTOR,"java/util/List","net/minecraft/server/level/ServerLevel","net/minecraft/world/phys/AABB","java/util/function/Predicate",Opcodes.INTEGER},1,new Object[]{"java/lang/Throwable"});
        mv.visitVarInsn(Opcodes.ASTORE,6);mv.visitVarInsn(Opcodes.ILOAD,5);callLean(mv,"exit","(Z)V");
        mv.visitVarInsn(Opcodes.ALOAD,6);mv.visitInsn(Opcodes.ATHROW);
        mv.visitMaxs(0,0);mv.visitEnd();
    }
    private static int scopeBodyAccess(int access){
        return (access&~(Opcodes.ACC_PUBLIC|Opcodes.ACC_PROTECTED))|Opcodes.ACC_PRIVATE|Opcodes.ACC_SYNTHETIC;
    }
    private static void markLean(int bit)throws Exception{
        Class.forName(LEAN,true,null).getMethod("installed",int.class).invoke(null,bit);
    }
