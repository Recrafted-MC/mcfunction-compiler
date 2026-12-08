#!/usr/bin/env python3
"""IR077 paired fresh-JVM publisher CPU and allocation campaign."""
import hashlib
import json
import os
from pathlib import Path
import statistics as stats
import subprocess
import sys
import ci_typed_ir065_coverage as coverage
from ci_typed_ir077_measurement import flags, AllocationProbe, SpawnMeasurement
from ci_server_event_cpu import find_server_thread
from ci_typed_ir013 import stop

ROOT = coverage.base.ROOT
OUT = ROOT / "build/reports/COMPILER-IR-077"
NS = {"blastback":"erb", "veinminer":"vm", "spawn-animations":"spawnanimations"}
ORDERS = (("native","ir075","ir076"), ("ir075","ir076","native"), ("ir076","native","ir075"))
LIMIT = .05
MIN_CPU = 500_000_000

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n")

def spread(values):
    return (max(values)-min(values))/stats.mean(values)

def blastback(arm, metric, dest):
    import ci_typed_ir042_publisher as pub
    import ci_typed_ir048_census as frozen
    base = coverage.base
    base.OUT = pub.OUT = dest
    base.options = lambda _: flags(arm, "erb")
    assert hashlib.sha256(frozen.CENSUS.read_bytes()).hexdigest() == frozen.CENSUS_SHA
    reference = json.loads(frozen.CENSUS.read_bytes())["event"]["state"]
    p,c,log = base.launch("ir077-"+arm)
    probe = None
    try:
        thread = find_server_thread(p.pid)
        warm = []
        for i in range(4):
            event = pub.event(c, thread, "warm-"+str(i))
            warm.append(event); write(dest/"warmup.json", warm)
            assert event["state"] == reference
            if len(warm)>=2 and spread([e["cpu_ns_per_tick"] for e in warm[-2:]])<=LIMIT: break
        stable = spread([e["cpu_ns_per_tick"] for e in warm[-2:]])<=LIMIT
        if metric == "allocation": probe = AllocationProbe(dest/"allocation")
        event = pub.event(c, thread, "measured", allocation=probe)
        write(dest/"event.json", event)
        assert event["state"] == reference and event["max_sampled_capture"]>=1000
        assert 600<=event["ticks"]<=630
        warm_quality = all(e["cpu"]["host_quality_pass"] and
            e["cpu"]["server_thread_cpu_running_ns"]>=MIN_CPU and 600<=e["ticks"]<=630 for e in warm)
        return {"event":event, "cpu":event["cpu"], "ticks":event["ticks"], "work":1,
                "wall_ns":event["wall_ns"], "allocation":event.get("allocation"),
                "warmup_stable":stable, "warmup_host_quality":warm_quality,
                "holdout_stable":spread([e["cpu_ns_per_tick"] for e in warm[-2:]]+
                    [event["cpu_ns_per_tick"]])<=LIMIT if metric=="cpu" else None}
    finally:
        if probe: probe.close()
        stop(p,c,log)

def veinminer(arm, metric, dest):
    env = os.environ | {"FC_IR077_RUN_ARM":arm, "FC_IR077_METRIC":metric,
        "FC_IR077_OUTPUT":str(dest)}
    cmd = [sys.executable, str(ROOT/"scripts/run_veinminer_profile.py"),
        "--stack","fabric","--compiler-mode","off","--side","4","--capture-timeout","150",
        "--no-spark","--capture-server-thread-cpu","--tick-stability-diagnostics",
        "--setup-rcon-timeout-seconds","30","--startup-readiness-record",str(dest/"startup.json")]
    with (dest/"runner.log").open("w") as log:
        proc = subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=750)
    assert proc.returncode==0, (dest/"runner.log").read_text()[-4000:]
    event=json.loads((dest/"results.json").read_text())
    assert event["valid_native_workload"] and event["work_after"]==event["work_expected"]==63
    assert event["ir077_arm"]==arm and event["ir065_arm"] is None
    assert event["spark"] is None and not event["diagnostic_only"]
    return {"event":event,"cpu":event["server_thread_event_cpu"],"ticks":None,"work":63,
        "wall_ns":round(event["operation_completion_seconds"]*1e9),"allocation":event["ir077_allocation"],
        "warmup_stable":event["tick_pre_event_stability"]["stable"],"warmup_host_quality":True,
        "holdout_stable":None}

def spawn_animations(pack, arm, metric, dest):
    import ci_typed_ir066_spawn_oracle as spawn
    spawn.OUT=dest
    measurement=SpawnMeasurement(arm,metric,dest)
    try:
        event=spawn.run(pack,"native" if arm=="native" else "consolidated",
                        diagnostics=False,census=False,measurement=measurement)
    finally: measurement.close()
    write(dest/"event.json",event)
    assert event["passed"] and event["connected_players"]==4 and event["ticks"]==240 and len(event["actors"])==24
    for a in event["actors"]:
        assert a["active_ticks"]==60 and a["last"]-a["first"]+1==60 and a["completion"]==a["last"]+1
        assert 3<=a["first"]<=6, a
    m=event["measurement"]
    return {"event":event,"cpu":m["cpu"],"ticks":240,"work":24,"wall_ns":m["wall_ns"],
        "allocation":m["allocation"],"warmup_stable":m["idle"]["stable"],"warmup_host_quality":True,
        "holdout_stable":None}

def run(pack_name, metric, order_id):
    for key in list(os.environ):
        if key.startswith("FC_"): del os.environ[key]
    dest=OUT/pack_name/metric/str(order_id);dest.mkdir(parents=True,exist_ok=True)
    report={"pack":pack_name,"metric":metric,"order_id":order_id,"status":"started",
            "rows":[],"performance_claim":False}
    try:
        pack=coverage.source(pack_name)
        report["publisher_sha256"]=pack.sha256
        order=ORDERS[order_id]; order=order+tuple(reversed(order))
        for i,arm in enumerate(order):
            out=dest/("%02d-"%i+arm);out.mkdir()
            row={"index":i,"arm":arm,"flags":flags(arm,NS[pack_name]),"status":"started"}
            report["rows"].append(row);write(dest/"campaign.json",report)
            try:
                data=(blastback(arm,metric,out) if pack_name=="blastback" else
                      veinminer(arm,metric,out) if pack_name=="veinminer" else
                      spawn_animations(pack,arm,metric,out))
                row.update(data)
                cpu=row["cpu"]["server_thread_cpu_running_ns"]
                row["cpu_ns_per_work"]=cpu/row["work"]
                row["cpu_ns_per_tick"]=cpu/row["ticks"] if row["ticks"] else None
                if metric=="allocation":
                    assert row["allocation"] is not None
                    delta=row["allocation"]["delta"]
                    row["server_bytes_per_work"]=delta["server_bytes"]/row["work"]
                    row["server_bytes_per_tick"]=delta["server_bytes"]/row["ticks"] if row["ticks"] else None
                    row["jvm_bytes_per_work"]=delta["jvm_bytes"]/row["work"]
                else: assert row["allocation"] is None
                row["quality_pass"]=(row["cpu"]["host_quality_pass"] and cpu>=MIN_CPU and
                    row["warmup_stable"] and row["warmup_host_quality"] and row["holdout_stable"] is not False)
                row["status"]="complete"
            except Exception as exc:
                row.update(status="invalid",error=repr(exc))
            write(dest/"campaign.json",report)
            print("IR077_ARM",json.dumps({k:v for k,v in row.items() if k not in ("event","flags","allocation")}),flush=True)
        if pack_name=="spawn-animations" and all(r["status"]=="complete" for r in report["rows"]):
            keys=("id","present","present_ticks","duplicates","active","active_ticks","passed")
            stable=lambda r:[{k:a[k] for k in keys} for a in r["event"]["actors"]]
            assert all(stable(r)==stable(report["rows"][0]) for r in report["rows"])
            for r in report["rows"]:
                r["activation_median"]=stats.median(a["first"] for a in r["event"]["actors"])
                r["strict_3_5"]=all(3<=a["first"]<=5 for a in r["event"]["actors"])
            controls=[r["activation_median"] for r in report["rows"] if r["arm"]=="native"]
            assert all(min(controls)-1<=r["activation_median"]<=max(controls)+1 for r in report["rows"])
        report["status"]="complete" if all(r["status"]=="complete" for r in report["rows"]) else "invalid"
    except BaseException as exc:
        report.update(status="invalid",error=repr(exc));raise
    finally:write(dest/"campaign.json",report)
    assert report["status"]=="complete"

if __name__=="__main__":
    run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
