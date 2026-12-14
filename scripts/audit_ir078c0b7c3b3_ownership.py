#!/usr/bin/env python3
"""Reopen original C3A effective classes, not vanilla or synthetic substitutes."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

SOURCES = {
    "lithium": (16592326813, "d686a2c0c1c7285c732d7e1f42d676bcab7398cf74a8741d5d4c8d81c6a51bc8"),
    "lb113": (16592280934, "9a6c5217402be31ab45c5ec155653050d296cd5bbbf4d32ca01a2893bf16a71b"),
}
CLASSES = {
    "ClassInstanceMultiMap": ("ClassInstanceMultiMap", "add", "remove", "find", "createAllOfType", "iterator", "getAllInstances", "lithium$getOrCreateAllOfTypeRaw", "lithium$replaceCollectionAndGet", "lithium$getAllOfGroupType"),
    "Entity": ("equals", "hashCode", "getId", "getType"),
    "EntitySection": ("add", "remove", "getEntities", "getEntitiesWithoutType", "getEntitiesStream", "getStatus", "getCollection"),
}
OUT = Path("build/reports/COMPILER-IR-078C0B7C3B3A-ownership")

def unique(z, basename):
    matches = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == basename]
    if not matches:
        raise AssertionError(("missing archived capture", basename))
    blobs = {z.read(n) for n in matches}
    if len(blobs) != 1:
        raise AssertionError(("conflicting duplicate capture", basename, matches))
    return blobs.pop()

def method_blocks(disassembly, names):
    # javap method declarations begin at indentation two, and include '('.
    starts = [i for i, line in enumerate(disassembly.splitlines())
              if re.match(r"^  \S.*\(.*\).*;\s*$", line)]
    lines = disassembly.splitlines()
    result = []
    for j, i in enumerate(starts):
        header = lines[i]
        if any(re.search(r"(?:[ .])" + re.escape(name) + r"\(", header) for name in names):
            result.append("\n".join(lines[i:starts[j+1] if j+1 < len(starts) else len(lines)]).rstrip())
    return result

def run(stack, artifact):
    aid, pin = SOURCES[stack]
    blob = artifact.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == pin, "archive digest mismatch"
    dest = OUT / stack
    dest.mkdir(parents=True, exist_ok=True)
    report = {"stack": stack, "source_artifact": aid, "source_sha256": pin, "classes": {}}
    with zipfile.ZipFile(artifact) as z, tempfile.TemporaryDirectory() as tmp:
        for name, methods in CLASSES.items():
            raw = unique(z, name + ".effective.class")
            path = Path(tmp) / (name + ".class")
            path.write_bytes(raw)
            dis = subprocess.run(["javap", "-p", "-c", "-s", str(path)], text=True, capture_output=True, check=True).stdout
            (dest / (name + ".javap.txt")).write_text(dis)
            blocks = method_blocks(dis, methods)
            if not blocks:
                raise AssertionError(("no selected method blocks", name))
            (dest / (name + ".selected.txt")).write_text("\n\n".join(blocks) + "\n")
            report["classes"][name] = {"sha256": hashlib.sha256(raw).hexdigest(), "headers": [b.splitlines()[0] for b in blocks]}
            print(stack, name, flush=True)
            for b in blocks:
                # Full source in artifact; selected methods are also visible in CI logs.
                print(b, flush=True)
        raw = unique(z, "mod-raw-access-inventory.json")
        (dest / "mod-raw-access-inventory.json").write_bytes(raw)
        report["mod_inventory_records"] = len(json.loads(raw))
    (dest / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print("C3B3_OWNERSHIP_AUDIT", json.dumps(report), flush=True)

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in SOURCES:
        raise SystemExit("usage: audit_ir078c0b7c3b3_ownership.py lithium|lb113 original.zip")
    run(sys.argv[1], Path(sys.argv[2]))
