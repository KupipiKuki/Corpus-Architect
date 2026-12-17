# Auditor Handoff — `DBF-G2-LIFECYCLE` (gate after QAQC iteration 1 PASS)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect`; Harvester `C:\Git\Dataset Harvester` READ-ONLY
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).
> **Precondition:** QAQC iteration 1 verdict is **PASS — CR=0** (all L1–L9 MET; no
> findings); owner signed the G2 design (2026-12-17, "Lets move through G1 and G2").
> **Binding contract:** `handoffs/DBF-G2-LIFECYCLE_auditor_handoff.md` (§1 role,
> §2 inputs, §3 review dimensions, §4 verdict rules/return block) applies in
> full; this addendum records the accurate state and inputs at dispatch.

---

## 1. State at dispatch (what you are reviewing)

- Baseline before G2: `b2f0016` (G1 DONE; CA v0.8.0, 378 tests).
- Iteration-1 checkpoint commit `dc1766a`: full G2 implementation —
  `corpus_architect/lifecycle.py` NEW (~1400 lines: L1 status store, L2 payload
  sha, L3 exclusive seal, L4 lock/replay/conflict/recovery/authorization,
  L5 idempotent finalization tail, L6 abandon/status, L7 reconcile/adopt-legacy/
  close-local-markers); `loop.py` lifecycle hooks + incremental rail + L5 tail;
  `cli.py` `run --actor/--authorize-attempt` + `status`/`abandon`/`reconcile`;
  `errors.py` `LifecycleError`; `license_policy.py` additive keyword-only
  `note=None` persist callback on `match_and_apply`; `__init__.py` +
  `pyproject.toml` 0.9.0; `tests/test_cli_wrapper.py` additive stub fixtures;
  `tests/test_lifecycle.py` NEW (67 tests + the 7 copy-based mutant probe);
  the three docs; coder iter1 report; architect probe `probe_g2.py`; iter2 handoff.
- Pre-QAQC fix cycle: the architect's probe found three contract gaps in iter1
  (strict validation accepted bool/float for int fields in status/seal; replay
  rewrote an already-current `request_status.json` via `updated_at`; `abandon_request`
  did not take `.request.lock`). Coder iteration 2 fixed them in the **working
  tree**: `_is_exact_int` gating in `_validate_status`/`_validate_seal`;
  `_status_reflects_seal` + no-op `_ensure_status_after_seal` on already-current
  replay (self-heal preserved); `with request_lock(request_dir):` around abandon's
  load/validate/write; +10 regression tests. The probe went 108/120 → **120/120**.
- HEAD at dispatch: the commit adding this addendum + QA report + iter2 coder
  report (parent `3726e0a` = QA dispatch handoff + probe update). **Working tree
  artifact**: uncommitted coder iteration-2 changes to
  `corpus_architect/lifecycle.py` and `tests/test_lifecycle.py`. Harvester clean.
- Battery (observed/reproduced by QAQC): `python -m pytest tests -q` -> **455
  passed** (445 iter1 baseline + 10 iter2; 378 pre-G2 + 67 G2 iter1 + 10 iter2);
  pyflakes on `corpus_architect`+`tests` -> 0; `--version` -> 0.9.0 (both literals
  + drift pin); both schemas compile; `schemas/`, `tests/fixtures/`, `README.md`,
  `LICENSE` byte-identical vs `b2f0016`; only the three named docs changed vs
  `b2f0016`; CR=0; Harvester clean.
- Quality gates:
  - Coder iter1 (`qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md`): declared
    deviations — (1) `run_attempt` lifecycle is opt-in (`lifecycle=False` default;
    the CLI `run` always passes `lifecycle=True`) to keep the prior 378 tests
    byte-identical without weakening them (G1 `license_policy=None` precedent);
    (2) additive `note` callback in `license_policy.py`, outside the handoff's
    expected modified list (needed for incremental rail on G1 decide-license
    invocations; no G1 behavior change, G1 tests green); (3) mutants a–g executed
    as a committed copy-based pytest probe (tmp_path copies, control green);
    (4) `reconcile --adopt-legacy` adopts only when `request_status.json` is
    absent (per spec scoping).
  - Coder iter2 (`qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md`): fixes F1/F2/F3
    + 10 regression tests; scope = `lifecycle.py` + `tests/test_lifecycle.py` only.
  - QAQC iter1 (`qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa.md`): **PASS — CR=0**,
    L1–L9 MET, no findings; probe `probe_g2.py` **120 passed, 0 failed**; seven
    copy-based mutants killed by intended tests + pristine control; pre-fix
    `dc1766a` fails the iter2 regression tests for the intended defects; optional
    live-copy reconcile check NOT RUN on safety grounds (copied configs carry
    relative `state_db` paths resolving to original scratch DBs from repo-root cwd).

---

## 2. Files to read

1. This addendum; `handoffs/DBF-G2-LIFECYCLE_auditor_handoff.md` (binding §1–§4).
2. `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G2 agreement row).
3. `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §4 (G2 design §4.1–4.8).
4. `handoffs/DBF-G2-LIFECYCLE_coder_handoff.md` (L1–L9) and
   `handoffs/DBF-G2-LIFECYCLE_coder_handoff_iter2.md` (F1/F2/F3).
5. Reports: `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md`,
   `qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md`,
   `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa.md`.
6. Implementation: `corpus_architect/lifecycle.py` (full; read in chunks —
   validation, lock, pre_run_check, finalize_attempt, _status_reflects_seal /
   _ensure_status_after_seal, abandon_request, status_view, _probe_tombstone,
   _adopt_legacy, reconcile); `corpus_architect/loop.py` (run_attempt lifecycle
   branch, incremental `_note`/`_persist`, finalization tail call,
   `recovery_lessons_entry`); `corpus_architect/cli.py` (run flags + status/
   abandon/reconcile handlers); `corpus_architect/errors.py`; `license_policy.py`
   `match_and_apply` `note` callback; `pyproject.toml` + `__init__.py` (0.9.0).
7. Docs: `docs/DESIGN_CLI_WRAPPER_V1.md` (step 12 + D4), `docs/CONTRACT.md`
   (~:199), `docs/HARVEST_HANDOFF.md` (~:421) — attempt-local marker language and
   no stale "stays open across attempts" sentence.
8. Tests: `tests/test_lifecycle.py` (skim structure/assertions incl. the
   falsification probe); `tests/test_cli_wrapper.py` (additive stub fixtures).
9. Probe: `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa_evidence/probe_g2.py`
   (read selectively to judge independence/soundness).

---

## 3. Review dimensions & verdict rules

Follow `handoffs/DBF-G2-LIFECYCLE_auditor_handoff.md` §3 (boundary fidelity,
durable completion/single publication, recovery vs re-run, authorization/request
lifecycle, reconciliation supported-CLI only, docs, fences/version/tests,
residual risks — incl. lock portability/stale locks, relative config paths under
reconcile's cwd, legacy missing config/rail, the G1 blocked-policy path never
sealing, status tampering bounded, existing-test interactions) and §4
(APPROVE/REJECT; numbered REQUIRED-CHANGES; SUGGESTIONS with owner). Also
adjudicate the declared deviations (opt-in lifecycle flag, additive
`license_policy.py` callback, mutants-as-pytest-probe, adopt-legacy scoping) and
verify the three iteration-2 fixes in the working tree. End with the full report
body and the HANDOFF RETURN block from §4 (TASK, ROLE AUDITOR, ITERATION 1,
MODE A, BASE_COMMIT `dc1766a` + working tree, HEAD_AT_RETURN, TREE_AT_RETURN,
BATTERY, CRITERIA L1..L9 MET/UNMET, INVARIANTS [ca-owns-request-status,
tombstones-local-supported-only, single-publication-seal, replay-conflict-recovery,
authorization-enforced, reconcile-supported-cli-only], MUTATIONS a–g, FINDINGS,
REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED, VERDICT APPROVE|REJECT).
