package dev.functioncompiler.mixin;
import dev.functioncompiler.IR054PathWitness;
import net.minecraft.commands.arguments.NbtPathArgument;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.commands.FunctionCommand;
import net.minecraft.server.commands.data.DataAccessor;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(FunctionCommand.class)
abstract class IR054AccessorFixtureMixin {
    @Inject(method="getArgumentTag",at=@At("HEAD"))
    private static void fc$ir054Accessor(NbtPathArgument.NbtPath path,DataAccessor accessor,CallbackInfoReturnable<CompoundTag> ci){
        IR054PathWitness.accessor(accessor);
    }
}
