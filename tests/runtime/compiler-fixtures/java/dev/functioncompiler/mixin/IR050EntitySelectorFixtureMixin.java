package dev.functioncompiler.mixin;
import dev.functioncompiler.IR050SelectorCensus;
import net.minecraft.commands.arguments.selector.EntitySelector;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.world.entity.Entity;
import java.util.List;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
@Mixin(EntitySelector.class)
abstract class IR050EntitySelectorFixtureMixin {
    @Inject(method="findEntities",at=@At("HEAD"))
    private void fc$ir050Enter(CommandSourceStack source,CallbackInfoReturnable<List<? extends Entity>> ci){
        IR050SelectorCensus.enter((EntitySelector)(Object)this,source);
    }
    @Inject(method="findEntities",at=@At("RETURN"))
    private void fc$ir050Exit(CallbackInfoReturnable<List<? extends Entity>> ci){
        IR050SelectorCensus.exit((EntitySelector)(Object)this,ci.getReturnValue());
    }
}
