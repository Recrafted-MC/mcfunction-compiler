import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.ProtectionDomain;

/**
 * Diagnostic agent: observes class-definition bytes after the game loader's
 * transformations. Never replaces bytes, retransforms, or asserts purity.
 * Output is temporary; only fingerprints and selected javap text are archived.
 */
public final class IR054ClassCapture {
    private static final String[] PREFIXES = {
        "net/minecraft/commands/", "net/minecraft/server/commands/",
        "net/minecraft/world/scores/", "net/minecraft/world/level/storage/",
        "net/minecraft/world/level/timers/", "net/minecraft/world/level/entity/", "net/minecraft/server/level/",
        "net/minecraft/world/effect/", "net/minecraft/world/entity/", "net/minecraft/nbt/",
        "net/minecraft/world/item/component/CustomData", "net/minecraft/core/component/DataComponents",
        "net/minecraft/world/level/storage/TagValue",
        "net/minecraft/server/ServerFunction", "net/minecraft/server/MinecraftServer",
        "net/minecraft/server/ServerScoreboard", "net/minecraft/server/permissions/",
        "net/minecraft/util/Util", "net/minecraft/Util", "net/minecraft/advancements/predicates/",
        "net/minecraft/util/profiling/", "net/minecraft/util/profiling/metrics/",
        "com/mojang/brigadier/", "net/fabricmc/fabric/", "dev/functioncompiler/"
    };

    public static void premain(String output, Instrumentation instrumentation) throws Exception {
        Path root = Path.of(output).toAbsolutePath().resolve(Long.toString(ProcessHandle.current().pid()));
        Files.createDirectories(root);
        Files.writeString(root.resolve("agent-ready"), "IR054 definition observer\n");
        // Initialize file APIs before installing the observer.
        instrumentation.addTransformer(new ClassFileTransformer() {
            @Override public byte[] transform(ClassLoader loader, String name, Class<?> redef,
                    ProtectionDomain domain, byte[] bytes) {
                if (name == null) return null;
                boolean wanted = false;
                for (String prefix : PREFIXES) {
                    if (name.startsWith(prefix)) { wanted = true; break; }
                }
                if (!wanted) return null;
                try {
                    String key = loader == null ? "bootstrap" :
                        loader.getClass().getName() + "-" + Integer.toHexString(System.identityHashCode(loader));
                    Path target = root.resolve(key).resolve(name + ".class");
                    Files.createDirectories(target.getParent());
                    Files.write(target, bytes, java.nio.file.StandardOpenOption.CREATE_NEW);
                } catch (Exception e) {
                    try {
                        Files.writeString(root.resolve("capture-errors"), name + ": " + e + "\n",
                            java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND);
                    } catch (Exception ignored) {
                        System.err.println("IR054 capture error " + name + ": " + e);
                    }
                }
                return null;
            }
        }, false);
    }
}
