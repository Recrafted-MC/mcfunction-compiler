package dev.functioncompiler.mixin;
import dev.functioncompiler.IR050SelectorCensus;
import dev.functioncompiler.IR052GuardWitness;
import net.minecraft.commands.CommandResultCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.ExecutionCommandSource;
import net.minecraft.commands.execution.ExecutionContext;
import net.minecraft.commands.execution.Frame;
import net.minecraft.commands.execution.tasks.CallFunction;
import net.minecraft.commands.functions.InstantiatedFunction;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
@Mixin(CallFunction.class)
abstract class IR052CallFunctionFixtureMixin<T extends ExecutionCommandSource<T>> {
    @Shadow @Final private InstantiatedFunction<T> function;
    @Shadow @Final private CommandResultCallback resultCallback;
    @Shadow @Final private boolean returnParentFrame;
    @Inject(method="execute(Lnet/minecraft/commands/ExecutionCommandSource;Lnet/minecraft/commands/execution/ExecutionContext;Lnet/minecraft/commands/execution/Frame;)V",at=@At("HEAD"))
    private void fc$ir052Call(T source,ExecutionContext<T> context,Frame frame,CallbackInfo ci){
        if(source instanceof CommandSourceStack stack && IR050SelectorCensus.focusActive())
            IR052GuardWitness.call(function,stack,context,frame,resultCallback,returnParentFrame,
                    IR050SelectorCensus.queueOrdinal(),IR050SelectorCensus.focusFunction(function));
    }
}
