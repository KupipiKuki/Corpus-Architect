"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H6 "prior 167
unweakened": AST-level comparison of every pre-existing test / helper /
table in tests/test_schemas.py between base b65f399 and the working tree.

READ-ONLY (git show + file read).
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE = "b65f399"
problems = []


def check(label, cond, detail=""):
    print("%s %s %s" % ("PASS" if cond else "FAIL", label, detail))
    if not cond:
        problems.append("%s %s" % (label, detail))


base_src = subprocess.run(
    ["git", "show", f"{BASE}:tests/test_schemas.py"], cwd=REPO_ROOT,
    capture_output=True, text=True, check=True).stdout
cur_src = (REPO_ROOT / "tests" / "test_schemas.py").read_text(encoding="utf-8")

base_tree = ast.parse(base_src)
cur_tree = ast.parse(cur_src)


def top_level(tree):
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = node
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = node
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out[node.target.id] = node
    return out


b, c = top_level(base_tree), top_level(cur_tree)
print("base top-level defs: %d   current: %d" % (len(b), len(c)))
removed = sorted(set(b) - set(c))
added = sorted(set(c) - set(b))
print("REMOVED top-level names: %r" % (removed,))
print("ADDED   top-level names: %r" % (added,))
check("U1 no pre-existing top-level name removed", not removed, removed)

changed = []
for name, node in b.items():
    if name not in c:
        continue
    if ast.dump(node) != ast.dump(c[name]):
        changed.append(name)
print("CHANGED pre-existing top-level nodes: %r" % (changed,))
check("U2 every pre-existing top-level node is AST-identical to base",
      not [n for n in changed if not n.endswith("NEGATIVES")],
      "non-table changes: %r (the 2 tables are verified by U4/U5)" % (changed,))

# no skip / xfail markers anywhere
for src, label in ((base_src, "base"), (cur_src, "current")):
    marks = [ln for ln in src.splitlines()
             if "pytest.mark.skip" in ln or "pytest.mark.xfail" in ln or "@pytest.mark.skip" in ln]
    print("%s skip/xfail markers: %r" % (label, marks))
cur_marks = [ln for ln in cur_src.splitlines()
             if "pytest.mark.skip" in ln or "pytest.mark.xfail" in ln]
check("U3 no skip/xfail marker in the current test module", not cur_marks, cur_marks)

# the prior negative tables are byte-identical in their PRIOR ENTRIES
import importlib.util
sys.path.insert(0, str(REPO_ROOT))


def load_nodes(src, name):
    """{key: ast node} for a module-level dict assignment (values may contain
    calls, so they are compared as ASTs, not literal_eval'd)."""
    mod = ast.parse(src)
    for node in mod.body:
        target = None
        value = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target, value = node.target.id, node.value
        if target == name and isinstance(value, ast.Dict):
            return {k.value: v for k, v in zip(value.keys, value.values)}
    return {}


for table, new_names in (
    ("SUITABILITY_NEGATIVES", [
        "suit_wrong_type", "suit_assessed_wrong_type", "suit_judge_model_wrong_type",
        "suit_aspects_wrong_type", "suit_aspect_wrong_type", "suit_aspect_name_wrong_type",
        "suit_aspect_assessment_wrong_type", "suit_aspect_evidence_wrong_type",
        "suit_sampled_wrong_type", "suit_sampled_item_wrong_type", "suit_reviewed_at_wrong_type",
        "suit_judge_model_empty", "suit_aspect_name_empty", "suit_aspect_assessment_empty",
        "suit_aspect_evidence_empty", "suit_reviewed_at_empty", "suit_aspect_missing_name",
        "suit_aspect_missing_assessment"]),
    ("REFINE_NEGATIVES", [
        "refine_wrong_type", "refine_rationale_wrong_type", "refine_based_on_criteria_wrong_type",
        "refine_criteria_item_wrong_type", "refine_search_wrong_type", "refine_shape_wrong_type",
        "refine_modality_wrong_type", "refine_seq_len_wrong_type", "refine_rationale_empty",
        "refine_modality_empty", "refine_shape_empty_object", "refine_seq_len_zero"]),
):
    bt = load_nodes(base_src, table)
    ct = load_nodes(cur_src, table)
    prior_changed = [k for k in bt if k not in ct or ast.dump(bt[k]) != ast.dump(ct[k])]
    print("%s: base=%d current=%d  prior entries changed/removed=%r  new=%r"
          % (table, len(bt), len(ct), prior_changed,
             [k for k in ct if k not in bt]))
    check("U4 %s prior entries untouched" % (table,), not prior_changed, prior_changed)
    check("U5 %s gained exactly the declared new entries" % (table,),
          sorted(k for k in ct if k not in bt) == sorted(new_names),
          sorted(k for k in ct if k not in bt))

print()
print("PROBLEMS: %d" % (len(problems),))
for p in problems:
    print("  ", p)
raise SystemExit(1 if problems else 0)