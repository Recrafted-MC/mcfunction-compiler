package dev.functioncompiler.mixin;
import dev.functioncompiler.IR050SelectorCensus;
import net.minecraft.commands.functions.CommandFunction;
import net.minecraft.resources.Identifier;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(targets="net.minecraft.commands.functions.FunctionBuilder")
abstract class IR050FunctionBuilderFixtureMixin {
    @Inject(method="build",at=@At("RETURN"))
    private void fc$ir050Register(Identifier id,CallbackInfoReturnable<CommandFunction<?>> ci){
        IR050SelectorCensus.register(id,ci.getReturnValue());
    }
}
