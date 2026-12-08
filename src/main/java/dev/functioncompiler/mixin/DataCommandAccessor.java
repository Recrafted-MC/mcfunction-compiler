package dev.functioncompiler.mixin;

import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import com.mojang.brigadier.exceptions.DynamicCommandExceptionType;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.NbtPathArgument.NbtPath;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.commands.data.DataAccessor;
import net.minecraft.server.commands.data.DataCommands;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;
import org.spongepowered.asm.mixin.gen.Invoker;

@Mixin(DataCommands.class)
public interface DataCommandAccessor {
    @Accessor("ERROR_MERGE_UNCHANGED")
    static SimpleCommandExceptionType functionCompiler$unchanged(){throw new AssertionError();}
    @Accessor("ERROR_EXPECTED_OBJECT")
    static DynamicCommandExceptionType functionCompiler$expectedObject(){throw new AssertionError();}
    @Invoker("getData")
    static int functionCompiler$get(CommandSourceStack source,DataAccessor target) throws CommandSyntaxException {throw new AssertionError();}
    @Invoker("getData")
    static int functionCompiler$getPath(CommandSourceStack source,DataAccessor target,NbtPath path) throws CommandSyntaxException {throw new AssertionError();}
    @Invoker("getNumeric")
    static int functionCompiler$getNumeric(CommandSourceStack source,DataAccessor target,NbtPath path,double scale) throws CommandSyntaxException {throw new AssertionError();}
    @Invoker("mergeData")
    static int functionCompiler$merge(CommandSourceStack source,DataAccessor target,CompoundTag value) throws CommandSyntaxException {throw new AssertionError();}
}
