                            if(name.equals("net/minecraft/util/ClassInstanceMultiMap")){
                                boolean mut=(method.equals("add")||method.equals("remove"))&&desc.equals("(Ljava/lang/Object;)Z");
                                boolean exp=(method.equals("getAllInstances")&&desc.equals("()Ljava/util/List;"))||(method.equals("lithium$getOrCreateAllOfTypeRaw")&&desc.equals("(Ljava/lang/Class;)Ljava/util/List;"))||(method.equals("lithium$replaceCollectionAndGet")&&desc.startsWith("(Ljava/lang/Class;")&&desc.endsWith(")Ljava/util/List;"));
                                if(mut||exp){
                                    report.append(name).append('\t').append("shadow-"+method).append('\t').append(desc).append('\n');
                                    return new MethodVisitor(Opcodes.ASM9,mv){
                                        void sh(String m,String d){super.visitMethodInsn(Opcodes.INVOKESTATIC,HELPER+"$Shadow",m,d,false);}
                                        @Override public void visitCode(){
                                            super.visitCode();super.visitVarInsn(Opcodes.ALOAD,0);
                                            if(mut){super.visitVarInsn(Opcodes.ALOAD,1);sh("beginMutation","(Ljava/lang/Object;Ljava/lang/Object;)V");}
                                            else{super.visitLdcInsn(method);sh("expose","(Ljava/lang/Object;Ljava/lang/String;)V");}
                                        }
                                        @Override public void visitInsn(int op){
                                            if(mut&&op==Opcodes.IRETURN){super.visitInsn(Opcodes.DUP);super.visitVarInsn(Opcodes.ALOAD,0);super.visitVarInsn(Opcodes.ALOAD,1);super.visitLdcInsn(method);sh("endMutation","(ZLjava/lang/Object;Ljava/lang/Object;Ljava/lang/String;)V");}
                                            super.visitInsn(op);
                                        }
                                    };
                                }
                            }
