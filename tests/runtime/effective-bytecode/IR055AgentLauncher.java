import java.lang.instrument.Instrumentation;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

/** Keep diagnostic ASM isolated from Fabric, Gradle and Minecraft loaders. */
public final class IR055AgentLauncher {
    public static void premain(String helper, Instrumentation inst) throws Exception {
        Path dir=Path.of(IR055AgentLauncher.class.getProtectionDomain().getCodeSource()
            .getLocation().toURI()).getParent();
        URLClassLoader isolated=new URLClassLoader(new URL[]{
            dir.resolve("link-worker.jar").toUri().toURL(),
            dir.resolve("asm-9.9.jar").toUri().toURL()
        },ClassLoader.getPlatformClassLoader());
        // Transformer retains its defining loader; do not close it while active.
        Class.forName("IR055LambdaAgent",true,isolated)
            .getMethod("premain",String.class,Instrumentation.class).invoke(null,helper,inst);
    }
}
