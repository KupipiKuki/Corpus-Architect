# Coder Handoff — `DBF-G3-DISPOSITION` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (base `e1897c5`; CA v0.9.0, **455 passed**;
> Harvester `C:\Git\Dataset Harvester` READ-ONLY)
> **Working tree at issue:** CLEAN
> **Task:** G3 — the Project Architect caller's disposition (submit /
> return-for-archival) persisted by the CA as an immutable, correlated sidecar
> and delivered/acknowledged through a deterministic outbox, without ever
> mutating the G2 sealed attempt record/seal.

Binding design: `docs/DESIGN_G3_G5_FINALIZATION.md` §1 (§2/§3 are later tasks).
Binding agreement row G3: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`.

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter). Implement exactly
this task and its tests. An independent QAQC pass follows.

Rules: no schema change (`schemas/` byte-identical); only `docs/HARVEST_HANDOFF.md`
may change under `docs/`; fixtures/README/LICENSE untouched; Harvester READ-ONLY;
no new dependency (stdlib only: `hashlib`, `json`, `os`, `pathlib`, `datetime`);
no commits; UTF-8/LF (CR=0); tests offline; leave the tree dirty.

---

## 2. Acceptance criteria (D1–D8)

> **D1 — `DispositionError` + lock + sealed-attempt integrity.**
> Add `DispositionError(CorpusArchitectError)` in `errors.py`. New
> `corpus_architect/disposition.py`. `decide(...)` validates the request dir and
> attempt dir exist, then inside `with lifecycle.request_lock(request_dir):`
> (the G2 `.request.lock`; serialize concurrent decisions) loads the seal via
> `lifecycle.read_seal(attempt_dir)`: a missing seal → bounded `DispositionError`
> ("attempt is not sealed"); a corrupt/key-mismatched seal → bounded error. The
> sealed `attempt_record.json` must exist, parse as a JSON object, validate
> against the attempt record schema (`request.validate_attempt_record`), its
> exact bytes must hash to `seal["record_sha256"]`, its `request_id`/`attempt`
> must equal the seal key, and `lifecycle.payload_sha256(record["handoff"])`
> must equal `seal["payload_sha256"]`. **Never write or modify
> `attempt_record.json` or `attempt_seal.json` (bytes must remain identical).**
>
> **D2 — decision semantics (existing schema + rule (f)).**
> `decide(request_dir, attempt, decision, *, actor, reason=None, outbox_dir=None)`
> accepts `decision` ∈ `submit | return-for-archival`; `actor` a non-empty
> bounded string (≤200 chars); optional `reason` a non-empty bounded string
> (≤1000 chars) when provided (None allowed; empty/whitespace-only refused when
> passed). Reject with bounded `DispositionError` when the sealed record's
> `outcome != "pass-to-architect"` (refine/request-more/exhausted/blocked rows
> are never ruled). Rule (f): `submit` requires non-empty
> `verdict.approved_datasets` (else bounded error naming rule (f) and the empty
> list); `return-for-archival` accepts empty or non-empty approvals. Build
> `decision_obj = {"decision": decision, "decided_at": <runner.utc_now()>,
> "reason": reason (only when reason is not None)}` and validate the **composed**
> record `{**record, "architect_decision": decision_obj}` with
> `validate_attempt_record` (the existing schema's `architect_decision` property
> — no schema change).
>
> **D3 — immutable disposition sidecar with package correlation.**
> Write `<attempt_dir>/architect_decision.json` atomically and **exclusively**
> (never overwrite) with exactly:
> `schema_version: 1`, `disposition_id` = `DISP-<request_id>-attempt-<n>`,
> `request_id`, `attempt` (int), `actor`, `decision` (the exact schema-shape
> object), `outcome` (`pass-to-architect`), `destination` (`corpus/approved` for
> submit, `archive` for return-for-archival), `record_sha256`,
> `payload_sha256`, `seal_sha256` (sha256 of the exact `attempt_seal.json`
> bytes), `approved_datasets` (copy of `verdict.approved_datasets`),
> `contributors` (from the final export report for the request category — each
> `{dataset_id, category, revision, verdict, reason, rows}`), `package` pins
> with `{path, sha256}`: `manifest`, `export_report`, `protocol` (required;
> resolved from `record["package"]["manifest"]`,
> `record["package"]["export_report"]`, `record["verdict"]["protocol"]`; a
> missing/unreadable required artifact refuses the decision with a bounded
> error because the disposition cannot be tied to the frozen package), plus
> `license_policy_receipt` and `license_policy_snapshot` (optional: `{path,
> sha256}` when `<attempt_dir>/license_policy_receipt.json` /
> `license_policy.snapshot.yaml` exist, else `null`), and `recorded_at` (same
> UTC stamp as `decided_at`). JSON: indent 2, `allow_nan=False`, UTF-8/LF,
> deterministic key order. The export report must parse and contain the request
> category's contributor list (else bounded error).
>
> **D4 — outbox transport envelope + acknowledgement receipt.**
> Default outbox: `<request_dir>/dispositions/`; `--outbox DIR`/`outbox_dir`
> overrides it (created if absent). Write the envelope
> `<outbox>/<disposition_id>.json` with bytes **byte-identical** to
> `architect_decision.json`, atomically and exclusively (never overwrite a
> different envelope). Then write the acknowledgement receipt
> `<attempt_dir>/architect_decision.ack.json` atomically:
> `schema_version: 1`, `disposition_id`, `request_id`, `attempt`, `decision`
> (decision string), `destination`, `actor`, `record_sha256`, `payload_sha256`,
> `seal_sha256`, `disposition_path`, `disposition_sha256`,
> `envelope_path`, `envelope_sha256`, `acknowledged_at` (= the disposition's
> `recorded_at`, deterministic), `status: "acknowledged"`. All artifacts
> UTF-8/LF, `allow_nan=False`.
>
> **D5 — idempotent replay, self-heal, conflict refusal.**
> If `architect_decision.json` already exists: parse/validate it strictly
> (invalid/corrupt → bounded integrity error, no mutation). Compare semantic
> identity: `decision.decision`, normalized `decision.reason` (absent == None),
> `actor`, and the pin hashes (`record_sha256`, `payload_sha256`,
> `seal_sha256`), `destination`.
> - identical → **replay**: return the existing ack with `replayed: true`; do
>   **not** rewrite or duplicate any existing file; if the envelope and/or ack
>   is missing (crash between writes) → self-heal by writing the missing
>   artifact(s) with bytes exactly as they would have been (envelope = existing
>   disposition bytes; ack computed from the existing disposition); if an
>   existing envelope or ack differs from the expected bytes → bounded
>   integrity/conflict error, never overwritten.
> - different decision, reason, or actor → bounded `DispositionError`
>   `"conflicting disposition for (<request_id>, <attempt>): ..."`, exit 1, **no
>   mutation** (no file changed/created).
>
> **D6 — CLI + bounds.**
> New subcommand dispatched BEFORE `load_request` (like status/abandon/reconcile):
> `corpus-architect decide --request-dir DIR --attempt N --decision
> submit|return-for-archival --actor ACTOR [--reason TEXT] [--outbox DIR]
> [--format md|json]` (format default `md`). Exit 0 on success; every failure is
> one bounded `error:` line (≤400 chars, no newline) and exit 1 (no traceback).
> `--format json` prints a deterministic JSON object
> `{"replayed": bool, "disposition": <disposition doc>, "ack": <ack doc>}`
> (indent 2, `allow_nan=False`, LF) plus the artifact paths inside the docs;
> `md` prints a concise summary (disposition_id, decision, destination, actor,
> recorded_at, record_sha256, disposition/envelope/ack paths, and a `replay:`
> line when replayed). A replay through the CLI exits 0 with the replay note.
> `decide` returns the ack/result dict from the Python API
> (`disposition.decide(...)`) carrying at least `replayed`, `disposition`,
> `ack`.
>
> **D7 — docs + version.** Update `docs/HARVEST_HANDOFF.md` (§4.1f decision
> semantics + §6 record note) to document that the sealed `attempt_record.json`
> stays immutable and the CA persists the architect's ruling via
> `corpus-architect decide` as `architect_decision.json` +
> `architect_decision.ack.json` + the outbox envelope, validating the composed
> record against the existing schema and rule (f). No other docs change.
> Version **0.10.0** in `pyproject.toml` and `corpus_architect/__init__.py`
> (drift pin). No schema change.
>
> **D8 — tests, battery, fences, falsification.**
> New `tests/test_disposition.py` covering: D1 validation matrix (missing dirs,
> unsealed attempt, corrupt/key-mismatched seal, tampered record sha mismatch,
> invalid record schema, payload mismatch); D2 outcomes (non-pass-to-architect
> refused; submit with `approved_datasets: []` refused; submit with non-empty
> accepted; return-for-archival with `[]` accepted; bad decision/actor/reason
> types/bounds; composed-record schema validation); D3 document exact fields,
> hashes, contributors, package pins, optional policy pins present/absent,
> sealed record+seal bytes unchanged, LF/CR=0; D4 outbox default + custom,
> envelope byte-identical to disposition, ack exact fields/hashes; D5 replay
> zero-write (existing bytes/mtimes unchanged, no duplicate envelope),
> missing-envelope/missing-ack self-heal, corrupt envelope/ack bounded error,
> conflicting decision/reason/actor refused with no mutation; D6 CLI md/json,
> replay note, exit codes, bounded one-line errors, decide without
> `--license-policy`/request load; end-to-end trace on a sealed
> pass-to-architect attempt with a non-empty `approved_datasets` (submit) and a
> second sealed attempt (return-for-archival), asserting the returned JSON is
> the acknowledged disposition tied to the package hashes; D7 version pin/doc
> check; **five copy-based falsification mutants** as committed pytest probes
> (throwaway `tmp_path` copies like `test_lifecycle.py`'s probe; pristine
> control green; mutants killed by the intended test, not SyntaxError):
> (a) mutate/rewrite the sealed record during decide; (b) allow `submit` with
> empty `approved_datasets`; (c) rewrite/duplicate the envelope on identical
> replay; (d) accept/overwrite a conflicting disposition; (e) skip the seal's
> `record_sha256` verification. All 455 prior tests stay green (no weakening).
> pyflakes 0; version 0.10.0; both schemas compile; fences byte-identical;
> Harvester clean; CR=0.

---

## 3. Expected file set

- New: `corpus_architect/disposition.py`, `tests/test_disposition.py`,
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`.
- Modified: `corpus_architect/cli.py`, `corpus_architect/errors.py`,
  `corpus_architect/__init__.py`, `pyproject.toml`, `docs/HARVEST_HANDOFF.md`.
- `tests/test_cli_wrapper.py` helper additions only if strictly needed (additive).
- Fenced: `schemas/` byte-identical, other docs/fixtures/README/LICENSE, the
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

Leave the tree dirty. Write `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`
and end it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION — Project Architect disposition persistence + acknowledged transport
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: e1897c5
HEAD_AT_RETURN: <git rev-parse --short HEAD; unchanged — no commits>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.10.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 .. D8          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) mutate sealed record on decide — KILLED by <test> | SURVIVED
  - (b) submit with empty approvals — KILLED by <test> | SURVIVED
  - (c) duplicate/rewrite envelope on replay — KILLED by <test> | SURVIVED
  - (d) accept conflicting disposition — KILLED by <test> | SURVIVED
  - (e) skip seal record_sha256 check — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

TURN BUDGET: read the relevant files first (errors.py, cli.py, lifecycle.py
lock/seal/status helpers, request.py validate_attempt_record, configgen.py,
loop.py record/package shape, tests/test_lifecycle.py helpers); edit in small
steps; run `python -m pytest tests/test_disposition.py -q` / `-k` subsets while
iterating; run the full suite ONCE at the end (~70 s); write the report and
return block before running out of turns. Do not poll long commands.
