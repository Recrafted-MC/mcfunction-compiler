package dev.functioncompiler.mixin;

import dev.functioncompiler.ProbeFunctionWrapper;
import net.minecraft.server.commands.ScheduleCommand;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

import java.util.Optional;

/** The native schedule helper tests the resolved function's concrete type
 * once, solely to reject direct macro scheduling. A compiler wrapper must
 * not conceal that type. Do not unwrap function lookup or queue callbacks. */
@Mixin(ScheduleCommand.class)
abstract class ScheduleCommandMixin {
    @Redirect(method="schedule",at=@At(value="INVOKE",target="Ljava/util/Optional;get()Ljava/lang/Object;"))
    private static Object functionCompiler$preserveMacroType(Optional<?> function) {
        Object resolved=function.get();
        return resolved instanceof ProbeFunctionWrapper<?> wrapper?wrapper.delegate():resolved;
    }
}
