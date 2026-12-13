"""QAQC: byte-accurate checks that the NaN test is untouched and that the new
rejection helper is strictly stronger than the pre-existing one."""
import ast
import subprocess
from pathlib import Path

REPO = r"C:\Git\Corpus Architect"
NAN = "test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate"


def blob(ref, rel):
    out = subprocess.run(["git", "-C", REPO, "show", ref + ":" + rel], capture_output=True)
    assert out.returncode == 0
    return out.stdout.decode("utf-8")


def seg(src, name):
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
    return None


b = blob("ff8f9b1", "tests/test_schemas.py")
n = Path(REPO, "tests", "test_schemas.py").read_text(encoding="utf-8")
bs, ns = seg(b, NAN), seg(n, NAN)
print("NaN test source segment byte-identical base vs worktree:", (bs or "").encode("utf-8") == (ns or "").encode("utf-8"))
print("NaN test still asserts schema-legal + predicate-rejected:")
for line in (ns or "").splitlines():
    if "RECORD_VALIDATOR.validate" in line or "_score_is_finite" in line or "_assert_rejected" in line:
        print("   ", line.strip())

# helper strength comparison
helper = seg(n, "_assert_exact_rejections")
old_helper = seg(b, "_assert_rejected")
print("")
print("pre-existing _assert_rejected present unchanged in worktree:", seg(n, "_assert_rejected") == old_helper)
print("new helper compares the FULL error set (set equality):", "errors == expected" in (helper or ""))
print("new helper requires a non-empty expected set at every call site:")
tree = ast.parse(n)
calls = 0
nonempty = 0
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_assert_exact_rejections":
        calls += 1
        arg = node.args[3] if len(node.args) > 3 else None
        if isinstance(arg, ast.Set) and len(arg.elts) > 0:
            nonempty += 1
print("   call sites:", calls, " with non-empty expected sets:", nonempty)
