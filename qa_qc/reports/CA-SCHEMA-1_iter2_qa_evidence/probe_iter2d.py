"""QAQC iteration-2 evidence probe, part 4: whole-doc consistency sweep, issuer-defect
reflection, test_gate_routes_records immutability, harvester owner log, scope counts."""
from __future__ import annotations

import difflib
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SB1 = REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter1_evidence" / "mutation_sandbox"


def head(t):
    print()
    print("=" * 78)
    print(t)
    print("=" * 78)


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout


HH = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
CT = (REPO / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
TEST = (REPO / "tests" / "test_schemas.py").read_text(encoding="utf-8")

head("21. WHOLE-DOC SWEEP - every 'exhausted'/'blocked' occurrence in both docs")
for label, text in (("docs/HARVEST_HANDOFF.md", HH), ("docs/CONTRACT.md", CT)):
    print(f"  --- {label}")
    for i, l in enumerate(text.splitlines(), 1):
        if re.search(r"exhausted|blocked", l):
            print(f"    :{i}: {l.strip()}")
print()
print("  every '0.75' / '>= 75%' gate statement in HARVEST_HANDOFF.md:")
for i, l in enumerate(HH.splitlines(), 1):
    if "0.75" in l or "75%" in l:
        print(f"    :{i}: {l.strip()}")

head("22. ISSUER-DEFECT REFLECTION - does any iteration-2 file characterise the defect?")
for rel in ("docs/HARVEST_HANDOFF.md", "docs/CONTRACT.md", "tests/test_schemas.py",
            "tests/fixtures/valid_attempt_record_below_gate.json"):
    txt = (REPO / rel).read_text(encoding="utf-8")
    for i, l in enumerate(txt.splitlines(), 1):
        if re.search(r"issuer|S5\(d\)|ambigu|option B|FAILURE", l, flags=re.I):
            print(f"    {rel}:{i}: {l.strip()}")
print("  (the architect recorded the issuer defect in handoffs/CA-SCHEMA-1_coder_handoff_iter2.md")
print("   section 3.1; the repo carries the corrected rule, not the defect history)")

head("23. test_gate_routes_records body IMMUTABLE since iteration 1")
old = (SB1 / "M1_drop_criteria_required" / "tests" / "test_schemas.py").read_text(encoding="utf-8")
def block(src):
    i = src.index("def test_gate_routes_records")
    return src[i:src.index("\n\n\n", i)]
b_old, b_new = block(old), block(TEST)
print("  iteration-1 body == iteration-2 body:", b_old == b_new)
for l in b_new.splitlines():
    print("   " + l)

head("24. HARVESTER owner-decision log (read-only) still present")
r = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "status", "--porcelain"], capture_output=True, text=True)
print(f"  harvester status lines: {len([l for l in r.stdout.splitlines() if l.strip()])}")
log = Path(r"C:\Git\Dataset Harvester\qa_qc\cycle_log.md")
if log.exists():
    txt = log.read_text(encoding="utf-8", errors="replace")
    hit = [l for l in txt.splitlines() if "OWNER DECISION" in l]
    print("  cycle_log.md OWNER DECISION entries:", hit)
else:
    print("  cycle_log.md not found")

head("25. SCOPE COUNTS for the return block")
st = git("status", "--porcelain", "-uall").splitlines()
mod = [l for l in st if l.startswith(" M")]
untracked_files = [l for l in st if l.startswith("??")]
top = sorted({l[3:].split("/")[0] for l in untracked_files})
print(f"  modified tracked files: {len(mod)} -> {mod}")
print(f"  untracked files (all, incl. evidence): {len(untracked_files)}")
print(f"  untracked top-level dirs/files: {top}")
own = [l for l in untracked_files if l[3:].startswith("qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence")
       or l[3:].startswith("qa_qc/reports/CA-SCHEMA-1_iter2_qa.md")]
print(f"  of which MY OWN QAQC iteration-2 artefacts: {len(own)}")
print(f"  non-evidence untracked (task deliverables): "
      f"{[l[3:] for l in untracked_files if not l[3:].startswith('qa_qc/')]}")
print(f"  HEAD = {git('rev-parse', '--short', 'HEAD').strip()}")
print(f"  git diff --stat 966398a (handoff base):")
print(git("diff", "--stat", "966398a").rstrip())