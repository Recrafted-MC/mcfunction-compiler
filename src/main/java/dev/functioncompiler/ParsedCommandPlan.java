package dev.functioncompiler;

import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.context.ContextChain;
import dev.functioncompiler.mixin.BuildContextsAccessor;
import dev.functioncompiler.mixin.CommandContextAccessor;
import dev.functioncompiler.mixin.ContextChainAccessor;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.execution.UnboundEntryAction;
import net.minecraft.commands.execution.tasks.BuildContexts;
import net.minecraft.commands.execution.CustomCommandExecutor;
import net.minecraft.commands.execution.CustomModifierExecutor;
import java.util.List;

/** Structural view of an actual parsed source entry. Native callbacks are
 * opaque effects until a dedicated adapter proves a stronger contract.
 * Capturing a plan is not authorization to execute or skip its stages. */
record ParsedCommandPlan(UnboundEntryAction<CommandSourceStack> original,
        String input, ContextChain<CommandSourceStack> chain, List<Stage> stages, CommandContext<CommandSourceStack> terminal) {
    enum Kind { CONTEXT, CONDITION, STORE, RUN, OPAQUE }
    record Stage(Kind kind, CommandContext<CommandSourceStack> parsed, List<String> nodes) {
        Stage { nodes = List.copyOf(nodes); }
    }
    ParsedCommandPlan {
        java.util.Objects.requireNonNull(original);
        java.util.Objects.requireNonNull(chain);
        java.util.Objects.requireNonNull(terminal);
        stages = List.copyOf(stages);
    }
    List<CommandContext<CommandSourceStack>> modifiers() {
        return stages.stream().map(Stage::parsed).toList();
    }
    ContextChain<CommandSourceStack> terminalChain() {
        var current = chain;
        while (current.getStage() != ContextChain.Stage.EXECUTE) current = current.nextStage();
        return current;
    }
    boolean ordered(Kind... kinds) {
        if (kinds.length != stages.size()) return false;
        for (int i = 0; i < kinds.length; i++)
            if (stages.get(i).kind() != kinds[i]) return false;
        return true;
    }
    boolean conditionsThenRun(int count) {
        if (count == 0) return stages.isEmpty();
        if (stages.size() != count + 1 || stages.getLast().kind() != Kind.RUN) return false;
        return stages.subList(0, count).stream().allMatch(s -> s.kind() == Kind.CONDITION);
    }
    boolean nativeRedirectsThenRun() {
        return stages.size() > 1 && stages.getLast().kind() == Kind.RUN
                && stages.subList(0, stages.size()-1).stream().allMatch(s ->
                    s.kind() == Kind.CONTEXT || s.kind() == Kind.CONDITION || s.kind() == Kind.STORE);
    }
    @SuppressWarnings("unchecked")
    static ParsedCommandPlan capture(UnboundEntryAction<CommandSourceStack> entry) {
        if (!(entry instanceof BuildContexts.Unbound<?> unbound)) return null;
        var access = (BuildContextsAccessor<CommandSourceStack>) (Object) unbound;
        var chain = access.functionCompiler$getCommand();
        var ca = (ContextChainAccessor<CommandSourceStack>) (Object) chain;
        var terminal = ca.functionCompiler$getExecutable();
        String input = access.functionCompiler$getCommandInput();
        if (terminal == null || input == null) return null;
        var stages = new java.util.ArrayList<Stage>();
        for (var ctx : ca.functionCompiler$getModifiers()) {
            var nodes = ScoreAddPrototype.nodeNames(ctx);
            Kind kind = Kind.OPAQUE;
            if (nodes.equals(List.of("run")) && ctx.getRedirectModifier() == null && !ctx.isForked())
                kind = Kind.RUN;
            else if (!nodes.isEmpty() && ctx.getRedirectModifier() != null
                    && !(ctx.getRedirectModifier() instanceof CustomModifierExecutor<?>)) {
                int prefix = stages.isEmpty() ? 1 : 0;
                if (nodes.size() > prefix && (prefix == 0 || nodes.getFirst().equals("execute")))
                kind = switch (nodes.get(prefix)) {
                    case "if", "unless" -> Kind.CONDITION;
                    case "store" -> Kind.STORE;
                    case "as", "at", "positioned", "rotated", "anchored", "in", "align", "facing", "on" -> Kind.CONTEXT;
                    default -> Kind.OPAQUE;
                };
            }
            stages.add(new Stage(kind, ctx, nodes));
        }
        return new ParsedCommandPlan(entry, input, chain, stages, terminal);
    }
    boolean ordinaryTerminal() {
        return terminal.getCommand() != null && !terminal.isForked()
                && !(terminal.getCommand() instanceof CustomCommandExecutor<?>);
    }
    @SuppressWarnings("unchecked")
    CommandContext<CommandSourceStack> detachedTerminal() {
        return new CommandContext<>(terminal.getSource(), terminal.getInput(),
                ((CommandContextAccessor<CommandSourceStack>) (Object) terminal).functionCompiler$getArguments(),
                terminal.getCommand(), terminal.getRootNode(), terminal.getNodes(),
                terminal.getRange(), terminal.getChild(), terminal.getRedirectModifier(), terminal.isForked());
    }
}
