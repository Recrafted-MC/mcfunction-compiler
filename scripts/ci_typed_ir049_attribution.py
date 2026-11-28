#!/usr/bin/env python3
"""IR049: descriptive on-CPU stack attribution, original publisher event."""
from __future__ import annotations
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir013 import stop
from ci_server_event_cpu import find_server_thread
from analyze_veinminer_jfr_cpu import interpret_events, _frames

OUT=pub.base.ROOT/"build/reports/COMPILER-IR-049-ATTRIBUTION"
SCHEDULE=("native","validated","validated","native")
MIN_CPU=500_000_000
# Nearest identifiable frame, not inclusive ancestor totals. Distinguish
# necessary game state operations from potential command orchestration.
GROUPS=(
    ("selector-query",("net.minecraft.commands.arguments.selector.","net.minecraft.world.level.entity.","net.minecraft.world.level.EntityGetter","net.minecraft.server.level.ServerEntityGetter")),
    ("nbt-and-codec",("net.minecraft.nbt.","com.mojang.serialization.","net.minecraft.util.datafix.")),
    ("score-state",("net.minecraft.world.scores.",)),
    ("world-entity-state",("net.minecraft.world.entity.","net.minecraft.world.level.","net.minecraft.world.phys.","net.minecraft.server.level.","net.minecraft.world.item.")),
    ("data-command",("net.minecraft.server.commands.data.","net.minecraft.server.commands.DataCommands")),
    ("score-command",("net.minecraft.server.commands.ScoreboardCommand",)),
    ("execute-command",("net.minecraft.server.commands.ExecuteCommand",)),
    ("function-command",("net.minecraft.server.commands.FunctionCommand",)),
    ("queue-or-function",("net.minecraft.commands.execution.","net.minecraft.commands.functions.","net.minecraft.server.ServerFunctionManager")),
    ("brigadier",("com.mojang.brigadier.",)),
    ("compiler",("dev.functioncompiler.",)),
)
# These ancestor-presence counters overlap deliberately.
PATHS={
    "function-queue":("net.minecraft.commands.execution.","net.minecraft.server.ServerFunctionManager"),
    "selector":("net.minecraft.commands.arguments.selector.",),
    "nbt-codec":("net.minecraft.nbt.","com.mojang.serialization."),
    "score-state":("net.minecraft.world.scores.",),
    "compiler":("dev.functioncompiler.",),
    "typed-score":("dev.functioncompiler.TypedScoreIR",),
    "typed-context":("dev.functioncompiler.TypedContextDispatch",),
    "build-contexts":("net.minecraft.commands.execution.tasks.BuildContexts",),
    "macro-instantiation":("net.minecraft.commands.functions.MacroFunction",),
}
def nearest(frames):
    for clazz,_ in frames:
        for name,prefixes in GROUPS:
            if clazz.startswith(prefixes):
                return name
        # Keep unknown Minecraft work separate instead of walking up
        # to a generic enclosing queue or compiler frame.
        if clazz.startswith("net.minecraft."):
            return "other-minecraft"
    return "other-runtime"

def distribution(events,tid):
    quality=interpret_events(events,tid)
    counts=Counter()
    paths=Counter()
    leaves=Counter()
    stacks=Counter()
    truncated=0
    for event in events:
        if event.get("type")!="jdk.CPUTimeSample":continue
        v=event.get("values") or {}
        t=v.get("eventThread") or {}
        if t.get("javaName")!="Server thread" or int(t.get("osThreadId") or -1)!=tid:continue
        frames=_frames(v)
        if v.get("failed") is True or not frames:continue
        truncated+=int((v.get("stackTrace") or {}).get("truncated") is True)
        category=nearest(frames)
        counts[category]+=1
        leaves[(category,".".join(frames[0]))]+=1
        stacks[(category,tuple(".".join(f) for f in frames[:12]))]+=1
        for name,prefixes in PATHS.items():
            if any(clazz.startswith(prefixes) for clazz,_ in frames):
                paths[name]+=1
    n=quality["valid_server_cpu_samples"]
    assert sum(counts.values())==n
    return {"quality":quality,"truncated_samples":truncated,
            "nearest_frame_categories":{k:{"samples":v,"fraction":v/n} for k,v in counts.most_common()},
            "overlapping_ancestor_presence":{k:{"samples":paths[k],"fraction":paths[k]/n} for k in PATHS},
            "top_leaf_methods":[{"category":k[0],"method":k[1],"samples":v} for k,v in leaves.most_common(40)],
            "top_stack_prefixes":[{"category":k[0],"frames":k[1],"samples":v} for k,v in stacks.most_common(30)],
            "interpretation":"Nearest identifiable frame buckets are disjoint descriptive samples, not exclusive method timings or removable CPU. Ancestor presence overlaps; never sum it."}

def jcmd(pid,*args):
    r=subprocess.run(["jcmd",str(pid),*args],text=True,capture_output=True,timeout=45,check=True)
    return r.stdout+"\n"+r.stderr

class RecordingBoundary:
    def __init__(self,client,pid,path):
        self.client=client
        self.pid=pid
        self.path=path
        self.started=False
        self.messages=[]
    def finish(self):
        if self.started:
            self.messages.append(jcmd(self.pid,"JFR.stop","name=ir049",f"filename={self.path.resolve()}"))
            self.started=False
            assert self.path.is_file() and self.path.stat().st_size>0
    def command(self,command):
        if command=="functioncompiler exec-census-start":
            self.messages.append(jcmd(self.pid,"JFR.start","name=ir049","settings=profile",
                "jdk.CPUTimeSample#enabled=true","jdk.CPUTimeSample#throttle=5ms",
                "jdk.CPUTimeSample#stackTrace=true","jdk.CPUTimeSamplesLost#enabled=true",
                "jdk.ExecutionSample#enabled=false"))
            self.started=True
            return "FC_EXEC started (JFR boundary only)"
        if command=="functioncompiler exec-census-stop":
            self.finish()
            return "FC_EXEC ended overflow=0 (JFR boundary only)"
        return self.client.command(command)

def options(arm):
    # Entire erb namespace, not the prior five-function experiment.
    # No IR048 activation. Both arms use the production JAR.
    return pub.base.DISABLED_FLAGS | {
        "FC_WRAPPER_PROBE":str(arm=="validated").lower(),
        "FC_TYPED_COMPILER_PROFILE":"validated" if arm=="validated" else "",
        "FC_TYPED_IR_NAMESPACE":"erb" if arm=="validated" else "",
        "FC_TYPED_IR_MODE":"bytecode" if arm=="validated" else "",
        "FC_TYPED_IR_FUNCTION_FILTER":"",
        "FC_TYPED_IR_CONTEXT_DISPATCH":"false",
        "FC_TYPED_IR_DIRECT_FUNCTION":"false",
        "FC_TYPED_IR_DIAGNOSTICS":"false",
        "FC_IR048_CENSUS":"false",
        "FC_IR041_COMPILE_TIMING":"false",
        "FC_FUNCTION_TIMING":"false",
        "FC_RUNTIME_TRACE":"false",
        "FC_COMMAND_CALLBACK_METRICS":"false",
        "FC_SCORE_ADD_METRICS":"false",
        "FC_SCORE_ADD_TIMING":"false",
        "FC_SCHED_ARCH_COUNTERS":"false",
    }

def run(index,arm,reference):
    label=f"boot-{index}-{arm}"
    pub.base.OUT=OUT
    pub.base.options=lambda _:options(arm)
    proc,client,log=pub.base.launch(label)
    r={"index":index,"arm":arm,"status":"started","warmup":[]}
    boundary=None
    try:
        status=client.command("functioncompiler status")
        r["profile"]=status
        assert "fixture_build=false" in status,status
        assert ("typed_profile=validated" in status)==(arm=="validated"),status
        thread=find_server_thread(proc.pid)
        r["thread"]=thread
        for i in range(2):
            e=pub.event(client,thread,label+f"-warm{i}")
            r["warmup"].append(e)
            assert e["state"]==reference,"warmup restoration mismatch"
            pub.save(label,r)
        path=OUT/(label+".jfr")
        boundary=RecordingBoundary(client,thread[0],path)
        e=pub.event(boundary,thread,label+"-profile",census=True)
        r["event"]=e
        r["jfr_messages"]=boundary.messages
        assert e["state"]==reference,"profiled restoration mismatch"
        assert e["cpu"]["host_quality_pass"] and e["environment"]["affinity_stable"],"host quality failed"
        assert e["cpu"]["server_thread_cpu_running_ns"]>=MIN_CPU and 600<=e["ticks"]<=630
        r["profile_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
        raw=subprocess.run(["jfr","print","--json","--stack-depth","128","--events",
            "jdk.CPUTimeSample,jdk.CPUTimeSamplesLost",str(path)],text=True,capture_output=True,timeout=120,check=True)
        events=json.loads(raw.stdout)["recording"]["events"]
        r["attribution"]=distribution(events,thread[1])
        r["status"]="accepted"
        return r
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc))
        raise
    finally:
        if boundary is not None:
            try:boundary.finish()
            except Exception as exc:r["jfr_stop_error"]=repr(exc)
            r["jfr_messages"]=boundary.messages
        stop(proc,client,log)
        pub.save(label,r)
        print("IR049_BOOT "+json.dumps({k:v for k,v in r.items() if k not in ("profile","warmup","event","attribution","jfr_messages")} | {"attribution":r.get("attribution",{}).get("nearest_frame_categories")}),flush=True)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    pub.OUT=OUT
    raw=census.CENSUS.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==census.CENSUS_SHA
    reference=json.loads(raw)["event"]["state"]
    r={"status":"started","publisher":pub.base.original_publisher(),"schedule":SCHEDULE,
       "diagnostic_only":True,"production_promotion":False,"boots":[]}
    try:
        for i,arm in enumerate(SCHEDULE):
            r["boots"].append(run(i,arm,reference))
            pub.save("results",r)
        r["status"]="observed"
        print("IR049_SUMMARY "+json.dumps({"status":r["status"],"boots":[{"arm":b["arm"],
            "samples":b["attribution"]["quality"]["valid_server_cpu_samples"],
            "categories":b["attribution"]["nearest_frame_categories"]} for b in r["boots"]]}),flush=True)
    except BaseException as exc:
        r.update(status="invalid",error=repr(exc));raise
    finally:pub.save("results",r)

if __name__=="__main__":main()
