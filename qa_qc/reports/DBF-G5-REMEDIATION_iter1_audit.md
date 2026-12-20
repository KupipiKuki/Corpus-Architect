All reads complete (13 read_file calls, within budget). I have verified the implementation, tests, docs, version literals, reports, and probe scripts. Composing the full audit report now.

---

# AUDITOR REPORT — DBF-G5-REMEDIATION, iteration 1, MODE A (read-only)

**Scope reviewed:** closure of Sol's two G5 findings at base `75c2dea`, auditor-gate `0100da4`, dirty tree (7 modified files, 0 untracked). Harvester repo untouched (read-only; cleanliness is QA-reported, not re-executed by me).

## Sol finding 1 — later attempts invalidate earlier frozen evidence: CLOSED

Read-verified in `corpus_architect/evidence.py`:

- `SNAPSHOT_DIRNAME = "evidence_snapshot"` (evidence.py:87); `REQUEST_LEVEL_ARTIFACTS` = status/lessons/reconciliation (evidence.py:122-126).
- `_capture_request_snapshots` (evidence.py:367-392): byte-exact copy, temp + `os.replace` (atomic), `if target.exists(): continue` (never overwritten). Called only from `freeze_evidence` under `first_freeze = not manifest_path.is_file()` (evidence.py:560-562) — capture strictly at first freeze.
- `_expected_artifact_paths` (evidence.py:340-365): expected set = required attempt trio + present optional attempt artifacts + **existing snapshot files only** + disposition envelope when the decision exists. Live root request-level records are never read. Used identically by `verify_evidence` (evidence.py:592-620), `freeze_evidence` replay/refresh (evidence.py:549-590), and `_backup_locked` (evidence.py:757-765).
- Manifest lists only `attempt-<n>/evidence_snapshot/<name>` paths; `_artifact_entries` hashes those. Identical replay returns before any write when `_recorded_set_is_current` (evidence.py:565-568) → zero-write. Refresh (set grew, e.g. disposition) refreezes without touching snapshots. Tampered/missing recorded snapshot → bounded "changed since the freeze"/"missing" via `_verify_recorded_artifacts` (evidence.py:528-537); unknown recorded paths → integrity fault (evidence.py:539-547).
- LF fence unchanged: `_load_manifest_json` refuses any CR byte and a missing final LF before parsing (evidence.py:262-272); `MANIFEST_KEYS`/`SCHEMA_VERSION = 1` unchanged (evidence.py:90-107, 84).

Tests read-verified in `tests/test_evidence.py`: `test_freeze_manifest_exact_shape_and_inventory` (~:389; asserts snapshot paths present, root paths absent, byte-exact copies), `test_first_freeze_snapshot_inventory_is_exact` (~:1230), `test_refresh_for_disposition_never_adds_or_rewrites_snapshots` (~:1245; includes a late-added `tombstone_reconciliation.json` NOT snapshotted, verify still passes), `test_attempt1_evidence_survives_authorized_attempt2` (~:1290; attempt 2 mutates live records → attempt 1 verify passes, freeze replay `replayed: true` with manifest+snapshot bytes/mtimes unchanged, backup bundle carries attempt-1-era snapshot bytes and no root mutable entries, restore+verify passes, attempt 2 gets its own snapshot), `test_tampered_or_missing_snapshot_refused` (~:1330; verify/freeze/backup all refuse, bounded). Execution: reported green by QAQC (probe_g5r 42/42 R1/R2 checks; pre_fix_check 5/5 reproduced the defect at base `75c2dea` — "evidence artifact changed since the freeze: lessons_learned.jsonl" — proving the fix is what closes it).

## Sol finding 2 — restored config still targets the original workspace: CLOSED

- `configgen.py`: `RESTORED_CONFIG_FILENAME = "restored_operational_config.yaml"` (configgen.py:52); `write_restored_operational_config` (configgen.py:176-244) requires the `harvester`/`local_llm` mappings and `api_key == ""` (non-redacted frozen config → bounded `CorpusArchitectError`, configgen.py:211-214), rewrites only `state_db`/`output_dir` to posix forms (configgen.py:215-217), preserves all other keys and `categories`, atomic temp+`os.replace`, LF.
- `restore_command` (evidence.py:1157-1258): all bundle files copied into staging and re-hashed against pins before any rename; the operational config is generated in staging at `attempt-<n>/restored_operational_config.yaml` pointing at `target.resolve()/attempt-<n>/harvester_state.db` and `.../harvested_datasets` (evidence.py:1205-1222) **before** `os.replace(staging, target)`; any `BaseException` removes staging and leaves the target absent/untouched (evidence.py:1229-1232). Frozen `categories.yaml` is just a byte-copied bundle file — untouched evidence. Operational config is in no bundle/backup-manifest/evidence-manifest inventory; `files_restored` counts bundle files only. JSON view and md add `operational_config`, `operational_state_db`, `operational_output_dir` (evidence.py:1232-1258).
- `preflight_restored_config` (evidence.py:1264-1312, exported in `__all__`): read-only, no lock; exact six-field return `{attempt, operational_config, state_db, output_dir, inside_target: True, api_key_redacted: True}`; bounded ≤400-char one-line `EvidenceError` for missing/unparseable config, missing mappings, non-empty api_key, non-string/non-absolute paths, paths not strictly inside `target.resolve()` (`resolved_target not in value.resolve().parents` — evidence.py:1296-1303; `resolve()` also defeats symlink escapes), missing DB file / output dir, and tampered frozen evidence (delegates to `verify_evidence(target, attempt)`).

Tests read-verified: `test_write_restored_operational_config_helper` (~:1465), `test_restore_generates_the_operational_config` (~:1530; exact absolute restored paths ≠ original attempt paths, redaction, preserved keys/categories, LF, frozen categories byte-identical, absent from all three inventories, restored verify passes, md fields), `test_restore_operational_config_failure_leaves_target_untouched` (~:1590), `test_preflight_restored_config_passes` (~:1605), `test_preflight_passes_with_the_original_workspace_removed` (~:1620, `shutil.rmtree(result.request_dir)`), `test_preflight_is_read_only_and_lock_free` (~:1630, SpyLock + full-tree byte compare), `test_preflight_refusal_matrix` (~:1650, nine bounded cases incl. outside-target, relative, live key, missing DB/output, tampered evidence). `test_restore_round_trip_byte_identical` (~:1020) asserts the restored target = bundle files + exactly the one extra operational config, and restored evidence verifies.

## Docs / version / tests / fences

- `docs/OPERATING_EVIDENCE_ROLLBACK.md`: §5 snapshot rule (first-freeze capture, later attempts never invalidate earlier evidence, refresh never rewrites, tamper bounded — lines 76-86), §6 backup/restore incl. snapshots in the bundle and the generated operational config (lines 118-160), §7 rollback: frozen `categories.yaml` is EVIDENCE ONLY, use only `restored_operational_config.yaml`, run `preflight_restored_config` and/or Harvester `--export-check` against the restored target only (lines 163-185). Header cites CA v0.12.0. Accurate against the code I read.
- Version 0.12.0 read-verified: `pyproject.toml:6`, `corpus_architect/__init__.py:14`, pins in `tests/test_evidence.py` (`test_operating_doc_and_version_pins`, ~:1195) and the two-line pin in `tests/test_disposition.py` (`test_version_pin`, ~:939-943: `assert __version__ == "0.12.0"` / `assert declared == "0.12.0" == __version__`). Probe confirms the disposition diff is exactly those two lines.
- Mutants (a)-(h) read-verified in `tests/test_evidence.py` `_MUTANT_PATCHES` (~:1705-1770): unique-anchor copy-based patches, (g) disables snapshot capture → killed by `test_attempt1_evidence_survives_authorized_attempt2`, (h) skips the path rewrite → killed by `test_restore_generates_the_operational_config`; pristine control `test_falsification_control_copy_stays_green` (~:1788). Kill executions reported by QAQC (probe replicates all eight + control, no SyntaxError).
- No-sqlite3 AST fence read-verified: `test_evidence_module_never_imports_sqlite3` (~:1140) and the evidence.py source I read contains no `sqlite3` reference.
- Adjudicated deviation confirmed: `tests/test_evidence.py` module docstring (line 24) still says "six copy-based falsification mutants (a)-(f)" — docstring-only, no functional effect; QAQC adjudicated. Non-blocking.
- Schemas/fixtures/README/LICENSE byte-identity, CR=0 byte counts, Harvester cleanliness, 7-modified/0-untracked scope: QA-reported (probe checks `git diff 75c2dea` scope + CR counts); I could not execute git (read-only, no shell) — see UNVERIFIED.

## Residual risks (dimension 5) — assessed acceptable, all documented

1. Snapshot capture only at first freeze; a request-level record appearing later is not retroactively frozen — documented (design R1; doc §5) and pinned by `test_refresh_for_disposition_never_adds_or_rewrites_snapshots`.
2. v0.11 manifests with live root paths are not migrated — documented in design; no committed manifests exist; acceptable.
3. Operational use of a restored workspace (e.g. Harvester export-check) mutates the restored working copy; the frozen bundle remains the immutable source — doc §7 states the frozen config is evidence only.
4. Containment: preflight uses `Path.resolve()` on both sides (stronger than lexical; symlink escapes refused) — noted, no change needed.
5. Preflight does not re-hash DB/output against `backup_manifest.json` because restore does not copy the backup manifest into the target (by design; `files_restored` excludes it). DB/output bytes are instead pinned at restore time (staged copies re-hashed before the atomic rename, evidence.py:1195-1203) and the frozen evidence re-verifies inside the target via preflight. Acceptable.

## Verdict reasoning

Both Sol G5 findings are genuinely closed with concrete behavior and tests: finding 1 by first-freeze attempt-scoped snapshots with a snapshot-derived expected set (mutant (g) proves the tests kill its absence; pre-fix worktree reproduced the defect at `75c2dea`), finding 2 by the staging-generated restored operational config targeting only absolute restored paths plus a read-only, containment-strict preflight that passes with the original workspace removed (mutant (h) proves the path-rewrite is pinned; pre-fix reproduced the original-workspace pointer). No material defect found in the code I read. Docs, version literals, pins, mutants, and fences are clean; the only deviation is an adjudicated docstring.

=== HANDOFF RETURN ===
TASK: DBF-G5-REMEDIATION
ROLE: AUDITOR
ITERATION: 1
MODE: A (read-only)
BASE_COMMIT: 75c2dea
HEAD_AT_RETURN: 0100da4 (unchanged — read-only, no commits)
TREE_AT_RETURN: 7 modified, 0 untracked
BATTERY: reported by QAQC iter1 (pytest 625 passed in two standalone runs + probe run; pyflakes 0; --version 0.12.0; schemas compile; probe_g5r 42/42; pre_fix_check 5/5; mutants a-h KILLED + control PASS; CR=0; Harvester clean); code/tests/docs read-verified by auditor, executions not re-run (read-only)
CRITERIA: R1 MET; R2 MET; R3 MET; R4 MET; R5 MET; R6 MET; R7 MET
INVARIANTS: attempt-evidence-immutable: MET (first-freeze-only snapshot capture, never overwritten, verify/freeze/backup read snapshots only — evidence.py:340-365,367-392,549-620,757-765; tests ~1230-1360); restored-config-targets-restored-only: MET (staging-generated attempt-<n>/restored_operational_config.yaml with absolute target.resolve() paths, configgen.py:176-244 + evidence.py:1205-1222; preflight strict containment evidence.py:1296-1303, passes with original removed); frozen-evidence-preserved: MET (bundle files byte-identical incl. frozen categories.yaml, op config in no manifest — evidence.py:1157-1258; tests ~1020,1530); preflight-read-only: MET (no writes/no lock — evidence.py:1264-1312; test ~1630); no-sqlite-access: MET (AST fence + no sqlite3 string in evidence.py)
MUTATIONS: (a) loop redaction skipped — KILLED by test_redaction_normal_run_leaves_durable_config_redacted; (b) freeze redaction skipped — KILLED by test_freeze_redacts_crash_left_live_key; (c) verify skips hash recompute — KILLED by test_verify_rejects_a_tampered_artifact; (d) freeze skips seal integrity — KILLED by test_freeze_unsealed_attempt_refused; (e) restore skips hash verification — KILLED by test_restore_refuses_a_tampered_bundle_file; (f) backup ignores Harvester lock — KILLED by test_backup_refuses_when_the_harvester_run_lock_is_present; (g) snapshot capture disabled — KILLED by test_attempt1_evidence_survives_authorized_attempt2; (h) restored config paths not rewritten — KILLED by test_restore_generates_the_operational_config; control — PASS (anchors read-verified unique in tests/test_evidence.py:~1705-1788; kill executions QA-reported)
FINDINGS: none material. Observation: tests/test_evidence.py:24 module docstring still says mutants (a)-(f) — docstring-only, QAQC-adjudicated, non-blocking
REQUIRED-CHANGES: NONE
SUGGESTIONS: 1) update the tests/test_evidence.py module docstring to mention mutants (g)-(h) in a future touch (docstring-only); 2) optionally note in docs/OPERATING_EVIDENCE_ROLLBACK.md that the backup manifest is intentionally not restored, so DB/output integrity rests on the restore-time staged hash check plus in-target evidence verify (preflight does not re-hash DB/output)
UNVERIFIED: execution-level battery (pytest 625 runs, pyflakes, --version, schema compile/byte-identity, probe 42/42, pre_fix 5/5, mutant kills, CR byte counts, git status 7 modified/0 untracked, Harvester clean) — QA-reported only; auditor is read-only with no shell
VERDICT: APPROVE
=== END RETURN ===
