# QAQC Handoff — `DBF-G2-LIFECYCLE` (QAQC iteration 1; dispatched after coder iteration 2 fixes)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect`; Harvester `C:\Git\Dataset Harvester` READ-ONLY
> **Binding contract:** `handoffs/DBF-G2-LIFECYCLE_qaqc_handoff.md` (§1 role,
> §2 inputs, §3 items 1–9, §4 verdict rules, §5 return contract) applies in
> full. This dispatch note records the accurate state, the executable probe and
> explicit hand-checks.
> **Precondition:** owner signed the G2 design (2026-12-17); coder iteration 1
> implemented G2 (v0.9.0, 445 tests); the architect's pre-QAQC probe found three
> contract gaps; coder iteration 2 fixed them (F1 strict int typing, F2 replay
> no-write, F3 abandon lock) with 10 regression tests; the architect probe now
> reports **120 passed, 0 failed**; battery **455 passed**.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify L1–L9 independently;
skepticism, not repair. **Write only under `C:\Git\Corpus Architect\qa_qc\reports\`**
using absolute paths (your session cwd is the Harvester repo — NEVER create or
write any file inside `C:\Git\Dataset Harvester`; verify it is clean before
returning). No commits; no task-file edits; mutations on COPIES; tests offline.

---

## 2. State at dispatch (reproduce yourself)

- Baseline before G2: `b2f0016` (G1 DONE; CA v0.8.0, 378 tests).
- Iteration-1 checkpoint commit `dc1766a`: full G2 implementation
  (`corpus_architect/lifecycle.py` NEW; `loop.py`, `cli.py`, `errors.py`,
  `license_policy.py` additive `note` callback, `__init__.py` +
  `pyproject.toml` 0.9.0; `tests/test_cli_wrapper.py` additive stub fixtures;
  `tests/test_lifecycle.py` NEW 67 tests; the three docs; coder iter1 report;
  architect probe `probe_g2.py`; iter2 handoff).
- Working tree at dispatch: coder iteration-2 **uncommitted** changes to
  `corpus_architect/lifecycle.py` and `tests/test_lifecycle.py` (F1/F2/F3 +
  10 regression tests), untracked `qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md`;
  HEAD is the handoff commit adding this note + the updated probe. Harvester
  clean.
- Architect-observed battery: `python -m pytest tests -q` -> **455 passed**
  (445 baseline + 10 iter2); `python -m pyflakes corpus_architect tests` -> exit 0;
  `python -m corpus_architect --version` -> `corpus-architect 0.9.0`; both
  schemas compile; `schemas/`, `tests/fixtures/`, `README.md`, `LICENSE`
  byte-identical vs `b2f0016`; only the three named docs changed vs `b2f0016`;
  CR=0 on changed/new files; Harvester clean.
- Coder reports: `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md`,
  `qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md`.
- Bug-fix context (verify from the diff/tests, do not trust blindly):
  - F1: `_is_exact_int` helper rejects `bool`/`float` for `schema_version`,
    `closed_by_attempt`, `attempts[*].attempt`, `authorizations[*].attempt`,
    `history[*].attempt` (status) and `schema_version`, `attempt` (seal).
  - F2: `_status_reflects_seal` + `_ensure_status_after_seal` make a sealed
    identical replay a NO-OP (no write/no `updated_at` bump) when the store
    already reflects the seal; missing/stale stores still self-heal.
  - F3: `abandon_request` validates dir/actor/reason first, then performs the
    load/validate/status-check/write inside `with request_lock(request_dir):`.

---

## 3. Executable instrument (architect-written; run it, don't trust it blindly)

`C:\Git\Corpus Architect\qa_qc\reports\DBF-G2-LIFECYCLE_iter1_qa_evidence\probe_g2.py`
— run from the CA repo root:
`python qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa_evidence/probe_g2.py`
(~3–4 min; expected **SUMMARY: 120 passed, 0 failed**). Self-contained fake
Harvester stub; covers: battery/fences/docs/test integrity/sqlite fence;
L1 strict validation matrix (incl. bool/float), L2 payload fingerprint,
L3 seal exclusive + validation; T1 first terminal flow (record/seal/status/
rail/lessons/CLI status read-only); T2 replay (byte-identical record/seal/rail/
lessons AND status across a 1.2 s gap; no new invocations; self-heal missing
status; stale-status repair); T3/T3u sealed + unsealed conflicting payload;
T4 corrupt/missing sealed record; T5 recovery (no re-harvest; lessons once;
clear-request via supported path once; idempotent when lessons/clear already
present); T6 status md/json/read-only/derived view/bad dir/request_id mismatch/
abandon; T7 authorization (attempt 2 without/partial/with flags, non-terminal
open, closed reopen history, first attempt none); T9 lock timeout ("request
busy"), OS release after crashed holder, concurrent CLI serialization (one
harvest, one replay, one lessons), abandon lock spy; T10 reconcile legacy
probes open/absent/unknown via `--list-requests`, receipt-only without adopt,
`--adopt-legacy` (seals 1/3/4, closes by attempt 4 terminal:exhausted,
attempt-5 invalid unsealed, no duplicate lessons/clear), close-local-markers
actor/reason + closed-only + supported `--clear-request` argv + post_state,
non-zero clear receipt + bounded error, list-failure unknown, open-request
refusal; seven independent copy-based mutants (a–g) + pristine control.
It is ARCHITECT-written: run it, inspect its stub/assertions, and do the
independent hand-checks below.

---

## 4. Mandatory independent hand-checks (quote real output in the report)

1. Run the probe; quote its `SUMMARY` and key section PASS lines (validation,
   replay no-write, authorization/reopen, lock, reconcile, mutants a–g +
   control).
2. Reproduce the battery/fences yourself: `python -m pytest tests -q` (455
   passed); `python -m pyflakes corpus_architect tests` (0); `python -m corpus_architect
   --version` (0.9.0); both schemas compile; `git diff b2f0016 -- schemas
   tests/fixtures README.md LICENSE` empty; `git diff b2f0016 --name-only --
   docs` == the three named docs; stale "stays open across attempts" sentence
   absent; CR=0 on changed/new files; `git status --porcelain -uall`;
   `git -C C:\Git\Dataset Harvester status --porcelain` empty.
3. Test integrity yourself: AST-compare existing `tests/test_cli_wrapper.py`
   test functions vs `b2f0016` (no removed/changed); no other existing test
   file changed; `tests/test_lifecycle.py` new; G1 tests (55) unchanged and
   green (e.g. `pytest tests/test_license_policy.py -q`).
4. Read `corpus_architect/lifecycle.py` (status/seal validation, lock,
   `pre_run_check`, `finalize_attempt`, `_ensure_status_after_seal`,
   `abandon_request`, `status_view`, `_probe_tombstone`, `_adopt_legacy`,
   `reconcile`), `loop.py` lifecycle branch/incremental rail/finalization,
   `cli.py` `run` + `status`/`abandon`/`reconcile`, and the docs diff for
   boundary fidelity and truthfulness. Confirm the G2 contract points
   (L1–L8) hold and no probe-specific special-casing exists.
5. Independently execute (your own small scripts under
   `C:\Git\Corpus Architect\qa_qc\reports\` or targeted calls; quote output) at
   least these adversarial cases from the binding handoff §3 item 9:
   - duplicate invocation after a crash between record and lessons (recovery
     must not duplicate lessons or re-harvest);
   - crash between lessons and seal (recovery skips the duplicate entry);
   - seal written but status not updated (next replay self-heals; status bytes
     unchanged when already current);
   - an attempt dir with a corrupt seal -> bounded integrity error, never re-run;
   - a status file with a different request_id -> bounded refusal, no invocation;
   - a legacy request where the latest attempt is non-terminal (adopt-legacy
     keeps the request open; terminal attempts close it);
   - reconcile with a missing attempt config -> local_tombstone unknown;
   - close-local-markers on an open request -> bounded error, no clear call;
   - payload fingerprint: key order (equal) vs one nested value change (differs).
6. Optional live-copy check (only if feasible; keep it safe): copy
   `attempts\REQ-2026-12-15-002` (attempts 1 refine, 3 refine, 4 exhausted; no
   status/seal) to a temp folder, then from cwd `C:\Git\Corpus Architect` run
   `python -m corpus_architect reconcile --request-dir <TEMP COPY> --harvester "C:\Git\Dataset Harvester\gemma_dataset_harvester.py" --adopt-legacy`
   and confirm status closed by attempt 4 (terminal:exhausted), attempts 1/3/4
   sealed, tombstones 1/3 open and 4 absent, lessons not duplicated.
   **WARNING: do NOT run `--close-local-markers` on this live copy** — the
   copied `categories.yaml` files carry relative `state_db` paths
   (`attempts/REQ-2026-12-15-002/attempt-N/harvester_state.db`) that resolve to
   the ORIGINAL live scratch DBs from cwd `C:\Git\Corpus Architect`, so a real
   `--clear-request` would mutate them. Close-local-markers coverage must be
   against the fake stub (or a copy whose config paths are rewritten to point
   into the copy). If the real Harvester CLI cannot run here, say so and rely on
   the stub probe (report it honestly as NOT RUN with the reason).

---

## 5. Verdict rules & return contract

PASS only if L1–L9 are independently evidenced (binding handoff §3 items 1–9),
the full battery reproduces (455 passed), the probe passes 120/0, the seven
copy-based mutants are validly killed with a pristine control, replay/conflict/
recovery/authorization/lock/reconcile behave exactly, docs are truthful, and no
material defect survives. FAIL for any defect listed in the binding handoff §4
(sealed attempt rewritten/re-published, conflicting payload accepted, duplicate
lessons, unauthorized closed-request attempt, direct SQLite access,
close-local-markers on an open request or without actor/reason, missing/wrong
seal/status, fenced change, wrong version, weakened test) with a reproduction
and an acceptance-testable required change.

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G2-LIFECYCLE_iter1_qa.md`; end
the file and your chat reply with the exact `=== HANDOFF RETURN ===` block from
`handoffs/DBF-G2-LIFECYCLE_qaqc_handoff.md` §5 (TASK / ROLE QAQC / ITERATION 1 /
MODE A / BASE_COMMIT `dc1766a` + working tree / HEAD_AT_RETURN /
TREE_AT_RETURN / REPORT_PATH / BATTERY (pytest count, pyflakes, version,
schemas compile, schema-fenced, harvester-untouched, scope, eol) / PROBE (checks
+ result; mutants a–g + control) / HAND_CHECKS (one line per binding §3 item
1–9 and per §4 item 1–6 above) / CRITERIA L1..L9 MET/UNMET with evidence /
MUTANTS a–g + control / FINDINGS (file:line) / VERDICT PASS|FAIL). If PASS,
state CR=0. FAIL requires numbered FAILURES entries with evidence and
acceptance-testable required changes.
