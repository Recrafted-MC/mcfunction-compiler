package dev.functioncompiler.mixin;
import dev.functioncompiler.IR050SelectorCensus;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(targets="net.minecraft.commands.arguments.selector.options.EntitySelectorOptions")
abstract class IR050PredicateFixtureMixin {
    @Inject(method="lambda$bootStrap$43",at=@At("RETURN"),remap=false)
    private static void fc$ir050Predicate(CallbackInfoReturnable<Boolean> ci){
        IR050SelectorCensus.predicate(ci.getReturnValue());
    }
}
