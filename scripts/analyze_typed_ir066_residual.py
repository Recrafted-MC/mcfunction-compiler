#!/usr/bin/env python3
"""Reproducible IR065 residual census audit. No raw publisher text in outputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile

PINS = {
    "blastback": (16117432862, "6f6b1de23fecd94f3362a21a629c3b8b9c9233df0f4d36ddbcc6c7bceb7eb9b9"),
    "veinminer": (16117632144, "ab4add92eb0720cc099222a244e12b26708f081283aa6201bf4c0a0724e19398"),
    "spawn-animations": (16120386174, "4853559342bc0c5036431f05cb76dd39b37e87c0e0ee1cce15efb9f087f14e75"),
}
ARMS = ("native", "validated", "consolidated")
FIELDS = ("native", "region", "boundary", "visits")

def category(row):
    stages = row["stages"].split(",")
    if row["outcome"] == "S":
        return "typed_singleton"
    if row["outcome"] != "V":
        return "unresolved_outcome"
    if "OPAQUE" in stages:
        return "opaque_stage"
    if row["root"] == "return" and row["terminal_kind"] == "CUSTOM":
        return "return_custom_terminal"
    if row["stages"] == "-":
        return "bare_custom_terminal" if row["terminal_kind"] == "CUSTOM" else "bare_ordinary_terminal"
    if len(stages) < 2 or stages[-1] != "RUN" or "RUN" in stages[:-1]:
        return "noncanonical_stage_shape"
    if row["terminal_kind"] == "CUSTOM":
        return "custom_terminal_shape"
    return "unresolved_ordinary"

def source_form(row, command):
    # This is a source-shape subdivision, NOT callback provenance or a
    # claim that every source matching a string could safely be lowered.
    if command is None:
        return "expanded_macro_identity_unavailable"
    root = row["root"]
    if root == "function":
        m = re.search(r"(?:^| run )function\s+(\S+)(?:\s+(.*))?$", command)
        if m:
            target, args = m.groups()
            if args:
                return "function_arguments_tag" if target.startswith("#") else "function_arguments"
            return "function_tag" if target.startswith("#") else "function_no_arguments"
    if root == "return":
        m = re.search(r"(?:^| run )return\s+(\S+)", command)
        if m:
            token = m.group(1)
            return "return_run" if token == "run" else "return_fail" if token == "fail" else "return_value" if re.fullmatch(r"[+-]?\d+", token) else "return_other"
    if root == "scoreboard":
        m = re.search(r"(?:^| run )scoreboard\s+(players|objectives)\s+(\w+)", command)
        if m:
            return "scoreboard_" + "_".join(m.groups())
    if root in ("tag", "data", "effect", "schedule"):
        m = re.search(r"(?:^| run )" + root + r"\s+(\w+)", command)
        if m and root != "tag":
            return root + "_" + m.group(1)
        if m and root == "tag":
            return "tag_operation"
    return root + "_other"


def top_words(command):
    """Top-level token screen; ignore whitespace inside selectors, SNBT and quotes."""
    words, current, depth, quote, escaped = [], [], 0, None, False
    for ch in command:
        if quote:
            current.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        elif ch in ("'", '"'):
            current.append(ch)
            quote = ch
        elif ch in "[{(":
            current.append(ch)
            depth += 1
        elif ch in "]})":
            current.append(ch)
            depth -= 1
        elif ch.isspace() and depth == 0:
            if current:
                words.append("".join(current))
                current = []
        else:
            current.append(ch)
    if current:
        words.append("".join(current))
    return words

def control_shape(command):
    if command is None:
        return "expanded_macro_identity_unavailable"
    words = top_words(command)
    pairs = set(zip(words, words[1:]))
    flags = []
    if ("return", "run") in pairs:
        flags.append("return_run")
    if ("run", "execute") in pairs:
        flags.append("nested_execute")
    if ("if", "function") in pairs or ("unless", "function") in pairs:
        flags.append("function_condition")
    if ("execute", "summon") in pairs:
        flags.append("execute_summon")
    return "+".join(flags) or "other_opaque_source_shape"

def terminal_operands(row, command):
    if command is None:
        return "expanded_macro_identity_unavailable"
    words = top_words(command)
    # Root classification comes from the actual parsed terminal; this only
    # refines source shapes of the corresponding last command segment.
    starts = [i for i,w in enumerate(words) if w == row["root"] and (i == 0 or words[i-1] == "run")]
    if not starts:
        return "unclassified"
    tail = words[starts[-1]:]
    if row["root"] == "function" and len(tail) >= 2:
        target = "tag" if tail[1].startswith("#") else "id"
        if len(tail) == 2:
            return "function_" + target + "_no_args"
        if len(tail) >= 4 and tail[2] == "with" and tail[3] in ("storage", "entity", "block"):
            return "function_" + target + "_with_" + tail[3]
        return "function_" + target + "_inline_or_other_args"
    if row["root"] == "tag" and len(tail) >= 3 and tail[2] in ("add", "remove", "list"):
        return "tag_" + tail[2]
    if row["root"] == "scoreboard" and len(tail) >= 4 and tail[1] == "players":
        def holder(token):
            if token == "@s":
                return "self"
            if token.startswith("@"):
                return "selector"
            if token == "*":
                return "wildcard"
            if token.startswith("#"):
                return "fake"
            return "literal"
        if tail[2] == "operation" and len(tail) >= 8:
            return "scoreboard_operation|" + holder(tail[3]) + "|" + tail[5] + "|" + holder(tail[6])
        return "scoreboard_" + tail[2] + "|" + holder(tail[3])
    return source_form(row, command)


def artifact(directory, aid):
    found = list(directory.glob(str(aid) + "-*.zip")) + list(directory.glob("github-actions-artifact-" + str(aid) + ".zip"))
    assert len(found) == 1, (aid, found)
    return found[0]

def analyze(name, directory, pack=None):
    aid, sha = PINS[name]
    path = artifact(directory, aid)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        raw = json.loads(z.read("COMPILER-IR-065/" + name + "/results.json"))
    assert raw["status"] == "accepted" and raw["pack"] == name
    assert tuple(a["arm"] for a in raw["arms"]) == ARMS
    for arm in raw["arms"]:
        census = arm["census"]
        assert census["summary"]["exact_entry_denominator"]
        assert census["summary"]["joined_plain_source_sites"] == census["summary"]["plain_source_sites"]
        assert all(sum(r[k] for r in census["sites"]) == census["summary"]["dynamic"][k] for k in FIELDS)
        assert all(r["visits"] == r["native"] + r["region"] + r["boundary"] for r in census["sites"])
    census = raw["arms"][-1]["census"]
    counts, shapes, forms, macro_counts = Counter(), Counter(), Counter(), Counter()
    opaque_shapes, operand_forms = Counter(), Counter()
    residual = []
    for row in census["sites"]:
        count = row["native"]
        if not count:
            continue
        cat = category(row)
        counts[cat] += count
        shapes["|".join((cat, row["root"], row["stages"], row["terminal_kind"]))] += count
        command = None
        if row["macro"]:
            macro_counts[cat] += count
            form = source_form(row, None)
        elif pack is not None:
            lines = pack.functions[row["owner"]]
            assert len(lines) == census["functions"][row["owner"]]
            command = lines[row["index"]]
            assert hashlib.sha256(command.encode()).hexdigest() == row["input_sha"], (row["owner"], row["index"])
            form = source_form(row, command)
        else:
            form = "source_not_reopened"
        forms[cat + "|" + form] += count
        if cat == "opaque_stage":
            opaque_shapes[control_shape(command) if pack is not None or row["macro"] else "source_not_reopened"] += count
        if row["root"] in ("function", "scoreboard", "tag"):
            operand_forms[cat + "|" + terminal_operands(row, command)] += count
        residual.append({k: row[k] for k in ("owner", "index", "macro", "root", "stages", "terminal_kind", "input_sha", "outcome", "native")} | {"category": cat, "source_form": form})
    total = census["summary"]["dynamic"]["native"]
    assert sum(counts.values()) == sum(shapes.values()) == sum(forms.values()) == total
    return {"artifact_id": aid, "sha256": sha, "total": total, "reached_sites": len(residual),
            "source_rejoined": pack is not None, "categories": dict(counts), "parsed_shapes": dict(shapes),
            "macro_categories": dict(macro_counts), "source_forms": dict(forms),
            "opaque_source_shapes": dict(opaque_shapes), "operand_forms": dict(operand_forms),
            "sites": sorted(residual, key=lambda r: (-r["native"], r["owner"], r["index"]))}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--join-sources", action="store_true")
    args = ap.parse_args()
    if args.join_sources:
        from ci_typed_ir065_coverage import source
    result = {"status": "accepted", "scope": "IR065 consolidated residual entries; structural exclusions not complete admission traces",
              "publishers": {name: analyze(name, args.artifact_dir, source(name) if args.join_sources else None) for name in PINS}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    for name, record in result["publishers"].items():
        print("IR066_RESIDUAL", name, json.dumps({k:v for k,v in record.items() if k != "sites"}, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
