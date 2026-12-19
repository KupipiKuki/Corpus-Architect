#!/usr/bin/env python
"""Pre-fix regression falsification for DBF-G3-DISPOSITION (iteration 2 fix).

Run from the CA repo root:
    python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/pre_fix_check.py

Creates a disposable git worktree at the task base commit 2b7243e, overlays the
final working-tree solution (corpus_architect, tests, schemas, docs, pyproject),
and runs the six iteration-2 replay/outbox regression selectors:

  * CONTROL (final implementation, inside the disposable worktree): all six green.
  * PRE-FIX (a throwaway copy whose `_replay_existing` is the iteration-1
    validate-after-write implementation, with its call site restored): the five
    bug-fix selectors fail by expected assertion / pytest.raises behaviour (not
    ImportError/SyntaxError); the same-custom-outbox zero-write selector stays
    green (it never exercised the bug).

Prints PASS/FAIL per check; removes the worktree in a finally; exits 0 only if
all expectations hold.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "2b7243e"

SELECTORS = [
    ("test_replay_with_different_outbox_refused_no_write", True),
    ("test_replay_custom_delivery_with_default_outbox_refused", True),
    ("test_divergent_ack_missing_envelope_refused_no_write", True),
    ("test_corrupt_ack_missing_envelope_refused_no_write", True),
    ("test_missing_ack_other_outbox_delivery_refused", True),
    ("test_same_custom_outbox_replay_zero_write_and_self_heal", False),
]

# The iteration-1 `_replay_existing` implementation (validate-after-write:
# writes a missing envelope/ack before validating the other artifact or the
# requested outbox). Restored verbatim into a throwaway copy.
OLD_REPLAY = '''def _replay_existing(
    attempt_dir: Path,
    outbox_dir: Path,
    existing: dict[str, Any],
    request_id: str,
    attempt: int,
) -> dict[str, Any]:
    """Identical replay: zero writes to existing artifacts; missing envelope
    or ack self-heals with exactly the bytes the original flow would have
    produced; divergent existing bytes are a bounded integrity fault."""
    disposition_path = attempt_dir / DISPOSITION_FILENAME
    disposition_payload = _read_bytes(disposition_path, "disposition integrity fault")
    envelope_path = outbox_dir / f"{existing['disposition_id']}.json"
    existing_envelope = _read_bytes_or_none(envelope_path, "disposition integrity fault")
    if existing_envelope is None:
        _ensure_outbox_dir(outbox_dir)
        _exclusive_write(envelope_path, disposition_payload, "outbox envelope")
        envelope_payload = disposition_payload
    elif existing_envelope != disposition_payload:
        raise _disposition_fault(
            f"the existing outbox envelope {envelope_path.as_posix()} differs from the "
            "immutable disposition document"
        )
    else:
        envelope_payload = existing_envelope
    ack_path = attempt_dir / ACK_FILENAME
    ack_doc = _build_ack(
        existing, disposition_path, disposition_payload, envelope_path, envelope_payload
    )
    ack_payload = _serialize(ack_doc)
    existing_ack = _read_bytes_or_none(ack_path, "disposition integrity fault")
    if existing_ack is None:
        _exclusive_write(ack_path, ack_payload, "acknowledgement receipt")
    elif existing_ack != ack_payload:
        raise _disposition_fault(
            f"the existing acknowledgement receipt {ack_path.as_posix()} differs from the ack "
            "recomputed from the immutable disposition document"
        )
    return _result(True, existing, ack_doc, disposition_path, envelope_path, ack_path)'''


def run(argv, cwd=None):
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True)


def run_selector(cwd: Path, selector: str) -> tuple[int, str]:
    p = run([sys.executable, "-m", "pytest", "tests/test_disposition.py", "-q", "-k", selector], cwd=cwd)
    return p.returncode, (p.stdout + p.stderr)


def first_failure_line(out: str) -> str:
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith("E ") or "AssertionError" in s or "DID NOT RAISE" in s or "Regex pattern" in s:
            return s[:160]
    tail = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return tail[-1][:160] if tail else ""


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))
        print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))

    tmp = Path(tempfile.mkdtemp(prefix="g3_prefix_check_"))
    wt = tmp / "wt"
    added = False
    try:
        p = run(["git", "worktree", "add", "--detach", str(wt), BASE])
        added = p.returncode == 0
        check("disposable git worktree created at base commit", added,
              (p.stderr or p.stdout).strip()[:120])
        if not added:
            return 1
        # overlay the final working-tree solution (incl. untracked new files)
        for name in ("corpus_architect", "tests", "schemas", "docs"):
            shutil.copytree(REPO / name, wt / name, dirs_exist_ok=True)
        shutil.copy2(REPO / "pyproject.toml", wt / "pyproject.toml")
        # sanity: the overlaid worktree is the final solution
        check("worktree base is 2b7243e + final working-tree overlay",
              run(["git", "rev-parse", "--short", "HEAD"], cwd=wt).stdout.strip() == BASE)
        # CONTROL: final implementation -> all six regression selectors green
        control_rc = []
        for selector, _expect_red in SELECTORS:
            rc, out = run_selector(wt, selector)
            control_rc.append(rc)
        check("CONTROL: final implementation passes all six iter2 regression selectors",
              all(rc == 0 for rc in control_rc), f"exit codes={control_rc}")

        # PRE-FIX copy: restore the iteration-1 validate-after-write replay
        pre = tmp / "pre_fix"
        shutil.copytree(wt, pre)
        disp_path = pre / "corpus_architect" / "disposition.py"
        src = disp_path.read_text(encoding="utf-8")
        start = src.index("def _replay_existing(")
        end = src.index("def _replay_with_existing_ack(")
        call_new = "        return _replay_existing(request_dir, attempt_dir, outbox_dir, existing)"
        call_old = "        return _replay_existing(attempt_dir, outbox_dir, existing, request_id, attempt)"
        if src.count(call_new) != 1:
            check("pre-fix patch anchors found (call site)", False, f"count={src.count(call_new)}")
            return 1
        patched = src[:start] + OLD_REPLAY + "\n\n\n" + src[end:]
        patched = patched.replace(call_new, call_old, 1)
        disp_path.write_text(patched, encoding="utf-8", newline="\n")
        compile_p = run([sys.executable, "-m", "py_compile", str(disp_path)], cwd=pre)
        check("pre-fix copy compiles (reconstructed iter-1 replay)", compile_p.returncode == 0,
              (compile_p.stderr or "")[:100])
        for selector, expect_red in SELECTORS:
            rc, out = run_selector(pre, selector)
            failed_named = f"FAILED tests/test_disposition.py::{selector}" in out
            forbidden = any(tok in out for tok in ("SyntaxError", "ImportError", "ModuleNotFoundError",
                                                   "IndentationError", "NameError"))
            if expect_red:
                check(f"PRE-FIX red by expected assertion: {selector}",
                      rc == 1 and failed_named and not forbidden,
                      f"rc={rc} :: {first_failure_line(out)}")
            else:
                check(f"PRE-FIX green (not a bug selector): {selector}", rc == 0, f"rc={rc}")
    finally:
        if added:
            run(["git", "worktree", "remove", "--force", str(wt)])
        shutil.rmtree(tmp, ignore_errors=True)
        # verify no leftover worktree registration
        leftovers = run(["git", "worktree", "list", "--porcelain"]).stdout.count("worktree ")
        if leftovers != 1:
            print(f"WARNING: worktree list count={leftovers}")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\nSUMMARY: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
