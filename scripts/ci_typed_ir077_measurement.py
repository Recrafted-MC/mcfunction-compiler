"""IR077 research-only measurement helpers. No JMX attach in CPU campaign."""
import json
import select
import subprocess
import time
from pathlib import Path
from ci_server_event_cpu import (find_server_thread, read_thread_schedstat,
    cgroup_throttle_count, event_cpu_delta, parse_tick_query, pre_event_stability)

FLAGS = ("RETURN_TRANSFER", "STANDALONE_TERMINALS", "GENERAL_DISPATCH",
         "CONTEXT_TRANSFER", "TAG_MUTATIONS", "GENERAL_SCORE", "DATA_TERMINALS",
         "SCHEDULE_TERMINALS", "EFFECT_TERMINALS", "TELEPORT_TERMINALS")
ARMS = ("native", "ir075", "ir076")

def flags(arm, ns):
    from ci_typed_ir065_coverage import flags as baseline
    assert arm in ARMS
    active = arm != "native"
    return baseline("consolidated" if active else "native", ns) | {
        "FC_TYPED_IR_" + f: str(active and (f != "TELEPORT_TERMINALS" or arm == "ir076")).lower()
        for f in FLAGS
    } | {
        "FC_TYPED_IR_DIAGNOSTICS": "false",
        "FC_IR065_CENSUS": "false",
        "FC_COMPILER_EXEC_CENSUS": "false",
        "FC_COMMAND_CALLBACK_METRICS": "false",
        "FC_COMMAND_CALLBACK_METRICS_ALL_QUEUES": "false",
        "FC_SELECTIVE_MACRO_ARGUMENTS_METRICS": "false",
        "FC_SCORE_ADD_METRICS": "false",
        "FC_RUNTIME_TRACE": "false",
        "FC_SCHED_ARCH_COUNTERS": "false",
    }

def allocation_delta(before, after):
    assert before["java_thread_id"] == after["java_thread_id"]
    keys = ("server_bytes", "jvm_bytes", "gc_collections", "gc_collection_time_ms")
    delta = {k: after[k] - before[k] for k in keys}
    assert all(v >= 0 for v in delta.values()), delta
    assert 0 < delta["server_bytes"] <= delta["jvm_bytes"], delta
    return delta

class AllocationProbe:
    def __init__(self, dest):
        self.dest = Path(dest)
        self.dest.mkdir(parents=True, exist_ok=True)
        self.proc = self.log = None

    def _line(self, timeout):
        assert select.select([self.proc.stdout], [], [], timeout)[0], "allocation sidecar timed out"
        line = self.proc.stdout.readline()
        if not line: raise RuntimeError("allocation sidecar exited; inspect stderr")
        return line.strip()

    def _snapshot(self):
        t0 = time.monotonic_ns()
        self.proc.stdin.write("snapshot\n"); self.proc.stdin.flush()
        row = json.loads(self._line(30))
        row.update(request_start_ns=t0, request_end_ns=time.monotonic_ns())
        return row

    def start(self, pid):
        assert self.proc is None
        self.log = (self.dest / "sidecar.stderr.log").open("w")
        java = Path(__file__).with_name("Ir077AllocationProbe.java")
        self.proc = subprocess.Popen(["java", "--add-modules", "jdk.attach", str(java), str(pid)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, text=True, bufsize=1)
        assert self._line(90) == "ready"
        self.before = self._snapshot()
        (self.dest / "before.json").write_text(json.dumps(self.before, indent=2))
        return self.before

    def finish(self):
        after = self._snapshot()
        (self.dest / "after.json").write_text(json.dumps(after, indent=2))
        result = {"before": self.before, "after": after, "delta": allocation_delta(self.before, after)}
        (self.dest / "delta.json").write_text(json.dumps(result, indent=2))
        self.close()
        return result

    def close(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                try:
                    self.proc.stdin.write("quit\n"); self.proc.stdin.flush()
                    self.proc.wait(timeout=10)
                except (OSError, subprocess.TimeoutExpired):
                    self.proc.kill(); self.proc.wait(timeout=10)
            self.proc.stdin.close(); self.proc.stdout.close()
            self.proc = None
        if self.log is not None:
            self.log.close(); self.log = None

class SpawnMeasurement:
    def __init__(self, arm, metric, dest):
        self.arm, self.metric = arm, metric
        self.probe = AllocationProbe(dest / "allocation") if metric == "allocation" else None

    def flags(self, ns): return flags(self.arm, ns)

    def start(self, launcher_pid, client):
        time.sleep(8)
        self.idle = pre_event_stability(parse_tick_query(client.command("tick query")))
        assert self.idle["stable"], self.idle
        self.thread = find_server_thread(launcher_pid)
        if self.probe: self.probe.start(self.thread[0])
        self.throttle = cgroup_throttle_count()
        self.before = read_thread_schedstat(*self.thread)
        self.wall = time.monotonic_ns()

    def finish(self):
        after = read_thread_schedstat(*self.thread)
        wall = time.monotonic_ns() - self.wall
        cpu = event_cpu_delta(self.before, after, self.throttle, cgroup_throttle_count())
        return {"cpu": cpu, "wall_ns": wall, "idle": self.idle,
                "allocation": self.probe.finish() if self.probe else None}

    def close(self):
        if self.probe: self.probe.close()
