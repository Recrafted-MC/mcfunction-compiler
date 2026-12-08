#!/usr/bin/env python3
"""Fixed-tick per-actor Spawn Animations oracle; never a timing benchmark."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

import run_spawn_animations_profile as sa
from run_veinminer_profile import generate_packet_ids
from ci_smoke_server import wait_for_rcon, unused_port
from ci_typed_ir013 import stop
from ci_typed_ir065_coverage import ARMS, flags, source

OUT = sa.ROOT / "build/reports/COMPILER-IR-066"
NS = "function_compiler_benchmark"
OBJECTIVE = "fc066"
WINDOW = 240
NAMES = [f"FCPlayer{i:02d}" for i in range(1, 5)]
IDS = [f"fc066_a{i:02d}" for i in range(24)]
FIELDS = ("present", "present_ticks", "duplicates", "active", "active_ticks", "first", "last", "completion")

def fixture(path):
    fn = path / f"data/{NS}/function"
    fn.mkdir(parents=True)
    (path / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "IR066 fixed actor oracle", "min_format": [97, 1], "max_format": [97, 1]}}))
    tag = path / "data/minecraft/tags/function/tick.json"
    tag.parent.mkdir(parents=True)
    tag.write_text(json.dumps({"values": [NS + ":tick"]}))
    (tag.parent / "load.json").write_text(json.dumps({"values": [NS + ":init"]}))
    (fn / "init.mcfunction").write_text(f"scoreboard objectives add {OBJECTIVE} dummy\nscoreboard players set #armed {OBJECTIVE} 0\nscoreboard players set #ticks {OBJECTIVE} 0\n")
    (fn / "tick.mcfunction").write_text(f"execute if score #armed {OBJECTIVE} matches 1 if score #ticks {OBJECTIVE} matches ..{WINDOW-1} run function {NS}:observe\n")
    spawn = [f"scoreboard players set #ticks {OBJECTIVE} 0"]
    observe = [f"scoreboard players add #ticks {OBJECTIVE} 1"]
    for i, actor in enumerate(IDS):
        key = f"#a{i:02d}"
        selector = f"@e[type=minecraft:zombie,tag=fc_sa,tag={actor}]"
        active = f"@e[type=minecraft:zombie,tag=fc_sa,tag={actor},tag=ts.sa.verify]"
        spawn.extend(f"scoreboard players set {key}_{field} {OBJECTIVE} 0" for field in FIELDS)
        # Stable fixture identity only; no publisher state is patched.
        bot = NAMES[i % len(NAMES)]
        dx, dz = 3 + (i // len(NAMES)) * 2, (i % len(NAMES)) * 2
        spawn.append(f'execute at {bot} run summon minecraft:zombie ~{dx} ~ ~{dz} {{Tags:["fc_sa","{actor}"]}}')
        observe.extend([
            f"scoreboard players set {key}_present {OBJECTIVE} 0",
            f"execute as {selector} run scoreboard players add {key}_present {OBJECTIVE} 1",
            f"execute if score {key}_present {OBJECTIVE} matches 1 run scoreboard players add {key}_present_ticks {OBJECTIVE} 1",
            f"execute if score {key}_present {OBJECTIVE} matches 2.. run scoreboard players add {key}_duplicates {OBJECTIVE} 1",
            f"scoreboard players set {key}_active {OBJECTIVE} 0",
            f"execute if entity {active} run scoreboard players set {key}_active {OBJECTIVE} 1",
            f"execute if score {key}_active {OBJECTIVE} matches 1 if score {key}_first {OBJECTIVE} matches 0 run scoreboard players operation {key}_first {OBJECTIVE} = #ticks {OBJECTIVE}",
            f"execute if score {key}_active {OBJECTIVE} matches 1 run scoreboard players add {key}_active_ticks {OBJECTIVE} 1",
            f"execute if score {key}_active {OBJECTIVE} matches 1 run scoreboard players operation {key}_last {OBJECTIVE} = #ticks {OBJECTIVE}",
            f"execute if score {key}_active {OBJECTIVE} matches 1 run scoreboard players set {key}_completion {OBJECTIVE} 0",
            f"execute if score {key}_present {OBJECTIVE} matches 1 if score {key}_active {OBJECTIVE} matches 0 if score {key}_first {OBJECTIVE} matches 1.. if score {key}_completion {OBJECTIVE} matches 0 run scoreboard players operation {key}_completion {OBJECTIVE} = #ticks {OBJECTIVE}",
        ])
    spawn.append(f"scoreboard players set #armed {OBJECTIVE} 1")
    (fn / "spawn_actors.mcfunction").write_text("\n".join(spawn) + "\n")
    (fn / "observe.mcfunction").write_text("\n".join(observe) + "\n")

def run(pack, arm, *, diagnostics=False, census=False, measurement=None):
    work = sa.ROOT / "build/runtime-runs" / ("ir066-spawn-" + arm)
    if work.exists():
        shutil.rmtree(work)
    packs = work / "world/datapacks"
    packs.mkdir(parents=True)
    if os.environ.get("FC_IR078C0_STACK"):
        from ci_typed_ir078c0 import install_stack
        install_stack(work,os.environ["FC_IR078C0_STACK"])
    shutil.copy2(pack.path, packs / "spawnanimations.zip")
    assert sa.sha256(packs / "spawnanimations.zip") == sa.SPAWN_PACK_SHA256
    fixture(packs / NS)
    (work / "eula.txt").write_text("eula=true\n")
    port, rcon_port = unused_port(), unused_port()
    pw = secrets.token_hex(16)
    (work / "server.properties").write_text("\n".join([
        "online-mode=false", "white-list=false", "enable-rcon=true", "broadcast-rcon-to-ops=false",
        "level-name=world", "level-seed=264010", "pause-when-empty-seconds=-1",
        "view-distance=4", "simulation-distance=4", "max-tick-time=-1", "max-players=6",
        f"server-port={port}", f"rcon.port={rcon_port}", f"rcon.password={pw}"]) + "\n")
    server_jar = sa.locate_official_server_jar()
    assert sa.sha256(server_jar) == sa.SERVER_JAR_SHA256
    packets = generate_packet_ids(server_jar)
    log = (OUT / ("spawn-" + arm + ".server.log")).open("w")
    env = os.environ | flags(arm, "spawnanimations") | {"FC_IR065_CENSUS": str(census).lower()}
    if measurement is not None:
        assert not diagnostics and not census
        env.update(measurement.flags("spawnanimations"))
    p = subprocess.Popen([str(sa.ROOT / "gradlew"), "--no-daemon",
        "-Dorg.gradle.jvmargs=-Xmx1G -Dfile.encoding=UTF-8", "-PfcJvmArgs=-Xms512M,-Xmx3G",
        f"-PfcRunDirectory={work.relative_to(sa.ROOT)}", "runServer"],
        cwd=sa.ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.PIPE)
    c = None
    bots = []
    try:
        c = wait_for_rcon(p, rcon_port, pw, timeout_seconds=300)
        if os.environ.get("FC_IR078C0_STACK"):
            from ci_typed_ir078c0 import verify_stack
            verify_stack(c,os.environ["FC_IR078C0_STACK"],OUT)
        enabled = c.command("datapack list enabled").lower()
        assert "spawnanimations" in enabled and NS in enabled, enabled
        for name in NAMES:
            bots.append(sa.PlayerBot(name, sa.SERVER_HOST, port, packets).connect())
            c.command(f"gamemode creative {name}")
        c.command("gamerule doDaylightCycle false")
        c.command("gamerule doMobSpawning false")
        c.command("time set midnight")
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            raw = c.command("scoreboard players get $version ts.sa.settings")
            if re.search(r"\b5023\b", raw):
                break
            time.sleep(.25)
        else:
            raise AssertionError("publisher initialization failed: " + raw)
        # All arms use the same open, flat fixture terrain and positions.
        # These are new pilot controls, not the original IR065 scenario.
        c.command("fill 12 64 -40 50 64 4 minecraft:grass_block")
        c.command("fill 12 65 -40 50 80 4 minecraft:air")
        for i, name in enumerate(NAMES):
            c.command(f"tp {name} 20.5 65 {-30.5 + 6*i} 0 0")
        c.command("kill @e[type=!minecraft:player]")
        assert sa.count_score(c, "#armed", OBJECTIVE) == 0
        c.command(f"scoreboard players set #armed {OBJECTIVE} 0")
        c.command(f"scoreboard players set #ticks {OBJECTIVE} 0")
        c.command("gamerule sendCommandFeedback false")
        before = c.command("functioncompiler ir008") if diagnostics else None
        if census:assert "FC_EXEC started" in c.command("fc_ir065 start")
        if measurement is not None:
            measurement.start(p.pid, c)
        c.command(f"function {NS}:spawn_actors")
        deadline = time.monotonic() + 120
        ticks = 0
        while time.monotonic() < deadline:
            ticks = sa.count_score(c, "#ticks", OBJECTIVE)
            if ticks >= WINDOW:
                break
            time.sleep(.2)
        measured = measurement.finish() if measurement is not None else None
        assert ticks == WINDOW, ("fixed observer window failed", ticks)
        if census:assert "overflow=0" in c.command("fc_ir065 stop")
        # Scores cannot change after the fixed observer window ends.
        actors = []
        for i, actor in enumerate(IDS):
            record = {field: sa.count_score(c, f"#a{i:02d}_{field}", OBJECTIVE) for field in FIELDS}
            record["id"] = actor
            record["passed"] = (record["present"] == 1 and record["present_ticks"] == WINDOW
                and record["duplicates"] == 0 and record["active"] == 0
                and 0 < record["active_ticks"] <= WINDOW
                and 1 <= record["first"] <= record["last"] < record["completion"] <= WINDOW)
            actors.append(record)
        for bot in bots:
            bot.assert_connected()
        after = c.command("functioncompiler ir008") if diagnostics else None
        return {"arm": arm, "ticks": ticks, "connected_players": len(bots), "actors": actors,
                "passed": all(a["passed"] for a in actors),
                **({"measurement": measured} if measurement is not None else {}),
                **({"diagnostics_before":before,"diagnostics_after":after} if diagnostics else {})}
    finally:
        for bot in bots:
            bot.close()
        if c is not None:
            stop(p, c, log)
        else:
            p.terminate()
            p.wait(timeout=40)
            log.close()

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for k in list(os.environ):
        if k.startswith("FC_"):
            del os.environ[k]
    pack = source("spawn-animations")
    report = {"status": "running", "window": WINDOW, "performance_claim": False,
              "publisher_sha256": pack.sha256, "arms": []}
    for arm in ARMS:
        try:
            result = run(pack, arm)
        except Exception as exc:
            result = {"arm": arm, "passed": False, "error": repr(exc)}
        report["arms"].append(result)
        print("IR066_ACTORS", json.dumps(result), flush=True)
        (OUT / "spawn-oracle.json").write_text(json.dumps(report, indent=2) + "\n")
    # A failed native arm invalidates the pilot; it is not a compiler defect.
    report["status"] = ("invalid_native_baseline" if not report["arms"][0]["passed"] else
                        "accepted" if all(a["passed"] for a in report["arms"]) else "differential_requires_investigation")
    (OUT / "spawn-oracle.json").write_text(json.dumps(report, indent=2) + "\n")
    assert report["status"] == "accepted", report["status"]

if __name__ == "__main__":
    main()
