"""QAQC iteration-2 evidence probe, part 2: fences, EOL, scope, diffs, harvester."""
from __future__ import annotations

import datetime
import difflib
import hashlib
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ITER1 = REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter1_evidence"
SB1 = ITER1 / "mutation_sandbox"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def head(t):
    print()
    print("=" * 78)
    print(t)
    print("=" * 78)


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout


head("7. FENCES - sha256 of the 9 fenced files vs the ITERATION-1 state")
print("  iteration-1 pristine copies come from qa_qc/reports/CA-SCHEMA-1_iter1_evidence/mutation_sandbox/")
print("  M1 mutated ONLY schemas/harvest_request.schema.json -> M1's other copies are pristine;")
print("  M2 mutated ONLY tests/fixtures/valid_attempt_record.json -> M2's request schema copy is pristine.")
PRISTINE = {
    "schemas/attempt_record.schema.json": SB1 / "M1_drop_criteria_required" / "schemas" / "attempt_record.schema.json",
    "schemas/harvest_request.schema.json": SB1 / "M2_confidence_074" / "schemas" / "harvest_request.schema.json",
    "pyproject.toml": SB1 / "M1_drop_criteria_required" / "pyproject.toml",
    "tests/fixtures/valid_attempt_record.json": SB1 / "M1_drop_criteria_required" / "tests" / "fixtures" / "valid_attempt_record.json",
    "tests/fixtures/valid_request.json": SB1 / "M1_drop_criteria_required" / "tests" / "fixtures" / "valid_request.json",
    "tests/test_schemas.py": SB1 / "M1_drop_criteria_required" / "tests" / "test_schemas.py",
    "docs/CONTRACT.md": SB1 / "M1_drop_criteria_required" / "docs" / "CONTRACT.md",
    "docs/HARVEST_HANDOFF.md": SB1 / "M1_drop_criteria_required" / "docs" / "HARVEST_HANDOFF.md",
}
for rel, base in PRISTINE.items():
    cur = REPO / rel
    same = base.exists() and sha(base) == sha(cur)
    tag = "IDENTICAL to iter1" if same else "CHANGED vs iter1"
    print(f"  {rel:<44} iter1={sha(base)[:16] if base.exists() else 'MISSING':<16} now={sha(cur)[:16]}  {tag}")
print()
ci = REPO / ".github" / "workflows" / "ci.yml"
print(f"  .github/workflows/ci.yml  size={ci.stat().st_size} (iter-1 QAQC report recorded 416 bytes)  sha256={sha(ci)}")
print("  (no iteration-1 sandbox copy of ci.yml exists; mtime evidence in section 7b)")
print()
print("  README.md / LICENSE / .gitattributes vs base b8f8474:")
d = git("diff", "--stat", "b8f8474", "--", "README.md", "LICENSE", ".gitattributes")
print(f"    git diff --stat b8f8474 -- README.md LICENSE .gitattributes -> {d.strip()!r}  (empty = clean)")
for rel in ("README.md", "LICENSE", ".gitattributes"):
    b = subprocess.run(["git", "-C", str(REPO), "show", f"b8f8474:{rel}"], capture_output=True).stdout
    print(f"    {rel:<16} base_sha256={hashlib.sha256(b).hexdigest()[:16]} cur_sha256={sha(REPO / rel)[:16]} identical={hashlib.sha256(b).hexdigest() == sha(REPO / rel)}")

head("7b. ITERATION-1 EVIDENCE untouched (sha256 + mtime of every iter-1 artefact)")
items = sorted([p for p in ITER1.rglob("*") if p.is_file()])
items += [REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter1_qa.md",
          REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter1_coder.md"]
newest = 0.0
for p in items:
    newest = max(newest, p.stat().st_mtime)
print(f"  files under iter1_evidence + the two iter-1 reports: {len(items)}")
print(f"  newest mtime among them: {datetime.datetime.fromtimestamp(newest).isoformat(timespec='seconds')}")
print(f"  aggregate sha256 of the sorted (path, sha256) list: ", end="")
agg = hashlib.sha256()
for p in sorted(items, key=lambda q: str(q.relative_to(REPO))):
    agg.update(str(p.relative_to(REPO)).encode())
    agg.update(sha(p).encode())
print(agg.hexdigest())
print()
print("  iteration-2 artefact mtimes (for comparison):")
for rel in ("docs/HARVEST_HANDOFF.md", "docs/CONTRACT.md", "tests/test_schemas.py",
            "tests/fixtures/valid_attempt_record_below_gate.json", ".gitignore",
            "qa_qc/reports/CA-SCHEMA-1_iter2_coder.md",
            "qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.py",
            "qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.out.txt"):
    p = REPO / rel
    print(f"    {datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec='seconds')}  {rel}")

head("8. EOL / byte scan of every iteration-2 new-or-modified file")
for rel in ("docs/HARVEST_HANDOFF.md", "docs/CONTRACT.md", "tests/test_schemas.py",
            "tests/fixtures/valid_attempt_record_below_gate.json", ".gitignore",
            "qa_qc/reports/CA-SCHEMA-1_iter2_coder.md",
            "qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.py",
            "qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.out.txt"):
    p = REPO / rel
    b = p.read_bytes()
    try:
        b.decode("utf-8")
        utf8 = "ok"
    except UnicodeDecodeError:
        utf8 = "FAIL"
    bom = "yes" if b[:3] == bytes([0xEF, 0xBB, 0xBF]) else "no"
    lfend = "yes" if b.endswith(bytes([10])) else "no"
    print(f"  {rel:<58} {len(b):>7} bytes  CR={b.count(13)}  utf8={utf8}  BOM={bom}  LF-end={lfend}")

head("9. RC5 - .gitignore content")
gi_path = REPO / ".gitignore"
gi = gi_path.read_text(encoding="utf-8")
print(f"  bytes={len(gi_path.read_bytes())}  CR={gi_path.read_bytes().count(13)}")
for l in gi.splitlines():
    print(f"    |{l}|")
lines = gi.splitlines()
for pat in ("__pycache__/", "*.pyc", ".pytest_cache/", "*.egg-info/"):
    print(f"  exact line {pat!r} present: {pat in lines}")

head("10. NO EXISTING TEST WEAKENED - diff of tests/test_schemas.py vs the iteration-1 copy")
old = (SB1 / "M1_drop_criteria_required" / "tests" / "test_schemas.py").read_text(encoding="utf-8").splitlines()
new = (REPO / "tests" / "test_schemas.py").read_text(encoding="utf-8").splitlines()
for l in difflib.unified_diff(old, new, "iter1/tests/test_schemas.py", "iter2/tests/test_schemas.py", lineterm="", n=2):
    print("  " + l)
print()
import re  # noqa: E402
old_names = re.findall(r"^def (test_\w+)", "\n".join(old), flags=re.M)
new_names = re.findall(r"^def (test_\w+)", "\n".join(new), flags=re.M)
print(f"  iteration-1 test functions: {len(old_names)}")
print(f"  iteration-2 test functions: {len(new_names)}")
print(f"  removed: {[n for n in old_names if n not in new_names] or 'NONE'}")
print(f"  added  : {[n for n in new_names if n not in old_names]}")
srcnow = (REPO / "tests" / "test_schemas.py").read_text(encoding="utf-8")
print("  skip/xfail markers:", re.findall(r"pytest\.mark\.(skip|xfail)|@pytest\.skip", srcnow) or "NONE")
print("  except-swallow:", re.findall(r"except[^\n]*:\s*\n\s*pass", srcnow) or "NONE")
print("  tests/ present at base b8f8474:", "tests" in git("ls-tree", "--name-only", "b8f8474"))

head("11. ITERATION-2 DOC DIFF - docs/HARVEST_HANDOFF.md vs the iteration-1 copy")
oldh = (SB1 / "M1_drop_criteria_required" / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8").splitlines()
newh = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8").splitlines()
for l in difflib.unified_diff(oldh, newh, "iter1/docs/HARVEST_HANDOFF.md", "iter2/docs/HARVEST_HANDOFF.md", lineterm="", n=2):
    print("  " + l)

head("11b. ITERATION-2 DOC DIFF - docs/CONTRACT.md vs the iteration-1 copy")
oldc = (SB1 / "M1_drop_criteria_required" / "docs" / "CONTRACT.md").read_text(encoding="utf-8").splitlines()
newc = (REPO / "docs" / "CONTRACT.md").read_text(encoding="utf-8").splitlines()
for l in difflib.unified_diff(oldc, newc, "iter1/docs/CONTRACT.md", "iter2/docs/CONTRACT.md", lineterm="", n=2):
    print("  " + l)

head("12. SCOPE - git status --porcelain (task files only) and diff --stat")
st = git("status", "--porcelain")
mod = [l for l in st.splitlines() if l.startswith(" M")]
untracked_top = sorted({l.split()[-1].split("/")[0] + ("/" + l.split()[-1].split("/")[1] if "/" in l.split()[-1] else "") for l in st.splitlines() if l.startswith("??")})
print("  modified (tracked):")
for l in mod:
    print("    " + l)
print("  untracked top-level entries:")
for l in sorted({l[3:].split("/")[0] for l in st.splitlines() if l.startswith("??")}):
    print("    " + l)
print()
print("  git diff --stat 966398a:")
print(git("diff", "--stat", "966398a").rstrip())
print()
print("  git log --oneline -3 (no coder commit expected):")
print(git("log", "--oneline", "-3").rstrip())

head("13. HARVESTER REPO untouched (read-only)")
r = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "status", "--porcelain"], capture_output=True, text=True)
print(f"  git status --porcelain lines: {len([l for l in r.stdout.splitlines() if l.strip()])}")
print(f"  output: {r.stdout!r}")
h = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
print(f"  harvester HEAD: {h.stdout.strip()}")