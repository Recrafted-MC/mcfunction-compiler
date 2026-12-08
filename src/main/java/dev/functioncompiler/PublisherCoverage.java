package dev.functioncompiler;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.functions.PlainTextFunction;
import net.minecraft.commands.functions.InstantiatedFunction;
import net.minecraft.commands.functions.CommandFunction;
import net.minecraft.commands.execution.tasks.BuildContexts;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import java.util.*;

/** IR065 opt-in bounded source census. Identity is the actual original parsed
 * entry, never a string-based runtime guess. Native visits on compiled sites
 * are fallback observations, not additional logical source entries. */
public final class PublisherCoverage {
    public static final boolean ENABLED=Boolean.parseBoolean(System.getenv("FC_IR065_CENSUS"));
    private static final String NS=System.getenv().getOrDefault("FC_IR065_NAMESPACE","");
    private static final int LIMIT=500_000;
    private static final IdentityHashMap<Object,Binding> ENTRIES=new IdentityHashMap<>();
    private static final Map<Key,Site> SITES=new LinkedHashMap<>();
    private static final Map<String,Integer> TEMPLATES=new TreeMap<>();
    private static volatile boolean active;
    private static long overflow, conflicts, unsupported, unmappedCompiled;
    private record Key(String owner,int index,boolean macro,String root,String stages,String terminalKind,String inputSha) {}
    private static final class Binding {
        final Site site; String role="NATIVE";
        Binding(Site site){this.site=site;}
    }
    private static final class Site {
        final Key key;
        String outcome="NATIVE";
        int predicates;
        boolean terminal;
        long observations, nativeVisits, nativeLoweredVisits, nativeAmbiguousVisits, regionAttempts, boundaryEntries;
        Site(Key key){this.key=key;}
    }
    private PublisherCoverage(){}
    private static String digest(String value){
        try{return HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(value.getBytes(java.nio.charset.StandardCharsets.UTF_8)));}
        catch(java.security.NoSuchAlgorithmException error){throw new IllegalStateException(error);}
    }
    private static boolean scope(Identifier id){return ENABLED && id!=null && NS.equals(id.getNamespace());}
    public static synchronized void plain(Identifier owner,CommandFunction<?> built){
        if(scope(owner) && built instanceof PlainTextFunction<?> p) register(owner,p,false);
    }
    public static synchronized void macro(Identifier owner,InstantiatedFunction<?> built){
        if(scope(owner) && built instanceof PlainTextFunction<?> p) register(owner,p,true);
    }
    private static void register(Identifier owner,PlainTextFunction<?> p,boolean macro){
        if (!macro) {
            Integer old=TEMPLATES.putIfAbsent(owner.toString(),p.entries().size());
            if(old!=null && old!=p.entries().size())conflicts++;
        }
        for(int i=0;i<p.entries().size();i++){
            Object entry=p.entries().get(i);
            if(ENTRIES.containsKey(entry)) {
                var old=ENTRIES.get(entry).site.key;
                if(!old.owner().equals(owner.toString()) || old.index()!=i || old.macro()!=macro)conflicts++;
                continue;
            }
            if(ENTRIES.size()>=LIMIT || SITES.size()>=LIMIT){overflow++;continue;}
            if(!(entry instanceof BuildContexts.Unbound<?>)){unsupported++;continue;}
            var plan=ParsedCommandPlan.capture((net.minecraft.commands.execution.UnboundEntryAction<CommandSourceStack>)entry);
            var names=plan==null?List.<String>of():ScoreAddPrototype.nodeNames(plan.terminal());
            String root=names.isEmpty()?"unknown":names.getFirst();
            // Macro expansions are grouped by template index and terminal
            // root, not claimed to be distinct physical source lines.
            String stages=plan==null?"UNKNOWN":String.join(",",plan.stages().stream().map(s->s.kind().name()).toList());
            if(stages.isEmpty())stages="-";
            String kind=plan==null?"UNKNOWN":plan.ordinaryTerminal()?"ORDINARY":"CUSTOM";
            String inputSha=macro||plan==null?"-":digest(plan.input().strip());
            var key=new Key(owner.toString(),i,macro,root,stages,kind,inputSha);
            Site site=SITES.computeIfAbsent(key,Site::new);
            ENTRIES.put(entry,new Binding(site));site.observations++;
        }
    }
    static synchronized void lowered(Identifier owner,PlainTextFunction<CommandSourceStack> original,
                                      MixedFunctionIR.Program program){
        if(!scope(owner))return;
        register(owner,original,!owner.equals(original.id()));
        for(var node:program.nodes()){
            String outcome=node instanceof MixedFunctionIR.TypedRegion t?(t.bytecode()?"J":"I"):
                    node instanceof MixedFunctionIR.CompositionalBoundary?"C":
                    node instanceof MixedFunctionIR.TypedCallBoundary?"D":
                    node instanceof MixedFunctionIR.TypedGuardBoundary?"G":
                    node instanceof MixedFunctionIR.TypedStoreBoundary?"T":
                    node instanceof MixedFunctionIR.TypedContextCallBoundary?"H":
                    node instanceof MixedFunctionIR.OpaqueBarrier b && b.kind()==MixedFunctionIR.BarrierKind.TYPED_SINGLETON?"S":"V";
            for(int i=node.firstSourceIndex();i<node.firstSourceIndex()+node.sourceCount();i++){
                var binding=ENTRIES.get(original.entries().get(i));
                if(binding==null){unmappedCompiled++;continue;}
                // The same plain-text entry may be shared among expanded
                // macro instances whose region boundaries differ. Do not
                // guess whether its native visits are fallback or opaque.
                if(!binding.role.equals("NATIVE") && !binding.role.equals(outcome))binding.role="MIXED";
                else binding.role=outcome;
                var site=binding.site;
                // A macro template position can compile differently across
                // expansions. Preserve MIXED instead of selecting last outcome.
                if(site.outcome.equals("NATIVE"))site.outcome=outcome;
                else if(!site.outcome.equals(outcome))site.outcome="MIXED";
                if(node instanceof MixedFunctionIR.CompositionalBoundary c){
                    site.predicates=Math.max(site.predicates,c.plan().typedStageCount());
                    site.terminal|=c.plan().terminalEffects()!=null || c.plan().tagMutation()!=null || c.plan().generalScore()!=null || c.plan().dataTerminal()!=null || c.plan().scheduleTerminal()!=null || c.plan().effectTerminal()!=null || c.plan().teleportTerminal()!=null;
                }
            }
        }
    }
    public static void nativeVisit(Object entry){
        if(!ENABLED || !active)return;
        var b=ENTRIES.get(entry);if(b!=null){
            if(b.role.equals("MIXED"))b.site.nativeAmbiguousVisits++;
            else if(b.role.length()==1 && "IJDGTHC".indexOf(b.role.charAt(0))>=0)b.site.nativeLoweredVisits++;
            else b.site.nativeVisits++;
        }
    }
    static void regionAttempt(Object original){
        if(!ENABLED || !active)return;
        var b=ENTRIES.get(original);if(b!=null)b.site.regionAttempts++;
        else unmappedCompiled++;
    }
    static void boundaryEntry(Object original){
        if(!ENABLED || !active)return;
        var b=ENTRIES.get(original);if(b!=null)b.site.boundaryEntries++;
        else unmappedCompiled++;
    }
    static int start(CommandSourceStack source){
        if(!ENABLED || active || NS.isBlank())return 0;
        for(Site s:SITES.values())s.nativeVisits=s.nativeLoweredVisits=s.nativeAmbiguousVisits=s.regionAttempts=s.boundaryEntries=0;
        FunctionCompilerMod.LOGGER.info("IR065_COUNTERS_BEGIN {}",TypedScoreIR.diagnosticStatus());
        active=true;
        source.sendSuccess(()->Component.literal("FC_EXEC started ir065"),false);
        return 1;
    }
    static int stop(CommandSourceStack source){
        if(!ENABLED || !active)return 0;
        active=false;
        FunctionCompilerMod.LOGGER.info("IR065_COUNTERS_END {}",TypedScoreIR.diagnosticStatus());
        FunctionCompilerMod.LOGGER.info("IR065_BEGIN namespace={}",NS);
        TEMPLATES.forEach((id,n)->FunctionCompilerMod.LOGGER.info("IR065_FUNCTION owner={} entries={}",id,n));
        for(Site s:SITES.values()) {
            Key k=s.key;
            FunctionCompilerMod.LOGGER.info("IR065_SITE owner={} index={} macro={} root={} stages={} terminal_kind={} input_sha={} outcome={} observations={} predicates={} typed_terminal={} native={} native_lowered={} native_ambiguous={} region={} boundary={}",
                    k.owner(),k.index(),k.macro(),k.root(),k.stages(),k.terminalKind(),k.inputSha(),s.outcome,s.observations,s.predicates,s.terminal,s.nativeVisits,s.nativeLoweredVisits,s.nativeAmbiguousVisits,s.regionAttempts,s.boundaryEntries);
        }
        long invalid=overflow+conflicts+unsupported+unmappedCompiled;
        FunctionCompilerMod.LOGGER.info("IR065_END overflow={} conflicts={} unsupported={} unmapped_compiled={}",overflow,conflicts,unsupported,unmappedCompiled);
        source.sendSuccess(()->Component.literal("FC_EXEC ended ir065 overflow="+invalid),false);
        return invalid==0?1:0;
    }
}
