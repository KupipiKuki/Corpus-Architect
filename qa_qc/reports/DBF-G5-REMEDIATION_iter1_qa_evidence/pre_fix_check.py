#!/usr/bin/env python
"""Pre-fix regression falsification for DBF-G5-REMEDIATION (iteration 1).

Run from the CA repo root:
    python qa_qc/reports/DBF-G5-REMEDIATION_iter1_qa_evidence/pre_fix_check.py

Creates disposable git worktrees at the remediation base commit 75c2dea:
  * CONTROL: overlay the final working-tree solution; selected remediation
    selectors pass.
  * PRE-FIX: base commit (no overlay), black-box behavioural script:
      - version 0.11.0; no write_restored_operational_config / no
        preflight_restored_config;
      - freeze attempt 1, backup, run authorized attempt 2 -> attempt 1
        verify FAILS (defect 1 reproduced);
      - restore old bundle -> restored categories.yaml still points at the
        original workspace path and no restored_operational_config.yaml exists
        (defect 2 reproduced).
Worktrees removed in a finally; prints PASS/FAIL; exits 0 only if expectations hold.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "75c2dea"
FORBIDDEN = ("ImportError", "ModuleNotFoundError", "SyntaxError", "IndentationError",
             "collection error", "errors during collection")

CONTROL_SELECTORS = [
    "test_first_freeze_snapshot_inventory_is_exact",
    "test_attempt1_evidence_survives_authorized_attempt2",
    "test_restore_generates_the_operational_config",
    "test_preflight_restored_config_passes",
]

PRE_FIX_SCRIPT = r'''
import json, sys, traceback
from pathlib import Path
import pytest
import test_cli_wrapper as cw
import corpus_architect
from corpus_architect import configgen, evidence, loop
from corpus_architect.errors import EvidenceError

out = {"version": corpus_architect.__version__}
out["has_operational_helper"] = hasattr(configgen, "write_restored_operational_config")
out["has_preflight"] = hasattr(evidence, "preflight_restored_config")
mp = pytest.MonkeyPatch()
try:
    root = Path(sys.argv[1]).resolve()
    harness = cw._Harness(root, mp, cw._success_spec())
    request = cw._criteria_request()
    first = loop.run_attempt(request, harness.stub, cw._llm(), lifecycle=True, backoff_s=0.0)
    ad = first.attempt_dir
    (ad / "harvester_state.db").write_bytes(b"fake-db-bytes\n")
    evidence.freeze_evidence(first.request_dir, 1)
    bundle = harness.root / "bundle"
    evidence.backup_command(first.request_dir, 1, bundle)
    # authorized attempt 2 mutates request-level status/lessons
    loop.run_attempt(request, harness.stub, cw._llm(), attempt=2, actor="owner",
                     authorize_attempt="pre-fix repro", lifecycle=True, backoff_s=0.0)
    try:
        evidence.verify_evidence(first.request_dir, 1)
        out["verify_after_attempt2"] = "passed"
        out["verify_error"] = ""
    except EvidenceError as exc:
        out["verify_after_attempt2"] = "failed"
        out["verify_error"] = str(exc)
    target = harness.root / "restored"
    evidence.restore_command(bundle, target)
    cats = target / "attempt-1" / "categories.yaml"
    import yaml
    data = yaml.safe_load(cats.read_text(encoding="utf-8"))
    out["restored_state_db"] = data["harvester"]["state_db"]
    out["restored_output_dir"] = data["harvester"]["output_dir"]
    out["operational_config_present"] = (target / "attempt-1" / "restored_operational_config.yaml").exists()
    out["request_dir"] = first.request_dir.as_posix()
    out["target"] = target.as_posix()
finally:
    mp.undo()
print(json.dumps(out))
'''


def run(argv, cwd=None):
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True)


def run_selector(cwd: Path, selector: str) -> tuple[int, str]:
    p = run([sys.executable, "-m", "pytest", "tests/test_evidence.py", "-q", "-x", "-k", selector], cwd=cwd)
    return p.returncode, (p.stdout + p.stderr)


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))
        print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))

    tmp = Path(tempfile.mkdtemp(prefix="g5r_prefix_check_"))
    control_wt = tmp / "control_wt"
    pre_wt = tmp / "pre_wt"
    added: list[Path] = []
    try:
        for wt in (control_wt, pre_wt):
            p = run(["git", "worktree", "add", "--detach", str(wt), BASE])
            if p.returncode != 0:
                check(f"disposable worktree created at base for {wt.name}", False,
                      (p.stderr or p.stdout).strip()[:120])
                return 1
            added.append(wt)
        check("disposable git worktrees created at base commit 75c2dea", True, "2 worktrees")

        # CONTROL: overlay final working tree
        for name in ("corpus_architect", "tests", "schemas", "docs"):
            shutil.copytree(REPO / name, control_wt / name, dirs_exist_ok=True)
        shutil.copy2(REPO / "pyproject.toml", control_wt / "pyproject.toml")
        codes = []
        outs = []
        for sel in CONTROL_SELECTORS:
            rc, out = run_selector(control_wt, sel)
            codes.append(rc)
            outs.append((sel, rc, out))
        check("CONTROL: final solution passes the selected remediation selectors",
              all(rc == 0 for rc in codes), f"exit codes={codes}")

        # PRE-FIX: base worktree unchanged, run black-box repro script
        script = tmp / "prefix_repro.py"
        script.write_text(PRE_FIX_SCRIPT, encoding="utf-8", newline="\n")
        env = dict(
            os.environ,
            PYTHONPATH=str(pre_wt) + os.pathsep + str(pre_wt / "tests"),
        )
        scenario = tmp / "scenario"
        scenario.mkdir()
        p = subprocess.run([sys.executable, str(script), str(scenario)], cwd=str(pre_wt),
                           capture_output=True, text=True, env=env)
        if p.returncode != 0:
            check("PRE-FIX scenario script ran", False, (p.stderr or p.stdout).strip()[-200:])
            return 1
        data = json.loads(p.stdout.strip().splitlines()[-1])
        check("PRE-FIX: version 0.11.0; operational config helper + preflight absent",
              data["version"] == "0.11.0" and data["has_operational_helper"] is False
              and data["has_preflight"] is False, json.dumps(data)[:160])
        check("PRE-FIX defect 1 reproduced: attempt 1 verify FAILS after authorized attempt 2",
              data["verify_after_attempt2"] == "failed"
              and ("changed since the freeze" in data["verify_error"] or "stale" in data["verify_error"]),
              data["verify_error"][:140])
        check("PRE-FIX defect 2 reproduced: restored categories still points at original workspace, no op config",
              data["operational_config_present"] is False
              and "attempts/" in data["restored_state_db"]
              and not data["restored_state_db"].startswith(data["target"]),
              f"state_db={data['restored_state_db']}")
    finally:
        for wt in added:
            run(["git", "worktree", "remove", "--force", str(wt)])
        shutil.rmtree(tmp, ignore_errors=True)
        listing = run(["git", "worktree", "list", "--porcelain"]).stdout.replace("\\", "/")
        leftover = [str(wt).replace("\\", "/") for wt in added if str(wt).replace("\\", "/") in listing]
        print(f"worktrees removed: {len(added) - len(leftover)}/{len(added)}")
        if leftover:
            print(f"WARNING: leftover created worktrees: {leftover}")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\nSUMMARY: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
