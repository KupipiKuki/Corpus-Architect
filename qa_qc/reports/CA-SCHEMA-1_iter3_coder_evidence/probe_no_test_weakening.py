"""Iter-3 evidence: no prior test was removed, weakened, skipped or swallowed.

Compares tests/test_schemas.py against the pristine iteration-2 copy
(qa_qc/reports/CA-SCHEMA-1_iter2_evidence/mutation_sandbox/honest_control/tests/
test_schemas.py, sha256 028489E83831AB51..., i.e. the state QAQC verified).
"""

from __future__ import annotations

import ast
import difflib
import hashlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
OLD = REPO / "qa_qc/reports/CA-SCHEMA-1_iter2_evidence/mutation_sandbox/honest_control/tests/test_schemas.py"
NEW = REPO / "tests/test_schemas.py"


def functions(path: Path) -> dict[str, str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.name: ast.get_source_segment(path.read_text(encoding="utf-8"), node) or ""
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
    }


def assertion_count(source: str) -> int:
    return sum(isinstance(node, ast.Assert) for node in ast.walk(ast.parse(source)))


def code_lines(source: str) -> list[str]:
    """Non-comment, non-docstring-significant lines (for a weakening-aware diff)."""
    out = []
    for line in source.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        out.append(stripped)
    return out


old, new = functions(OLD), functions(NEW)
print("old file sha256[:16]:", hashlib.sha256(OLD.read_bytes()).hexdigest()[:16])
print("new file sha256[:16]:", hashlib.sha256(NEW.read_bytes()).hexdigest()[:16])
print("iteration-2 test functions:", len(old), "-> iteration-3:", len(new))
removed = sorted(set(old) - set(new))
added = sorted(set(new) - set(old))
print("removed:", removed or "NONE")
print("added:", added or "NONE")

print()
print("=" * 78)
print("CHANGED EXISTING TESTS (assertion counts must not drop)")
print("=" * 78)
changed: list[str] = []
for name in sorted(set(old) & set(new)):
    if old[name] != new[name]:
        changed.append(name)
        before, after = assertion_count(old[name]), assertion_count(new[name])
        flag = "OK (comment-only)" if code_lines(old[name]) == code_lines(new[name]) else "CODE CHANGED"
        print(f"  {name}: assertions {before} -> {after}  [{flag}]")
        for line in difflib.unified_diff(old[name].split("\n"), new[name].split("\n"), lineterm="", n=0):
            if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
                print(f"      {line}")
if not changed:
    print("  NONE - every iteration-2 test body is byte-identical")

print()
print("=" * 78)
print("SUITE HYGIENE")
print("=" * 78)
text = NEW.read_text(encoding="utf-8")
for marker in ("@pytest.mark.skip", "xfail", "pytest.skip(", "try:", "except"):
    print(f"  {marker!r} occurrences:", text.count(marker))
print("  assertions total (iteration-2 -> iteration-3):",
      sum(assertion_count(source) for source in old.values()),
      "->",
      sum(assertion_count(source) for source in new.values()))

print()
print("=" * 78)
print("FIXTURE / DOCS SANITY (prior claims still true)")
print("=" * 78)
doc = (REPO / "docs/HARVEST_HANDOFF.md").read_text(encoding="utf-8")
contract = (REPO / "docs/CONTRACT.md").read_text(encoding="utf-8")
for needle in ("regardless of confidence", "machine-readable mirror"):
    print(f"  {needle!r}: HARVEST_HANDOFF.md={doc.count(needle)} CONTRACT.md={contract.count(needle)}")
print("  'accept' as an outcome token in HARVEST_HANDOFF.md lines:",
      [i + 1 for i, line in enumerate(doc.split("\n")) if '"accept"' in line or "| accept" in line])
print("  outcome enum mentions in the doc (should be 5-value only):",
      [line.strip()[:70] for line in doc.split("\n") if "refine | request-more" in line])
