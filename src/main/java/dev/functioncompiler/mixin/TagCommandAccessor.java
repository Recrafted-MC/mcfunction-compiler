package dev.functioncompiler.mixin;

import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.TagCommand;
import net.minecraft.world.entity.Entity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** Native message/error descriptors; no new command registration or mutation hook. */
@Mixin(TagCommand.class)
public interface TagCommandAccessor {
    @Accessor("RESPONSE_ADD")
    static CommandResponseTracker.MessagesWithArg<Entity,String> functionCompiler$getAddResponse() {
        throw new AssertionError();
    }
    @Accessor("RESPONSE_REMOVE")
    static CommandResponseTracker.MessagesWithArg<Entity,String> functionCompiler$getRemoveResponse() {
        throw new AssertionError();
    }
    @Accessor("ERROR_ADD_FAILED")
    static SimpleCommandExceptionType functionCompiler$getAddError() {
        throw new AssertionError();
    }
    @Accessor("ERROR_REMOVE_FAILED")
    static SimpleCommandExceptionType functionCompiler$getRemoveError() {
        throw new AssertionError();
    }
}
