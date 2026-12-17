All artifacts read. I have everything needed for the verdict. Here is the audit report.

---

# AUDITOR REPORT ΓÇö DBF-G1-POLICY (auditor gate, iteration 1)

**Role/mode:** AUDITOR (Mistral Large 4), MODE A READ-ONLY. I executed no commands; every check below is read-verified against the working tree at HEAD `0f399bf` (uncommitted iter-2 fix on `license_policy.py` + `tests/test_license_policy.py` on top of checkpoints). Execution results are quoted from the QAQC reports and are marked as such.

## 1. Boundary fidelity ΓÇö MET (read-verified)

- **Explicit-only snapshot.** `cli.py:76-82` defines `--license-policy` with `default=None` and no env fallback; `cli.py:121-127` loads/validates it via `load_policy_snapshot` **before** `run_attempt`, so an invalid/missing snapshot exits before any workspace or Harvester invocation (pinned by `test_cli_run_validates_snapshot_before_any_invocation` and the iter-2 CLI malformed-decision test: exit 1, one `error:` line, `harness.phases() == []`, no `attempts/` dir).
- **Supported path only.** All Harvester contact is `subprocess.run([sys.executable, harvester, ...])` in `runner.py:76-93`; `runner.decide_license` (`runner.py:143-175`) builds exactly `[--config, cfg, --category, cat, --decide-license, ds, --decision, d, --decision-sha, rev, --decided-by, reviewer, --decision-note, note]`, and the one-action guard `_assert_one_action` (`runner.py:66-73`, `ACTION_LEVERS` including `--decide-license`) rejects multi-lever argv. No changed module contains `sqlite3` or a Harvester import; `test_wrapper_never_imports_the_harvester` pins this (the Harvester is imported in **tests only**, as a read-only reference).
- **Own generated state_db only.** `_apply_license_policy` (`loop.py:192-254`) uses the `config_path` from `generate_configs` for this attempt; the receipt pins `state_db` from that generated config (`license_policy.config_state_db`, `license_policy.py:365-379`) ΓÇö test asserts it equals `<attempt_dir>/harvester_state.db`.
- **Scope.** `scope` must equal `private-internal` (`license_policy.py:164-170`); the scope rides the decision note (`SCOPE_NOTE = "scope=private-internal"`, `license_policy.py:45`), the receipt `scope` field, and the lessons block. No public-promotion path exists.

## 2. Exact matching / no over-apply ΓÇö MET

- Match is exact `(dataset_id, category, revision)` tuple equality (`match_and_apply`, `license_policy.py:295-354`), case-sensitive, no wildcard/prefix/family logic; `revision` must match `^[0-9a-f]{40}$` (`REVISION_RE`, `license_policy.py:43-44`), rejecting `UNKNOWN`, `*`, 39-hex prefixes, and uppercase.
- Unmatched entries ΓåÆ `unmatched`, **no CLI call**, not a failure. Unlisted contributors ΓåÆ untouched, never auto-allowed (tests `test_unmatched_entry_is_never_applied...`, `test_unknown_revision_entry_is_unmatched_exact_key_only`, `test_unlisted_contributor_is_never_auto_allowed`; vectors D/E).
- Decision-derived discovery verdicts: same decision ΓåÆ `already_applied` (no CLI call); different ΓåÆ `conflict`, detected from the discovery verdict, never overwritten (`_existing_decision`, `license_policy.py:330-338`). `block` ΓåÆ `BLOCKED/DECISION_BLOCK` ΓåÆ mechanical fail ΓåÆ `accepted` false with no special case (`test_block_decision_yields_blocked_contributor_without_blocking_finalization`).

## 3. Sequence ΓÇö MET

- With snapshot, after harvest exit 0 (`loop.py:301-313`): discovery `export_check` ΓåÆ preserved at `export_gate_report.discovery.json` (`loop.py:207-212`) ΓåÆ `match_and_apply` (one rail entry per call) ΓåÆ final `export_check` ΓåÆ `verify_final` ΓåÆ receipt ΓåÆ evaluation runs on the **final** report (`export_report` returned by `_apply_license_policy` feeds `mechanical_pass`/`dataset_approvals`). Rail order pinned: `[open-request, harvest, export-check, decide-license, export-check, clear-request]`.
- Absent snapshot: single `export_check`, no discovery copy, no receipt, no frozen snapshot, no lessons block (`loop.py:303-307`; `test_no_policy_path_is_unchanged_single_export_check`; probe no-policy case).
- Invalid snapshot: fails in `cli.main` before `run_attempt` ΓÇö no workspace, no invocation.

## 4. Evidence ΓÇö MET

- Receipt key set exactly per P5 (test asserts `set(receipt) == RECEIPT_KEYS`): `snapshot_path`/`snapshot_sha256`, `frozen_snapshot_path` with byte-identical frozen copy, `generated_config_path`, `state_db`, `discovery_report_path`+sha256, `final_report_path`+sha256 (null only if stopped pre-final), `ca_version`, `generated_at`, `status`, per-entry `outcome`/`cli_exit_code`/`final_verdict`/`final_reason`, discovery `contributors` inventory, `counts`. Written atomically, UTF-8/LF, `allow_nan=False` (`write_receipt`, `license_policy.py:455-467`).
- Lessons `license_policy` block additive, success path only, receipt posix-relative to the request dir (`lessons_block`, `license_policy.py:470-486`; asserted as `"attempt-1/license_policy_receipt.json"`).
- Rail: one `decide-license` entry per applied call with exact argv, `exit_code`, `started`, `elapsed_s`; note is the deterministic bounded string `scope=...; policy=...; evidence=...; rationale=...` Γëñ 1000 chars (`decision_note`, `license_policy.py:282-292`; field limits cap it at ~974, so the >1000 raise is purely defensive). argv-list, no shell ΓåÆ no escaping surface.

## 5. Block-finalization ΓÇö MET

- On `conflict`/`apply_failed`/`verify_failed` (`BLOCK_OUTCOMES`, `license_policy.py:96-97`): frozen snapshot + discovery copy + rail entries + receipt (partial outcomes, status `blocked`) are all persisted, then `_write_rail` is called and a bounded single-line `LicensePolicyError` is raised (`loop.py:236-252`) **before** `run_attempt` builds/validates/persists `attempt_record.json`, appends lessons, or issues `clear_request`. CLI handler (`cli.py:143-146`) prints one bounded `error:` line, exit 1. Tests + adversarial vectors A/B1/B2 assert: no record, no lessons, no clear-request, rail has the decide + final-check entries with exit codes `[0,1]` etc. Recovery by retry: a corrected decision shows decision-derived on the fresh discovery report ΓåÆ `already_applied` ΓåÆ proceeds (design ┬º3.2 step 5; `test_discovery_decision_derived_same_decision_is_already_applied`).

## 6. Fences / version / tests ΓÇö MET (read-verified; git-level checks corroborated, see UNVERIFIED)

- Version `0.8.0` in both literals (`pyproject.toml:6`, `corpus_architect/__init__.py:14`) plus `test_version_drift_pin` (pyproject Γåö `__version__` Γåö live `--version`).
- `tests/test_license_policy.py`: 769 lines read in full ΓÇö validation matrix (unknown/missing keys at both levels, all field limits, revision shape incl. uppercase/prefix/wildcard, duplicate keys, non-string `decision` list/dict/int/bool/null, mixed-type unknown keys), flow tests (end-to-end, receipt pins, already_applied, conflict, unmatched, unknown revision, unlisted, block, apply_failed, verify_failed, harvest-fail skip, no-policy unchanged, CLI pre-validation, CLI threading, reference-gated real-Harvester contract test with honest `skipif` reason). Iter-2 additions are purely additive (+9 cases); no existing test weakened/removed/skipped. `tests/test_cli_wrapper.py` G1 support is the fake-harvester `--decide-license` lever + decision overlay (read at lines 120-180); QAQC reports record no diff vs `7ac8d6f` for this file in iter2/iter3.
- Iter-1 P1 defect verified fixed in source: `license_policy.py:203` area now reads `if not isinstance(entry["decision"], str) or entry["decision"] not in DECISIONS:` (type first), and both unknown-key sorts use `key=str` (F2). Six copy-based mutants aΓÇôf are anchored in `probe_g1.py:575-612` with a pristine control and a SyntaxError guard, each mapped to its intended killing test ΓÇö valid kills, not compile kills.

## 7. Residual risks / edge cases ΓÇö reviewed

Note length bounded (Γëñ1000, defensive raise); multiple entries processed in snapshot order with in-order rail (vector A: exits `[0,1]`); category-scoped matching (contributors filtered by request category, key includes category ΓÇö an entry for another category is `unmatched`); partial apply **continues** to the final export-check (so the receipt carries final-report hashes) then blocks; Harvester CLI lock (exit 2) surfaces as `apply_failed` ΓåÆ block (fail-closed); re-apply after correction ΓåÆ `already_applied`; latest-decision-per-key in the Harvester table is handled by relying on the discovery verdict for conflict detection (documented in design ┬º1/┬º3.2). One accepted behavior noted: a missing/unreadable discovery report yields an empty contributor inventory (fail-closed `contributors_of`), so entries read `unmatched` and the run fails closed at evaluation on the final report ΓÇö no over-apply path.

## FINDINGS

None material. The iter-1 P1 defect (raw `TypeError` at `license_policy.py:203`) is fixed by the iter-2 working-tree change and regression-pinned (5 decision-type params + 2 mixed-key tests + 2 CLI-level params).

Minor observations (non-blocking): the iter-3 QA report file itself appears to carry a small CRLF tail (outside the CR=0 scope, which covers the changed source/test files); and the "missing discovery report ΓåÆ all unmatched" behavior is fail-closed only via the final-report evaluation ΓÇö worth one line of doc.

---

=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY ΓÇö license policy snapshot + pre-export --decide-license application
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, READ-ONLY; read_file only, no commands executed)
BASE_COMMIT: 72442d3 + working tree (uncommitted iter-2 fix to corpus_architect/license_policy.py and tests/test_license_policy.py)
HEAD_AT_RETURN: 0f399bf
TREE_AT_RETURN: working tree = HEAD 0f399bf + uncommitted modifications to corpus_architect/license_policy.py, tests/test_license_policy.py (coder iter-2 fix: F1 isinstance-str decision guard, F2 key=str unknown-key sorts, +9 regression tests); license_policy.py/tests/test_license_policy.py new since 7ac8d6f checkpoint; no other drift observed in files read
BATTERY (QAQC-reported, not re-executed by this read-only adapter; sources read-verified):
  pytest: PASS 378 passed (369 baseline + 9 iter-2) ΓÇö reported by iter2/iter3 QAQC
  pyflakes: PASS exit 0 ΓÇö reported
  version: PASS corpus-architect 0.8.0 ΓÇö literals read at pyproject.toml:6 and corpus_architect/__init__.py:14; drift pin test read at tests/test_cli_wrapper.py (test_version_drift_pin)
  schemas-compile: PASS both ΓÇö reported
  schema-fenced: PASS byte-identical schemas/docs/fixtures/README/LICENSE vs 7ac8d6f ΓÇö reported by iter2/iter3 QAQC
  harvester-untouched: PASS porcelain empty ΓÇö reported by iter2/iter3 QAQC
  scope: expected coder files only ΓÇö reported; consistent with files read
  eol: PASS CR=0 on the two changed source/test files ΓÇö reported
  probes: probe_g1.py 66/0, probe_g1_adversarial.py 16/0 (vectors A-E) ΓÇö reported; probe sources read in full and sound (self-contained stubs driving production loop.run_attempt/load_policy_snapshot; mutants anchored with pristine control + SyntaxError guard)
  reference-gated real-Harvester contract test: 1 passed, 54 deselected (ran, not skipped) ΓÇö reported; skipif honest in source
CRITERIA:
  P1 MET ΓÇö strict loader/validator; F1/F2 fixed in working tree (license_policy.py:203 isinstance guard; key=str sorts); bounded single-line LicensePolicyError for all malformed types incl. unhashable list/dict decisions and mixed-type keys; regression tests present
  P2 MET ΓÇö --license-policy explicit-only, validated before run_attempt (cli.py:121-127); with-snapshot split flow and no-policy single-check (loop.py:301-313); tests pin rail order and absence
  P3 MET ΓÇö exact (dataset_id, category, revision) matching; unmatched/unlisted never invoke CLI; conflict detected not overwritten; runner.decide_license exact one-action argv with bounded note (runner.py:143-175)
  P4 MET ΓÇö verify_final checks applied/already_applied keys against ALLOWED/DECISION_ALLOW or BLOCKED/DECISION_BLOCK incl. missing contributor; block decision keeps accepted false via existing gate
  P5 MET ΓÇö receipt key set/pins verified in tests; frozen snapshot byte-identical; additive lessons block (request-dir-relative receipt); block path: receipt+snapshot+rail written, bounded LicensePolicyError before any record/lessons/clear, exit 1 one line
  P6 MET ΓÇö fail-closed: invalid snapshot before any invocation/workspace; exact-only matching (no wildcard/case-fold); no-policy byte-identical behavior
  P7 MET ΓÇö Harvester repo untouched (reported); subprocess-only, no import (read-verified across all changed modules + test_wrapper_never_imports_the_harvester); reference-gated contract test honest and ran
  P8 MET ΓÇö 378 tests additive-only, no weakened test observed; six mutants a-f killed by intended tests with pristine control; version 0.8.0 both literals + drift pin; fences reported byte-identical; CR=0 reported
INVARIANTS:
  exact-revision-only: HOLDS (REVISION_RE ^[0-9a-f]{40}$; exact tuple match; vectors D/E)
  supported-cli-only: HOLDS (subprocess --decide-license only; no sqlite3/import in changed modules)
  pre-export-order: HOLDS (discovery export-check preserved -> decide-license -> final export-check -> evaluation on final report)
  block-no-record: HOLDS (conflict/apply_failed/verify_failed -> receipt+snapshot+rail, then bounded raise before record/lessons/clear; vectors A/B1/B2)
  absence-unchanged: HOLDS (no snapshot -> single export-check, no discovery copy/receipt/frozen/lessons block)
MUTATIONS:
  (a) exact-key fallback by dataset ΓÇö KILLED (test_unknown_revision_entry_is_unmatched_exact_key_only)
  (b) no block outcomes ΓÇö KILLED (test_conflicting_decision_blocks_finalization)
  (c) verify_final disabled ΓÇö KILLED (test_final_verification_mismatch_blocks_finalization)
  (d) auto-allow unlisted ΓÇö KILLED (test_unlisted_contributor_is_never_auto_allowed)
  (e) double export-check on no-policy path ΓÇö KILLED (test_no_policy_path_is_unchanged_single_export_check)
  (f) revision shape check disabled ΓÇö KILLED (test_snapshot_validation_rejects_violations)
  control: PASS (exit codes [0,0,0,0,0,0]) ΓÇö per probe source read
FINDINGS:
  1. None blocking. Iter-1 P1 defect (raw TypeError on unhashable decision at license_policy.py:203) is fixed in the working tree and regression-pinned; iter-2 QAQC evidence gap closed by iter-3 adversarial probe (16/0, vectors A-E) whose source I read and found sound and independent of the coder harness.
REQUIRED-CHANGES: NONE
SUGGESTIONS:
  S1 (owner: coder GLM 5.3, optional): document that a missing/unreadable discovery report degrades to all-unmatched and fails closed only at final-report evaluation; one line in design ┬º3.2 would pin it.
  S2 (owner: QAQC GPT-6 Luna, hygiene): the iter-3 QA report file appears to carry a CRLF tail; keep CR=0 across qa_qc report files too.
UNVERIFIED (read-only adapter; could not execute):
  - Independent execution of pytest/pyflakes/--version/schema-compile/git status/Harvester porcelain/fence byte-identity/CR byte counts ΓÇö corroborated by iter1-3 QAQC reports and probe sources, not re-run by me.
  - Live `python -m corpus_architect --version` output ΓÇö literals and drift-pin test read-verified only.
  - Git-level tree state (TREE_AT_RETURN composition beyond the files read) ΓÇö inferred from handoffs/reports.
VERDICT: APPROVE
=== END HANDOFF RETURN ===