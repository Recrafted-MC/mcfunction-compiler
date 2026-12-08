#!/usr/bin/env python3
"""IR078A native vs consolidated publisher attribution and separate path census."""
import hashlib
import json
import os
import statistics
import subprocess
import sys
import ci_typed_ir065_coverage as coverage
import ci_typed_ir066_spawn_oracle as spawn
import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as frozen
from ci_typed_ir077_measurement import flags,SpawnMeasurement
from ci_typed_ir078a_profile import Recording
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop

ROOT=coverage.base.ROOT
OUT=ROOT/"build/reports/COMPILER-IR-078A-CORRECTED"
NS={"blastback":"erb","veinminer":"vm","spawn-animations":"spawnanimations"}
ORDER=("native","ir076","ir076","native")
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2)+"\n")
def actor_gate(e):
    assert e["passed"] and e["ticks"]==240 and e["connected_players"]==4 and len(e["actors"])==24,e
    for a in e["actors"]:
        assert a["active_ticks"]==60 and a["last"]-a["first"]+1==60 and a["completion"]==a["last"]+1 and 3<=a["first"]<=6,a

class SpawnProfile(SpawnMeasurement):
    def __init__(self,arm,metric,dest):
        super().__init__(arm,metric,dest)
        self.recording=Recording(dest,metric)
    def start(self,pid,client):
        # Reuse idle and Server-thread readiness checks; attach before closing CPU start boundary.
        super().start(pid,client)
        self.recording.start(self.thread[0])
        from ci_server_event_cpu import read_thread_schedstat,cgroup_throttle_count
        import time
        self.throttle=cgroup_throttle_count()
        self.before=read_thread_schedstat(*self.thread)
        self.wall=time.monotonic_ns()
    def finish(self):
        result=super().finish()
        result["profile"]=self.recording.finish()
        return result
    def close(self):
        self.recording.close();super().close()

def profile(pack,name,arm,metric,dest):
    rec=Recording(dest,metric)
    if name=="blastback":
        base=coverage.base;base.OUT=pub.OUT=dest
        base.options=lambda _:flags(arm,NS[name])
        assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest()==frozen.CENSUS_SHA
        reference=json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
        p,c,log=base.launch("profile-"+arm)
        try:
            thread=find_server_thread(p.pid)
            warm=[]
            for i in range(2):
                e=pub.event(c,thread,"warm-"+str(i));warm.append(e);write(dest/"warmup.json",warm)
                assert e["state"]==reference
            e=pub.event(c,thread,"profile",recording=rec)
            write(dest/"event.json",e)
            assert e["state"]==reference and e["max_sampled_capture"]>=1000 and 600<=e["ticks"]<=630
            cpu=e["cpu"];work=e["ticks"]
        finally:rec.close();stop(p,c,log)
    elif name=="veinminer":
        env=os.environ|{"FC_IR077_RUN_ARM":arm,"FC_IR077_METRIC":metric,"FC_IR077_OUTPUT":str(dest)}
        cmd=[sys.executable,str(ROOT/"scripts/run_veinminer_profile.py"),"--stack","fabric",
             "--compiler-mode","off","--side","4","--capture-timeout","150","--no-spark",
             "--capture-server-thread-cpu","--tick-stability-diagnostics",
             "--setup-rcon-timeout-seconds","30","--startup-readiness-record",str(dest/"startup.json")]
        with (dest/"runner.log").open("w") as log:
            p=subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=750)
        assert p.returncode==0,(dest/"runner.log").read_text()[-4000:]
        e=json.loads((dest/"results.json").read_text())
        assert e["valid_native_workload"] and e["work_after"]==e["work_expected"]==63
        assert e["ir077_arm"]==arm and e["diagnostic_only"] and e["ir078_profile"]
        cpu=e["server_thread_event_cpu"];work=63
    else:
        spawn.OUT=dest;m=SpawnProfile(arm,metric,dest)
        try:e=spawn.run(pack,"native" if arm=="native" else "consolidated",measurement=m)
        finally:m.close()
        write(dest/"event.json",e);actor_gate(e)
        cpu=e["measurement"]["cpu"];work=240
    assert cpu["host_quality_pass"] and cpu["server_thread_cpu_running_ns"]>=500_000_000,cpu
    attribution=rec.analyze(cpu["server_thread_tid"])
    return {"cpu":cpu,"normalizer":work,"profile_sha256":hashlib.sha256(rec.path.read_bytes()).hexdigest(),
        "attribution":attribution,"event":e}

def census(pack,name,arm,dest):
    # Separate JVMs; these measurements are entry/exposure counts, not CPU timings.
    native=arm=="native";mode="native" if native else "consolidated"
    for key,value in flags(arm,NS[name]).items():os.environ[key]=value
    coverage.OUT=dest
    if name=="spawn-animations":
        spawn.OUT=dest
        e=spawn.run(pack,mode,diagnostics=not native,census=True);actor_gate(e)
        c=coverage.parse((dest/("spawn-"+mode+".server.log")).read_text(errors="replace"),NS[name],pack)
        r={"event":e,"census":c}
    else:r=(coverage.blastback if name=="blastback" else coverage.veinminer)(pack,mode,NS[name])
    coverage.qualify(r,mode)
    c=r["census"];s=c["summary"]
    assert s["exact_entry_denominator"] and s["joined_plain_source_sites"]==s["plain_source_sites"]
    return r

def main(name,metric):
    for k in list(os.environ):
        if k.startswith("FC_"):del os.environ[k]
    dest=OUT/name/metric;dest.mkdir(parents=True,exist_ok=True)
    report={"name":name,"metric":metric,"status":"started","diagnostic_only":True,"rows":[]}
    try:
        pack=coverage.source(name);report["publisher_sha256"]=pack.sha256
        for i,arm in enumerate(ORDER if metric!="census" else ("native","ir076")):
            out=dest/(str(i)+"-"+arm);out.mkdir()
            row={"arm":arm,"status":"started"};report["rows"].append(row);write(dest/"report.json",report)
            try:
                result=census(pack,name,arm,out) if metric=="census" else profile(pack,name,arm,metric,out)
                row.update(result,status="complete")
                if metric=="census":
                    print("IR078A_CENSUS",json.dumps({"arm":arm,"summary":result["census"]["summary"],
                        "runtime_deltas":result["runtime_deltas"]}),flush=True)
                else:
                    a=result["attribution"]
                    print("IR078A_PROFILE",json.dumps({"arm":arm,"samples":a["samples"],"weight":a["total_weight"],
                        "categories":a["categories"],"paths":a["overlapping_paths"],"top_leaves":a["top_leaves"][:15],
                        "ess":a["effective_sample_size"],"max_weight_fraction":a["max_sample_weight_fraction"],
                        "window":a["window"],"callers":a["top_subsystem_callers"]}),flush=True)
            except Exception as exc:row.update(status="invalid",error=repr(exc));print("IR078A_ERROR",repr(exc),flush=True)
            finally:write(dest/"report.json",report)
        report["status"]="complete" if all(r["status"]=="complete" for r in report["rows"]) else "invalid"
    except BaseException as exc:report.update(status="invalid",error=repr(exc));raise
    finally:write(dest/"report.json",report)
    assert report["status"]=="complete"
if __name__=="__main__":main(sys.argv[1],sys.argv[2])
