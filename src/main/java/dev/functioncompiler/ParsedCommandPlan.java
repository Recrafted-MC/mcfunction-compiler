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
        String input, List<Stage> stages, CommandContext<CommandSourceStack> terminal) {
    enum Kind { CONTEXT, CONDITION, STORE, RUN, OPAQUE }
    record Stage(Kind kind, CommandContext<CommandSourceStack> parsed, List<String> nodes) {
        Stage { nodes = List.copyOf(nodes); }
    }
    ParsedCommandPlan { stages = List.copyOf(stages); }
    @SuppressWarnings("unchecked")
    static ParsedCommandPlan capture(UnboundEntryAction<CommandSourceStack> entry) {
        if (!(entry instanceof BuildContexts.Unbound<?> unbound)) return null;
        var access = (BuildContextsAccessor<CommandSourceStack>) (Object) unbound;
        var chain = access.functionCompiler$getCommand();
        var ca = (ContextChainAccessor<CommandSourceStack>) (Object) chain;
        var terminal = ca.functionCompiler$getExecutable();
        String input = access.functionCompiler$getCommandInput();
        if (terminal == null || input == null) return null;
        var stages = ca.functionCompiler$getModifiers().stream().map(ctx -> {
            var nodes = ScoreAddPrototype.nodeNames(ctx);
            Kind kind = Kind.OPAQUE;
            if (nodes.equals(List.of("run")) && ctx.getRedirectModifier() == null && !ctx.isForked())
                kind = Kind.RUN;
            else if (nodes.size() >= 2 && nodes.getFirst().equals("execute")
                    && ctx.getRedirectModifier() != null
                    && !(ctx.getRedirectModifier() instanceof CustomModifierExecutor<?>)) {
                kind = switch (nodes.get(1)) {
                    case "if", "unless" -> Kind.CONDITION;
                    case "store" -> Kind.STORE;
                    case "as", "at", "positioned", "rotated", "anchored", "in", "align", "facing", "on" -> Kind.CONTEXT;
                    default -> Kind.OPAQUE;
                };
            }
            return new Stage(kind, ctx, nodes);
        }).toList();
        return new ParsedCommandPlan(entry, input, stages, terminal);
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
