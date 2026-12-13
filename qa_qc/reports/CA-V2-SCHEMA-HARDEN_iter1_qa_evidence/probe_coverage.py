"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H1 COMPLETENESS.

Independently enumerates EVERY keyword constraint in the fenced schema's
suitability_review and refine_proposal subtrees, then matches each against the
negatives that exist in tests/test_schemas.py (all 52, pre-existing + new).
Reports every constraint that is still UNPINNED.

Expected (auditor finding 1): exactly two, both harmless:
  - suitability_review.aspects minItems: 0  (rejects nothing)
  - refine_proposal.proposed_shape.verifier `type` (guarded by its enum)
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

spec = importlib.util.spec_from_file_location(
    "ts_mod", REPO_ROOT / "tests" / "test_schemas.py"
)
assert spec and spec.loader
ts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ts)

SCHEMA = ts.ATTEMPT_SCHEMA


def descend(node, path):
    for elem in path:
        node = node["items"] if isinstance(elem, int) else node["properties"][elem]
    return node


def enumerate_constraints(path, node, out):
    """Collect (keyword, path) for every constraint keyword in the subtree."""
    for key in ("type", "minLength", "minimum", "maximum", "minItems", "minProperties",
                "pattern", "enum", "additionalProperties", "anyOf", "oneOf", "allOf"):
        if key in node:
            out.append((key, path))
    if "required" in node:
        for rkey in node["required"]:
            out.append(("required", path, rkey))
    for name, sub in node.get("properties", {}).items():
        enumerate_constraints(path + (name,), sub, out)
    if "items" in node:
        enumerate_constraints(path + (0,), node["items"], out)


def negative_identity(table, base_record, name):
    mutate, keyword, prefix = table[name]
    doc = copy.deepcopy(base_record)
    mutate(doc)
    if keyword == "required":
        parent = doc
        base_parent = base_record
        for elem in prefix:
            parent = parent[elem]
            base_parent = base_parent[elem]
        lost = sorted(set(base_parent) - set(parent))
        return (keyword, prefix, lost[0] if len(lost) == 1 else tuple(lost))
    return (keyword, prefix)


def main():
    constraints = []
    enumerate_constraints(("suitability_review",), SCHEMA["properties"]["suitability_review"], constraints)
    enumerate_constraints(("refine_proposal",), SCHEMA["properties"]["refine_proposal"], constraints)

    pinned = {}
    for table, base in (
        (ts.SUITABILITY_NEGATIVES, ts.VALID_RECORD_SUITABILITY),
        (ts.REFINE_NEGATIVES, ts.VALID_RECORD_REFINE_PROPOSAL),
    ):
        for name in table:
            ident = negative_identity(table, base, name)
            pinned.setdefault(ident, []).append(name)

    print("SCHEMA CONSTRAINTS IN THE TWO SUBTREES: %d" % (len(constraints),))
    unpinned = []
    for c in constraints:
        key = c[0] if c[0] != "required" else "required"
        hit = pinned.get(c)
        if hit:
            print("  PINNED   %-14s %-50s <- %s" % (c[0], c[1], ",".join(hit)))
        else:
            unpinned.append(c)
            print("  UNPINNED %-14s %s" % (c[0], c[1]))
    print()
    print("UNPINNED COUNT: %d" % (len(unpinned),))
    for c in unpinned:
        print("   ", c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())