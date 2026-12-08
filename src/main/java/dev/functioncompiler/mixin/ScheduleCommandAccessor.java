package dev.functioncompiler.mixin;

import com.mojang.brigadier.exceptions.DynamicCommandExceptionType;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import net.minecraft.server.commands.ScheduleCommand;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(ScheduleCommand.class)
public interface ScheduleCommandAccessor {
    @Accessor("ERROR_SAME_TICK")
    static SimpleCommandExceptionType functionCompiler$sameTick(){throw new AssertionError();}
    @Accessor("ERROR_MACRO")
    static SimpleCommandExceptionType functionCompiler$macro(){throw new AssertionError();}
    @Accessor("ERROR_CANT_REMOVE")
    static DynamicCommandExceptionType functionCompiler$cantRemove(){throw new AssertionError();}
}
