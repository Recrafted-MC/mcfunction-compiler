package dev.functioncompiler;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.CustomCommandExecutor;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Bounded diagnostic compilation ledger, shared by plain and expanded macros.
 * Counts compilation observations, NOT unique source lines or executions.
 * No native contexts, callbacks, operands, NBT, or command text retained.
 */
final class CompilerCoverageLedger {
    private static final boolean ENABLED = Boolean.parseBoolean(System.getenv("FC_TYPED_IR_COVERAGE"));
    private static final int MAX_OWNERS = 512, MAX_SITES = 256;
    enum Outcome {
        OPAQUE, REPRESENTED_NATIVE, TYPED_SINGLETON, TYPED_INTERPRETER, TYPED_BYTECODE,
        NATIVE_CALL_PLAN, NATIVE_GUARD_PLAN, NATIVE_STORE_PLAN, NATIVE_CONTEXT_PLAN, COMPOSITIONAL_PLAN
    }
    record Site(int index, String stages, String terminal, String terminalKind, Outcome outcome,
                boolean parsed, boolean opaqueStage, int typedPredicateStages, boolean typedTerminal, String transfer, boolean standalone, String dispatch, int summonStages, int nestedRuns, String tagMutation, String generalScore, String dataTerminal, String scheduleTerminal, String effectTerminal, String teleportTerminal) {}
    record Snapshot(long observation, String owner, String instance, int sourceCount,
                    int parsed, int opaqueStage, Map<Outcome,Integer> outcomes, List<Site> sites) {}
    private static final Map<String,Snapshot> LATEST = new LinkedHashMap<>();
    private static final EnumMap<Outcome,Long> TOTAL = new EnumMap<>(Outcome.class);
    private static long observations, sources, parsedSources, opaqueStageSources, evictions;
    private CompilerCoverageLedger() {}
    static boolean enabled() { return ENABLED; }

    private static Outcome outcome(MixedFunctionIR.Node node, ParsedCommandPlan plan) {
        if (node instanceof MixedFunctionIR.CompositionalBoundary) return Outcome.COMPOSITIONAL_PLAN;
        if (node instanceof MixedFunctionIR.TypedRegion t)
            return t.bytecode() ? Outcome.TYPED_BYTECODE : Outcome.TYPED_INTERPRETER;
        if (node instanceof MixedFunctionIR.TypedCallBoundary) return Outcome.NATIVE_CALL_PLAN;
        if (node instanceof MixedFunctionIR.TypedGuardBoundary) return Outcome.NATIVE_GUARD_PLAN;
        if (node instanceof MixedFunctionIR.TypedStoreBoundary) return Outcome.NATIVE_STORE_PLAN;
        if (node instanceof MixedFunctionIR.TypedContextCallBoundary) return Outcome.NATIVE_CONTEXT_PLAN;
        if (node instanceof MixedFunctionIR.OpaqueBarrier b
                && b.kind() == MixedFunctionIR.BarrierKind.TYPED_SINGLETON)
            return Outcome.TYPED_SINGLETON;
        return plan == null ? Outcome.OPAQUE : Outcome.REPRESENTED_NATIVE;
    }

    static synchronized void record(Identifier owner, MixedFunctionIR.Program program,
                                    List<ParsedCommandPlan> plans) {
        if (!ENABLED) return;
        if (plans.size() != program.sourceCount()) throw new IllegalArgumentException("coverage source gap");
        var counts = new EnumMap<Outcome,Integer>(Outcome.class);
        var sites = new ArrayList<Site>();
        int parsed = 0, opaqueStage = 0;
        for (var node : program.nodes()) {
            for (int i = node.firstSourceIndex(); i < node.firstSourceIndex()+node.sourceCount(); i++) {
                var plan = plans.get(i);
                Outcome out = outcome(node, plan);
                counts.merge(out,1,Integer::sum);
                boolean unknown = plan != null && plan.stages().stream()
                        .anyMatch(s -> s.kind() == ParsedCommandPlan.Kind.OPAQUE);
                if (plan != null) parsed++;
                if (unknown) opaqueStage++;
                if (sites.size() < MAX_SITES) {
                    String stages = plan == null ? "-" : String.join(",",
                            plan.stages().stream().map(s -> s.kind().name()).toList());
                    if (stages.isEmpty()) stages = "-";
                    String terminal = "-";
                    String kind = "UNKNOWN";
                    if (plan != null) {
                        var names = ScoreAddPrototype.nodeNames(plan.terminal());
                        if (!names.isEmpty()) terminal = names.getFirst();
                        kind = plan.ordinaryTerminal() ? "ORDINARY"
                                : plan.terminal().getCommand() instanceof CustomCommandExecutor<?> ? "CUSTOM" : "OPAQUE";
                    }
                    int typedPredicates=node instanceof MixedFunctionIR.CompositionalBoundary c
                            ? c.plan().typedStageCount() : 0;
                    boolean typedTerminal=node instanceof MixedFunctionIR.CompositionalBoundary c
                            && (c.plan().terminalEffects()!=null || c.plan().tagMutation()!=null || c.plan().generalScore()!=null || c.plan().dataTerminal()!=null || c.plan().scheduleTerminal()!=null || c.plan().effectTerminal()!=null || c.plan().teleportTerminal()!=null);
                    String transfer=node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().transfer()!=null
                            ? c.plan().transfer().kind().name():"-";
                    boolean standalone=node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().standalone();
                    String dispatch=node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().dispatch()!=null
                            ? c.plan().dispatch().label():"-";
                    var contextTransfer=node instanceof MixedFunctionIR.CompositionalBoundary c ? c.plan().contextTransfer():null;
                    sites.add(new Site(i, stages, terminal, kind, out, plan != null, unknown, typedPredicates, typedTerminal,transfer,standalone,dispatch,
                            contextTransfer==null?0:contextTransfer.summons(),contextTransfer==null?0:contextTransfer.nestedRuns(),
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().tagMutation()!=null?c.plan().tagMutation().name():"-",
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().generalScore()!=null?c.plan().generalScore().name():"-",
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().dataTerminal()!=null?c.plan().dataTerminal().name():"-",
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().scheduleTerminal()!=null?c.plan().scheduleTerminal().name():"-",
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().effectTerminal()!=null?c.plan().effectTerminal().name():"-",
                            node instanceof MixedFunctionIR.CompositionalBoundary c && c.plan().teleportTerminal()!=null?c.plan().teleportTerminal().name():"-"));
                }
            }
        }
        if (counts.values().stream().mapToInt(Integer::intValue).sum() != program.sourceCount())
            throw new IllegalStateException("coverage conservation");
        observations++;
        sources += program.sourceCount();
        parsedSources += parsed;
        opaqueStageSources += opaqueStage;
        counts.forEach((k,v) -> TOTAL.merge(k,v.longValue(),Long::sum));
        String key = owner.toString();
        LATEST.remove(key);
        if (LATEST.size() >= MAX_OWNERS) {
            LATEST.remove(LATEST.keySet().iterator().next());
            evictions++;
        }
        LATEST.put(key,new Snapshot(observations,key,program.id().toString(),program.sourceCount(),
                parsed,opaqueStage,Map.copyOf(counts),List.copyOf(sites)));
    }
    private static String counts(Map<Outcome,? extends Number> values) {
        var text = new StringBuilder();
        for (Outcome o : Outcome.values()) {
            Number n = values.get(o);
            text.append(' ').append(o.name().toLowerCase(java.util.Locale.ROOT))
                    .append('=').append(n == null ? 0 : n.longValue());
        }
        return text.toString();
    }
    static synchronized String describe(String query) {
        if (!ENABLED) return "IR060 disabled";
        if (query.isBlank())
            return "IR060 cumulative observations="+observations+" source_lines="+sources+
                    " parsed="+parsedSources+" opaque_stage="+opaqueStageSources+
                    " retained_owners="+LATEST.size()+" evictions="+evictions+counts(TOTAL);
        String[] words = query.strip().split("\\s+");
        var snapshot = LATEST.get(words[0]);
        if (snapshot == null) return "IR060 no observation for "+words[0];
        if (words.length == 1)
            return "IR060 latest owner="+snapshot.owner()+" instance="+snapshot.instance()+
                    " observation="+snapshot.observation()+" source_lines="+snapshot.sourceCount()+
                    " parsed="+snapshot.parsed()+" opaque_stage="+snapshot.opaqueStage()+
                    " retained_sites="+snapshot.sites().size()+counts(snapshot.outcomes());
        if (words.length != 2) return "IR060 invalid query";
        try {
            int index = Integer.parseInt(words[1]);
            if (index < 0 || index >= snapshot.sites().size()) return "IR060 site unavailable";
            Site site = snapshot.sites().get(index);
            return "IR060 site="+index+" observation="+snapshot.observation()+
                    " stages="+site.stages()+" terminal="+site.terminal()+
                    " terminal_kind="+site.terminalKind()+" outcome="+site.outcome()+
                    " parsed="+site.parsed()+" opaque_stage="+site.opaqueStage()
                    +" typed_predicate_stages="+site.typedPredicateStages()
                    +" typed_terminal="+site.typedTerminal()+" control_transfer="+site.transfer()+" standalone="+site.standalone()+" general_dispatch="+site.dispatch()+" summon_stages="+site.summonStages()+" nested_runs="+site.nestedRuns()+" tag_mutation="+site.tagMutation()+" general_score="+site.generalScore()+" data_terminal="+site.dataTerminal()+" schedule_terminal="+site.scheduleTerminal()+" effect_terminal="+site.effectTerminal()+" teleport_terminal="+site.teleportTerminal();
        } catch (NumberFormatException invalid) { return "IR060 invalid index"; }
    }
    static int report(CommandSourceStack source, String query) {
        String message = describe(query);
        source.sendSuccess(() -> Component.literal(message), false);
        return 1;
    }
}
