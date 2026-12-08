"""Research-only JFR attribution. CPU and allocation recordings are separate."""
import hashlib
import time
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from collections import Counter
from analyze_veinminer_jfr_cpu import _frames, interpret_events

# Prefer the innermost recognized frame; stop at unclassified Minecraft code.
# Generic JDK work inherits its nearest recognizable owner, not its outermost caller.
GROUPS=(
 ("compiler-generated",("dev.functioncompiler.TypedScoreIR$Generated$",)),
 ("macro-instantiation",("net.minecraft.commands.functions.MacroFunction","net.minecraft.commands.functions.StringTemplate","net.minecraft.commands.functions.InstantiatedFunction","net.minecraft.commands.functions.CommandFunction")),
 ("macro-provider",("net.minecraft.server.commands.FunctionCommand$1","net.minecraft.server.commands.FunctionCommand$2","dev.functioncompiler.SelectiveMacroArgumentPrototype")),
 ("selector",("net.minecraft.commands.arguments.selector.","net.minecraft.world.level.entity.","net.minecraft.world.level.EntityGetter","net.minecraft.server.level.ServerEntityGetter")),
 ("nbt-codec",("net.minecraft.nbt.","com.mojang.serialization.","net.minecraft.util.datafix.")),
 ("score-state",("net.minecraft.world.scores.",)),
 ("context-state",("net.minecraft.commands.CommandSourceStack",)),
 ("world-entity",("net.minecraft.world.entity.","net.minecraft.world.level.","net.minecraft.world.phys.","net.minecraft.server.level.","net.minecraft.world.item.")),
 ("data-command",("net.minecraft.server.commands.data.","net.minecraft.server.commands.DataCommands")),
 ("score-command",("net.minecraft.server.commands.ScoreboardCommand",)),
 ("execute-command",("net.minecraft.server.commands.ExecuteCommand",)),
 ("function-command",("net.minecraft.server.commands.FunctionCommand",)),
 ("native-queue",("net.minecraft.commands.execution.","net.minecraft.server.ServerFunctionManager")),
 ("brigadier",("com.mojang.brigadier.",)),
 ("compiler-runtime",("dev.functioncompiler.",)),
)
PATHS={
 "native-queue":("net.minecraft.commands.execution.","net.minecraft.server.ServerFunctionManager"),
 "build-contexts":("net.minecraft.commands.execution.tasks.BuildContexts",),
 "native-leaf":("net.minecraft.commands.execution.tasks.ExecuteCommand",),
 "compiler":("dev.functioncompiler.",),
 "generated":("dev.functioncompiler.TypedScoreIR$Generated$",),
 "compositional":("dev.functioncompiler.CompositionalCommandPlan",),
 "typed-score":("dev.functioncompiler.TypedScoreIR",),
 "selector":("net.minecraft.commands.arguments.selector.",),
 "nbt-codec":("net.minecraft.nbt.","com.mojang.serialization."),
 "macro-instantiation":("net.minecraft.commands.functions.MacroFunction",),
 "function-command":("net.minecraft.server.commands.FunctionCommand",),
 "score-state":("net.minecraft.world.scores.",),
 "entity-data-provider":("net.minecraft.server.commands.data.EntityDataAccessor",),
 "storage-data-provider":("net.minecraft.server.commands.data.StorageDataAccessor",),
 "macro-provider":("net.minecraft.server.commands.FunctionCommand$1","net.minecraft.server.commands.FunctionCommand$2"),
 "data-terminal":("dev.functioncompiler.DataTerminal","net.minecraft.server.commands.data.DataCommands"),
 "entity-serialization":("net.minecraft.world.entity.Entity.save","net.minecraft.world.entity.Entity.saveWithoutId"),
}
def category(frames):
    for clazz,method in frames:
        for name,prefixes in GROUPS:
            if clazz.startswith(prefixes):return name
        if clazz.startswith("net.minecraft."):return "other-minecraft"
    return "other-runtime"

def timestamp(event):
    raw=(event.get("values") or {}).get("startTime")
    if not raw:raise ValueError("missing JFR timestamp")
    return datetime.fromisoformat(raw.replace("Z","+00:00"))

def window_events(events,tid,metric,start,end):
    # Allocation weights cover bytes since the preceding sample for that thread.
    # Exclude the first in-window sample prospectively, even if its weight is small.
    relevant=[e for e in events if e.get("type") in ("jdk.CPUTimeSample","jdk.CPUTimeSamplesLost","jdk.ObjectAllocationSample")]
    inside=[e for e in relevant if start<=timestamp(e)<=end]
    removed=None
    if metric=="profile-allocation":
        server=[e for e in inside if e.get("type")=="jdk.ObjectAllocationSample" and
                int(((e.get("values") or {}).get("eventThread") or {}).get("osThreadId") or -1)==tid]
        if server:
            first=min(server,key=timestamp);inside.remove(first)
            removed={"timestamp":timestamp(first).isoformat(),"weight":first["values"].get("weight")}
    return inside,{"pre_window_events":sum(timestamp(e)<start for e in relevant),
        "post_window_events":sum(timestamp(e)>end for e in relevant),"first_in_window_allocation_excluded":removed}

def distribution(events, tid, metric, min_samples=None):
    cpu=metric=="profile-cpu"
    kind="jdk.CPUTimeSample" if cpu else "jdk.ObjectAllocationSample"
    minimum=min_samples if min_samples is not None else (150 if cpu else 100)
    quality=interpret_events(events,tid,min_samples=minimum) if cpu else {}
    counts,paths,leaves,stacks,objects=Counter(),Counter(),Counter(),Counter(),Counter()
    n=total=truncated=missing=missing_weight=0
    weights=[]; callers=Counter()
    for event in events:
        if event.get("type")!=kind:continue
        v=event.get("values") or {};t=v.get("eventThread") or {}
        if t.get("javaName")!="Server thread" or int(t.get("osThreadId") or -1)!=tid:continue
        weight=1 if cpu else int(v.get("weight") or 0)
        if weight<=0:raise ValueError("invalid allocation sample weight")
        frames=_frames(v)
        if v.get("failed") is True or not frames:
            missing+=1;missing_weight+=weight;continue
        n+=1;total+=weight;weights.append(weight)
        truncated+=int((v.get("stackTrace") or {}).get("truncated") is True)
        group=category(frames);counts[group]+=weight
        leaves[(group,".".join(frames[0]))]+=weight
        stacks[(group,tuple(".".join(f) for f in frames[:20]))]+=weight
        if not cpu:objects[str((v.get("objectClass") or {}).get("name","unknown"))]+=weight
        for name,prefix in PATHS.items():
            if any((c+"."+m if name=="entity-serialization" else c).startswith(prefix) for c,m in frames):paths[name]+=weight
        if group in ("selector","nbt-codec"):
            for c,m in frames:
                if c.startswith(("net.minecraft.server.commands.","dev.functioncompiler.","net.minecraft.world.entity.")):
                    callers[(group,c+"."+m)]+=weight
                    break
    if n<minimum or missing_weight/(total+missing_weight)>.10:
        raise ValueError(f"insufficient usable {metric} samples: {n}, missing={missing}")
    assert sum(counts.values())==total
    if cpu:assert n==quality["valid_server_cpu_samples"]
    ess=total**2/sum(w*w for w in weights)
    concentration=max(weights)/total
    allocation_quality=cpu or (ess>=50 and concentration<=.10)
    return {"metric":metric,"quality":quality,"samples":n,"total_weight":total,
        "effective_sample_size":ess,"max_sample_weight_fraction":concentration,
        "allocation_weight_quality_pass":allocation_quality,
        "top_sample_weights":sorted(weights,reverse=True)[:20],
        "top_subsystem_callers":[{"category":k[0],"caller":k[1],"weight":v} for k,v in callers.most_common(30)],
        "missing_samples":missing,"missing_weight":missing_weight,"truncated_samples":truncated,
        "unit":"sample" if cpu else "JFR allocation sample weight (bytes, estimate)",
        "categories":{k:{"weight":v,"fraction":v/total} for k,v in counts.most_common()},
        "overlapping_paths":{k:{"weight":paths[k],"fraction":paths[k]/total} for k in PATHS},
        "top_leaves":[{"category":k[0],"method":k[1],"weight":v} for k,v in leaves.most_common(50)],
        "top_stacks":[{"category":k[0],"frames":k[1],"weight":v} for k,v in stacks.most_common(50)],
        "top_allocated_classes":objects.most_common(50),
        "interpretation":"Disjoint nearest identifiable stack category; JDK leaf work may be attributed to its nearest recognized caller. Inclusive paths overlap. Neither is exact exclusive timing, eliminated work, or causal performance."}

def jcmd(pid,*args):
    r=subprocess.run(["jcmd",str(pid),*args],capture_output=True,text=True,timeout=60,check=True)
    return r.stdout+"\n"+r.stderr

class Recording:
    def __init__(self,dest,metric):
        self.dest=Path(dest);self.dest.mkdir(parents=True,exist_ok=True)
        self.path=self.dest/"event.jfr";self.metric=metric;self.pid=None;self.active=False
    def start(self,pid):
        self.pid=pid
        cpu=self.metric=="profile-cpu"
        # default settings minimize unrelated events; explicitly enable only the target sampler.
        msg=jcmd(pid,"JFR.start","name=ir078a","settings=default",
            "jdk.ExecutionSample#enabled=false","jdk.NativeMethodSample#enabled=false",
            "jdk.ObjectAllocationInNewTLAB#enabled=false","jdk.ObjectAllocationOutsideTLAB#enabled=false",
            "jdk.CPUTimeSample#enabled="+str(cpu).lower(),"jdk.CPUTimeSample#throttle=5ms",
            "jdk.CPUTimeSample#stackTrace=true","jdk.CPUTimeSamplesLost#enabled="+str(cpu).lower(),
            "jdk.ObjectAllocationSample#enabled="+str(not cpu).lower(),
            "jdk.ObjectAllocationSample#stackTrace=true","jdk.ObjectAllocationSample#throttle=500/s")
        self.active=True
        (self.dest/"jfr-start.txt").write_text(msg)
        time.sleep(5)  # pre-roll: establish allocation sampling before the event
        self.window_start=datetime.now(timezone.utc)
        (self.dest/"window-start.txt").write_text(self.window_start.isoformat())
    def finish(self):
        assert self.active
        self.window_end=datetime.now(timezone.utc)
        (self.dest/"window-end.txt").write_text(self.window_end.isoformat())
        msg=jcmd(self.pid,"JFR.stop","name=ir078a","filename="+str(self.path.resolve()))
        self.active=False
        (self.dest/"jfr-stop.txt").write_text(msg)
        assert self.path.is_file() and self.path.stat().st_size>0
        return {"sha256":hashlib.sha256(self.path.read_bytes()).hexdigest(),"file":self.path.name}
    def close(self):
        if self.active:
            try:self.finish()
            except Exception as exc:(self.dest/"jfr-close-error.txt").write_text(repr(exc))
    def analyze(self,tid):
        kinds="jdk.CPUTimeSample,jdk.CPUTimeSamplesLost" if self.metric=="profile-cpu" else "jdk.ObjectAllocationSample"
        r=subprocess.run(["jfr","print","--json","--stack-depth","128","--events",kinds,str(self.path)],
            capture_output=True,text=True,timeout=120,check=True)
        events=json.loads(r.stdout)["recording"]["events"]
        start=datetime.fromisoformat((self.dest/"window-start.txt").read_text())
        end=datetime.fromisoformat((self.dest/"window-end.txt").read_text())
        events,window=window_events(events,tid,self.metric,start,end)
        result=distribution(events,tid,self.metric)
        result["window"]=window|{"start":start.isoformat(),"end":end.isoformat()}
        (self.dest/"attribution.json").write_text(json.dumps(result,indent=2)+"\n")
        if not result["allocation_weight_quality_pass"]:
            raise ValueError("allocation weights concentrated; attribution retained but unqualified")
        return result
