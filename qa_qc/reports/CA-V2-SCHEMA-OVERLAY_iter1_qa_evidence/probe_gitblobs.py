"""QAQC: byte-accurate git blob extraction + AST compare (no console pipe)."""
import ast
import subprocess
import sys
from pathlib import Path

REPO = r"C:\Git\Corpus Architect"


def blob(ref, rel):
    out = subprocess.run(["git", "-C", REPO, "show", ref + ":" + rel], capture_output=True)
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    return out.stdout


def norm(src):
    t = ast.parse(src)
    for n in ast.walk(t):
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "__version__":
            n.value.value = "X"
    return ast.dump(t)


base = blob(sys.argv[1], "corpus_architect/__init__.py").decode("utf-8")
cur = Path(REPO, "corpus_architect", "__init__.py").read_text(encoding="utf-8")
print("corpus_architect/__init__.py")
print("  AST identical after normalizing __version__: ", norm(base) == norm(cur))
print("  base bytes == cur bytes:", blob(sys.argv[1], "corpus_architect/__init__.py") == Path(REPO, "corpus_architect", "__init__.py").read_bytes())
print("  base __version__ literal:", [ast.literal_eval(n.value) for n in ast.parse(base).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "__version__"])
print("  cur  __version__ literal:", [ast.literal_eval(n.value) for n in ast.parse(cur).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "__version__"])

# byte-accurate AST diff of the test module
b = blob(sys.argv[1], "tests/test_schemas.py").decode("utf-8")
n = Path(REPO, "tests", "test_schemas.py").read_text(encoding="utf-8")


def funcs(src):
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return dict((x.name, ast.dump(x)) for x in tree.body if isinstance(x, ast.FunctionDef))


fb, fn = funcs(b), funcs(n)
added = sorted(set(fn) - set(fb))
removed = sorted(set(fb) - set(fn))
changed = sorted(k for k in set(fb) & set(fn) if fb[k] != fn[k])
print("")
print("tests/test_schemas.py AST diff (docstrings stripped), base=%s" % sys.argv[1])
print("  ADDED   :", added)
print("  REMOVED :", removed)
print("  CHANGED :", changed)
print("  UNCHANGED count:", len(set(fb) & set(fn)) - len(changed))
# byte-accuracy of the base copy vs the blob
print("  base blob sha of tests/test_schemas.py:", subprocess.run(["git", "-C", REPO, "rev-parse", sys.argv[1] + ":tests/test_schemas.py"], capture_output=True, text=True).stdout.strip())
