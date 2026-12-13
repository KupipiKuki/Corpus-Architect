"""QAQC: AST diff of tests/test_schemas.py base(ff8f9b1) vs worktree.

Enumerates every top-level test function, compares the AST with docstrings
stripped, and reports ADDED / REMOVED / CHANGED ids. Also byte-compares the
NaN test source segment.
"""
import ast
import difflib
import sys
from pathlib import Path

BASE = Path(sys.argv[1])
NEW = Path(sys.argv[2])
OUT = Path(sys.argv[3])


def strip_doc(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree


def funcs(path):
    src = path.read_text(encoding="utf-8")
    tree = strip_doc(ast.parse(src))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            out[node.name] = ast.dump(node)
    return out, src


base_f, base_src = funcs(BASE)
new_f, new_src = funcs(NEW)

added = sorted(set(new_f) - set(base_f))
removed = sorted(set(base_f) - set(new_f))
changed = sorted(k for k in set(base_f) & set(new_f) if base_f[k] != new_f[k])
unchanged = sorted(k for k in set(base_f) & set(new_f) if base_f[k] == new_f[k])

lines = []
lines.append("BASE test functions: %d" % len(base_f))
lines.append("NEW  test functions: %d" % len(new_f))
lines.append("")
lines.append("ADDED (%d):" % len(added))
for k in added:
    lines.append("  + %s" % k)
lines.append("REMOVED (%d):" % len(removed))
for k in removed:
    lines.append("  - %s" % k)
lines.append("CHANGED, AST (docstrings stripped) (%d):" % len(changed))
for k in changed:
    lines.append("  ~ %s" % k)
lines.append("UNCHANGED: %d functions" % len(unchanged))
lines.append("")

# only test_/helper functions that are TESTS
tests_base = sorted(k for k in base_f if k.startswith("test_"))
tests_new = sorted(k for k in new_f if k.startswith("test_"))
lines.append("test_ functions base=%d new=%d (delta=%+d)" % (len(tests_base), len(tests_new), len(tests_new) - len(tests_base)))
lines.append("")

# the NaN test: byte-identical source segment?
NAN = "test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate"


def segment(src, name):
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node), node.lineno
    return None, None


b_seg, b_line = segment(base_src, NAN)
n_seg, n_line = segment(new_src, NAN)
lines.append("NaN test %s: byte-identical source segment = %s (base line %s -> new line %s)" % (NAN, b_seg == n_seg, b_line, n_line))
lines.append("")

# unified source diff of the CHANGED test functions only
for name in changed:
    lines.append("=========== source diff (docstrings shown) for %s ===========" % name)
    b_seg, _ = segment(base_src, name)
    n_seg, _ = segment(new_src, name)
    d = difflib.unified_diff((b_seg or "").splitlines(), (n_seg or "").splitlines(), "base/" + name, "new/" + name, lineterm="")
    lines.extend(d)
    lines.append("")

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
