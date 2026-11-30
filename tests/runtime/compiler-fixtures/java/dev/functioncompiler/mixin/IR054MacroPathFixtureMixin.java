package dev.functioncompiler.mixin;
import com.mojang.brigadier.CommandDispatcher;
import dev.functioncompiler.IR054PathWitness;
import net.minecraft.commands.functions.MacroFunction;
import net.minecraft.commands.functions.InstantiatedFunction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(MacroFunction.class)
abstract class IR054MacroPathFixtureMixin {
    @Unique private boolean fc$ir054Focus(){
        return IR054PathWitness.active() && ((MacroFunction<?>)(Object)this).id().toString().equals(System.getenv("FC_IR051_FOCUS"));
    }
    @Inject(method="instantiate",at=@At("HEAD"))
    private void fc$ir054Instantiate(CompoundTag arguments,CommandDispatcher<?> dispatcher,CallbackInfoReturnable<InstantiatedFunction<?>> ci){
        if(fc$ir054Focus())IR054PathWitness.instantiate(arguments);
    }
    @Inject(method="substituteAndParse",at=@At("HEAD"))
    private void fc$ir054Miss(CallbackInfoReturnable<InstantiatedFunction<?>> ci){
        if(fc$ir054Focus())IR054PathWitness.miss();
    }
    @Inject(method="instantiate",at=@At("RETURN"))
    private void fc$ir054Return(CallbackInfoReturnable<InstantiatedFunction<?>> ci){
        if(fc$ir054Focus())IR054PathWitness.returned(ci.getReturnValue());
    }
    @Inject(method="stringify",at=@At("HEAD"))
    private static void fc$ir054Stringify(Tag tag,CallbackInfoReturnable<String> ci){
        IR054PathWitness.stringify(tag);
    }
}
