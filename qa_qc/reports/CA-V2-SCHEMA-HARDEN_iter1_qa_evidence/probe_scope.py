"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H5 / H6 scope,
byte-identity, EOL and truthfulness.

READ-ONLY against the repo (only reads files and runs git plumbing).
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE = "b65f399"
PRE_V2 = "a6fd3cb"
problems = []


def check(label, cond, detail=""):
    print("%s %s %s" % ("PASS" if cond else "FAIL", label, detail))
    if not cond:
        problems.append("%s %s" % (label, detail))


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True,
                          text=True, check=True).stdout


def blob(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], cwd=REPO_ROOT,
                          capture_output=True, check=True).stdout


print("=== H5 loop.py: docstrings only, emitted text byte-identical ===")
cur = (REPO_ROOT / "corpus_architect" / "loop.py").read_text(encoding="utf-8")
base = blob(BASE, "corpus_architect/loop.py").decode("utf-8")
cur_tree = ast.parse(cur)
base_tree = ast.parse(base)


def strip_docstrings(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(
                getattr(body[0], "value", None), ast.Constant
            ) and isinstance(body[0].value.value, str):
                node.body = body[1:]
    return tree


def code_without_docstrings(src):
    tree = strip_docstrings(ast.parse(src))
    return ast.dump(tree)


check("H5.a executable code identical to base (docstrings stripped)",
      code_without_docstrings(cur) == code_without_docstrings(base))


def const_strings(src):
    tree = ast.parse(src)
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.setdefault(node.value, []).append(node.lineno)
    return out


cur_c, base_c = const_strings(cur), const_strings(base)
changed = (set(cur_c) - set(base_c)) | (set(base_c) - set(cur_c))
check("H5.b only the two docstrings changed (4 constant values in/out)",
      len(changed) == 4 and all(isinstance(s, str) and len(s) > 40 for s in changed),
      "changed=%d" % (len(changed),))
for s in sorted(changed, key=len):
    print("      CHANGED CONSTANT (%d chars): %r" % (len(s), s[:70]))


def emitted_lines(src):
    """The literal protocol strings written by write_protocol (the `lines`
    list) - the text persisted into qaqc_protocol.md."""
    tree = ast.parse(src)
    fn = [n for n in ast.walk(tree)
          if isinstance(n, ast.FunctionDef) and n.name == "write_protocol"][0]
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "lines":
            return [elt.value for elt in node.value.elts
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str)]
    return []


cur_emitted, base_emitted = emitted_lines(cur), emitted_lines(base)
check("H5.c emitted protocol strings byte-identical",
      cur_emitted == base_emitted,
      "n=%d" % (len(cur_emitted),))
check("H5.d the 'deterministic evaluation only' wording is in the emitted block",
      any("deterministic evaluation only" in s for s in cur_emitted),
      [s for s in cur_emitted if "deterministic" in s])
check("H5.e the emitted block declares the criteria ARE the protocol",
      any("ARE the protocol" in s for s in cur_emitted))
check("H5.f the emitted block states the 0.75 gate is the owner rule",
      any("0.75 (owner rule" in s for s in cur_emitted))
print("  EMITTED PROTOCOL LINES:")
for s in cur_emitted:
    print("    |", s)

print()
print("=== H5 module docstring truth ===")
pre_v2_schema = json.loads(blob(PRE_V2, "schemas/attempt_record.schema.json").decode("utf-8"))
cur_schema = json.loads(blob(BASE, "schemas/attempt_record.schema.json").decode("utf-8"))
check("H5.f CA-V2-SCHEMA extended the schema additively with exactly two optional objects",
      set(cur_schema["properties"]) - set(pre_v2_schema["properties"])
      == {"suitability_review", "refine_proposal"},
      sorted(set(cur_schema["properties"]) - set(pre_v2_schema["properties"])))
check("H5.g the invocation block is unchanged since the pre-CA-V2-SCHEMA base",
      cur_schema["properties"]["invocation"] == pre_v2_schema["properties"]["invocation"])
check("H5.h the two new objects are optional (not in the top-level required list)",
      "suitability_review" not in cur_schema["required"]
      and "refine_proposal" not in cur_schema["required"])

design = (REPO_ROOT / "docs" / "DESIGN_CLI_WRAPPER_V2.md").read_text(encoding="utf-8")
sec4 = design.split("## 4")[1].split("\n## ")[0] if "## 4" in design else ""
check("H5.i DESIGN_CLI_WRAPPER_V2.md has a section 4", bool(sec4))
check("H5.j section 4 describes the suitability review",
      "suitability_review" in sec4, "")
check("H5.k section 4 declares the field ADDITIVE OPTIONAL (the docstring's citation)",
      "additive" in sec4.lower() and "optional" in sec4.lower(), "")
schema_desc = cur_schema["properties"]["suitability_review"]["description"]
score_desc = cur_schema["properties"]["suitability_review"]["properties"]["score"]["description"]
check("H5.l the schema itself calls the suitability score EVIDENCE, not the decision (supports 'ADVISORY')",
      "not the acceptance decision" in score_desc, score_desc[:90])
check("H5.m the schema describes the review as a judgement-layer record outside verdict",
      "judgement-layer" in schema_desc and "OUTSIDE verdict" in schema_desc, schema_desc[:90])
check("H5.n DESIGN_CLI_WRAPPER_V2.md is untouched vs base (fenced)",
      blob(BASE, "docs/DESIGN_CLI_WRAPPER_V2.md") == (REPO_ROOT / "docs" / "DESIGN_CLI_WRAPPER_V2.md").read_bytes())

print()
print("=== H6 byte-identity of fenced paths ===")
fenced = [
    "schemas/attempt_record.schema.json",
    "schemas/harvest_request.schema.json",
    "docs/HARVEST_HANDOFF.md",
    "docs/CONTRACT.md",
    "docs/DESIGN_CLI_WRAPPER_V2.md",
    "README.md",
    "LICENSE",
    ".gitattributes",
    ".gitignore",
    ".github/workflows/ci.yml",
    "pyproject.toml",
    "tests/fixtures/valid_attempt_record.json",
    "tests/fixtures/valid_attempt_record_below_gate.json",
    "tests/fixtures/valid_attempt_record_mechanical_fail.json",
    "tests/fixtures/valid_attempt_record_suitability.json",
    "tests/fixtures/valid_request.json",
]
for path in fenced:
    p = REPO_ROOT / path
    if not p.exists():
        print("SKIP (absent) %s" % (path,))
        continue
    same = blob(BASE, path) == p.read_bytes()
    check("H6 byte-identical: %s" % (path,), same,
          "sha=%s" % (hashlib.sha256(p.read_bytes()).hexdigest()[:12],))

print()
print("=== H6 version literals ===")
init = (REPO_ROOT / "corpus_architect" / "__init__.py").read_text(encoding="utf-8")
check("H6.a __init__.py version literal still 0.3.0", '0.3.0' in init)
check("H6.b __init__.py untouched vs base",
      blob(BASE, "corpus_architect/__init__.py") == (REPO_ROOT / "corpus_architect" / "__init__.py").read_bytes())
pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
check("H6.c pyproject version literal still 0.3.0", '0.3.0' in pyproject)
check("H6.d pyproject untouched vs base",
      blob(BASE, "pyproject.toml") == (REPO_ROOT / "pyproject.toml").read_bytes())

print()
print("=== H6 EOL (CR) scan ===")
for path in ["corpus_architect/loop.py", "tests/test_schemas.py",
             "tests/fixtures/valid_attempt_record_refine_proposal.json",
             "qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md"]:
    data = (REPO_ROOT / path).read_bytes()
    cr = data.count(b"\r")
    check("H6.e CR=0 in %s" % (path,), cr == 0, "CR=%d bytes=%d" % (cr, len(data)))

print()
print("=== H6 no print() in library code ===")
libfiles = sorted((REPO_ROOT / "corpus_architect").rglob("*.py"))
hits = []
for f in libfiles:
    rel = f.relative_to(REPO_ROOT).as_posix()
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if "print(" in line and not line.strip().startswith("#"):
            hits.append("%s:%d %s" % (rel, i, line.strip()))
cli_hits = [h for h in hits if h.startswith("corpus_architect/cli.py")]
other_hits = [h for h in hits if not h.startswith("corpus_architect/cli.py")]
check("H6.f no print() outside the CLI entry module", not other_hits, other_hits)
check("H6.g cli.py (the only print() user) is byte-identical to base - pre-existing",
      blob(BASE, "corpus_architect/cli.py") == (REPO_ROOT / "corpus_architect" / "cli.py").read_bytes(),
      cli_hits)
diff_txt = git("diff", BASE, "--", "corpus_architect")
check("H6.h the task diff adds no print()", "print(" not in diff_txt)

print()
print("=== scope ===")
status = git("status", "--porcelain")
print("git status --porcelain:\n%s" % (status,))
expected = {
    " M corpus_architect/loop.py",
    " M tests/fixtures/valid_attempt_record_refine_proposal.json",
    " M tests/test_schemas.py",
    "?? qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md",
}
got = set(l for l in status.splitlines() if l.strip())
check("H6.g working tree = the expected 3 modified + coder report (pre-QAQC)", got == expected,
      sorted(got))
print("worktrees:")
print(git("worktree", "list"))

print()
print("PROBLEMS: %d" % (len(problems),))
for p in problems:
    print("  ", p)
raise SystemExit(1 if problems else 0)