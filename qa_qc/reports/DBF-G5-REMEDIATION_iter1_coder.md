# DBF-G5-REMEDIATION — coder report (iteration 1, 2026-12-20)

**Repo:** `C:\Git\Corpus Architect` — base `75c2dea` (design+handoffs commit; CA v0.11.0,
612 tests). Harvester `C:\Git\Dataset Harvester` untouched and clean throughout.
No commits made; the tree is left dirty as instructed.

## What was implemented

**R1 — attempt-scoped snapshots (`corpus_architect/evidence.py`).**
`SNAPSHOT_DIRNAME = "evidence_snapshot"`. At the FIRST freeze of an attempt
(when no `evidence_manifest.json` exists yet) the mutable request-level records
(`REQUEST_LEVEL_ARTIFACTS`: `request_status.json`, `lessons_learned.jsonl`,
`tombstone_reconciliation.json`) are byte-copied into
`attempt-<n>/evidence_snapshot/<name>` (temp + `os.replace`, never overwriting an
existing snapshot). The manifest artifacts list uses the snapshot paths only —
no root live request-level paths. `_expected_artifact_paths` (shared by verify,
freeze replay and backup) now derives the request-level portion from the
EXISTING snapshot files instead of the live root records; the disposition
envelope still rides when the decision exists. Snapshot capture happens only at
first freeze; a refresh never adds/rewrites snapshots; identical replay remains
zero-write; a tampered/missing recorded snapshot is a bounded integrity error.

**R2 — attempt 1 survives attempt 2.** Proven by
`test_attempt1_evidence_survives_authorized_attempt2`: freeze attempt 1, run an
authorized attempt 2 (mutating `request_status.json` and appending
`lessons_learned.jsonl`), then attempt 1 verify passes, freeze replay is
zero-write (manifest + snapshot bytes/mtimes unchanged), backup carries the
attempt-1-era snapshot bytes (never the mutated live records), restore +
verify pass, and attempt 2 gets its own snapshot.

**R3 — restored operational config (`corpus_architect/configgen.py` +
`evidence.restore_command`).** `RESTORED_CONFIG_FILENAME =
"restored_operational_config.yaml"` and public
`write_restored_operational_config(frozen_config_path, state_db, output_dir,
dest_path) -> Path`: parses the frozen YAML, requires the
`harvester`/`local_llm` mappings and a redacted `local_llm.api_key == ""`
(non-redacted frozen config is a bounded `CorpusArchitectError`), rewrites only
`harvester.state_db`/`output_dir` to the provided posix paths, preserves every
other key and `categories`, writes UTF-8/LF atomically. `restore_command`
generates it in the staging dir pointing at
`target.resolve()/attempt-<n>/harvester_state.db` and `.../harvested_datasets`
BEFORE the atomic rename; any failure leaves the target untouched and the
staging temp cleaned. All bundle files remain byte-identical; the operational
config is in no bundle/manifest inventory. The restore JSON/md views add
`operational_config`, `operational_state_db`, `operational_output_dir`;
`files_restored` still counts bundle files excluding the backup manifest.
Restored `evidence --verify` passes (the extra file is ignored). No `cli.py`
change was needed (the view flows from `restore_command`).

**R4 — read-only preflight (`evidence.preflight_restored_config`, exported in
`__all__`).** Read-only, no lock, no writes: validates the restored operational
config (parse, `api_key == ""`, absolute `state_db`/`output_dir` strictly inside
`target.resolve()`, state DB file + output dir exist) and verifies the frozen
evidence in the target; returns exactly `{attempt, operational_config,
state_db, output_dir, inside_target: True, api_key_redacted: True}`; every
failure is one bounded `EvidenceError` line. Passing with the original request
dir removed is pinned by test.

**R5 — docs/version.** `docs/OPERATING_EVIDENCE_ROLLBACK.md` updated (§5
snapshot rule + later attempts never invalidating earlier frozen evidence; §6
snapshots in the bundle/restore + the generated operational config; §7
rollback: frozen `categories.yaml` is evidence only, use only the restored
operational config, run `preflight_restored_config` and/or Harvester
`--export-check --config <restored_operational_config.yaml>` against the
restored target only). Version 0.12.0 in `pyproject.toml` +
`corpus_architect/__init__.py`; version pins updated in `tests/test_evidence.py`
and the two literal lines in `tests/test_disposition.py`. Only
`OPERATING_EVIDENCE_ROLLBACK.md` changed under docs; schemas/ byte-identical.

**R6 — tests (`tests/test_evidence.py`).** Prior coverage preserved (redaction,
manifest shape/CRLF fence/replay/tamper/stale, verify read-only, locks, backup
layout/refusals, restore round-trip/refusals/traversal, AST no-sqlite3,
docs/version — updated only for the snapshot paths, the restored-target extra
operational config file and the 0.12.0 pins). Eleven new tests cover the full
handoff matrix; mutants (a)-(f) anchors kept unique and killed, plus new
copy-based mutants (g) snapshot-capture-disabled and (h)
restored-config-paths-not-rewritten, with the pristine control green.

## Battery (all run 2026-12-20)

- `python -m pytest tests -q` — **625 passed** in 265.66s (baseline 612 adjusted:
  11 new test functions + 2 new mutant probes).
- `python -m pyflakes corpus_architect tests` — exit 0.
- `python -m corpus_architect --version` — `corpus-architect 0.12.0`.
- Schemas compile (Draft202012Validator.check_schema, both) — PASS;
  `schemas/` byte-identical (untouched per `git status`).
- `git status --porcelain -uall` — 7 modified files, only the expected set;
  only `docs/OPERATING_EVIDENCE_ROLLBACK.md` under docs; fixtures/README/LICENSE
  untouched.
- `git -C "C:\Git\Dataset Harvester" status --porcelain` — clean (READ-ONLY
  respected).
- CR=0 on every changed file (grep `\r`); stdlib only, no new dependency;
  `evidence.py` has no sqlite3 import/reference (AST test green); no commits.

=== HANDOFF RETURN ===
TASK: DBF-G5-REMEDIATION — attempt-scoped evidence snapshots + restored operational config/preflight
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 75c2dea
HEAD_AT_RETURN: 75c2dea (unchanged — no commits)
TREE_AT_RETURN: 7 modified, 1 untracked
REPORT_PATH: qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md
BATTERY:
  pytest: PASS 625 passed
  pyflakes: PASS exit 0
  version: PASS corpus-architect 0.12.0
  schemas-compile: PASS
  schema-fenced: PASS byte-identical
  harvester-untouched: PASS clean
  scope: CLEAN
  eol: CLEAN
CRITERIA:
  R1 MET — first-freeze byte-exact snapshots under attempt-<n>/evidence_snapshot/, manifest/verify/backup read snapshots only (test_freeze_manifest_exact_shape_and_inventory, test_first_freeze_snapshot_inventory_is_exact, test_refresh_for_disposition_never_adds_or_rewrites_snapshots)
  R2 MET — attempt 1 verify + zero-write freeze replay + backup + restore-verify all pass after an authorized attempt 2 mutated the live records (test_attempt1_evidence_survives_authorized_attempt2; tamper/missing: test_tampered_or_missing_snapshot_refused)
  R3 MET — write_restored_operational_config + staging-generated attempt-<n>/restored_operational_config.yaml with exact absolute restored paths, redaction, LF, byte-identical bundle files, absent from every manifest, JSON/md view fields (test_write_restored_operational_config_helper, test_restore_generates_the_operational_config, test_restore_operational_config_failure_leaves_target_untouched)
  R4 MET — preflight_restored_config read-only/lock-free, exact return fields, bounded refusal matrix incl. pass-after-original-removed (test_preflight_restored_config_passes, test_preflight_passes_with_the_original_workspace_removed, test_preflight_is_read_only_and_lock_free, test_preflight_refusal_matrix)
  R5 MET — OPERATING_EVIDENCE_ROLLBACK.md §5/§6/§7 updated; 0.12.0 in pyproject.toml + __init__.py + both test version pins (two-line test_disposition.py literal only)
  R6 MET — prior coverage preserved, 11 new tests, mutants (a)-(h) all killed by intended tests, control green
  R7 MET — 625 passed, pyflakes 0, --version 0.12.0, schemas compile + byte-identical, scope clean, Harvester clean, CR=0, stdlib only, no commits, tree dirty
NEW_TESTS:
  - test_first_freeze_snapshot_inventory_is_exact — exact snapshot inventory, byte-exact live copies, optional tombstone rule
  - test_refresh_for_disposition_never_adds_or_rewrites_snapshots — refresh/disposition never touches snapshots; post-freeze live records not snapshotted
  - test_attempt1_evidence_survives_authorized_attempt2 — the closed G5 finding: verify/zero-write replay/backup/restore of attempt 1 after authorized attempt 2; attempt 2 own snapshot
  - test_tampered_or_missing_snapshot_refused — tampered/missing recorded snapshot refused by verify/freeze/backup, bounded
  - test_write_restored_operational_config_helper — exact path rewrite, preserved keys/categories, LF, frozen config untouched, redaction/mapping/YAML refusals
  - test_restore_generates_the_operational_config — file under target attempt dir, exact restored paths (not original), api_key "", preserved keys/categories, LF, frozen categories.yaml byte-identical, not in bundle/evidence manifest, JSON/md fields, verify passes
  - test_restore_operational_config_failure_leaves_target_untouched — helper failure during staging: target absent, no staging leftovers
  - test_preflight_restored_config_passes — exact six-field return
  - test_preflight_passes_with_the_original_workspace_removed — restored generation is self-sufficient
  - test_preflight_is_read_only_and_lock_free — no writes, no lock
  - test_preflight_refusal_matrix — nine bounded refusals: missing config, invalid YAML, missing mapping, live api_key, outside target, relative path, missing DB, missing output dir, tampered evidence
FILES_CHANGED:
  - corpus_architect/evidence.py — SNAPSHOT_DIRNAME, first-freeze snapshot capture, snapshot-derived expected set, preflight_restored_config, restore operational config + view/md fields, __all__ exports
  - corpus_architect/configgen.py — RESTORED_CONFIG_FILENAME + write_restored_operational_config
  - corpus_architect/__init__.py — version 0.12.0
  - pyproject.toml — version 0.12.0
  - docs/OPERATING_EVIDENCE_ROLLBACK.md — §5 snapshot rule, §6 snapshots + operational config in bundle/restore, §7 rollback procedure
  - tests/test_evidence.py — updated snapshot-path/operational-config/version expectations, 11 new tests, mutants (g)/(h)
  - tests/test_disposition.py — two version-pin literal lines 0.11.0 -> 0.12.0 (only)
  - qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md — this report (new)
MUTANTS:
  - (a) loop redaction skipped — KILLED by test_redaction_normal_run_leaves_durable_config_redacted
  - (b) freeze redaction skipped — KILLED by test_freeze_redacts_crash_left_live_key
  - (c) verify skips hash recompute — KILLED by test_verify_rejects_a_tampered_artifact
  - (d) freeze skips seal integrity — KILLED by test_freeze_unsealed_attempt_refused
  - (e) restore skips hash verification — KILLED by test_restore_refuses_a_tampered_bundle_file
  - (f) backup ignores Harvester lock — KILLED by test_backup_refuses_when_the_harvester_run_lock_is_present
  - (g) snapshot capture disabled / live request records used — KILLED by test_attempt1_evidence_survives_authorized_attempt2
  - (h) restored config paths not rewritten to restored target — KILLED by test_restore_generates_the_operational_config
DEVIATIONS: tests/test_evidence.py module docstring left at its prior (a)-(f) summary — a repo hook declined a docstring-only edit to the test file as non-functional; all functional test changes were applied normally.
VERDICT: DONE
=== END RETURN ===
