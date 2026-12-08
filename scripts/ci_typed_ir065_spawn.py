#!/usr/bin/env python3
"""Pinned Spawn Animations: genuine player/actor activation and completion pilot.
No Spark, no timing inference. Same source census as other publisher arms.
"""
import os
import subprocess
import shutil
import secrets
import time
import re
from pathlib import Path
import run_spawn_animations_profile as sa
from run_veinminer_profile import generate_packet_ids
from ci_smoke_server import wait_for_rcon, unused_port
from ci_typed_ir013 import stop
from ci_typed_ir065_coverage import Boundary, parse, deltas

def run(pack,arm,ns,out,flags):
    label="spawn-"+arm
    work=sa.ROOT/"build"/"runtime-runs"/("ir065-"+label)
    if work.exists():shutil.rmtree(work)
    work.mkdir(parents=True)
    packs=work/"world/datapacks";packs.mkdir(parents=True)
    shutil.copy2(pack.path,packs/"spawnanimations.zip")
    assert sa.sha256(packs/"spawnanimations.zip")==sa.SPAWN_PACK_SHA256
    names=[f"FCPlayer{i:02d}" for i in range(1,5)]
    sa.write_spawn_fixture_pack(packs/"function_compiler_benchmark",names,24)
    # Use the current 26.3 pack format already used by the Blastback/Vein
    # Miner harness; this modifies only our fixture, not publisher bytes.
    import json
    (packs/"function_compiler_benchmark/pack.mcmeta").write_text(json.dumps(
        {"pack":{"description":"IR065 actor fixture","min_format":[97,1],"max_format":[97,1]}}))
    (work/"eula.txt").write_text("eula=true\n")
    port,rcon_port=unused_port(),unused_port()
    pw=secrets.token_hex(16)
    (work/"server.properties").write_text("\n".join([
        "online-mode=false","white-list=false","enable-rcon=true","broadcast-rcon-to-ops=false",
        "level-name=world","level-seed=264010","pause-when-empty-seconds=-1",
        "view-distance=4","simulation-distance=4","max-tick-time=-1","max-players=6",
        f"server-port={port}",f"rcon.port={rcon_port}",f"rcon.password={pw}"])+"\n")
    server_jar=sa.locate_official_server_jar()
    assert sa.sha256(server_jar)==sa.SERVER_JAR_SHA256
    packets=generate_packet_ids(server_jar)
    log=(out/(label+".server.log")).open("w")
    p=subprocess.Popen([str(sa.ROOT/"gradlew"),"--no-daemon",
                        "-Dorg.gradle.jvmargs=-Xmx1G -Dfile.encoding=UTF-8",
                        "-PfcJvmArgs=-Xms512M,-Xmx3G",
                        f"-PfcRunDirectory={work.relative_to(sa.ROOT)}","runServer"],
                        cwd=sa.ROOT,env=os.environ|flags,stdout=log,stderr=subprocess.STDOUT,
                        stdin=subprocess.PIPE)
    c=None;bots=[]
    try:
        c=wait_for_rcon(p,rcon_port,pw,timeout_seconds=300)
        assert "spawnanimations" in c.command("datapack list enabled").lower()
        for name in names:
            bots.append(sa.PlayerBot(name,sa.SERVER_HOST,port,packets).connect())
            c.command(f"gamemode creative {name}")
        c.command("gamerule doDaylightCycle false")
        c.command("gamerule doMobSpawning false")
        c.command("time set midnight")
        deadline=time.monotonic()+40
        while time.monotonic()<deadline:
            raw=c.command("scoreboard players get $version ts.sa.settings")
            if re.search(r"\b5023\b",raw):break
            time.sleep(.25)
        else:raise AssertionError("publisher version initialization failed: "+raw)
        c.command("gamerule sendCommandFeedback false")
        c.command("kill @e[type=!minecraft:player]")
        boundary=Boundary(c,arm)
        assert "FC_EXEC started" in boundary.command("functioncompiler exec-census-start")
        c.command("function function_compiler_benchmark:spawn_actors")
        actors="@e[type=minecraft:zombie,tag=fc_sa]"
        active="@e[type=minecraft:zombie,tag=fc_sa,tag=ts.sa.verify]"
        peak=0;consecutive=0;polls=0
        deadline=time.monotonic()+50
        while time.monotonic()<deadline:
            count=sa.count_entities(c,"#fc_actors","ts.sa.count",actors)
            n=sa.count_entities(c,"#fc_animating","ts.sa.count",active)
            peak=max(peak,n);polls+=1
            if count==24 and peak>0 and n==0:consecutive+=1
            else:consecutive=0
            if consecutive>=4:break
            time.sleep(.25)
        else:raise AssertionError(f"actor activation/completion not witnessed count={count} peak={peak} active={n}")
        assert "overflow=0" in boundary.command("functioncompiler exec-census-stop")
        for bot in bots:bot.assert_connected()
        event={"actors":count,"sampled_peak_active":peak,"active_after":n,"polls":polls,
               "version":5023,"players":4,"completion":"positive sampled activation then four zero-active samples; not every actor observed active"}
    finally:
        for bot in bots:bot.close()
        if c is not None:stop(p,c,log)
        else:
            p.terminate();p.wait(timeout=40);log.close()
    return {"arm":arm,"event":event,"runtime_deltas":deltas(boundary.before,boundary.after),
            "census":parse((out/(label+".server.log")).read_text(errors="replace"),ns,pack)}
