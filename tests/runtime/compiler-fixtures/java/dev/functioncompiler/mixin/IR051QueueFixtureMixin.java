package dev.functioncompiler.mixin;

import dev.functioncompiler.IR050SelectorCensus;
import net.minecraft.commands.execution.CommandQueueEntry;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Fixture-only ordering witness; not a command-effect or purity proof. */
@Mixin(CommandQueueEntry.class)
abstract class IR051QueueFixtureMixin {
    @Inject(method="execute",at=@At("HEAD"))
    private void fc$ir051QueueEntry(CallbackInfo ci){
        IR050SelectorCensus.queueEntry();
    }
}
