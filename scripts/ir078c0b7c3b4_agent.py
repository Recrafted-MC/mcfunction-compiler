"""Generate the oracle build and the diagnostic-free timing build from the same Lean.inc."""
import hashlib
from pathlib import Path
import ci_typed_ir078c0b as census
import ir078c0b7c3b3_agent as prior
from ir078c0b7c3b3_agent import replace_once as once

SOURCE=census.ROOT/"tests/runtime/selector-lean-agent"
CANDIDATE=census.ROOT/"tests/runtime/selector-presence-cost-agent"

def core():
    return (SOURCE/"Lean.inc").read_text()

def kernel():
    k=(CANDIDATE/"T0PresenceState.java").read_text()
    k=k[k.index("public final class T0PresenceState"):]
    return once(k,"public final class T0PresenceState","public static final class T0PresenceState")

def methods(s,start,end,body):
    a=s.index(start);b=s.index(end,a+len(start))
    return s[:a]+body+"\n"+s[b:]

def diagnostic_candidate(s):
    s=once(s,"static final Object BUILDING=new Object();","static final Object BUILDING=Lean.BUILDING;")
    s=methods(s,"        static final ClassValue<Field[]> OWN=","        record View", "")
    s=methods(s,"        static Object slot(Object map)","        static void failMap",'''        static Object slot(Object map)throws Exception{return Lean.slot(map);}
        static void slot(Object map,Object value)throws Exception{Lean.slot(map,value);}
        static boolean busy(Object map)throws Exception{return Lean.busy(map);}
        static void busy(Object map,boolean value)throws Exception{Lean.busy(map,value);}
        static void disable(Object map)throws Exception{Lean.disable(map);}''')
    # Independent Active oracle/fixture resolver is retained. Lean uses its own
    # cached identity registry, ClassValue checks and method handle.
    s=methods(s,"        public static void expose(Object map,String method)","        public static void entry(Object map)",'''        public static void expose(Object map,String method){
            Lean.expose(map);
            metric("exposure_"+method);
            if(!enabled)metric("exposure_before_capture");
            if(!Active.campaignPhase())metric("exposure_outside_legacy_phase");
        }''')
    s=methods(s,"        public static void entry(Object map)","        /** Called after Lithium",'''        public static void entry(Object map){
            synchronized(map){
                try{
                    if(busy(map)||slot(map)==BUILDING)metric("reentrant_or_abandoned");
                    else if(slot(map) instanceof T0PresenceState x&&x.owner!=Thread.currentThread())metric("foreign_mutation");
                    Lean.entry(map);
                }catch(Throwable e){failMap(map,"entry",e);}
            }
        }''')
    s=methods(s,"        public static void operand(Object map","        public static void finish(boolean changed",'''        public static void operand(Object map,Object entity,boolean adding){
            Object actual=Lean.operand(map,entity,adding);
            if(actual!=null&&actual!=entity)metric("equal_id_distinct_operand");
        }''')
    s=methods(s,"        public static void finish(boolean changed","        public static void abort(Object map)",'''        public static void finish(boolean changed,Object map,boolean adding){
            synchronized(map){
                try{
                    Object before=slot(map);
                    Lean.finish(changed,map,adding);
                    Object s=slot(map);
                    if(before instanceof T0PresenceState&&valid(s)){
                        if(!reconcile((T0PresenceState)s,view(map))){
                            disable(map);error("mutation census",new AssertionError("lean counts diverged"));
                        }else{
                            metric("mutation_reconciled");
                            if(!fixtureMode)metric(changed?(adding?"live_add":"live_remove"):"live_noop");
                        }
                    }else if(s==null)metric("cold_mutation");
                }catch(Throwable e){failMap(map,"finish",e);}
            }
        }''')
    s=methods(s,"        public static void abort(Object map)","        static void materialize",'''        public static void abort(Object map){Lean.abort(map);metric("explicit_exception");}''')
    s=methods(s,"        static void materialize(Object map","        public static void observe",'''        static void materialize(Object map,Collection<?> actual)throws Exception{
            if(slot(map)!=null||busy(map))return;
            Lean.materialize(map,actual);
            if(valid(slot(map)))metric("materialized");else metric("build_unsupported");
        }''')
    s=methods(s,"        public static void observe(Collection<?> actual","        static boolean decide",'''        public static void observe(Collection<?> actual,Object map,Object test){
            Query q=current();
            try{
                Object old=slot(map);
                Lean.observe(actual,map,test);
                if(old==null&&slot(map)!=null){
                    if(valid(slot(map)))metric("materialized");else metric("build_unsupported");
                }
                if(q==null||!q.spatial||installed!=3||!healthy)return;
                if(!Lean.inScope()){error("scope",new AssertionError("missing lean scope on native find"));return;}
                if(phase.startsWith("active_"))metric("native_find");
                synchronized(map){
                    if(Active.exactTest(test)!=Lean.eligible(map,test)){error("eligibility",new AssertionError("exact-test gate mismatch"));return;}
                    if(!Lean.eligible(map,test))return;
                    Object state=slot(map);
                    if(valid(state)&&!busy(map)&&!reconcile((T0PresenceState)state,view(map))){
                        disable(map);
                        if(phase.equals("active_bypass_typed")&&Active.bypassMap!=null&&Active.bypassMap.get()==map)
                            metric("legacy_bypass_detected_on_find");
                        else error("native find census",new AssertionError("lean state diverged"));
                    }
                }
            }catch(Throwable e){failMap(map,"observe",e);}
        }''')
    s=once(s,"boolean proposed=v!=null&&T0PresenceState.mayReject(s,test,v.base,v.alias,v.typed);","boolean proposed=Lean.propose(map,test);")
    s=once(s,"            Active.tryReject(section,map,test);\n            Query q=current();",'''            Active.tryReject(section,map,test);
            Query q=current();
            if(q!=null&&q.spatial!=Lean.inScope()){error("scope",new AssertionError("lean spatial scope differs from diagnostic"));return false;}''')
    s=once(s,"if(installed!=3||!healthy){metric(\"inactive_guard\");return false;}","if(installed!=3||!healthy||!Lean.ready()){metric(\"inactive_guard\");return false;}")
    s=once(s,"if(!Active.exactTest(test)){metric(\"non_exact_fallback\");return false;}","if(Active.exactTest(test)!=Lean.eligible(map,test)){error(\"eligibility\",new AssertionError(\"exact-test gate mismatch\"));return false;}\n                    if(!Lean.eligible(map,test)){metric(\"non_exact_fallback\");return false;}")
    s=once(s,'            totals.put("healthy",healthy?1L:0L);','            totals.put("healthy",healthy&&Lean.healthy?1L:0L);\n            totals.put("lean_installed_mask",(long)Lean.installed);')
    # Reuse the fixture's outside-phase checks and add an actual nested scope witness.
    s=once(s,'                metric("fixture_building_invalidation");','''                metric("fixture_building_invalidation");
                boolean outer=Lean.inScope();
                boolean prev=Lean.enter(null);
                require(!Lean.inScope(),"nested nonspatial did not mask scope");
                boolean inner=Lean.enter(new Object());
                require(Lean.inScope(),"nested spatial scope absent");
                Lean.exit(inner);require(!Lean.inScope(),"nested restore failed");
                Lean.exit(prev);require(Lean.inScope()==outer,"outer scope not restored");
                metric("fixture_nested_scope");''')
    return s

def prepare(root,src):
    original=census.build_agent
    def build(root,src):
        src=Path(src)
        helper=(src/"IR078SelectorCounters.java").read_text().rstrip()
        start=helper.index("    /**\n     * Qualification adapter.")
        candidate=helper[start:-1]
        helper=helper[:start]+diagnostic_candidate(candidate)+core()+"\n}\n"
        (src/"IR078SelectorCounters.java").write_text(helper)
        a=(src/"IR078SelectorAgent.java").read_text()
        a=once(a,"    public static void premain(",(SOURCE/"LeanHooks.inc").read_text()+"\n    public static void premain(")
        a=once(a,"int[] sites=new int[8];","int[] sites=new int[9];")
        start=a.index("                        @Override public void visitEnd(){")
        end=a.index("                        @Override public MethodVisitor visitMethod",start)
        a=a[:start]+'''                        @Override public void visit(int version,int access,String n,String sig,String parent,String[] interfaces){
                            mapInterface(cv,version,access,n,sig,parent,interfaces);
                        }
                        @Override public void visitEnd(){
                            if(MAP.equals(name))mapMembers(cv);
                            super.visitEnd();
                        }
'''+a[end:]
        a=once(a,"MethodVisitor mv=super.visitMethod(access,method,desc,sig,exceptions);",'''boolean scope=scoped(name,method,desc);
                            if(scope){sites[8]++;scopeWrapper(cv,access,sig,exceptions);}
                            MethodVisitor mv=super.visitMethod(scope?scopeBodyAccess(access):access,scope?SCOPE_BODY:method,desc,sig,exceptions);''')
        a=once(a,"                    byte[] result=report.length()==0?bytes:writer.toByteArray();",'''                    if(SELECTOR.equals(name)&&sites[8]!=1)throw new IllegalStateException("lean scope contract");
                    byte[] result=report.length()==0?bytes:writer.toByteArray();''')
        a=once(a,"                    String basename=name.substring(name.lastIndexOf('/')+1);",'''                    if(cm||cs||SELECTOR.equals(name))markLean(cm?1:cs?2:4);
                    String basename=name.substring(name.lastIndexOf('/')+1);''')
        (src/"IR078SelectorAgent.java").write_text(a)
        return original(root,src)
    census.build_agent=build
    try:return prior.prepare(root,src)
    finally:census.build_agent=original

def build_lean(root,src):
    src=Path(src);src.mkdir(parents=True,exist_ok=True)
    (src/"IR078SelectorCounters.java").write_text("import java.util.*;\npublic final class IR078SelectorCounters {\n"+kernel()+"\n"+core()+"\n}\n")
    agent=once((SOURCE/"LeanAgent.java.in").read_text(),"    // SHARED_HOOKS",(SOURCE/"LeanHooks.inc").read_text())
    (src/"IR078SelectorAgent.java").write_text(agent)
    return census.build_agent(root,src)

def source_digest():
    return hashlib.sha256(core().encode()).hexdigest()
