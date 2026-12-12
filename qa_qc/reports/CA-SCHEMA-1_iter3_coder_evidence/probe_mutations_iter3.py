"""Iter-3 mutation proofs, run on COPIES under qa_qc/reports/.

Variants:
  honest_control  - unmutated copy -> suite green
  M_accept        - RC1: "accept" re-added to the outcome enum -> must FAIL
  M_prose         - RC2: the auditor's doc-only mutation, restoring
                    "**regardless of confidence**" in 4.1 -> must FAIL
  M_route         - RC2: the gate block's >= 0.75 route rewritten to "refine"
                    -> must FAIL (proves the route lines, not just the phrase)

Nothing outside qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence/ is written.
"""

import shutil
import subprocess
import sys
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
SANDBOX = EVIDENCE / "mutation_sandbox"
REPO = EVIDENCE.parents[2]

OLD_ENUM = b'"enum": ["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'
NEW_ENUM = b'"enum": ["accept", "refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'

MUTATIONS = {
    "M_accept": [(REPO / "schemas" / "attempt_record.schema.json", OLD_ENUM, NEW_ENUM)],
    "M_prose": [
        (
            REPO / "docs" / "HARVEST_HANDOFF.md",
            b"**below the gate** \xe2\x80\x94 when confidence < 0.75",
            b"**regardless of confidence** \xe2\x80\x94 when confidence < 0.75",
        )
    ],
    "M_route": [
        (
            REPO / "docs" / "HARVEST_HANDOFF.md",
            b'confidence >= 0.75  ->  outcome "pass-to-architect"',
            b'confidence >= 0.75  ->  outcome "refine"',
        )
    ],
}


def build(name: str) -> Path:
    root = SANDBOX / name
    if root.exists():
        shutil.rmtree(root)
    for part in ("schemas", "docs", "tests"):
        shutil.copytree(REPO / part, root / part)
    (root / "pyproject.toml").write_bytes((REPO / "pyproject.toml").read_bytes())
    return root


def apply(root: Path, edits: list[tuple[Path, bytes, bytes]]) -> None:
    for source, old, new in edits:
        target = root / source.relative_to(REPO)
        data = target.read_bytes()
        assert data.count(old) == 1, f"{source.name}: {old[:40]!r} occurs {data.count(old)} times"
        target.write_bytes(data.replace(old, new))


for name, edits in [("honest_control", [])] + list(MUTATIONS.items()):
    root = build(name)
    if edits:
        apply(root, edits)
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header", "-rf"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print("=" * 72)
    print(f"VARIANT {name}: exit={run.returncode}")
    print(run.stdout.strip())
    if run.stderr.strip():
        print("STDERR:", run.stderr.strip()[:400])
    (EVIDENCE / f"mutation_{name}.out.txt").write_text(
        f"exit={run.returncode}\n$ python -m pytest tests -q --no-header -rf\n{run.stdout}\n{run.stderr}\n",
        encoding="utf-8",
        newline="\n",
    )
print("=" * 72)
print("sandbox:", SANDBOX)
