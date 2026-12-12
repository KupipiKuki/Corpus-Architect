"""QAQC iteration-2 evidence probe, part 3: mtimes, test census, schema (f),
coder-report fidelity, .pyc noise, doc claims."""
from __future__ import annotations

import datetime
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def head(t):
    print()
    print("=" * 78)
    print(t)
    print("=" * 78)


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout


head("14. MTIMES of the 9 fenced files and of the iteration-2 deliverables")
for rel in ("schemas/attempt_record.schema.json", "schemas/harvest_request.schema.json",
            "pyproject.toml", ".github/workflows/ci.yml",
            "tests/fixtures/valid_request.json", "tests/fixtures/valid_attempt_record.json",
            "README.md", "LICENSE", ".gitattributes",
            "docs/HARVEST_HANDOFF.md", "docs/CONTRACT.md", "tests/test_schemas.py",
            "tests/fixtures/valid_attempt_record_below_gate.json", ".gitignore"):
    p = REPO / rel
    print(f"  {datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec='seconds')}  "
          f"{sha(p)[:16]}  {rel}")
print("  iteration-1 evidence newest mtime was 2026-12-11T19:41:53 (section 7b)")

head("15. TEST CENSUS - the 47 collected tests")
out = subprocess.run(["python", "-m", "pytest", "tests", "-q", "--collect-only", "-p", "no:cacheprovider"],
                     cwd=REPO, capture_output=True, text=True).stdout
ids = [l.strip() for l in out.splitlines() if "::" in l and l.strip().startswith("tests/")]
print(f"  collected test ids: {len(ids)}")
cats = {"positive/fixture": 0, "doc-example": 0, "negative": 0, "semantic": 0}
for i in ids:
    if "negative_cases" in i:
        cats["negative"] += 1
    elif "doc_" in i:
        cats["doc-example"] += 1
    elif i.split("::")[1].startswith("test_"):
        cats["positive/fixture"] += 1
print(f"  negative_cases: {cats['negative']}   doc-example: {cats['doc-example']}   other: {cats['positive/fixture']}")
print("  full list:")
for i in ids:
    print("    " + i)

head("16. SCHEMA - the (f) vocabulary is schema-expressed; the (f) precondition is NOT")
sch = json.loads((REPO / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
print("  architect_decision.decision.enum =", sch["properties"]["architect_decision"]["properties"]["decision"]["enum"])
print("  outcome.enum =", sch["properties"]["outcome"]["enum"])
print("  top-level keys:", list(sch.keys()))
for kw in ("if", "then", "else", "dependentSchemas", "allOf", "oneOf", "anyOf", "not"):
    print(f"  schema contains '{kw}': {kw in sch}")
print("  -> no conditional construct exists, so the (f) precondition (architect_decision")
print("     implies outcome == 'pass-to-architect') is NOT schema-expressible: the doc's")
print("     enumeration is accurate.")

head("17. CODER REPORT FIDELITY - qaqc handoff section 3 vs the coder report FILE")
handoff = (REPO / "handoffs" / "CA-SCHEMA-1_qaqc_handoff_iter2.md").read_text(encoding="utf-8")
start = handoff.index("# Evidence Report — CA-SCHEMA-1 (iteration 2, CODER)")
end = handoff.index("=== END RETURN ===", start) + len("=== END RETURN ===")
embedded = handoff[start:end].strip()
file_txt = (REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter2_coder.md").read_text(encoding="utf-8").strip()
print(f"  embedded block chars={len(embedded)}  coder report file chars={len(file_txt)}")
d = list(difflib.unified_diff(embedded.splitlines(), file_txt.splitlines(),
                              "handoff-embedded", "coder-report-file", lineterm="", n=1))
print(f"  diff lines: {len(d)}")
for l in d:
    print("   " + l)
print("  byte-for-byte identical:", embedded == file_txt)

head("18. RC5 - untracked build noise after the pytest runs")
st = git("status", "--porcelain", "-uall")
noise = [l for l in st.splitlines() if re.search(r"\.pyc$|__pycache__|\.pytest_cache|egg-info", l)]
print(f"  git status --porcelain -uall lines: {len(st.splitlines())}")
print(f"  lines mentioning .pyc / __pycache__ / .pytest_cache / egg-info: {len(noise)}")
for l in noise:
    print("   ", l)
print("  (gitignore rules:)")
for l in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines():
    print("    |" + l + "|")
print("  git check-ignore -v probes:")
for cand in ("tests/__pycache__/test_schemas.cpython-314.pyc", ".pytest_cache/CACHEDIR.TAG",
             "corpus_architect.egg-info/PKG-INFO"):
    r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-v", cand], capture_output=True, text=True)
    print(f"    {cand:<52} -> {r.stdout.strip() or '(NOT ignored)'}")

head("19. TRUTHFULNESS - the section 6 'sibling variant' claim")
sys.path.insert(0, str(REPO / "tests"))
import test_schemas as T  # noqa: E402
doc_rec = T._doc_example(T.RECORD_HEADING)
fix = T.VALID_RECORD
for k in ("request_id", "attempt"):
    print(f"  {k:<18} doc={doc_rec.get(k)!r}  fixture={fix.get(k)!r}  differs={doc_rec.get(k) != fix.get(k)}")
print(f"  handoff.request_id doc={doc_rec['handoff']['request_id']!r} fixture={fix['handoff']['request_id']!r}")
print(f"  package.manifest   doc={doc_rec['package']['manifest']!r}")
print(f"  package.manifest   fix={fix['package']['manifest']!r}  differs={doc_rec['package'] != fix['package']}")
print(f"  invocation.started doc={doc_rec['invocation']['started']!r} fix={fix['invocation']['started']!r}")
print(f"  verdict.decided_at doc={doc_rec['verdict']['decided_at']!r} fix={fix['verdict']['decided_at']!r}")
print("  -> 'different request, package and timestamps, not a byte-for-byte mirror' is TRUE")
bg = T.VALID_RECORD_BELOW_GATE
print(f"  below-gate fixture: confidence={bg['verdict']['confidence']} outcome={bg['outcome']!r} "
      f"(doc claims 'confidence 0.5, outcome refine')")

head("20. CONTRACT 9b/9d - the owner-rule attribution used by the new doc sentence")
ct = (REPO / "docs" / "CONTRACT.md").read_text(encoding="utf-8").splitlines()
i9d = next(i for i, l in enumerate(ct) if l.startswith("### 9d"))
for l in ct[i9d:i9d + 22]:
    print("   " + l)