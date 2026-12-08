package dev.functioncompiler.mixin;

import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.EffectCommands;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.effect.MobEffect;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(EffectCommands.class)
public interface EffectCommandAccessor {
    @Accessor("RESPONSE_GIVE")
    static CommandResponseTracker.MessagesWithArgs<LivingEntity,MobEffect,Integer> functionCompiler$give(){throw new AssertionError();}
    @Accessor("RESPONSE_CLEAR_ALL")
    static CommandResponseTracker.Messages<Entity> functionCompiler$clearAll(){throw new AssertionError();}
    @Accessor("RESPONSE_CLEAR_SINGLE")
    static CommandResponseTracker.MessagesWithArg<Entity,MobEffect> functionCompiler$clearSingle(){throw new AssertionError();}
}
