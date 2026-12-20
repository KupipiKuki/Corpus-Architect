# Coder Handoff — `DBF-G5-EVIDENCE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (base: the commit adding the G5 design
> refinement + these handoffs; CA v0.10.0, **532 passed**; Harvester
> `C:\Git\Dataset Harvester` READ-ONLY)
> **Working tree at issue:** CLEAN
> **Task:** G5 — secret redaction of the generated harvest config, a frozen
> evidence manifest + verify command, a quiescent DB+output backup/restore pair,
> and the operating rule document.
> **Binding design:** `docs/DESIGN_G3_G5_FINALIZATION.md` §3 (G5).
> **Agreement row:** `CA_DATABASE_FINALIZATION_HANDOFF.md` G5.

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter). Implement exactly
this task and its tests + operator doc. An independent QAQC pass follows.

Rules: no schema change (`schemas/` byte-identical); only the NEW
`docs/OPERATING_EVIDENCE_ROLLBACK.md` changes under `docs/`; fixtures/README/
LICENSE untouched; Harvester repo READ-ONLY and clean; no new dependency
(stdlib only); no commits; UTF-8/LF (CR=0) on changed/new files; tests offline;
leave the tree dirty; all 532 prior tests stay green and no existing test is
modified/weakened.

---

## 2. Acceptance criteria (V1–V8)

> **V1 — config secret redaction (loop finally + helper).**
> In `configgen.py` add a helper (e.g. `redact_config_api_key(path: Path | str)
> -> bool`) that loads the YAML config and replaces
> `harvester.local_llm.api_key` with `""` (keeping model/base_url and every
> other key/value intact), rewriting atomically UTF-8/LF; returns whether it
> changed anything; missing file → no-op. Ensure `_dump_yaml` writes LF
> (`newline="\n"`). `loop.py` calls the redaction in a `finally` covering every
> sealed attempt path so `attempt-<n>/categories.yaml` ends with
> `local_llm.api_key == ""` after: normal success, G1 policy-block
> (`LicensePolicyError`), any exception after config generation, and G2
> lifecycle replay/recovery returns. Use the durable
> `<attempt_dir>/categories.yaml` path in rail argv / `record.generated.config`
> / receipts exactly as today (no transient-path argv changes; existing tests
> `test_four_invocations...`, `test_license_policy` decide argv/receipt pins
> stay green unchanged). `generate_configs` itself still writes the live key
> for the Harvester invocations (existing configgen test unchanged); after
> `run_attempt` the secret must not appear in any file under the request dir
> (test with a distinct secret key). Redaction in a `finally` must never mask
> the original exception (guard against config parse errors).
>
> **V2 — `EvidenceError` + frozen evidence manifest format.**
> Add `EvidenceError(CorpusArchitectError)` in `errors.py`. New
> `corpus_architect/evidence.py`. `freeze_evidence(request_dir, attempt)`:
> requires a sealed attempt (G2 seal valid; `attempt_record.json` exists,
> validates, exact bytes hash == `seal.record_sha256`, key matches, and
> `payload_sha256(record.handoff) == seal.payload_sha256`; unsealed/corrupt →
> bounded `EvidenceError`). Redaction: if `categories.yaml` still has a
> non-empty `local_llm.api_key`, atomically rewrite it to `""` (LF) BEFORE
> hashing; if the config is missing/unparseable → bounded `EvidenceError`.
> Build `<attempt_dir>/evidence_manifest.json` (atomic temp+os.replace, UTF-8/LF,
> `allow_nan=False`, indent 2, deterministic key order): `schema_version: 1`,
> `request_id`, `attempt`, `frozen_at`, `ca_version`, `record_sha256`,
> `seal_sha256`, `payload_sha256`, `config_redacted: true`, and `artifacts`: a
> sorted list of `{path, sha256, bytes}` where `path` is posix relative to the
> **request dir**, covering:
> - REQUIRED (missing → bounded error): `attempt-<n>/attempt_record.json`,
>   `attempt-<n>/attempt_seal.json`, `attempt-<n>/categories.yaml`;
> - INCLUDED WHEN PRESENT: `attempt-<n>/invocations.json`,
>   `attempt-<n>/request.json`, `attempt-<n>/qaqc_protocol.md`,
>   `attempt-<n>/harvested_datasets/harvest_manifest.json`,
>   `attempt-<n>/harvested_datasets/export_gate_report.json`,
>   `attempt-<n>/harvested_datasets/export_gate_report.discovery.json`,
>   `attempt-<n>/license_policy_receipt.json`,
>   `attempt-<n>/license_policy.snapshot.yaml`,
>   `attempt-<n>/architect_decision.json`,
>   `attempt-<n>/architect_decision.ack.json`;
> - REQUEST-LEVEL WHEN PRESENT: `request_status.json`,
>   `lessons_learned.jsonl`, `tombstone_reconciliation.json`, and the
>   disposition outbox envelope `dispositions/<DISP-id>.json` when
>   `attempt-<n>/architect_decision.json` exists.
> The manifest never hashes itself. `frozen_at`/`ca_version` are written once;
> identical replay must NOT rewrite the manifest (zero-write; return
> `replayed: true`); an existing manifest that is corrupt, or whose recorded
> artifact hashes/pins no longer match the current files, is a bounded
> integrity error and is never overwritten.
>
> **V3 — `evidence` CLI (freeze + verify).**
> `corpus-architect evidence --request-dir DIR [--attempt N] [--verify]
> [--status? no] [--format md|json]` dispatched BEFORE `load_request` (like
> status/decide/reconcile). `--attempt` omitted → operate on every sealed
> attempt under `request_dir` (sorted by attempt number); bounded error when
> there are none. Freeze runs under `lifecycle.request_lock(request_dir)` (the
> lock file may be created; that is the only side effect besides the manifest /
> redaction). `--verify` is read-only: requires an existing valid manifest;
> recomputes every listed artifact sha256+bytes, rejects missing/changed files,
> unknown/missing manifest keys, bad types, and record/seal pin mismatches;
> writes nothing (no lock, no manifest). Exit 0 on success; every failure is one
> bounded `error:` line (≤400 chars, no newline) and exit 1. JSON output:
> `{"results": [{"attempt": n, "status": "frozen"|"verified", "replayed": bool,
> "request_id": ..., "manifest_path": ..., "record_sha256": ...,
> "seal_sha256": ..., "artifact_count": n, "config_redacted": bool}, ...]}`
> (`indent 2`, LF, `allow_nan=False`); md lists one concise block per attempt.
>
> **V4 — `backup` CLI (quiescent DB + output generation + frozen evidence).**
> `corpus-architect backup --request-dir DIR --attempt N --out DIR [--format
> md|json]` before `load_request`. Requires a sealed attempt and a valid,
> current frozen `evidence_manifest.json` (verify it first; missing/stale/
> tampered → bounded error; run `evidence` first). Under
> `lifecycle.request_lock(request_dir)`. Quiescent check: resolve the attempt's
> `harvester_state.db` from the durable config (config `harvester.state_db`,
> cwd-relative as existing configs; if relative resolve against cwd; fall back
> to `<attempt_dir>/harvester_state.db` if the config path does not resolve) and
> refuse with a bounded error if the Harvester run lock `<state_db>.lock` exists
> ("harvester run lock present; stop the harvester before backup") or if the
> state DB / `harvested_datasets/` directory is missing. `--out` must not exist
> or be an empty directory; build in a temp staging dir beside `--out` and
> rename into place (no partial bundle; temp cleaned on failure). Bundle layout
> mirrors request-dir-relative paths: `attempt-<n>/harvester_state.db` (byte
> copy), `attempt-<n>/harvested_datasets/**` (every file, byte copy),
> `attempt-<n>/evidence_manifest.json`, and every artifact listed in the
> evidence manifest (byte copy) — no duplicate/conflicting paths. Write
> `backup_manifest.json` at the bundle root (atomic UTF-8/LF, `allow_nan=False`,
> deterministic key order): `schema_version: 1`, `kind:
> "corpus-architect-backup"`, `request_id`, `attempt`, `created_at`, `ca_version`,
> `record_sha256`, `seal_sha256`, `payload_sha256`, `evidence_manifest_sha256`,
> `state_db_sha256`, `output_tree_sha256`, `harvester_lock_absent: true`,
> `files`: sorted `[{path, sha256, bytes}]` for EVERY bundle file except
> `backup_manifest.json` (posix relative paths). `output_tree_sha256` =
> sha256 over the sorted lines `relative_path + "\t" + sha256 + "\n"` for every
> file under `attempt-<n>/harvested_datasets/` (relative path from the bundle
> root, UTF-8). Byte-copy only — NEVER import sqlite3 or open SQLite in
> `evidence.py`. Source attempt/request dirs remain byte-unchanged. JSON output
> summary includes `bundle`, `attempt`, `files_copied`, `state_db_sha256`,
> `output_tree_sha256`, `record_sha256`, `seal_sha256`,
> `evidence_manifest_sha256`; md concise. Errors bounded single-line + exit 1.
>
> **V5 — `restore` CLI (verify-then-restore DB+output generation together).**
> `corpus-architect restore --backup DIR --target DIR [--format md|json]`
> before `load_request`. Validate `backup_manifest.json` strictly (missing/
> corrupt/wrong kind/schema/bad types → bounded error). Verify BEFORE writing
> anything: bundle file set equals `files` (+ manifest itself) with no
> extra/missing files; every listed file's sha256+bytes match; recomputed
> `state_db_sha256` matches the DB file; recomputed `output_tree_sha256`
> matches the documented formula; `evidence_manifest_sha256` matches; the
> attempt record bytes hash to `record_sha256`, the seal's `record_sha256`
> equals it, and `payload_sha256(record.handoff)` matches `payload_sha256`;
> the embedded evidence manifest validates. `--target` must not exist or be an
> empty directory (else bounded error). Restore all bundle files except
> `backup_manifest.json` into a temp staging dir beside `--target`, verify
> copied hashes, then rename into place; on any failure the target is untouched
> (absent/empty) and the staged temp is cleaned. Restored DB and output
> generation are byte-identical to the bundle; no sqlite3 import/open in
> `evidence.py`. JSON output summary includes `restored: true`, `target`,
> `files_restored`, `state_db_sha256`, `output_tree_sha256`,
> `evidence_manifest_sha256`, `record_sha256`, `seal_sha256`; md concise.
> Errors bounded single-line + exit 1.
>
> **V6 — CLI wiring, docs, version.** Add `evidence`/`backup`/`restore`
> subparsers (with `--format md|json`, `--verify` on evidence) in `cli.py`,
> dispatched before `load_request`, usage docstring updated. New
> `docs/OPERATING_EVIDENCE_ROLLBACK.md` covering: serialization (G2
> `.request.lock`, Harvester's `<state_db>.lock`; never snapshot mid-run),
> durable completion point (the seal), recovery checkpoints (record → lessons →
> rail/clear → seal → status), redaction rule (durable config api_key empty;
> evidence freeze redacts crash-left key; QAQC secret-absence witness),
> frozen evidence manifest + verify, backup/restore rule (DB + paired output/
> provenance generation together; quiescent; verify before restore; rollback
> reference), destination scope (`private-internal`). No other file under
> `docs/` changes. Version **0.11.0** in `pyproject.toml` + `__init__.py`
> (drift pin).
>
> **V7 — tests (`tests/test_evidence.py`, new).** Offline fake-harvester
> fixtures (reuse `_Harness` patterns). Cover: redaction V1 (normal run, G1
> policy-block path, exception path, G2 replay/recovery; categories.yaml
> api_key == ""; model/base_url/state_db/output_dir preserved; distinct secret
> absent from all files in request dir; existing rail argv/config-path pins
> unchanged); evidence manifest exact shape/artifacts/sorted/required+optional
> (incl. policy receipt/snapshot, decision/ack + outbox envelope, request
> status/lessons) and redaction-of-unredacted-config on freeze; freeze
> idempotent zero-write replay, tampered-artifact/manifest refusal (never
> overwrite), unsealed/missing-required/corrupt-seal refusals; verify pass,
> tampered/missing/extra/corrupt-manifest failures, read-only; `--attempt`
> omitted multi-attempt + none; JSON/md outputs; CLI before load_request and
> bounded one-line errors + exit 1; backup full flow (bundle layout/manifest
> exact/output_tree formula/state_db/output bytes/source untouched), refusals
> (no evidence manifest, stale manifest, non-empty/file out, missing DB/output,
> Harvester run lock present, unsealed attempt, request locked), lock/redaction
> side effects; restore full round-trip (all files byte-identical; restored DB
> + output tree equal original) and refusal matrix (missing/corrupt manifest,
> wrong kind, missing/extra/tampered file, bad state_db/output_tree/evidence/
> record/seal pins, non-empty/file target, failure leaves target untouched);
> no sqlite3 import/AST check in evidence.py; docs/version checks; **six
> copy-based falsification mutants** as committed pytest probes (throwaway
> tmp_path copies like `test_lifecycle.py`; unique anchors; pristine control
> green; killed by intended test not SyntaxError):
> (a) loop redaction skipped (categories.yaml retains api_key after run);
> (b) evidence freeze skips redaction of an unredacted config;
> (c) evidence `--verify` trusts the manifest without recomputing artifact hashes;
> (d) evidence freeze skips the sealed-record/seal integrity check;
> (e) restore skips bundle hash verification (copies tampered bytes);
> (f) backup ignores the Harvester run lock (non-quiescent snapshot allowed).
>
> **V8 — battery/fences.** Full `python -m pytest tests -q` green: **532 prior
> + new** (report exact total; no existing test modified/weakened/removed);
> pyflakes 0 on `corpus_architect`+`tests`; `--version` 0.11.0 (both literals +
> drift pin); both schemas compile and `schemas/` byte-identical; only the new
> `docs/OPERATING_EVIDENCE_ROLLBACK.md` added under docs; fixtures/README/
> LICENSE untouched; Harvester clean; CR=0 on changed/new files; no new
> dependency; no commits; tree left dirty.

---

## 3. Expected file set

- New: `corpus_architect/evidence.py`, `tests/test_evidence.py`,
  `docs/OPERATING_EVIDENCE_ROLLBACK.md`,
  `qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md`.
- Modified: `corpus_architect/configgen.py`, `corpus_architect/loop.py`,
  `corpus_architect/cli.py`, `corpus_architect/errors.py`,
  `corpus_architect/__init__.py`, `pyproject.toml`.
- Fenced: `schemas/`, fixtures/README/LICENSE, all other docs/tests, the
  Harvester repo.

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

Leave the tree dirty. Write `qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md` and
end it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE — secret redaction + frozen evidence + backup/restore + operating rule
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: <short sha of the G5 design+handoffs commit>
HEAD_AT_RETURN: <git rev-parse --short HEAD; unchanged — no commits>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.11.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  V1 .. V8          MET | UNMET — <one-line evidence each>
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
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

TURN BUDGET: read the relevant files first (configgen.py, loop.py around
`_execute_attempt` and `run_attempt` lifecycle branch, cli.py subcommands/
dispatch, errors.py, lifecycle.py seal/lock/status helpers, request.py
validate_attempt_record, tests/test_cli_wrapper.py `_Harness`,
tests/test_lifecycle.py helpers); edit in small steps; run
`python -m pytest tests/test_evidence.py -q` and targeted -k subsets while
iterating; run the full suite ONCE at the end (~75 s; expect 532 + new); write
the coder report as soon as core+tests are green and end with the exact return
block before running out of turns. Do not poll long commands.


---

## 6. Addendum — path safety (auditor residual-risk requirement)

In V5 `restore`, every manifest path (`files[*].path` and any evidence-artifact
paths) must be a safe relative posix path: refuse absolute paths, drive-letter
prefixes, backslashes, empty segments, `.`/`..` segments, and any path escaping
the bundle/target (bounded `EvidenceError` before any write). Apply the same
safe-path rule in `backup` when copying evidence artifacts into the bundle and
in `evidence` freeze when recording artifact paths. Add regression tests for
traversal attempts.
