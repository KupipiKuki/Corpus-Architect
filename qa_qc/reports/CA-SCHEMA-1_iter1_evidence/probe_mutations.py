"""QAQC mutation proof for CA-SCHEMA-1 iter1.

All mutations are applied to COPIES under qa_qc/reports/CA-SCHEMA-1_iter1_evidence/
mutation_sandbox/. No task file (schemas/, docs/, tests/, config) is read-write
touched: the sandbox is built by copying, and every write target is under
qa_qc/reports/.

For each variant we re-run the task's own test suite against the mutated copy
and report which tests fail -> proves the suite actually pins the behaviour.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SANDBOX = Path(__file__).resolve().parent / "mutation_sandbox"

VARIANTS: list[tuple[str, str, str]] = []


def build(name: str) -> Path:
    d = SANDBOX / name
    if d.exists():
        shutil.rmtree(d)
    for sub in ("schemas", "tests", "docs"):
        shutil.copytree(REPO / sub, d / sub)
    shutil.copy2(REPO / "pyproject.toml", d / "pyproject.toml")
    return d


def run(name: str, label: str, mutate) -> None:
    d = build(name)
    mutate(d)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=d, capture_output=True, text=True,
    )
    tail = [l for l in proc.stdout.splitlines() if l.strip()][-1:] or ["<no output>"]
    failed = [l.strip() for l in proc.stdout.splitlines() if l.startswith("FAILED") or l.startswith("ERROR")]
    print("=" * 78)
    print(f"VARIANT {name}: {label}")
    print("=" * 78)
    print(f"  exit={proc.returncode}  summary: {tail[0]}")
    for f in failed:
        print(f"  {f}")
    if not failed:
        print("  (no failures -> the mutation was NOT caught -> that behaviour is unpinned)")
    print()


def edit_json(path: Path, fn) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


# ---- M1: drop "criteria" from the request schema's top-level required list
def m1(d: Path) -> None:
    def fn(data):
        data["required"] = [r for r in data["required"] if r != "criteria"]
    edit_json(d / "schemas" / "harvest_request.schema.json", fn)


# ---- M2: fixture confidence 0.75 -> 0.74 (below the gate)
def m2(d: Path) -> None:
    def fn(data):
        data["verdict"]["confidence"] = 0.74
    edit_json(d / "tests" / "fixtures" / "valid_attempt_record.json", fn)


# ---- M3: drop "confidence" from the verdict required list
def m3(d: Path) -> None:
    def fn(data):
        data["properties"]["verdict"]["required"] = [
            r for r in data["properties"]["verdict"]["required"] if r != "confidence"
        ]
    edit_json(d / "schemas" / "attempt_record.schema.json", fn)


# ---- M4: remove "pass-to-architect" from the outcome enum
def m4(d: Path) -> None:
    def fn(data):
        data["properties"]["outcome"]["enum"] = [
            e for e in data["properties"]["outcome"]["enum"] if e != "pass-to-architect"
        ]
    edit_json(d / "schemas" / "attempt_record.schema.json", fn)


# ---- M5: min_test_pass_rate criterion silently PASSES in the fixture
def m5(d: Path) -> None:
    def fn(data):
        for r in data["verdict"]["criteria_results"]:
            if r["criterion_id"] == "C-04":
                r["satisfied"] = True
                r["evidence"] = "tests passed"
        data["verdict"]["confidence"] = 1.0
    edit_json(d / "tests" / "fixtures" / "valid_attempt_record.json", fn)


# ---- M6: invert the BELOW-gate branch of rule (d) in the test copy
#      (does any record exercise that branch at all?)
def m6(d: Path) -> None:
    p = d / "tests" / "test_schemas.py"
    src = p.read_text(encoding="utf-8")
    old = 'assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}'
    new = 'assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)'
    assert old in src, "M6 anchor not found"
    p.write_text(src.replace(old, new), encoding="utf-8", newline="\n")


# ---- M7: mutate the >=gate branch of rule (d) (control: must be caught)
def m7(d: Path) -> None:
    p = d / "tests" / "test_schemas.py"
    src = p.read_text(encoding="utf-8")
    old = 'assert record["outcome"] == "pass-to-architect"  # rule (d)'
    new = 'assert record["outcome"] == "refine"  # MUTATED (wrong)'
    assert old in src, "M7 anchor not found"
    p.write_text(src.replace(old, new), encoding="utf-8", newline="\n")


# ---- M8: drop the architect_decision enum down to one value (owner vocabulary)
def m8(d: Path) -> None:
    def fn(data):
        data["properties"]["architect_decision"]["properties"]["decision"]["enum"] = ["submit"]
    edit_json(d / "schemas" / "attempt_record.schema.json", fn)


# ---- M9: widen the approved_datasets pattern to accept anything
def m9(d: Path) -> None:
    def fn(data):
        data["properties"]["verdict"]["properties"]["approved_datasets"]["items"]["pattern"] = "^.+$"
    edit_json(d / "schemas" / "attempt_record.schema.json", fn)


# ---- M10: relax criteria id pattern
def m10(d: Path) -> None:
    def fn(data):
        data["properties"]["criteria"]["items"]["properties"]["id"]["pattern"] = "^.+$"
    edit_json(d / "schemas" / "harvest_request.schema.json", fn)


if __name__ == "__main__":
    SANDBOX.mkdir(parents=True, exist_ok=True)
    run("M1_drop_criteria_required", "drop 'criteria' from harvest_request required list", m1)
    run("M2_confidence_074", "fixture verdict.confidence 0.75 -> 0.74 (below the gate)", m2)
    run("M3_drop_verdict_confidence_required", "drop 'confidence' from verdict required list", m3)
    run("M4_drop_pass_to_architect_enum", "remove 'pass-to-architect' from the outcome enum", m4)
    run("M5_min_test_pass_rate_silently_passes", "fixture C-04 min_test_pass_rate satisfied=true", m5)
    run("M6_invert_below_gate_branch", "test copy: below-gate branch asserts the WRONG outcome", m6)
    run("M7_invert_above_gate_branch", "test copy: above-gate branch asserts the WRONG outcome", m7)
    run("M8_narrow_architect_decision_enum", "architect_decision.decision enum -> ['submit'] only", m8)
    run("M9_widen_approved_datasets_pattern", "approved_datasets pattern -> '^.+$'", m9)
    run("M10_relax_criterion_id_pattern", "criteria.id pattern -> '^.+$'", m10)
