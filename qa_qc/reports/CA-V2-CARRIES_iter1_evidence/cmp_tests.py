"""QAQC evidence: compare every pre-existing test function (AST level) between
the pre-fix base (61c73a5) and the current tree, to detect weakening, deletion,
skip-marking, or vacuous rewrites of the 116-test baseline. Read-only.
"""
from __future__ import annotations

import ast
import difflib
import pathlib
import sys

EVID = pathlib.Path(__file__).resolve().parent
REPO = EVID.parents[2]

PAIRS = [
    ("tests/test_cli_wrapper.py", EVID / "base_test_cli_wrapper.py"),
    ("tests/test_schemas.py", EVID / "base_test_schemas.py"),
]


def funcs(src):
    tree = ast.parse(src)
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = ast.unparse(node)
    return out


def decorators(node):
    return [ast.unparse(d) for d in getattr(node, "decorator_list", [])]


def marks(tree):
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = decorators(node)
    return out


def toplevel(src):
    tree = ast.parse(src)
    return [
        ast.unparse(n)
        for n in tree.body
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]


rc = 0
for rel, base_path in PAIRS:
    cur_path = REPO / rel
    base_src = base_path.read_text(encoding="utf-8")
    cur_src = cur_path.read_text(encoding="utf-8")
    base_f, cur_f = funcs(base_src), funcs(cur_src)
    base_m, cur_m = marks(ast.parse(base_src)), marks(ast.parse(cur_src))

    removed = sorted(set(base_f) - set(cur_f))
    added = sorted(set(cur_f) - set(base_f))
    changed = sorted(n for n in set(base_f) & set(cur_f) if base_f[n] != cur_f[n])

    print("=== %s ===" % rel)
    print("base functions: %d   current: %d" % (len(base_f), len(cur_f)))
    print("REMOVED (%d): %s" % (len(removed), removed))
    print("ADDED   (%d): %s" % (len(added), added))
    print("CHANGED (%d):" % len(changed))
    for n in changed:
        b, c = base_m.get(n, []), cur_m.get(n, [])
        print("  - %s" % n)
        print("      decorators base   : %s" % b)
        print("      decorators current: %s" % c)
        if b != c:
            print("      *** DECORATOR CHANGED ***")
            rc = 1
        d = list(difflib.unified_diff(base_f[n].splitlines(), cur_f[n].splitlines(), lineterm="", n=1))
        for line in d:
            print("      " + line)
    print("--- module-level (non-function) statement diff ---")
    d = list(difflib.unified_diff(toplevel(base_src), toplevel(cur_src), lineterm="", n=0))
    for line in d:
        print("  " + line)
    print()

print("SCRIPT_EXIT %d" % rc)
sys.exit(rc)
