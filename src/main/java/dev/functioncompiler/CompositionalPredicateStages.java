package dev.functioncompiler;

import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.resources.Identifier;
import net.minecraft.world.scores.ScoreHolder;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.Scoreboard;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.LongAdder;

/** Stage-level score facts. No cache crosses a native callback, a group,
 * a source identity, or a command invocation. All typed stages still own
 * their native modifier quota and branch in the compositional executor. */
final class CompositionalPredicateStages {
    private static final boolean ENABLED = TypedCompilerConfiguration.flag("FC_TYPED_IR_STAGE_PREDICATES");
    private static final boolean DIAGNOSTICS = Boolean.parseBoolean(System.getenv("FC_TYPED_IR_DIAGNOSTICS"));
    private static final LongAdder GROUPS=new LongAdder(), LOWERED=new LongAdder(),
            EVALUATED=new LongAdder(), FALLBACKS=new LongAdder(), READS=new LongAdder(),
            REUSED=new LongAdder(), PROOF_PASS=new LongAdder(), PROOF_FAIL=new LongAdder(),
            BARRIERS=new LongAdder(), INVALIDATIONS=new LongAdder(), MULTI=new LongAdder();
    private CompositionalPredicateStages() {}

    /** Native stages are opaque effects, including scalar redirects and stores.
     * Only the existing validated score read contract is admitted as read-only.
     * This is not an assertion of purity of arbitrary native callbacks. */
    enum EffectKind { SCORE_READ, OPAQUE_NATIVE }
    record Effects(EffectKind kind, Set<TypedScoreIR.Slot> reads,
                   boolean invalidatesFacts, boolean mayChangeSource) {
        Effects { reads=Set.copyOf(reads); }
        static Effects nativeStage() {
            return new Effects(EffectKind.OPAQUE_NATIVE,Set.of(),true,true);
        }
        static Effects score(CompoundScoreIR.Predicate predicate) {
            return new Effects(EffectKind.SCORE_READ,CompoundScoreIR.reads(List.of(predicate)),false,false);
        }
    }
    record Group(CompoundScoreIR.Plan plan) {}
    record Typed(Group group, CompoundScoreIR.Stage stage) {}

    static List<CompositionalCommandPlan.Stage> prepare(
            List<CompositionalCommandPlan.Stage> stages, Identifier owner) {
        if (!ENABLED || !CompoundScoreIR.enabled()) return stages;
        var result=new ArrayList<CompositionalCommandPlan.Stage>(stages.size());
        var pending=new ArrayList<CompoundScoreIR.Predicate>();
        var nativeStages=new ArrayList<CompositionalCommandPlan.Stage>();
        for (var stage:stages) {
            var c=stage.parsed();
            var nodes=c.getNodes();
            CompoundScoreIR.Predicate predicate=null;
            // Require the same native forked ExecuteCommand callback family
            // as the existing score adapters. Inspect exact parsed node range.
            if (c.isForked() && c.getRedirectModifier().getClass().getNestHost()
                    ==net.minecraft.server.commands.ExecuteCommand.class && !nodes.isEmpty()) {
                String part=c.getInput().substring(nodes.getFirst().getRange().getStart(),
                        nodes.getLast().getRange().getEnd());
                if (part.startsWith("execute ")) part=part.substring(8);
                predicate=ScoreAddPrototype.parseTypedPredicateStage(c,part);
            }
            if (predicate==null || pending.size()==CompoundScoreIR.MAX_PREDICATES) {
                flush(result,nativeStages,pending,owner);
            }
            if (predicate==null) result.add(stage);
            else {
                nativeStages.add(stage);
                pending.add(predicate);
            }
        }
        flush(result,nativeStages,pending,owner);
        return List.copyOf(result);
    }
    private static void flush(List<CompositionalCommandPlan.Stage> out,
                              List<CompositionalCommandPlan.Stage> nativeStages,
                              List<CompoundScoreIR.Predicate> predicates,Identifier owner) {
        if (predicates.isEmpty()) return;
        Group group=new Group(CompoundScoreIR.preparePredicates(predicates,
                CompoundScoreIR.dataflowEnabledFor(owner),null,null));
        for (int i=0;i<predicates.size();i++) {
            var old=nativeStages.get(i);
            out.add(new CompositionalCommandPlan.Stage(old.parsed(),old.forked(),
                    Effects.score(predicates.get(i)),new Typed(group,group.plan().stages().get(i))));
        }
        if (DIAGNOSTICS) { GROUPS.increment(); LOWERED.add(predicates.size()); }
        nativeStages.clear(); predicates.clear();
    }

    /** Invocation-local facts. In multi-source stages, no value cache; a
     * static proof survives only if every earlier invocation stayed typed.
     * Native fallback invalidates the entire prefix BEFORE invoking callback. */
    static final class Session {
        private Group group;
        private boolean valid;
        private CommandSourceStack cachedSource;
        private int[] values;
        private int visited,present;
        void begin(CompositionalCommandPlan.Stage stage) {
            if (stage.effects().invalidatesFacts()) {
                if (group!=null && DIAGNOSTICS) BARRIERS.increment();
                group=null; valid=false; clearValues();
                return;
            }
            Group next=stage.typed().group();
            if (group!=next) {
                group=next; valid=true; clearValues();
            }
        }
        private void clearValues() {
            cachedSource=null; values=null; visited=present=0;
        }
        private Boolean decline() {
            if (DIAGNOSTICS) {
                FALLBACKS.increment();
                if (valid) INVALIDATIONS.increment();
            }
            valid=false; clearValues();
            return null;
        }
        Boolean evaluate(Typed typed,CommandSourceStack source,boolean scalar) {
            if (source.callback()!=CommandResultCallback.EMPTY) return decline();
            var p=typed.stage().predicate();
            var board=source.getServer().getScoreboard();
            // Validate live objectives and holders before any proof. Missing
            // objective/entity is not the same as an absent score row.
            var lo=board.getObjective(p.left().objective());
            ScoreHolder lh=p.left().self()?source.getEntity():p.left().holder();
            var ro=p.right()==null?null:p.left().objective().equals(p.right().objective())
                    ?lo:board.getObjective(p.right().objective());
            ScoreHolder rh=p.right()==null?null:p.right().self()?source.getEntity():p.right().holder();
            if (lo==null || lh==null || (p.right()!=null && (ro==null || rh==null))) return decline();
            if (DIAGNOSTICS) { EVALUATED.increment(); if (!scalar) MULTI.increment(); }
            boolean reuse=valid && typed.group().plan().dataflow();
            if (!scalar || !reuse || typed.group().plan().stages().size()==1) clearValues();
            else if (cachedSource!=source) {
                clearValues(); cachedSource=source;
                values=new int[typed.group().plan().slots().size()];
            }
            if (reuse && typed.stage().evaluation()!=CompoundScoreIR.Evaluation.READ) {
                boolean pass=typed.stage().evaluation()==CompoundScoreIR.Evaluation.KNOWN_PASS;
                if (DIAGNOSTICS) { if (pass) PROOF_PASS.increment(); else PROOF_FAIL.increment(); }
                return pass;
            }
            int li=typed.stage().leftIndex(),ri=typed.stage().rightIndex();
            // The per-source cache stores integer/absence snapshots, not live
            // score objects. No cache in fanout, even if later reduced to one.
            long left=read(li,board,lh,lo);
            boolean matched=false;
            if (left!=Long.MIN_VALUE) {
                if (p.right()==null) matched=p.range().matches((int)left);
                else {
                    long right=ri==li?left:read(ri,board,rh,ro);
                    matched=right!=Long.MIN_VALUE && ScoreConditionCommand.compareScores((int)left,(int)right,p.comparison());
                }
            }
            return matched!=p.unless();
        }
        // All actual values are int; a long sentinel represents absence without boxing.
        private long read(int slot,Scoreboard board,ScoreHolder holder,Objective objective) {
            int bit=1<<slot;
            if (values!=null && (visited&bit)!=0) {
                if (DIAGNOSTICS) REUSED.increment();
                return (present&bit)!=0?values[slot]:Long.MIN_VALUE;
            }
            if (DIAGNOSTICS) READS.increment();
            var info=board.getPlayerScoreInfo(holder,objective);
            if (values!=null) {
                visited|=bit;
                if (info!=null) { present|=bit; values[slot]=info.value(); }
            }
            return info==null?Long.MIN_VALUE:info.value();
        }
    }
    /** The pure scalar-call fast path retains its whole-group preflight and
     * existing allocation-free single predicate case. Null means fallback
     * before any modifier debit. Both old D and consolidated C use this leaf. */
    static Boolean evaluateScalarCall(CompoundScoreIR.Plan predicates, String input,
            CommandSourceStack source, net.minecraft.commands.execution.ExecutionContext<CommandSourceStack> context,
            LongAdder reused, LongAdder emptyDebits, LongAdder proofs) {
        if (predicates.stages().isEmpty()) return true;
        Scoreboard board = source.getServer().getScoreboard();
        // Single-stage common case: avoid allocation of guard scratch.
        if (predicates.stages().size() == 1) {
            var stage = predicates.stages().getFirst();
            var left = stage.predicate().left();
            var right = stage.predicate().right();
            Objective lo = board.getObjective(left.objective());
            Objective ro = right == null ? null : left.objective().equals(right.objective())
                    ? lo : board.getObjective(right.objective());
            ScoreHolder lh = left.self() ? source.getEntity() : left.holder();
            ScoreHolder rh = right == null ? null : right.self() ? source.getEntity() : right.holder();
            if (lo == null || lh == null || (right != null && (ro == null || rh == null))) {
                return null;
            }
            boolean pass;
            context.profiler().push(() -> input);
            try {
                context.incrementCost();
                var l = board.getPlayerScoreInfo(lh, lo);
                boolean matched = false;
                if (l != null) {
                    if (right == null) matched = stage.predicate().range().matches(l.value());
                    else {
                        var r = stage.leftIndex() == stage.rightIndex() ? l : board.getPlayerScoreInfo(rh, ro);
                        matched = r != null && ScoreConditionCommand.compareScores(
                                l.value(), r.value(), stage.predicate().comparison());
                    }
                }
                pass = matched != stage.predicate().unless();
            } finally { context.profiler().pop(); }
            return pass;
        }
        int n = predicates.slots().size();
        Objective[] objectives = new Objective[predicates.objectives().size()];
        ScoreHolder[] holders = new ScoreHolder[n];
        for (int i = 0; i < objectives.length; i++) {
            objectives[i] = board.getObjective(predicates.objectives().get(i));
            if (objectives[i] == null) { return null; }
        }
        for (int i = 0; i < n; i++) {
            var operand = predicates.slots().get(i).operand();
            holders[i] = operand.self() ? source.getEntity() : operand.holder();
            if (holders[i] == null) { return null; }
        }
        boolean pass = true;
        int[] values = new int[n];
        int visited = 0, present = 0;
        context.profiler().push(() -> input);
        try {
            for (var stage : predicates.stages()) {
                // Native BuildContexts charges remaining modifiers even
                // on the empty-source path and does not gate mid-chain.
                context.incrementCost();
                if (!pass) { if (DIAGNOSTICS) emptyDebits.increment(); continue; }
                if (stage.evaluation() != CompoundScoreIR.Evaluation.READ) {
                    if (DIAGNOSTICS) {
                        reused.increment();
                        if (stage.dataflowProven()) proofs.increment();
                    }
                    pass = stage.evaluation() == CompoundScoreIR.Evaluation.KNOWN_PASS;
                    continue;
                }
                int left = stage.leftIndex(), right = stage.rightIndex();
                int bit = 1 << left;
                if (!predicates.dataflow() || (visited & bit) == 0) {
                    var info = board.getPlayerScoreInfo(holders[left],
                            objectives[predicates.slots().get(left).objectiveIndex()]);
                    visited |= bit;
                    if (info != null) { present |= bit; values[left] = info.value(); }
                } else if (DIAGNOSTICS) reused.increment();
                boolean matched = false;
                if ((present & bit) != 0) {
                    if (right == -1) matched = stage.predicate().range().matches(values[left]);
                    else {
                        int rb = 1 << right;
                        if (right != left && (!predicates.dataflow() || (visited & rb) == 0)) {
                            var info = board.getPlayerScoreInfo(holders[right],
                                    objectives[predicates.slots().get(right).objectiveIndex()]);
                            visited |= rb;
                            if (info != null) { present |= rb; values[right] = info.value(); }
                        } else if (DIAGNOSTICS) reused.increment();
                        matched = (present & rb) != 0 && ScoreConditionCommand.compareScores(
                                values[left], values[right], stage.predicate().comparison());
                    }
                }
                pass = matched != stage.predicate().unless();
            }
        } finally { context.profiler().pop(); }
        return pass;
    }

    static String diagnostics() {
        return " ir062_groups="+GROUPS.sum()+" ir062_lowered="+LOWERED.sum()
                +" ir062_evaluated="+EVALUATED.sum()+" ir062_fallbacks="+FALLBACKS.sum()
                +" ir062_reads="+READS.sum()+" ir062_reused="+REUSED.sum()
                +" ir062_proof_pass="+PROOF_PASS.sum()+" ir062_proof_fail="+PROOF_FAIL.sum()
                +" ir062_barriers="+BARRIERS.sum()+" ir062_invalidations="+INVALIDATIONS.sum()
                +" ir062_multi="+MULTI.sum();
    }
}
