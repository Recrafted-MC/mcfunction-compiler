import com.sun.management.ThreadMXBean;
import com.sun.tools.attach.VirtualMachine;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.management.GarbageCollectorMXBean;
import java.util.List;
import javax.management.MBeanServerConnection;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public class Ir077AllocationProbe {
    public static void main(String[] args) throws Exception {
        VirtualMachine vm = VirtualMachine.attach(args[0]);
        String address;
        try { address = vm.startLocalManagementAgent(); }
        finally { vm.detach(); }
        try (JMXConnector connector = JMXConnectorFactory.connect(new JMXServiceURL(address));
             BufferedReader input = new BufferedReader(new InputStreamReader(System.in))) {
            MBeanServerConnection connection = connector.getMBeanServerConnection();
            ThreadMXBean threads = ManagementFactory.newPlatformMXBeanProxy(
                connection, ManagementFactory.THREAD_MXBEAN_NAME, ThreadMXBean.class);
            if (!threads.isThreadAllocatedMemorySupported())
                throw new IllegalStateException("Thread allocation accounting unsupported");
            if (!threads.isThreadAllocatedMemoryEnabled()) threads.setThreadAllocatedMemoryEnabled(true);
            long server = -1;
            for (var info : threads.getThreadInfo(threads.getAllThreadIds())) {
                if (info != null && info.getThreadName().equals("Server thread")) {
                    if (server != -1) throw new IllegalStateException("Duplicate Server thread");
                    server = info.getThreadId();
                }
            }
            if (server < 0) throw new IllegalStateException("Missing Server thread");
            List<GarbageCollectorMXBean> collectors = ManagementFactory.getPlatformMXBeans(
                connection, GarbageCollectorMXBean.class);
            if (collectors.isEmpty()) throw new IllegalStateException("No GC beans");
            System.out.println("ready");
            System.out.flush();
            for (String line; (line = input.readLine()) != null;) {
                if (line.equals("quit")) break;
                if (!line.equals("snapshot")) throw new IllegalArgumentException(line);
                long bytes = threads.getThreadAllocatedBytes(server);
                long total = threads.getTotalThreadAllocatedBytes();
                long gcCount = 0, gcTime = 0;
                for (GarbageCollectorMXBean collector : collectors) {
                    long count = collector.getCollectionCount(), time = collector.getCollectionTime();
                    if (count < 0 || time < 0) throw new IllegalStateException("Unavailable GC counter");
                    gcCount += count;
                    gcTime += time;
                }
                if (bytes < 0 || total < bytes) throw new IllegalStateException("Invalid allocation counter");
                System.out.printf("{\"java_thread_id\":%d,\"server_bytes\":%d,\"jvm_bytes\":%d,\"gc_collections\":%d,\"gc_collection_time_ms\":%d}%n",
                    server, bytes, total, gcCount, gcTime);
                System.out.flush();
            }
        }
    }
}
