package dev.functioncompiler.mixin;
import dev.functioncompiler.IR050SelectorCensus;
import net.minecraft.commands.functions.MacroFunction;
import net.minecraft.commands.functions.InstantiatedFunction;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(MacroFunction.class)
abstract class IR050MacroFixtureMixin {
    @Inject(method="instantiate",at=@At("RETURN"))
    private void fc$ir050Macro(CallbackInfoReturnable<InstantiatedFunction<?>> ci){
        IR050SelectorCensus.registerMacro(((MacroFunction<?>)(Object)this).id(),ci.getReturnValue());
    }
}
