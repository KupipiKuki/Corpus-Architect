"""CA-V2-REFINE iter1 coder — R4 falsification driver (mutants on copies).

Copies the package/tests/schemas into this evidence directory, applies each
of the three R4 mutants to the COPY only, runs the targeted tests there,
and writes per-mutant pytest logs. The working tree is never touched.
Run from the repo root:  python qa_qc/reports/CA-V2-REFINE_iter1_coder_evidence/mutants.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
REPO = EVIDENCE.parents[2]
COPY = EVIDENCE / "mutant_tree"

MUTANTS = {
    # (a) the rule table always proposes: the None cases must go red.
    "a_always_propose": (
        "corpus_architect/refine.py",
        """    # Rule 3: no expressible tightening (min_new_rows, require_providers,
    # a dup failure at seq_len == 1, a non-swappable verifier).
    return None""",
        """    return {
        "rationale": "mutant: always proposes",
        "based_on_criteria": [request["criteria"][0]["id"]],
        "proposed_shape": {"seq_len": 8},
    }""",
        ["tests/test_refine.py"],
    ),
    # (b) the attempt cap removed: the cap test must go red.
    "b_no_cap": (
        "corpus_architect/loop.py",
        "elif dirs.attempt > refine.REFINE_MAX_ATTEMPTS:",
        "elif False:  # mutant: cap removed",
        ["tests/test_cli_wrapper.py::test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap"],
    ),
    # (c) refine_proposal attached to a non-refine outcome: the
    # protocol-rule pin (proposal => outcome refine) must go red.
    "c_proposal_on_request_more": (
        "corpus_architect/loop.py",
        """    if outcome == "refine":
        # CA-V2-REFINE: the proposal rides the record top-level, only on a
        # refine outcome — the schema's protocol rule (a record carrying
        # refine_proposal must have outcome "refine") is test/reader-side,
        # so this condition is what keeps the persisted record legal.
        record["refine_proposal"] = refine_proposal""",
        """    if outcome == "refine" or outcome == "request-more":
        record["refine_proposal"] = refine_proposal or {
            "rationale": "mutant: proposal on a non-refine outcome",
            "based_on_criteria": ["C-01"],
            "proposed_shape": {"seq_len": 8},
        }""",
        ["tests/test_cli_wrapper.py::test_below_gate_too_few_rows_routes_request_more_no_proposal"],
    ),
}


def build_copy() -> None:
    if COPY.exists():
        shutil.rmtree(COPY)
    COPY.mkdir(parents=True)
    for name in ("corpus_architect", "tests", "schemas"):
        shutil.copytree(REPO / name, COPY / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", COPY / "pyproject.toml")


def apply(path: str, old: str, new: str) -> None:
    target = COPY / path
    src = target.read_text(encoding="utf-8")
    assert src.count(old) == 1, f"anchor not unique in {path}: {src.count(old)}"
    target.write_text(src.replace(old, new), encoding="utf-8")


def run_pytest(args: list[str], log_name: str) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *args, "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=COPY, capture_output=True, text=True,
    )
    (EVIDENCE / log_name).write_text(proc.stdout + proc.stderr, encoding="utf-8")
    return proc.returncode, proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""


def main() -> int:
    build_copy()
    summary = []
    for name, (path, old, new, tests) in MUTANTS.items():
        apply(path, old, new)
        code, tail = run_pytest(tests, f"{name}.log")
        verdict = "RED (killed)" if code != 0 else "GREEN (SURVIVED)"
        summary.append(f"{name}: exit {code} -> {verdict}; last line: {tail}")
        build_copy()  # pristine copy for the next mutant
    # control: the pristine copy passes the same targeted tests
    for name, (_, _, _, tests) in MUTANTS.items():
        code, tail = run_pytest(tests, f"control_{name}.log")
        assert code == 0, f"control run for {name} unexpectedly red: {tail}"
    print("\n".join(summary))
    print("controls: all green on the pristine copy")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
