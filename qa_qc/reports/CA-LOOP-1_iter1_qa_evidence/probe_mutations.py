"""QAQC iteration-1 mutation sandbox for CA-LOOP-1 (NOT part of the task tree).

Copies the CA tree into the approved temp scratch, applies one behavioural
mutation at a time and runs the suite there. The task tree is NEVER mutated.
Each mutation must be caught by at least one test; a mutation that survives
means the suite is vacuous for that behaviour.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Corpus Architect")

MUTATIONS = [
    ("Q1_rule_c_silently_passes", "corpus_architect/evaluate.py",
     """            if verifier != _IO_EXEC_VERIFIER:
                satisfied = False""",
     """            if verifier != _IO_EXEC_VERIFIER:
                satisfied = True""",
     "rule (c): min_test_pass_rate silently passes without the io_exec verifier"),

    ("Q2_retry_budget_removed", "corpus_architect/runner.py",
     "HARVEST_MAX_ATTEMPTS = 3", "HARVEST_MAX_ATTEMPTS = 1",
     "D5: the bounded exit-2 retry budget is removed"),

    ("Q3_fullmatch_disabled", "corpus_architect/request.py",
     "if not isinstance(request_id, str) or _REQUEST_ID_RE.fullmatch(request_id) is None:",
     "if not isinstance(request_id, str) or _REQUEST_ID_RE.match(request_id) is None:",
     "ID-LOCKSTEP: the full-match id check becomes a prefix match"),

    ("Q4_accepted_drops_mechanical_pass", "corpus_architect/loop.py",
     "accepted = confidence >= evaluate.CONFIDENCE_GATE and mechanical",
     "accepted = confidence >= evaluate.CONFIDENCE_GATE",
     "P8/D6: accepted ignores the mechanical export-gate pass"),

    ("Q5_d1_approves_review", "corpus_architect/evaluate.py",
     """        elif "REVIEW" in contributor:
            excluded.append({"dataset_id": dataset_id, "reason": "export verdict REVIEW (owner-resolved, D1)"})""",
     """        elif "REVIEW" in contributor:
            approved.append(dataset_id)""",
     "D1: REVIEW datasets are approved instead of excluded"),

    ("Q6_tombstone_never_cleared", "corpus_architect/loop.py",
     'TERMINAL_OUTCOMES = frozenset({"pass-to-architect", "exhausted", "blocked"})',
     'TERMINAL_OUTCOMES = frozenset()',
     "P10: the tombstone is never cleared on a terminal outcome"),

    ("Q7_measurement_drops_eval_rows", "corpus_architect/evaluate.py",
     "new_rows = _as_int(summary.get(\"train_rows\")) + _as_int(summary.get(\"eval_rows\"))",
     "new_rows = _as_int(summary.get(\"train_rows\"))",
     "P6: new_rows omits the eval rows"),
]


def copy_tree(dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(REPO, dest, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", ".pytest_cache", "*.egg-info", "qa_qc"))


def main() -> int:
    scratch = Path(sys.argv[1]).resolve()
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    survivors = []
    for name, relpath, old, new, why in MUTATIONS:
        box = scratch / name
        copy_tree(box)
        target = box / relpath
        text = target.read_text(encoding="utf-8")
        if old not in text:
            print("=== %s === ANCHOR MISSING (%s) -> MUTATION NOT APPLIED" % (name, relpath))
            survivors.append((name, "ANCHOR MISSING"))
            continue
        target.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
        proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q"],
                              cwd=str(box), capture_output=True, text=True)
        tail = [l for l in proc.stdout.splitlines() if l.startswith("FAILED")
                or " passed" in l or " failed" in l]
        print("=== %s === %s" % (name, why))
        for l in tail[-8:]:
            print("    " + l)
        if proc.returncode == 0:
            survivors.append((name, "SURVIVED (no test caught it)"))
            print("    !! SURVIVED")
        else:
            print("    caught (suite exit %d)" % proc.returncode)
        shutil.rmtree(box)
    print("")
    print("=== MUTATION SUMMARY: %d mutations, %d survivors ===" % (len(MUTATIONS), len(survivors)))
    for n, why in survivors:
        print("  SURVIVED: %s :: %s" % (n, why))
    return 1 if survivors else 0


if __name__ == "__main__":
    raise SystemExit(main())
