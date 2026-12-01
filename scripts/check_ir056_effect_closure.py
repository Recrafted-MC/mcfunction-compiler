#!/usr/bin/env python3
"""Reproduce IR056's evidence boundary. Offline audit, NOT a runtime certificate."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

A_HASH = "0fc0452c622d16c593e0b7cf2d0a124aa84fedaf24fd2892ddee747820f5b14b"
B_HASH = "c58e76ffc244c11c4e255a9a05da4edf9576a8b1c61815f6a567945eee535fbc"
A_ROOT = "COMPILER-IR-054-EFFECTIVE/"
B_ROOT = "COMPILER-IR-055-PROVENANCE/"


def checked_zip(file, expected):
    assert hashlib.sha256(file.read_bytes()).hexdigest() == expected
    z = zipfile.ZipFile(file)
    assert z.testzip() is None
    return z


def audit(a, b):
    with checked_zip(a, A_HASH) as za, checked_zip(b, B_HASH) as zb:
        pa = json.loads(za.read(A_ROOT + "results.json"))
        pb = json.loads(zb.read(B_ROOT + "results.json"))
        graph = json.loads(zb.read(B_ROOT + "provenance.json"))
        deps = json.loads(zb.read(B_ROOT + "validated/dependencies.json"))
        trace = json.loads(zb.read(B_ROOT + "validated/path.json"))
        assert pa["status"] == pb["status"] == "observed"
        assert not pa["effect_authority"] and not pb["effect_authority"]
        left = {x["name"]: x["sha256"] for x in pa["effective"]["inventory"]}
        assert len(left) == len(pa["effective"]["inventory"])
        right = {x["name"]: x["sha256"] for x in deps["disassembled"]}
        assert len(right) == len(deps["disassembled"])
        shared = left.keys() & right.keys()
        equal = sorted(k for k in shared if left[k] == right[k])
        different = sorted(k for k in shared if left[k] != right[k])
        assert (len(shared), len(equal), len(different)) == (46, 30, 16)
        assert len(graph["objects"]) == 30 and len(graph["fields"]) == 71
        objects = graph["objects"]
        selectors = {int(k) for k, v in objects.items()
                     if v["class"] == "net.minecraft.commands.arguments.selector.EntitySelector"}
        fields = {(x["owner"], x["name"]): x for x in graph["fields"]}
        global_selectors = sorted(i for i in selectors
                                  if fields[i, "currentEntity"]["value"] == "false")
        assert len(global_selectors) == 2
        maps = []
        for i in global_selectors:
            for k, value in {"maxResults": "1", "worldLimited": "false",
                             "range": "null", "aabb": "null",
                             "contextFreePredicates": "list-size:5"}.items():
                assert fields[i, k]["value"] == value
            score_predicate = fields[i, "contextFreePredicates[4]"]["child"]
            assert "lambda$bootStrap$47" in objects[str(score_predicate)]["link"]
            map_id = fields[score_predicate, "arg$1"]["child"]
            assert objects[str(map_id)]["class"] == "java.util.HashMap"
            assert not any(f["owner"] == map_id for f in graph["fields"])
            maps.append(map_id)
        assert len(set(maps)) == 2
        rows = trace["rows"]
        assert len(rows) == 5588 and all(r["cache_hit_observed"] and r["structural_candidate"] for r in rows)
        exposure = sum(r["exposed_predicates"] for r in rows)
        assert exposure == 32257642
        storage = zb.read(B_ROOT + "validated/effective-dependencies/net.minecraft.world.level.storage.CommandStorage.javap.txt").decode()
        assert "SavedDataStorage.get:" in storage and "Map.put:" in storage
        # Absence of a measured namespace-cache branch must not be silently
        # inferred from a native macro cache hit.
        assert all("storage_namespace_hit" not in r for r in rows)
        return {
            "status": "evidence_reviewed", "shared_definitions": len(shared),
            "identical": equal, "different": different,
            "diagnostic_only": sorted(right.keys() - left.keys()),
            "opaque_score_map_ids": maps, "namespace_cache_hits_measured": False,
            "structural_pairs": len(rows), "exposed_predicates": exposure,
            "certified_pairs": 0, "runtime_authority": False,
            "disposition": "no_go_under_current_support_contract",
            "note": "Fingerprint equality is not a purity proof; differences do not establish semantic differences."
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ordinary", type=Path)
    parser.add_argument("provenance", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.ordinary, args.provenance), indent=2))
