package dev.functioncompiler.mixin;
import dev.functioncompiler.PublisherCoverage;
import net.minecraft.commands.functions.MacroFunction;
import net.minecraft.commands.functions.InstantiatedFunction;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(MacroFunction.class)
abstract class PublisherMacroMixin {
    @Inject(method="instantiate",at=@At("RETURN"))
    private void fc$publisherExpansion(CallbackInfoReturnable<InstantiatedFunction<?>> ci){
        if(PublisherCoverage.ENABLED)PublisherCoverage.macro(((MacroFunction<?>)(Object)this).id(),ci.getReturnValue());
    }
}
