# Coder Handoff — `DBF-G5-REMEDIATION` (iteration 1, review closure 2026-12-20)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (base `cb9fbaa`; CA v0.11.0, 612 tests;
> Harvester `C:\Git\Dataset Harvester` READ-ONLY and clean)
> **Task:** close Sol's two G5 findings — attempt-specific snapshots of mutable
> request records; restored operational config + read-only preflight.
> **Binding design:** `handoffs/DBF-G5-REMEDIATION_design.md`.

## 1. Rules / fences

No schema change (`schemas/` byte-identical); only `docs/OPERATING_EVIDENCE_ROLLBACK.md`
changes under `docs/`; fixtures/README/LICENSE untouched; Harvester READ-ONLY/clean;
stdlib only (no new dependency; `evidence.py` must never import/reference sqlite3);
no commits; UTF-8/LF (CR=0) on changed/new files; leave tree dirty; all prior tests
outside `tests/test_evidence.py` stay green unchanged except the adjudicated two-line
`tests/test_disposition.py` version-pin literal 0.11.0 -> 0.12.0. You may update
`tests/test_evidence.py` (this task's evidence test file) for the intentional path/
operational-config changes while preserving its prior coverage (no weakened assertion,
no removed test without equivalent replacement).

## 2. Acceptance criteria (R1–R8)

> **R1 — attempt-scoped snapshots of mutable request records.**
> In `evidence.py` define `SNAPSHOT_DIRNAME = "evidence_snapshot"` and snapshot the
> mutable request-level records (`REQUEST_LEVEL_ARTIFACTS`: `request_status.json`,
> `lessons_learned.jsonl`, `tombstone_reconciliation.json`) at **first freeze** of an
> attempt (when no `evidence_manifest.json` exists yet) into
> `<attempt_dir>/evidence_snapshot/<name>` as byte-exact copies (write temp +
> `os.replace`; never overwrite an existing snapshot). The manifest's artifacts list
> uses the snapshot paths `attempt-<n>/evidence_snapshot/<name>` (sorted) instead of
> the root live request-level paths; request-level records are NOT listed at root.
> On verify/freeze replay/backup, the expected artifact set is derived from the
> attempt dir (required trio + present optional attempt artifacts), existing
> snapshot files for known names under `attempt-<n>/evidence_snapshot/`, and the
> disposition envelope when the attempt decision exists — NOT from live root
> request-level files. Snapshot capture happens only at first freeze; a refresh of
> an existing manifest for newly appeared attempt-level artifacts (e.g. decision/ack/
> envelope) must not create new request-level snapshots or rewrite existing snapshots.
> Identical replay remains zero-write (`replayed: true`; manifest and snapshot bytes/
> mtimes unchanged). Manifest keys/order and `schema_version: 1` stay unchanged; the
> LF-only manifest fence stays. A snapshot artifact changed/missing -> bounded error.
>
> **R2 — attempt 1 survives attempt 2.**
> Prove (tests + behavior): freeze/verify attempt 1, then run an authorized attempt 2
> that changes request-level `request_status.json` and appends `lessons_learned.jsonl`.
> After attempt 2: attempt 1 `verify_evidence` passes; `freeze_evidence` returns
> `replayed: true` with zero writes (manifest + snapshot unchanged); `backup_command`
> for attempt 1 succeeds and the bundle contains attempt 1's snapshot files (byte-equal
> to attempt-1-era request-level bytes) and not the mutated live request-level files;
> restore + `verify_evidence` in the target passes. Attempt 2 freeze has its own
> snapshot. Tampering/deleting a recorded snapshot fails verify/freeze/backup bounded.
>
> **R3 — restored operational config.**
> Add to `configgen.py`: `RESTORED_CONFIG_FILENAME = "restored_operational_config.yaml"`
> and public helper
> `write_restored_operational_config(frozen_config_path, state_db, output_dir, dest_path) -> Path`:
> parse frozen YAML (require mapping with `harvester` and `local_llm` mappings;
> require `local_llm.api_key == ""` — a non-redacted frozen config is a bounded
> `CorpusArchitectError`), set `harvester["state_db"]` and `harvester["output_dir"]`
> to the provided paths (posix string forms), preserve every other key and
> `categories`, require/set `local_llm.api_key == ""`, write UTF-8/LF atomically
> (`_dump_yaml` style with `sort_keys=False`). `restore_command` creates this file in
> the restore staging dir at `attempt-<n>/restored_operational_config.yaml` pointing
> at absolute restored paths (`target.resolve()/attempt-<n>/harvester_state.db` and
> `.../harvested_datasets`), before the atomic staging rename; any error leaves the
> target absent/untouched and temp cleaned. All bundle files (including frozen
> `categories.yaml`) remain byte-identical; the operational config is NOT added to
> the backup bundle/manifest or evidence manifest. Restore output JSON adds keys
> `operational_config`, `operational_state_db`, `operational_output_dir` (absolute
> posix paths; `files_restored` still counts bundle files excluding backup manifest);
> md lists them. `evidence --verify` in the restored target still passes (extra
> operational config ignored).
>
> **R4 — read-only restored preflight helper.**
> Add public `evidence.preflight_restored_config(target_dir: Path | str, attempt: int) -> dict`
> (export in `__all__`): read-only; requires a valid restored operational config for
> that attempt; returns `{"attempt": n, "operational_config": <absolute posix path>,
> "state_db": <absolute posix path>, "output_dir": <absolute posix path>,
> "inside_target": true, "api_key_redacted": true}`; bounded `EvidenceError` if the
> operational config is missing/unparseable, `local_llm.api_key != ""`, state_db/
> output_dir are not absolute paths strictly inside `target.resolve()`, state DB file
> or output dir missing, or the frozen evidence in the target fails
> `verify_evidence(target, attempt)`. It must not write anything or create a lock.
> Passing preflight with the original workspace removed/renamed is the proof that
> the restored operational config targets only the restored generation.
>
> **R5 — docs / version.** Update `docs/OPERATING_EVIDENCE_ROLLBACK.md`:
> §5 frozen evidence — mutable request-level records are snapshotted under
> `attempt-<n>/evidence_snapshot/` at first freeze; later attempts do not invalidate
> earlier frozen evidence; §6 backup/restore — bundle/restore carry snapshots and
> restore generates `<attempt-<n>/restored_operational_config.yaml`; §7 rollback
> procedure — restored frozen `categories.yaml` is evidence only (never reuse it for
> operations); use only the restored operational config (absolute restored DB +
> paired output tree), run `preflight_restored_config` and/or Harvester
> `--export-check --config <restored_operational_config.yaml>` against the restored
> target only; restored frozen evidence verifies byte-for-byte. Version **0.12.0**
> in `pyproject.toml` + `corpus_architect/__init__.py`; update version pins in
> `tests/test_evidence.py` and the two literal lines in `tests/test_disposition.py`
> (`test_version_pin`). No other doc/test changes.
>
> **R6 — tests (`tests/test_evidence.py`).**
> Update prior expectations for snapshot artifact paths / restored target now
> containing the generated operational config (preserve all prior coverage: redaction,
> manifest shape/CRLF fence/replay/tamper/stale, verify read-only, locks, backup
> layout/refusals, restore round-trip/refusals/traversal, AST no-sqlite3, docs/version).
> New tests must cover:
> - attempt 1 freeze -> attempt 2 authorized run mutates request_status.json and
>   lessons_learned.jsonl -> attempt 1 verify, freeze replay (zero-write: manifest +
>   snapshot bytes/mtimes unchanged), backup (bundle snapshot bytes == attempt-1-era
>   bytes, no live request-level file entries), restore + verify pass; attempt 2
>   has its own snapshot; tampered/missing snapshot refused;
> - first freeze snapshot inventory exact (`attempt-1/evidence_snapshot/request_status.json`,
>   `attempt-1/evidence_snapshot/lessons_learned.jsonl`, optional tombstone) and no
>   root request-level paths; refresh for disposition does not add/rewrite snapshots;
> - restore operational config: file present under target attempt dir, parses, exact
>   `harvester.state_db`/`output_dir` absolute restored paths inside target (not the
>   original attempt paths), `local_llm.api_key == ""`, model/base_url/other keys and
>   categories preserved, LF; frozen `categories.yaml` byte-identical to bundle and
>   untouched; operational config not in backup bundle/manifest or evidence manifest;
>   JSON/md restore view fields; restored evidence verify passes; generated for an
>   existing empty target too; helper failure/error during staging leaves target
>   untouched and no staging leftovers;
> - `preflight_restored_config` passes after restore; passes with the original
>   request dir renamed/removed (disposable fixture); refuses tampered operational
>   config (paths outside target, missing DB/output, non-empty api_key, missing
>   config, invalid YAML), bounded one-line errors, read-only (no writes/lock);
>   frozen evidence tamper in target refused;
> - **eight copy-based falsification mutants** as committed pytest probes (same
>   throwaway-copy pattern as the existing `_MUTANT_PATCHES`, unique anchors,
>   pristine control green, killed by intended test not SyntaxError): existing
>   (a)–(f) anchors kept unique and killed; new (g) snapshot capture disabled/live
>   request-level paths used (killed by the attempt-1-survives-attempt-2 test);
>   new (h) restored operational config does not rewrite state_db/output_dir to the
>   restored target (killed by the operational-config/preflight test).
>
> **R7 — battery/fences.** Full `python -m pytest tests -q` green (report exact
> total; baseline 612 with test_evidence updated + new tests); pyflakes 0 on
> `corpus_architect`+`tests`; `--version` 0.12.0; schemas compile + byte-identical;
> only `docs/OPERATING_EVIDENCE_ROLLBACK.md` under docs; fixtures/README/LICENSE
> untouched; Harvester clean; CR=0 on all changed/new files; no new dependency; no
> commits; tree dirty.

## 3. Expected file set

- Modified: `corpus_architect/evidence.py`, `corpus_architect/configgen.py`,
  `corpus_architect/__init__.py`, `pyproject.toml`, `docs/OPERATING_EVIDENCE_ROLLBACK.md`,
  `tests/test_evidence.py`, `tests/test_disposition.py` (two version literal lines only),
  `qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md` (new report).
- New files: `qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md`.
- Do NOT modify `corpus_architect/cli.py` unless strictly needed (restore view/md
  automatically flows from `restore_command`); if changed, report it.

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain
```

## 5. Return contract

Write `qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md` and end both it and your
final reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G5-REMEDIATION — attempt-scoped evidence snapshots + restored operational config/preflight
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: cb9fbaa
HEAD_AT_RETURN: cb9fbaa (unchanged — no commits)
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md
BATTERY:
  pytest: PASS <n> passed | FAIL
  pyflakes: PASS exit 0 | FAIL
  version: PASS corpus-architect 0.12.0 | FAIL
  schemas-compile: PASS | FAIL
  schema-fenced: PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope: CLEAN | DRIFT <paths>
  eol: CLEAN | VIOLATION <paths>
CRITERIA:
  R1 .. R7 MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) loop redaction skipped — KILLED by <test> | SURVIVED
  - (b) freeze redaction skipped — KILLED by <test> | SURVIVED
  - (c) verify skips hash recompute — KILLED by <test> | SURVIVED
  - (d) freeze skips seal integrity — KILLED by <test> | SURVIVED
  - (e) restore skips hash verification — KILLED by <test> | SURVIVED
  - (f) backup ignores Harvester lock — KILLED by <test> | SURVIVED
  - (g) snapshot capture disabled / live request records used — KILLED by <test> | SURVIVED
  - (h) restored config paths not rewritten to restored target — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

TURN BUDGET: read `evidence.py`, `configgen.py`, `tests/test_evidence.py` relevant
sections first; edit in small steps; run `python -m pytest tests/test_evidence.py -q`
while iterating (full suite once at the end, ~5 min; expect baseline 612 adjusted +
new tests); write the report as soon as core+tests are green and end with the exact
return block before running out of turns. Do not poll long commands.
