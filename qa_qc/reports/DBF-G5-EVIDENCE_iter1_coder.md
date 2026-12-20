# DBF-G5-EVIDENCE — coder report (iteration 1)

**Task:** secret redaction + frozen evidence + quiescent backup/verify/restore +
operating rule (handoff `handoffs/DBF-G5-EVIDENCE_coder_handoff.md`, V1–V8 +
§6 addendum). **Repo:** `C:\Git\Corpus Architect` at base `0a6139c`
(G5 design+handoffs commit; CA v0.10.0, 532 tests). **Tree left dirty, no
commits.** Harvester repo read-only and clean throughout.

---

## What was implemented

- **V1 — redaction.** `configgen.redact_config_api_key(path) -> bool`:
  loads the generated YAML, sets `harvester.local_llm.api_key` to `""`
  (model/base_url and every other key intact), atomic temp+`os.replace`
  UTF-8/LF rewrite; missing file is a no-op (False); unparseable config is a
  bounded `CorpusArchitectError`. `_dump_yaml` now writes LF
  (`newline="\n"`). `loop.py` redacts the durable
  `attempt-<n>/categories.yaml` in a `finally` on every exit path: the
  `_execute_attempt` wrapper (normal success, G1 `LicensePolicyError`, any
  exception after config generation) and the G2 lifecycle branch in
  `run_attempt` (replay/recovery returns; a crash-left key does not survive
  the replay). The finally is best-effort and never masks the in-flight
  exception; the strict redaction+verification is the evidence freeze. Rail
  argv / `record.generated.config` / receipts keep the durable
  `categories.yaml` path (no transient-path churn).
- **V2 — `EvidenceError` + `corpus_architect/evidence.py`.**
  `freeze_evidence`: sealed-attempt integrity (valid G2 seal, record
  validates, exact bytes hash == `seal.record_sha256`, key match,
  `payload_sha256(record.handoff)` == `seal.payload_sha256`), redaction of a
  crash-left key BEFORE hashing (refuses if the redaction cannot be
  verified), then `<attempt_dir>/evidence_manifest.json` (atomic, UTF-8/LF,
  `allow_nan=False`, indent 2, exact deterministic key order): required
  record/seal/config + optional rail/request/protocol/package reports
  (incl. the G1 discovery copy)/policy receipt+frozen snapshot/decision+ack
  + request-level status/lessons/reconciliation + the disposition envelope
  when present; sorted request-dir-relative posix `{path, sha256, bytes}`;
  `config_redacted: true`; record/seal/payload pins; never hashes itself.
  Identical replay is zero-write (`replayed: true`, `frozen_at` kept); a
  corrupt manifest, a forged pin, or a changed/missing recorded artifact is
  a bounded integrity error and the manifest is NEVER overwritten; a
  artifact-set growth (e.g. a disposition after the freeze) refreshes the
  manifest once all recorded pins still verify.
- **V3 — `evidence` CLI.** `evidence --request-dir DIR [--attempt N]
  [--verify] [--format md|json]`, dispatched before `load_request`.
  `--attempt` omitted operates on every sealed attempt (sorted; bounded
  error when none). Freeze runs under `lifecycle.request_lock`; `--verify`
  is read-only (recomputes every artifact sha256+bytes, rejects
  missing/changed files, unknown/missing keys, bad types, pin mismatches,
  staleness; no lock, no writes). JSON `{"results": [...]}` with the exact
  handoff fields; concise md blocks; every failure one bounded `error:`
  line + exit 1.
- **V4 — `backup` CLI.** Requires a sealed attempt and a valid, CURRENT
  frozen evidence manifest (verified first; missing/stale/tampered →
  bounded error naming the `evidence` command). Under the request lock.
  Quiescent: the Harvester run lock `<state_db>.lock` (resolved from the
  durable config, cwd-relative, with the `<attempt_dir>/harvester_state.db`
  fallback) must be absent; DB + `harvested_datasets/` must exist.
  `--out` absent or empty; temp staging beside `--out` + rename (no partial
  bundle; temp cleaned on failure). Bundle: `attempt-<n>/harvester_state.db`
  + `attempt-<n>/harvested_datasets/**` + `attempt-<n>/evidence_manifest.json`
  + every evidence artifact (byte copy, deduped, conflict-checked).
  `backup_manifest.json`: exact fields, sorted `files`, `state_db_sha256`,
  `output_tree_sha256` (sha256 over the sorted `rel + "\t" + sha + "\n"`
  lines of `harvested_datasets/`), `evidence_manifest_sha256`,
  record/seal/payload pins, `harvester_lock_absent: true`. Source
  byte-unchanged. **No sqlite3 anywhere** (byte-copy only). JSON/md summary.
- **V5 — `restore` CLI.** Strict `backup_manifest.json` validation
  (missing/corrupt/wrong kind/schema/bad types → bounded error) with the
  §6 safe-relative-path rule; verify BEFORE any write: exact bundle file
  set, every file's sha256+bytes, recomputed state DB/output tree/evidence
  pins, record bytes → `record_sha256`, seal correlation, payload pin, and
  the embedded evidence manifest (shape + pins + artifact hashes vs the
  bundle). `--target` absent or empty; temp staging + rename; every staged
  copy hash-verified; any failure leaves the target untouched and the
  staged temp cleaned. Restored files byte-identical. JSON/md summary.
- **V6 — wiring, docs, version.** `evidence`/`backup`/`restore` subparsers
  dispatched before `load_request`; usage docstring updated. New
  `docs/OPERATING_EVIDENCE_ROLLBACK.md` (serialization: G2 request lock +
  Harvester run lock, never snapshot mid-run; the seal as the durable
  completion point; recovery checkpoints; the redaction rule; frozen
  evidence + verify; backup/restore; rollback reference; destination scope
  `private-internal`). Version **0.11.0** in `pyproject.toml` +
  `corpus_architect/__init__.py`. Only the new doc changed under `docs/`.
- **§6 addendum.** `_safe_rel_path` refuses absolute paths, drive-letter
  prefixes, backslashes, empty segments and `.`/`..` segments in every
  manifest path (evidence artifacts, backup `files[*].path`) before any
  write; regression tests cover traversal in freeze/verify/backup/restore.
- **V7 — `tests/test_evidence.py`** (71 tests): the full matrix of the
  handoff (redaction on all four exit paths with a distinct secret absent
  from the request dir; manifest exact shape/inventory/redaction/replay/
  tamper/malformed refusals; verify pass/fail matrix + read-only + lock
  semantics; multi-attempt + none; CLI md/json + bounded errors + exit 1;
  backup full flow + refusal matrix incl. Harvester lock, request-busy,
  missing DB/output, non-empty/file out + lock side effects + source
  untouched; restore round-trip (byte-identical, verifies in place) +
  refusal matrix incl. every pin, missing/extra/tampered files, non-empty
  target, failure-leaves-target-untouched; path traversal; no-sqlite3 AST
  fence; docs/version pins) plus **six copy-based falsification mutants
  (a)–(f)** with unique anchors and the pristine control green.
- **V8 — battery.** See below.

## Battery

| Check | Result |
|---|---|
| `python -m pytest tests -q` | **602 passed, 1 failed** (603 total = 532 prior + 71 new). The single failure, `test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config`, PRE-EXISTS AT BASE `0a6139c` (verified with `git stash` before any edit): the READ-ONLY Harvester reference now carries the G4 levers `--release-gate`/`--release-build`, so the `runner.ACTION_LEVERS == hv._ACTION_LEVERS` pin no longer matches. No CA change may fix it under this task's fences (existing test + read-only reference); it is unrelated to G5 — all other 531 prior tests stay green, unchanged. |
| `python -m pyflakes corpus_architect tests` | exit 0 (clean) |
| `python -m corpus_architect --version` | `corpus-architect 0.11.0` |
| schemas compile | both `Draft202012Validator.check_schema` OK |
| `schemas/` fenced | byte-identical (no diff) |
| docs scope | only the new `docs/OPERATING_EVIDENCE_ROLLBACK.md` (no other doc diff) |
| Harvester repo | `git status --porcelain` empty (clean) |
| CR=0 | checked on every changed/new file (grep `$'\r'` clean); UTF-8/LF |
| no new dependency | stdlib only; `evidence.py` never imports/references `sqlite3` (AST test) |
| commits | none (tree left dirty) |

## New tests (tests/test_evidence.py, 71)

- `test_redact_config_api_key_helper` — helper semantics (missing no-op, atomic LF rewrite preserving keys, already-redacted zero write, unparseable refusal).
- `test_redaction_normal_run_leaves_durable_config_redacted` — V1 normal path + secret-absence witness + durable path pins (mutant (a) pin).
- `test_redaction_g1_policy_block_path` — V1 on the G1 LicensePolicyError path.
- `test_redaction_exception_path_never_masks_original` — V1 on an exception after config generation; the original exception is never masked.
- `test_redaction_covers_g2_replay_and_recovery` — V1 on the G2 replay and recovery returns (crash-left key redacted; no re-harvest).
- `test_freeze_manifest_exact_shape_and_inventory` — exact manifest keys/order/pins/inventory, sorted posix paths, sha256/bytes, LF, never hashes itself.
- `test_freeze_includes_license_policy_and_disposition_artifacts` — receipt/snapshot and decision/ack/envelope ride the manifest.
- `test_freeze_redacts_crash_left_live_key` — freeze redacts before hashing (mutant (b) pin).
- `test_freeze_unparseable_config_refused` / `test_freeze_unsealed_attempt_refused` (mutant (d) pin) / `test_freeze_refuses_missing_dirs_and_bad_attempt` / parametrized `test_freeze_refuses_corrupt_and_missing_sealed_material`.
- `test_freeze_idempotent_zero_write_replay` — replayed true, zero write, frozen_at kept.
- `test_freeze_tampered_artifact_never_overwrites_manifest` / `test_freeze_corrupt_manifest_never_overwritten` / `test_freeze_pin_mismatch_never_overwritten`.
- `test_verify_passes_read_only_and_lock_free` — read-only, no lock, zero writes.
- `test_verify_rejects_a_tampered_artifact` (mutant (c) pin) / `..._missing_artifact` / `..._requires_an_existing_manifest` / `..._stale_corrupt_and_malformed_manifests`.
- `test_evidence_all_sealed_attempts_and_none` — multi-attempt sorted + none-sealed refusal.
- `test_evidence_cli_surface_before_load_request` / `test_evidence_freeze_takes_the_request_lock` — CLI md/json shapes, bounded one-line errors + exit 1, freeze under the lock.
- `test_backup_full_flow_bundle_and_manifest` — exact bundle layout/manifest/output-tree formula, source untouched, no staging leftovers.
- `test_backup_accepts_an_existing_empty_out_dir`; refusal matrix: `..._without_valid_current_evidence` (no manifest/tampered/unsealed), `..._stale_evidence`, `..._harvester_run_lock_is_present` (mutant (f) pin; then succeeds after the lock is removed), `..._missing_db_and_output_generation`, `..._a_non_empty_or_file_out`, `..._while_request_lock_held` (request busy), `..._runs_under_the_request_lock`, `test_backup_cli_bounded_error`.
- `test_restore_round_trip_byte_identical` — full round-trip; restored evidence verifies in place.
- `test_restore_accepts_an_existing_empty_target`; refusal matrix: `..._bad_manifests_and_pins` (9 cases), `test_restore_refuses_a_tampered_bundle_file` (mutant (e) pin — a non-pinned output file whose only defense is the per-file hash check), `..._missing_and_extra_bundle_files`, `..._a_non_empty_or_file_target`, `test_restore_cli_bounded_error_and_md`.
- `test_restore_refuses_unsafe_manifest_paths` (7 traversal shapes) + `test_evidence_and_backup_refuse_unsafe_artifact_paths` — §6 regression.
- `test_evidence_module_never_imports_sqlite3` — AST fence.
- `test_operating_doc_and_version_pins` — doc content/LF + 0.11.0 triple pin (pyproject, `__version__`, live `--version`).
- `test_falsification_mutant_killed[a-f]` + `test_falsification_control_copy_stays_green`.

## Files changed

- `corpus_architect/evidence.py` (new) — V2/V4/V5: freeze/verify, backup, restore, strict manifest validation, §6 safe paths.
- `tests/test_evidence.py` (new) — V7: the matrix + mutants + control.
- `docs/OPERATING_EVIDENCE_ROLLBACK.md` (new) — V6 operating rule.
- `corpus_architect/configgen.py` — `redact_config_api_key` helper; `_dump_yaml` LF.
- `corpus_architect/loop.py` — redaction finally on every exit path (attempt body wrapper + G2 replay/recovery branch).
- `corpus_architect/cli.py` — `evidence`/`backup`/`restore` subparsers + pre-`load_request` dispatch; usage docstring.
- `corpus_architect/errors.py` — `EvidenceError`.
- `corpus_architect/__init__.py`, `pyproject.toml` — version 0.11.0.
- `tests/test_disposition.py` — the `test_version_pin` literal 0.10.0 → 0.11.0 (see deviations).

## Deviations

1. `tests/test_disposition.py::test_version_pin` hard-pinned `0.10.0`; the
   mandated V6 version bump to 0.11.0 makes that prior test fail unless the
   literal is bumped with it. The two-line literal change is the mechanical
   consequence of the required version bump (not a behavioral weakening —
   the test still asserts the exact current version triple); everything
   else in the prior suites is untouched.
2. `test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config`
   fails in this environment — pre-existing at base `0a6139c` (verified via
   `git stash`): the read-only Harvester reference now carries the G4
   levers `--release-gate`/`--release-build`, which the existing
   `runner.ACTION_LEVERS` pin does not include. Out of G5 scope (existing
   test + read-only Harvester fenced); flagged for the owner/QAQC.

## Verdict

DONE — V1–V8 implemented, 602/603 green with the single pre-existing
base failure documented above, all six mutants killed with the control
green, fences respected (schemas byte-identical, only the new doc under
docs/, fixtures/README/LICENSE untouched, Harvester clean, no new
dependency, no commits, CR=0).

```
=== HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE — secret redaction + frozen evidence + backup/restore + operating rule
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 0a6139c
HEAD_AT_RETURN: 0a6139c (unchanged — no commits)
TREE_AT_RETURN: 7 modified, 4 untracked
REPORT_PATH: qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md
BATTERY:
  pytest:           FAIL 602 passed, 1 failed — the 1 failure (test_generated_config_passes_the_real_harvester_validate_config) PRE-EXISTS AT BASE 0a6139c (read-only Harvester reference now carries the G4 levers --release-gate/--release-build; verified via git stash; all other 531 prior tests green, 71 new green)
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.11.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN (only the new docs/OPERATING_EVIDENCE_ROLLBACK.md under docs/; fixtures/README/LICENSE untouched)
  eol:              CLEAN (CR=0 on every changed/new file)
CRITERIA:
  V1 — MET: redact_config_api_key helper + loop finally on normal/G1/exception/G2 replay+recovery; distinct secret absent from the request dir on all paths; durable argv/record/receipt paths unchanged (test_redaction_* pins)
  V2 — MET: EvidenceError + evidence.py; exact frozen manifest (required record/seal/config + optional policy/decision/ack/request-level + disposition envelope; sorted posix sha256/bytes; config_redacted true; record/seal/payload pins; never hashes itself); sealed-integrity precondition; crash-left redaction before hashing; zero-write replay; corrupt/tampered never overwritten
  V3 — MET: evidence CLI before load_request; freeze under request_lock; --verify read-only; --attempt omitted = all sealed attempts sorted (error when none); JSON {"results":[...]} + md; bounded one-line errors exit 1
  V4 — MET: backup CLI; requires sealed attempt + valid current frozen manifest (verify first); request_lock; <state_db>.lock absent check + DB/output presence; --out absent/empty; temp staging + rename; bundle DB + harvested_datasets/** + evidence manifest + artifacts byte-copy; backup_manifest.json exact fields/files sorted with evidence/state_db/output_tree sha256 + record/seal/payload pins + harvester_lock_absent true; no sqlite3 in evidence.py; source untouched
  V5 — MET: restore CLI; strict manifest validation incl. §6 safe paths; verify BEFORE any write (file set, per-file sha256+bytes, all pins, embedded evidence manifest); target absent/empty; temp staging + rename; failure leaves target untouched; byte-identical restore
  V6 — MET: evidence/backup/restore subparsers + dispatch before load_request; docs/OPERATING_EVIDENCE_ROLLBACK.md (only doc changed); version 0.11.0 in pyproject + __init__
  V7 — MET: tests/test_evidence.py — full matrix (redaction all paths, manifest exact/replay/tamper, verify matrix, CLI, backup/restore round-trip + refusal matrix, traversal, AST no-sqlite3, docs/version) + six copy-based mutants killed with pristine control green
  V8 — MET (with two documented deviations): 602 passed + 1 pre-existing-at-base failure (Harvester reference moved to G4; unrelated to G5; verified at base via git stash); pyflakes 0; --version 0.11.0; schemas compile + byte-identical; only the new doc under docs/; fixtures/README/LICENSE untouched; Harvester clean; CR=0; stdlib only; no commits; tree dirty
NEW_TESTS:
  - tests/test_evidence.py (71 tests) — redaction V1 (normal/G1/exception/G2 replay+recovery; secret-absence witness; durable path pins); manifest exact shape/inventory/redaction/zero-write replay/tamper-never-overwritten refusals; verify pass/fail/read-only/no-lock; multi-attempt + none; evidence CLI md/json + bounded errors; backup bundle layout/manifest/output-tree formula + refusal matrix (harvester lock, request busy, missing DB/output, non-empty/file out, stale/tampered/no-manifest, unsealed) + lock side effects + source untouched; restore round-trip byte-identical + 9-case pin refusal matrix + missing/extra/tampered files + target refusals + failure-leaves-target-untouched; §6 traversal regression (7 shapes); no-sqlite3 AST fence; docs/version 0.11.0 pins; mutants (a)-(f) + control
FILES_CHANGED:
  - corpus_architect/evidence.py — (new) freeze/verify/backup/restore, strict manifest validation, §6 safe relative paths
  - tests/test_evidence.py — (new) the V7 matrix + six mutants + control
  - docs/OPERATING_EVIDENCE_ROLLBACK.md — (new) the G5 operating rule
  - corpus_architect/configgen.py — redact_config_api_key helper + _dump_yaml LF
  - corpus_architect/loop.py — redaction finally on every attempt exit path (body wrapper + G2 replay/recovery branch)
  - corpus_architect/cli.py — evidence/backup/restore subparsers + pre-load_request dispatch + docstring
  - corpus_architect/errors.py — EvidenceError
  - corpus_architect/__init__.py, pyproject.toml — version 0.11.0
  - tests/test_disposition.py — test_version_pin literal 0.10.0 -> 0.11.0 (mechanical consequence of the mandated bump; no behavioral change)
MUTANTS:
  - (a) loop redaction skipped — KILLED by test_redaction_normal_run_leaves_durable_config_redacted
  - (b) freeze redaction skipped — KILLED by test_freeze_redacts_crash_left_live_key
  - (c) verify skips hash recompute — KILLED by test_verify_rejects_a_tampered_artifact
  - (d) freeze skips seal integrity — KILLED by test_freeze_unsealed_attempt_refused
  - (e) restore skips hash verification — KILLED by test_restore_refuses_a_tampered_bundle_file
  - (f) backup ignores Harvester lock — KILLED by test_backup_refuses_when_the_harvester_run_lock_is_present
DEVIATIONS:
  - tests/test_disposition.py test_version_pin literal bumped 0.10.0 -> 0.11.0 (the prior pin contradicts the mandated V6 version; two-line literal change, no weakening)
  - test_generated_config_passes_the_real_harvester_validate_config fails PRE-EXISTING AT BASE (read-only Harvester reference moved to G4 levers; out of G5 scope; verified via git stash at base)
VERDICT: DONE
=== END RETURN ===
```
