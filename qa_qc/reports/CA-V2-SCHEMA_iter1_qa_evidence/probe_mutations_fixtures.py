"""QAQC evidence probe - CA-V2-SCHEMA iter1: FIXTURE-LEVEL MUTATION SANDBOX.

Proves the two PROTOCOL semantic pins (a) score<->judge_model nullity and
(c) refine_proposal => outcome "refine" have a LOAD-BEARING sweep over the
valid record set (not only an in-test counter-witness).

Runs inside the disposable worktree.  The real repo is never touched.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

WT = Path(sys.argv[1])
FIX = WT / "tests" / "fixtures"
SUIT = FIX / "valid_attempt_record_suitability.json"
REF = FIX / "valid_attempt_record_refine_proposal.json"
SUIT_PRISTINE = SUIT.read_text(encoding="utf-8")
REF_PRISTINE = REF.read_text(encoding="utf-8")


def run(kfilter=""):
    cmd = [sys.executable, "-m", "pytest", "tests/test_schemas.py", "-q", "--tb=no"]
    if kfilter:
        cmd += ["-k", kfilter]
    p = subprocess.run(cmd, cwd=WT, capture_output=True, text=True)
    failed = sorted({l.split("::")[-1].split(" ")[0] for l in p.stdout.splitlines() if l.startswith("FAILED ")})
    return failed, p.stdout.strip().splitlines()[-1]


def restore():
    SUIT.write_text(SUIT_PRISTINE, encoding="utf-8")
    REF.write_text(REF_PRISTINE, encoding="utf-8")


restore()
failed, tail = run("")
print("baseline:", tail, "failures:", failed)
assert not failed
print()

CASES = [
    ("F1 suitability fixture: score -> null while judge_model stays a string "
     "(schema-legal incoherent witness)",
     lambda: (lambda d: d["suitability_review"].update(score=None))(json.loads(SUIT_PRISTINE)),
     SUIT,
     "score_is_none_iff_judge_model_is_none",
     {"test_score_is_none_iff_judge_model_is_none"}),
    ("F2 suitability fixture: judge_model -> null while score stays 0.82",
     lambda: (lambda d: d["suitability_review"].update(judge_model=None))(json.loads(SUIT_PRISTINE)),
     SUIT,
     "score_is_none_iff_judge_model_is_none",
     {"test_score_is_none_iff_judge_model_is_none"}),
    ("F3 refine fixture: outcome 'refine' -> 'request-more' (proposal present, outcome not refine)",
     lambda: (lambda d: d.update(outcome="request-more"))(json.loads(REF_PRISTINE)),
     REF,
     "refine_proposal_implies_refine_outcome",
     {"test_refine_proposal_implies_refine_outcome"}),
    ("F4 suitability fixture gains a refine_proposal while outcome stays 'pass-to-architect' "
     "(schema-legal counter-witness on the sweep)",
     lambda: (lambda d: d.update(refine_proposal=json.loads(REF_PRISTINE)["refine_proposal"]))(json.loads(SUIT_PRISTINE)),
     SUIT,
     "refine_proposal_implies_refine_outcome",
     {"test_refine_proposal_implies_refine_outcome"}),
]

problems = []
for name, mutate, target, kfilter, expect in CASES:
    restore()
    obj = mutate()
    target.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    failed, tail = run(kfilter)
    hit = expect.issubset(set(failed))
    print(f"[{'OK(load-bearing)' if hit else 'UNEXPECTED'}] {name}")
    print(f"    expected : {sorted(expect)}")
    print(f"    observed : {failed}")
    print(f"    pytest   : {tail}")
    print()
    if not hit:
        problems.append((name, failed))

restore()
assert SUIT.read_text(encoding="utf-8") == SUIT_PRISTINE
assert REF.read_text(encoding="utf-8") == REF_PRISTINE
print("fixtures restored")
print(f"SUMMARY: {len(CASES)} fixture mutations; load-bearing={len(CASES) - len(problems)}; unexpected={len(problems)}")
for n, f in problems:
    print("  UNEXPECTED:", n, f)
