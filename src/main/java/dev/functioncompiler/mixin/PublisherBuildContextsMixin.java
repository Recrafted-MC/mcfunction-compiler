package dev.functioncompiler.mixin;
import dev.functioncompiler.PublisherCoverage;
import net.minecraft.commands.execution.tasks.BuildContexts;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(BuildContexts.Unbound.class)
abstract class PublisherBuildContextsMixin {
    @Inject(method="execute(Lnet/minecraft/commands/ExecutionCommandSource;Lnet/minecraft/commands/execution/ExecutionContext;Lnet/minecraft/commands/execution/Frame;)V",at=@At("HEAD"))
    private void fc$publisherVisit(CallbackInfo ci){
        if(PublisherCoverage.ENABLED)PublisherCoverage.nativeVisit(this);
    }
}
