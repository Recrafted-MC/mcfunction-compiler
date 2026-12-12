                                    if(section&&owner.equals("net/minecraft/util/ClassInstanceMultiMap")&&m.equals("find")&&d.equals("(Ljava/lang/Class;)Ljava/util/Collection;")){
                                        super.visitInsn(Opcodes.DUP);super.visitVarInsn(Opcodes.ALOAD,0);super.visitFieldInsn(Opcodes.GETFIELD,SECTION,"storage","Lnet/minecraft/util/ClassInstanceMultiMap;");super.visitVarInsn(Opcodes.ALOAD,1);
                                        super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Shadow","observe","(Ljava/util/Collection;Ljava/lang/Object;Ljava/lang/Object;)V",false);
                                        report.append(name).append("\tshadow-native-find\t").append(d).append('\n');
                                    }
