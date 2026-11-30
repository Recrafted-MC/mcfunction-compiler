package dev.functioncompiler.mixin;
import dev.functioncompiler.IR054PathWitness;
import net.minecraft.nbt.CompoundTag;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(targets="net.minecraft.server.commands.FunctionCommand$2")
abstract class IR054ProviderFixtureMixin {
    @Inject(method="arguments",at=@At("HEAD"))
    private void fc$ir054Provider(CallbackInfoReturnable<CompoundTag> ci){
        if(IR054PathWitness.active())
            IR054PathWitness.provider(((FunctionCommandMacroProviderAccessor)(Object)this).functionCompiler$getProvider());
    }
}
