#!/usr/bin/env python3
"""IR054: effective class-definition evidence for a compiler-local effect proof."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import ci_typed_ir042_publisher as pub
import ci_typed_ir048_census as census
from ci_typed_ir013 import stop

OUT = pub.base.ROOT / "build/reports/COMPILER-IR-054-EFFECTIVE"
REQUIRED = (
    "net/minecraft/commands/arguments/selector/EntitySelector",
    "net/minecraft/commands/arguments/selector/options/EntitySelectorOptions",
    "net/minecraft/server/commands/ExecuteCommand",
    "net/minecraft/server/commands/FunctionCommand",
    "net/minecraft/commands/functions/MacroFunction",
    "net/minecraft/commands/execution/tasks/BuildContexts",
    "net/minecraft/commands/execution/tasks/BuildContexts$Unbound",
    "net/minecraft/commands/execution/tasks/CallFunction",
    "net/minecraft/commands/execution/tasks/ContinuationTask",
    "net/minecraft/commands/execution/CommandQueueEntry",
    "net/minecraft/commands/execution/ExecutionContext",
    "net/minecraft/commands/CommandSourceStack",
    "com/mojang/brigadier/context/ContextChain",
    "net/minecraft/world/level/entity/EntityLookup",
    "net/minecraft/server/level/ServerLevel",
)
EXTRA_PREFIXES = (
    "net/minecraft/server/commands/FunctionCommand$",
    "net/minecraft/server/commands/ExecuteCommand$",
    "net/minecraft/commands/functions/MacroFunction$",
    "net/minecraft/commands/execution/tasks/ContinuationTask$",
    "net/minecraft/server/commands/data/",
    "net/minecraft/world/level/storage/CommandStorage",
    "net/minecraft/world/scores/Scoreboard",
    "net/minecraft/server/ServerScoreboard",
    "net/minecraft/world/scores/ScoreAccess",
    "net/fabricmc/fabric/impl/entity/event/",
    "net/fabricmc/fabric/api/entity/event/",
    "net/fabricmc/fabric/api/event/",
    "net/fabricmc/fabric/impl/base/event/",
    "dev/functioncompiler/mixin/CallFunctionMixin",
    "dev/functioncompiler/mixin/ExecutionContextMixin",
)
CALL = re.compile(r"^\s*(\d+):\s+(invokevirtual|invokeinterface|invokespecial|invokestatic|invokedynamic)\s+.*?(?://\s*(.*))?$")
METHOD = re.compile(r"^  \S.*\(.*\).*[;{]$")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_agent(work):
    classes = work / "agent-classes"
    classes.mkdir()
    src = pub.base.ROOT / "tests/runtime/effective-bytecode/IR054ClassCapture.java"
    subprocess.run(["javac", "--release", "21", "-d", str(classes), str(src)], check=True)
    manifest = work / "MANIFEST.MF"
    manifest.write_text("Manifest-Version: 1.0\nPremain-Class: IR054ClassCapture\n\n")
    jar = work / "observer.jar"
    subprocess.run(["jar", "cfm", str(jar), str(manifest), "-C", str(classes), "."], check=True)
    return jar


def select_server(root):
    candidates = []
    for pid in root.iterdir():
        if not pid.is_dir():
            continue
        definitions = {}
        for loader in pid.iterdir():
            if not loader.is_dir():
                continue
            for path in loader.rglob("*.class"):
                name = path.relative_to(loader).as_posix()[:-6]
                definitions.setdefault(name, []).append(path)
        if all(name in definitions for name in REQUIRED):
            candidates.append((pid, definitions))
    assert len(candidates) == 1, f"expected one server process, got {[p.name for p, _ in candidates]}"
    pid, definitions = candidates[0]
    assert (pid / "agent-ready").is_file()
    assert not (pid / "capture-errors").exists(), (pid / "capture-errors").read_text()
    # A required or disassembled name must resolve uniquely; do not
    # assume Brigadier and every Minecraft class share a defining loader.
    return pid, definitions


def calls(text):
    """Inventory invocations; this is not a sound JVM call-graph resolver."""
    method = ""
    edges = []
    for line in text.splitlines():
        if METHOD.match(line):
            method = line.strip()
        m = CALL.match(line)
        if m:
            offset, opcode, target = m.groups()
            edges.append({"method": method, "offset": int(offset), "opcode": opcode, "target": target or ""})
    return edges


def collect(root):
    pid, definitions = select_server(root)
    inventory = []
    selected = []
    disassembly = OUT / "effective"
    disassembly.mkdir()
    for name, paths in sorted(definitions.items()):
        for p in paths:
            inventory.append({"name": name, "loader": p.relative_to(pid).parts[0],
                              "sha256": digest(p), "bytes": p.stat().st_size})
        if name in REQUIRED or name.startswith(EXTRA_PREFIXES):
            assert len(paths) == 1, (name, paths)
            selected.append((name, paths[0]))
    edges = []
    for name, p in selected:
        out = subprocess.run(["javap", "-p", "-s", "-c", str(p)], check=True,
                             text=True, capture_output=True, timeout=60).stdout
        dest = disassembly / (name.replace("/", ".") + ".javap.txt")
        dest.write_text(out)
        edges.extend({"class": name, **e} for e in calls(out))
    # Only fingerprints, disassembly and a structural inventory leave temp storage.
    hooks = [e for e in edges if re.search(r"fabric|mixinextras|functionCompiler|handler\$|wrapMethod\$", e["target"], re.I)]
    dynamic = [e for e in edges if e["opcode"] in ("invokeinterface", "invokevirtual", "invokedynamic")]
    report = {"pid": pid.name, "loaders": sorted({x["loader"] for x in inventory}), "inventory": inventory,
              "disassembled": [n for n, _ in selected], "invocation_edges": edges,
              "hook_edges": hooks, "dynamic_dispatch_count": len(dynamic),
              "effect_authority": False,
              "limitations": ["Class-definition observer, not a complete resolved call graph",
                              "Hidden/generated classes, later transformations and runtime listener instances not certified",
                              "No query purity, mutation exclusion or closed-world effect proof"]}
    return report


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pub.OUT = OUT
    pub.base.OUT = OUT
    for key in list(os.environ):
        if key.startswith("FC_"):
            del os.environ[key]
    r = {"status": "started", "production_promotion": False, "effect_authority": False}
    try:
        r["publisher"] = pub.base.original_publisher()
        raw = census.CENSUS.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == census.CENSUS_SHA
        reference = json.loads(raw)["event"]["state"]
        with tempfile.TemporaryDirectory(prefix="ir054-") as t:
            work = Path(t)
            agent = build_agent(work)
            capture = work / "class-definitions"
            capture.mkdir()
            old = os.environ.get("JAVA_TOOL_OPTIONS")
            # Agent also attaches to build subprocesses; disambiguate by actual classes.
            assert not re.search(r"-javaagent:|-agentlib:|-agentpath:", old or ""), "preexisting agent"
            os.environ["JAVA_TOOL_OPTIONS"] = ((old or "") + f" -javaagent:{agent}={capture}").strip()
            pub.base.options = lambda _: pub.base.DISABLED_FLAGS | {
                "FC_WRAPPER_PROBE": "false", "FC_TYPED_COMPILER_PROFILE": "", "FC_TYPED_IR_MODE": ""}
            try:
                proc, client, log = pub.base.launch("ir054-production-native")
                try:
                    status = client.command("functioncompiler status")
                    assert "fixture_build=false" in status, status
                    r["runtime_status"] = status
                    r["event"] = pub.event(client, label="ir054-production-native")
                    assert r["event"]["state"] == reference, "restoration mismatch"
                finally:
                    stop(proc, client, log)
            finally:
                if old is None:
                    os.environ.pop("JAVA_TOOL_OPTIONS", None)
                else:
                    os.environ["JAVA_TOOL_OPTIONS"] = old
            r["effective"] = collect(capture)
            r["agent_sha256"] = digest(agent)
        r["status"] = "observed"
        e = r["effective"]
        print("IR054_SUMMARY " + json.dumps({
            "definitions": len(e["inventory"]), "disassembled": len(e["disassembled"]),
            "hook_edges": len(e["hook_edges"]), "dynamic_dispatch_count": e["dynamic_dispatch_count"],
            "effect_authority": False}), flush=True)
    except BaseException as exc:
        r.update(status="invalid", error=repr(exc))
        raise
    finally:
        pub.save("results", r)


if __name__ == "__main__":
    main()
