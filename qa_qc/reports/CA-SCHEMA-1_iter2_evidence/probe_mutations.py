"""CA-SCHEMA-1 iter2 mutation proofs — run ONLY on copies under qa_qc/reports/.

Variants:
  honest_control                     - unmutated copy, must stay green (47)
  M6_invert_below_gate_branch        - test_gate_routes_records else-branch now
                                       asserts the WRONG outcome; must FAIL
  M8_narrow_architect_decision_enum  - architect_decision.decision enum narrowed
                                       to ["submit"]; must FAIL

Copies of docs/, schemas/, tests/ are made into each variant dir (pytest runs
from the variant root, and tests/test_schemas.py resolves REPO_ROOT relative to
__file__, so the sandbox is self-contained). The task tree is never written to.
"""
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Corpus Architect")
SANDBOX = REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter2_evidence" / "mutation_sandbox"

M6_OLD = 'assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}'
M6_NEW = 'assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)'
M8_OLD = '"enum": ["submit", "return-for-archival"]'
M8_NEW = '"enum": ["submit"]'


def build(name: str) -> Path:
    root = SANDBOX / name
    if root.exists():
        shutil.rmtree(root)
    for d in ("docs", "schemas", "tests"):
        shutil.copytree(REPO / d, root / d, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def mutate_file(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path}: expected exactly one {old!r}, got {text.count(old)}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def run(name: str, mutation=None) -> None:
    root = build(name)
    if mutation is not None:
        mutation(root)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q"],
        cwd=root, capture_output=True, text=True,
    )
    print(f"VARIANT {name}: exit={proc.returncode}")
    print(proc.stdout)
    if proc.returncode == 0 and mutation is not None:
        print("!! NOT CAUGHT - the mutation survives the suite")
    print("=" * 72)


def m6(root: Path) -> None:
    mutate_file(root / "tests" / "test_schemas.py", M6_OLD, M6_NEW)


def m8(root: Path) -> None:
    mutate_file(root / "schemas" / "attempt_record.schema.json", M8_OLD, M8_NEW)


run("honest_control")
run("M6_invert_below_gate_branch", m6)
run("M8_narrow_architect_decision_enum", m8)
