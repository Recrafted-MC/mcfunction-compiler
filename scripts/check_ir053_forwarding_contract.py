#!/usr/bin/env python3
"""Offline reference model, never a runtime authority or optimization."""
import argparse
from dataclasses import dataclass, replace
from itertools import permutations, product
import json
from pathlib import Path


def first_match(sequence):
    return next((entity for entity, eligible in sequence if eligible), None)


def prefix_certificate(before, after):
    """Conservative oracle: exact ordered eligible-state prefix through old hit."""
    for i, (_, eligible) in enumerate(before):
        if eligible:
            return before[:i + 1] == after[:i + 1]
    return False


@dataclass(frozen=True)
class Boundary:
    context: str = "ctx"
    thread: str = "thread"
    source: str = "source"
    action: str = "exact-call"
    frame: str = "exact-child"
    entry: str = "first-entry"
    selector: str = "parsed-selector-job1"
    generation: int = 1
    expected_path: bool = True
    native_budget_passed: bool = True
    permission_passed: bool = True
    empty_callback: bool = True
    no_tracer: bool = True
    no_return_parent: bool = True
    query_pure: bool = True


@dataclass
class Token:
    expected: Boundary
    before: tuple
    spent: bool = False

    def consume(self, actual, after):
        # Only this model has access to an exact prefix oracle. No production
        # caller may supply an unverified boolean as an effect certificate.
        if self.spent:
            return None
        self.spent = True
        if actual != self.expected:
            return None
        if not all((actual.expected_path, actual.native_budget_passed,
                    actual.permission_passed, actual.empty_callback,
                    actual.no_tracer, actual.no_return_parent, actual.query_pure)):
            return None
        if not prefix_certificate(self.before, after):
            return None
        return first_match(self.before)

    def discard(self):
        self.spent = True


def model_check():
    # All ordered subsets of four distinct identities, all boolean eligibility maps.
    states = [tuple(zip(order, flags)) for n in range(5)
              for order in permutations(range(4), n) for flags in product((False, True), repeat=n)]
    admitted = weak_wrong = pairs = 0
    boundary = Boundary()
    for before in states:
        old = first_match(before)
        for after in states:
            pairs += 1
            native = first_match(after)
            actual = Token(boundary, before).consume(boundary, after)
            if actual is not None:
                admitted += 1
                assert actual == old == native
            if old is not None and (old, True) in after and old != native:
                weak_wrong += 1
    assert weak_wrong > 0 and admitted > 0
    before = ((0, False), (1, True), (2, False))
    after = ((0, False), (1, True), (3, True))
    assert prefix_certificate(before, after)  # suffix changes are allowed
    changed = ((0, True), (1, True), (2, False))
    assert not prefix_certificate(before, changed)
    assert first_match(changed) == 0 and (1, True) in changed
    changes = {name: "different" for name in ("context", "thread", "source", "action", "frame", "entry", "selector")}
    changes.update(generation=2, expected_path=False, native_budget_passed=False,
                   permission_passed=False, empty_callback=False, no_tracer=False,
                   no_return_parent=False, query_pure=False)
    for key, value in changes.items():
        token = Token(boundary, before)
        assert token.consume(replace(boundary, **{key: value}), after) is None, key
        assert token.consume(boundary, after) is None, key  # no replay on fallback
    token = Token(boundary, before)
    assert token.consume(boundary, after) == 1
    assert token.consume(boundary, after) is None
    token = Token(boundary, before)
    token.discard()
    assert token.consume(boundary, after) is None
    return {"ordered_states": len(states), "state_pairs": pairs, "prefix_admitted": admitted,
            "false_admissions": 0, "weak_eligibility_counterexamples": weak_wrong,
            "individual_boundary_mismatch_cases": len(changes), "one_shot_and_discard_checked": True}


def audit_trace(report):
    assert report["status"] == "observed" and not report["forwarding_proven"]
    orig = report["original"]
    queries = {r["ordinal"]: r for r in orig["queries"]}
    pairs = orig["witnesses"]
    assert len(queries) == 11358 and len(pairs) == 5588
    assert len({p["guard"] for p in pairs}) == len({p["selection"] for p in pairs}) == len(pairs)
    structural = exposure = 0
    for p in pairs:
        a, b = queries[p["guard"]], queries[p["selection"]]
        assert a["index"] == 1 and b["index"] == 0 and a["result"] != "none"
        assert p["calls"] == 1 and p["call_queue"] == a["queue"] + 1 and b["queue"] == p["call_queue"] + 1
        assert p["guard_call_source_same"] and p["call_selection_source_same"]
        assert p["empty_callback"] and not p["tracer"] and not p["return_parent"] and not p["mutated"]
        assert p["result_same"] and a["result"] == b["result"] and a["predicates"] == b["predicates"]
        assert orig["sites"][a["key"]]["selector"] == orig["sites"][b["key"]]["selector"]
        structural += 1
        exposure += b["predicates"]
    assert exposure == 32257642
    assert {k: v["witness"]["result_same"] for k, v in report["fixture"].items()} == {
        "stable": True, "macro_binding_changed": False, "earlier_becomes_eligible": False}
    return {"observed_structural_agreement": structural, "exposed_predicates": exposure,
            "effect_authority_available": False, "certified_forwarding_pairs": 0,
            "production_admission": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, help="Extracted IR052 results.json")
    args = parser.parse_args()
    result = {"model": model_check(), "runtime_authority": False}
    if args.trace:
        result["trace"] = audit_trace(json.loads(args.trace.read_text()))
    print(json.dumps(result, indent=2))
