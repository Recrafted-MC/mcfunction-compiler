package dev.functioncompiler.mixin;

import com.mojang.brigadier.exceptions.CommandSyntaxException;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.coordinates.Coordinates;
import net.minecraft.server.commands.CommandResponseTracker;
import net.minecraft.server.commands.LookAt;
import net.minecraft.server.commands.TeleportCommand;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Relative;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;
import org.spongepowered.asm.mixin.gen.Invoker;
import java.util.Set;

@Mixin(TeleportCommand.class)
public interface TeleportCommandAccessor {
    @Accessor("RESPONSE_TELEPORT_TO_POS")
    static CommandResponseTracker.MessagesWithArg<Entity,Vec3> functionCompiler$positionResponse(){throw new AssertionError();}
    @Accessor("RESPONSE_TELEPORT_TO_ENTITY")
    static CommandResponseTracker.MessagesWithArg<Entity,Entity> functionCompiler$entityResponse(){throw new AssertionError();}
    @Invoker("getRelatives")
    static Set<Relative> functionCompiler$relatives(Coordinates pos,Coordinates rot,boolean sameDimension){throw new AssertionError();}
    @Invoker("performTeleport")
    static void functionCompiler$relocate(CommandSourceStack source,Entity target,ServerLevel level,
            double x,double y,double z,Set<Relative> flags,float yaw,float pitch,LookAt lookAt)
            throws CommandSyntaxException {throw new AssertionError();}
}
