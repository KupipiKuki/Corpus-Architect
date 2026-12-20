#!/usr/bin/env python
"""Pre-fix regression falsification for DBF-G5-EVIDENCE (iteration 2 fix).

Run from the CA repo root:
    python qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/pre_fix_check.py

Creates a disposable git worktree at the G5 base commit 0a6139c:

  * CONTROL: overlay the final working-tree solution (corpus_architect, tests,
    schemas, docs, pyproject) into the worktree; the selected G5 regression
    selectors plus the cross-repo ACTION_LEVERS parity pin all pass.
  * PRE-FIX: a second disposable worktree left at base 0a6139c (no overlay).
    The parity test fails behaviourally (AssertionError on the missing G4
    release levers -- no ImportError/SyntaxError/collection error); the G5
    capabilities are observably absent black-box: version 0.10.0, no
    evidence/backup/restore subcommands (argparse exit 2), no
    corpus_architect.evidence module, no redact_config_api_key helper, and no
    docs/OPERATING_EVIDENCE_ROLLBACK.md.

Worktrees are removed in a finally; prints PASS/FAIL per check; exits 0 only
if all expectations hold.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "0a6139c"

G5_SELECTORS = [
    "test_redaction_normal_run_leaves_durable_config_redacted",
    "test_freeze_manifest_exact_shape_and_inventory",
    "test_backup_full_flow_bundle_and_manifest",
    "test_restore_round_trip_byte_identical",
    "test_falsification_control_copy_stays_green",
]
PARITY_TEST = (
    "tests/test_cli_wrapper.py::"
    "test_generated_config_passes_the_real_harvester_validate_config"
)
FORBIDDEN = (
    "ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError",
    "collection error", "errors during collection",
)


def run(argv, cwd=None):
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO),
                          capture_output=True, text=True)


def run_test(cwd: Path, target: str, selector: str | None = None) -> tuple[int, str]:
    argv = [sys.executable, "-m", "pytest", target, "-q"]
    if selector:
        argv += ["-k", selector]
    p = run(argv, cwd=cwd)
    return p.returncode, (p.stdout + p.stderr)


def first_failure_line(out: str) -> str:
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith("FAILED ") or "AssertionError" in s or s.startswith("E "):
            return s[:160]
    tail = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return tail[-1][:160] if tail else ""


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))
        print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))

    tmp = Path(tempfile.mkdtemp(prefix="g5_prefix_check_"))
    control_wt = tmp / "control_wt"
    pre_wt = tmp / "pre_wt"
    added: list[Path] = []
    try:
        for wt in (control_wt, pre_wt):
            p = run(["git", "worktree", "add", "--detach", str(wt), BASE])
            if p.returncode != 0:
                check(f"disposable git worktree created at base for {wt.name}", False,
                      (p.stderr or p.stdout).strip()[:120])
                return 1
            added.append(wt)
        check("disposable git worktrees created at base commit 0a6139c", True, "2 worktrees")

        # CONTROL: overlay final solution (source + tests + schemas + docs + pyproject)
        for name in ("corpus_architect", "tests", "schemas", "docs"):
            shutil.copytree(REPO / name, control_wt / name, dirs_exist_ok=True)
        shutil.copy2(REPO / "pyproject.toml", control_wt / "pyproject.toml")
        ctrl = [run_test(control_wt, "tests/test_evidence.py", sel)[0] for sel in G5_SELECTORS]
        rc_par, out_par = run_test(control_wt, PARITY_TEST)
        check("CONTROL: final solution passes the selected G5 regression selectors",
              all(rc == 0 for rc in ctrl), f"exit codes={ctrl}")
        check("CONTROL: ACTION_LEVERS parity pin passes with the iter-2 runner fix",
              rc_par == 0, f"rc={rc_par} :: {first_failure_line(out_par)}")

        # PRE-FIX: base commit, no overlay
        rc_pre_par, out_pre_par = run_test(pre_wt, PARITY_TEST)
        failed_named = "FAILED" in out_pre_par and "test_generated_config_passes_the_real_harvester_validate_config" in out_pre_par
        forbidden = any(tok in out_pre_par for tok in FORBIDDEN)
        check("PRE-FIX: parity test fails behaviourally (AssertionError on missing G4 levers)",
              rc_pre_par == 1 and failed_named and not forbidden
              and ("release-build" in out_pre_par or "release-gate" in out_pre_par),
              f"rc={rc_pre_par} :: {first_failure_line(out_pre_par)}")

        p_ver = run([sys.executable, "-m", "corpus_architect", "--version"], cwd=pre_wt)
        check("PRE-FIX: version is 0.10.0 (G5 bump absent)",
              p_ver.returncode == 0 and p_ver.stdout.strip().endswith("0.10.0"),
              p_ver.stdout.strip())

        for sub in ("evidence", "backup", "restore"):
            p_sub = run([sys.executable, "-m", "corpus_architect", sub, "--help"], cwd=pre_wt)
            check(f"PRE-FIX: no '{sub}' subcommand (argparse invalid choice exit 2)",
                  p_sub.returncode == 2 and "invalid choice" in p_sub.stderr
                  and sub in p_sub.stderr,
                  f"rc={p_sub.returncode} :: {p_sub.stderr.strip().splitlines()[-1][:120] if p_sub.stderr.strip() else ''}")

        probe_src = (
            "import importlib.util, json; "
            "from corpus_architect import configgen; "
            "print(json.dumps({"
            "'evidence_module': importlib.util.find_spec('corpus_architect.evidence') is not None, "
            "'redact_helper': hasattr(configgen, 'redact_config_api_key')}))"
        )
        p_probe = run([sys.executable, "-c", probe_src], cwd=pre_wt)
        probe = json.loads(p_probe.stdout) if p_probe.returncode == 0 and p_probe.stdout.strip() else {}
        check("PRE-FIX: no corpus_architect.evidence module and no redact_config_api_key helper",
              p_probe.returncode == 0 and probe == {"evidence_module": False, "redact_helper": False},
              f"rc={p_probe.returncode} probe={probe} err={p_probe.stderr[:100]!r}")

        check("PRE-FIX: docs/OPERATING_EVIDENCE_ROLLBACK.md absent at base",
              not (pre_wt / "docs/OPERATING_EVIDENCE_ROLLBACK.md").exists())
    finally:
        for wt in added:
            run(["git", "worktree", "remove", "--force", str(wt)])
        shutil.rmtree(tmp, ignore_errors=True)
        listing = run(["git", "worktree", "list", "--porcelain"]).stdout.replace("\\", "/")
        leftover_paths = [str(wt).replace("\\", "/") for wt in added
                          if str(wt).replace("\\", "/") in listing]
        print(f"worktrees removed: {len(added) - len(leftover_paths)}/{len(added)}")
        if leftover_paths:
            print(f"WARNING: leftover created worktrees: {leftover_paths}")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\nSUMMARY: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
