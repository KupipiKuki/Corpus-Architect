# Database finalization — G1 (license policy application) + G2 (request lifecycle) — design record

**Status:** SIGNED OFF — owner direction 2026-12-17 ("Lets move through G1 and
G2"). The agreement rows in `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`
and the G1/G2 design choices in §2 are approved; dispatched in sequence: G1
(`DBF-G1-POLICY`) then G2 (`DBF-G2-LIFECYCLE`).

**Baselines:** Corpus Architect `ced76ba` (v0.7.0), Dataset Harvester `e6daa72`
(v0.10.0-exec1c; the agreement handoff committed at `0294cff`). The agreement
handoff at `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` is the
authority; this record designs the first two implementation tasks (G1, G2). G3
(Project Architect caller / final disposition), G4 (whole-view release gate) and
G5 (evidence/locking/rollback operating rule) remain separate follow-ups.

---

## 1. Verified baseline (2026-12-16)

| Handoff claim | Evidence (read-only verification) |
|---|---|
| G1: CA creates a separate Harvester DB per attempt; no license decisions applied | `corpus_architect/configgen.py:140` writes `state_db: <attempt_dir>/harvester_state.db`; `loop.py` runs harvest → `export_check` (:232) → `evaluate_criteria` (:239) → `dataset_approvals` (:242) with no `--decide-license` step. Live passing attempts: 4 `REVIEW / LICENSE_MISSING` contributors, `approved_datasets: []`. |
| G2: request tombstones are per-attempt local markers; CA has no request-level status | Live SQLite `request_tombstones` for `REQ-2026-12-15-002`: attempt-1 DB and attempt-3 DB retain `(REQ-2026-12-15-002, opened_at)`, attempt-4 DB (terminal) is empty. Each attempt has its own state DB (`attempt-<n>/harvester_state.db`). CA has no request-level status file; `loop.py` only appends lessons and clears the tombstone when terminal (`:388-392`). |
| G3/G4/G5 supporting | `architect_decision` exists only as a schema property (no CA code/CLI); live `pass-to-architect` with `approved_datasets: []` and export-check exit 3; generated `categories.yaml` contains `api_key: …` in plaintext; record/lessons/invocation writes are separate. |

Harvester contract relied on (already shipped, no production change expected for
G1/G2):

- `--decide-license DATASET --decision allow|block --decision-sha REVISION
  --decided-by WHO --decision-note NOTE --category CAT --config CFG` (one action
  lever; lock-guarded; idempotent) writes `license_decisions(dataset_id, category,
  sha, decision, decided_by, decided_at, note)` where `sha` is the staging
  sha-key = the dataset revision (40-hex; `_dataset_sha_key`).
- Export gate (`--export-check` report `contributors[]` entries carry
  `dataset_id, category, revision, rows, views, verdict, reason, state_license,
  state_status`); a decision row with `allow` → `verdict ALLOWED`, `reason
  DECISION_ALLOW`; `block` → `verdict BLOCKED`, `reason DECISION_BLOCK`; the
  decision wins over policy; decision lookup is exact `(dataset_id, category,
  sha)`.
- `--list-requests` (one action lever, `--config CFG`) prints
  `OPEN REQUESTS (n):` / `REQUEST <id> opened_at=<ts>` or `No open request
  tombstones - the harvester holds no open requests.` (verified live on
  attempt-3: open; attempt-4: absent).
- `--clear-request <id>` (one action lever) deletes the local tombstone row;
  idempotent.

---

## 2. Owner sign-off needed before dispatch

The owner signs the four agreement rows in the Harvester handoff. For G1/G2 the
specific design choices to confirm or amend:

**G1**
1. `--license-policy PATH` is an **explicit operator path only** (no default, no
   env fallback; absent = current behavior unchanged).
2. Snapshot format + strict validation (§3.1); `scope` must be
   `private-internal` for this rollout (public promotion stays a separate owner
   decision).
3. Pre-export sequence: harvest → **discovery `export-check`** → apply matching
   decisions via `--decide-license` → **final `export-check`** → evaluate that
   final report. Absent snapshot keeps today's single `export-check`.
4. Conflict/partial/verification failure **blocks finalization**: a bounded
   `LicensePolicyError`, receipt written, no attempt record/route/seal; caller
   reconciles and retries the same attempt key.
5. Receipt artifact: `license_policy_receipt.json` in the attempt dir + frozen
   snapshot copy `license_policy.snapshot.yaml` + additive lessons
   `license_policy` block. **No attempt-record schema change** (schemas fenced).

**G2**
6. Request-level status file: `<request_dir>/request_status.json` (authoritative;
   CA-owned); attempt seal: `attempt-<n>/attempt_seal.json` (durable completion
   point).
7. Status vocabulary: `open` / `closed`; close reasons `terminal:<outcome>` and
   `abandoned`; a terminal outcome closes the request; a non-terminal outcome
   leaves it open.
8. Attempt key `(request_id, attempt)`; canonical payload fingerprint (§4.2).
   Identical retry of a sealed attempt replays it; a conflicting payload is
   refused; a valid unsealed record is recovered (finalized) without re-harvest;
   an incomplete attempt with the same payload is re-run.
9. Caller authorization (`--actor` + `--authorize-attempt REASON`) is required
   for any new attempt beyond the first existing attempt and for any run on a
   closed request (which reopens it with an authorization event).
10. New CLI subcommands `status`, `abandon`, `reconcile`; `run` gains `--actor`
    and `--authorize-attempt`.
11. Legacy reconciliation uses only the Harvester supported paths
    (`--list-requests` read probe, `--clear-request` to close), never direct
    SQLite access; `--close-local-markers` only for a closed request, with
    actor+reason.
12. Docs language update in `docs/DESIGN_CLI_WRAPPER_V1.md`, `docs/CONTRACT.md`
    and `docs/HARVEST_HANDOFF.md` (tombstones are attempt-local markers; CA owns
    request status).

Recommended sequencing: **G1 first, then G2** (G2's seals/lifecycle wrap the
G1-extended `run_attempt`; both touch `loop.py`).

---

## 3. G1 design — `DBF-G1-POLICY`

**Repo:** Corpus Architect (Harvester read-only; no Harvester production change).

### 3.1 Snapshot format (`--license-policy PATH`)

YAML or JSON mapping (strict; unknown keys rejected at every level; all values
strings unless noted; bounded lengths in parentheses):

```yaml
snapshot_id: "F6-private-internal-2026-12-16"   # (120) unique id
scope: "private-internal"                        # the ONLY accepted scope this rollout
approved_by: "owner"                             # (120)
approved_at: "2026-12-16"                        # ISO-8601 date/datetime
approval_reference: "qa_qc/cycle_log.md#F6"      # (300) evidence reference
entries:                                         # non-empty list
  - dataset_id: "MatrixStudio/Codeforces-Python-Submissions"   # (300)
    category: "python"                           # (120)
    revision: "5e8f3f770e93aecd82fd7149dfe98fbb64e5395f"       # ^[0-9a-f]{40}$ ONLY
    decision: "allow"                            # allow | block
    reviewer: "owner"                            # (120)
    rationale: "F6 private/internal acceptance"  # (500)
    evidence_reference: "qa_qc/cycle_log.md#F6"  # (300)
```

Validation (`license_policy.load_policy_snapshot(path) -> dict` + source sha256):
missing/unreadable → bounded `LicensePolicyError`; wrong types/unknown keys/
empty strings; `scope != "private-internal"`; `revision` not a concrete 40-hex
git revision (no wildcard, prefix, `unknown` sentinel); duplicate
`(dataset_id, category, revision)`; `decision` outside `{allow, block}`;
oversized fields. The snapshot is frozen into the attempt dir as
`license_policy.snapshot.yaml` (exact bytes) with its sha256 in the receipt.

### 3.2 CLI + run flow

- `corpus-architect run --license-policy PATH` (explicit only). `cli.main`
  validates the snapshot **before** `run_attempt` (invalid snapshot → bounded
  error, no workspace, no invocation). `run_attempt` gains a keyword-only
  `license_policy: Mapping | None = None` (the resolved snapshot + path/sha).
- **Without** a snapshot: byte-identical behavior today (one `export-check`).
- **With** a snapshot (after harvest exit 0, before evaluation):
  1. **Discovery:** run `export_check` (existing runner call) → load the
     discovery report → copy it to `<output_dir>/export_gate_report.discovery.json`
     (evidence; the final report still lands at `export_gate_report.json`).
     Contributors = the discovery report's contributors for the request category
     (each has `dataset_id, category, revision, verdict, reason, rows, views`).
  2. **Match** each snapshot entry to a contributor by exact
     `(dataset_id, category, revision)`:
     - no contributor matches → `unmatched` (never applied; no CLI call; **not** a
       failure — the snapshot may cover sources absent from this attempt);
     - contributor matches:
       - discovery verdict is decision-derived (`ALLOWED/DECISION_ALLOW` =
         existing allow; `BLOCKED/DECISION_BLOCK` = existing block): same as the
         snapshot → `already_applied` (no CLI call); different → `conflict`
         (block-finalization condition);
       - otherwise → invoke the Harvester one-action CLI:
         `[python, harvester, "--config", config_path, "--category", category,
         "--decide-license", dataset_id, "--decision", decision,
         "--decision-sha", revision, "--decided-by", reviewer,
         "--decision-note", note]`
         with deterministic bounded
         `note = "scope=private-internal; policy=<snapshot_id>; evidence=<evidence_reference>; rationale=<rationale>"`
         (≤ 1000 chars). exit 0 → `applied`; non-zero → `apply_failed`
         (block-finalization condition). Each call is a separate rail entry
         (phase `decide-license`, argv, exit_code, started, elapsed_s).
     - contributors with no snapshot entry → `unlisted` (untouched; stay
       unresolved per the gate — never auto-allowed).
  3. **Final check:** run `export_check` again → load the final report. Verify
     every `applied`/`already_applied` key: final contributor verdict/reason ==
     `ALLOWED/DECISION_ALLOW` for `allow`, or `BLOCKED/DECISION_BLOCK` for `block`.
     Mismatch → `verify_failed` (block-finalization condition).
  4. **No block condition** → proceed with the existing evaluation/routing on the
     final report (a `block` decision yields a BLOCKED contributor → mechanical
     fail → accepted false, exactly the existing gate semantics). The receipt and
     lessons block are written; the record is built/persisted as today (schemas
     fenced; no new record field).
  5. **Any block condition** (`conflict`, `apply_failed`, `verify_failed`) → write
     the receipt (partial outcomes) + snapshot copy + rail, then raise a bounded
     `LicensePolicyError` (a `CorpusArchitectError`) **before** building/
     validating/persisting `attempt_record.json`: the attempt is not finalized
     (no record, no seal, exit 1, one bounded `error:` line). Reconciliation:
     fix the snapshot/DB conflict, re-apply the corrected decision via the
     supported `--decide-license` path if needed, then retry the same attempt key
     (identical payload; the fresh discovery report now shows `already_applied`
     for the corrected decision).

### 3.3 Receipt + lessons

`<attempt_dir>/license_policy_receipt.json` (atomic, UTF-8/LF,
`allow_nan=False`): `schema_version: 1`, `snapshot_id`, `snapshot_path`,
`snapshot_sha256`, `scope`, `approved_by`, `approved_at`, `approval_reference`,
`frozen_snapshot_path` (`license_policy.snapshot.yaml`), `generated_config_path`,
`state_db` (the generated config's `state_db` value — the exact target DB),
`discovery_report_path` + sha256, `final_report_path` + sha256 (null if the flow
stopped before the final check), `ca_version`, `generated_at`, `status`
(`applied` | `blocked`), `entries` (per snapshot entry: `dataset_id, category,
revision, decision, outcome` in
`applied|already_applied|unmatched|conflict|apply_failed|verify_failed`,
`cli_exit_code`, `final_verdict`, `final_reason`), `contributors` (discovery
inventory: id/category/revision/verdict/reason), `counts` (applied,
already_applied, unmatched, unlisted, conflict, apply_failed, verify_failed).
The lessons entry gains an additive
`license_policy: {snapshot_id, scope, applied, already_applied, unmatched,
unlisted, receipt}` block (success path only; the block path has no record/lessons
entry).

### 3.4 G1 fences / expected files

- New: `corpus_architect/license_policy.py`; `tests/test_license_policy.py`;
  coder/QAQC/auditor reports.
- Modified: `corpus_architect/loop.py`, `corpus_architect/cli.py`,
  `corpus_architect/runner.py` (new `decide_license` helper),
  `corpus_architect/errors.py` (`LicensePolicyError`), `pyproject.toml` +
  `corpus_architect/__init__.py` (0.8.0), `tests/test_cli_wrapper.py` (flow
  helpers only if needed).
- Fenced: `schemas/` (byte-identical), `docs/`, fixtures, README/LICENSE, the
  Harvester repo, existing docs.

---

## 4. G2 design — `DBF-G2-LIFECYCLE`

**Repo:** Corpus Architect (docs updates in this repo; Harvester read-only, no
production change).

### 4.1 Request status store (`<request_dir>/request_status.json`)

Atomic write (temp + `os.replace`), UTF-8/LF, `allow_nan=False`; strict
validation on read (corrupt/invalid → bounded `LifecycleError`, never guessed):

```json
{
  "schema_version": 1,
  "request_id": "REQ-2026-12-15-002",
  "category": "python",
  "status": "open",
  "opened_at": "2026-12-16T02:29:00Z",
  "updated_at": "2026-12-16T02:40:50Z",
  "closed_at": null,
  "close_reason": null,
  "closed_by_attempt": null,
  "closed_by_actor": null,
  "close_note": null,
  "attempts": {
    "1": {"attempt": 1, "state": "sealed", "legacy": false,
          "sealed_at": "2026-12-16T02:40:50Z", "outcome": "refine",
          "terminal": false, "record_sha256": "...", "payload_sha256": "...",
          "record_path": "attempt-1/attempt_record.json"}
  },
  "authorizations": [
    {"attempt": 2, "actor": "owner", "reason": "...",
     "authorized_at": "2026-12-16T02:45:00Z"}
  ],
  "history": [
    {"event": "closed", "at": "...", "reason": "terminal:pass-to-architect",
     "attempt": 1},
    {"event": "reopened", "at": "...", "actor": "owner", "reason": "..."}
  ]
}
```

- `status`: `open` (new request, after a non-terminal attempt, or reopened by an
  authorization) or `closed` (after a terminal attempt — `close_reason:
  "terminal:<outcome>"`, `closed_by_attempt: n` — or explicit abandon —
  `close_reason: "abandoned"`, `closed_by_actor`, `close_note`).
- `request_status.request_id` must equal the incoming request's `request_id`; a
  mismatch is a bounded `LifecycleError` (conflicting request id for the dir).

### 4.2 Payload fingerprint and attempt key

- Attempt key = `(request_id, attempt)` as resolved by `resolve_dirs`
  (`attempt-<n>` under the request dir).
- `payload_sha256 = sha256(json.dumps(payload, sort_keys=True,
  separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()` where
  `payload` is the request mapping as issued (the object written to
  `request.json`). Pinned by tests (key order/whitespace independent; any value
  change alters the hash).

### 4.3 Attempt seal (`<attempt_dir>/attempt_seal.json`)

Atomic write and **exclusive creation** (never overwrite an existing seal):
`{schema_version: 1, request_id, attempt, sealed_at, outcome, terminal,
record_sha256, payload_sha256, record_path}`; `record_sha256` is the sha256 of
the exact `attempt_record.json` bytes. The seal is the durable completion point.

### 4.4 Run flow (`run_attempt` + CLI `--actor`, `--authorize-attempt`)

1. **Lock:** acquire a per-request advisory lock on `<request_dir>/.request.lock`
   for the whole run (Windows `msvcrt.locking`, POSIX `fcntl.flock`; blocking
   with a bounded timeout, e.g. 60 s; timeout → bounded `LifecycleError` "request
   busy"). The OS releases it on crash. This serializes duplicate invocations of
   the same attempt/request.
2. **Seal check** for `(request_id, attempt)`:
   - Seal present: compute `payload_sha256`.
     - equal → **replay**: verify `attempt_record.json` exists, its sha256 equals
       the seal's `record_sha256`, and it validates; ensure `request_status.json`
       reflects the seal (idempotent update if missing/stale); return the existing
       record (no new invocations/lessons/writes; rail = existing
       `invocations.json` if present); CLI exit 0 with a replay note.
     - different → **conflicting payload refused**: bounded `LifecycleError`, exit
       1, no mutation.
     - record missing/corrupt/hash-mismatch → bounded `LifecycleError` (sealed
       record integrity failure; never silently re-run).
   - No seal:
     - attempt dir has `request.json` (or a record) whose payload fingerprint
       differs from incoming → bounded `LifecycleError` conflicting payload, exit
       1, no mutation.
     - valid `attempt_record.json` exists whose `handoff` matches the incoming
       payload and it validates → **recovery**: run the idempotent finalization
       tail (§4.5) on that record (no re-harvest), return it.
     - otherwise (fresh or incomplete attempt): **authorization check** — if
       `request_status.json` exists and (status is `closed` OR the attempt number
       is not an existing key in `attempts` and there is at least one prior
       attempt) → require `--actor ACTOR` + `--authorize-attempt REASON`; missing
       → bounded `LifecycleError` "caller authorization required for another
       attempt" (exit 1, no mutation). Provided → append an `authorizations`
       entry; if the request was closed, reopen (`status: open`, append a
       `reopened` history event, clear `closed_*`). First attempt of a new
       request needs no authorization.
       Then execute the existing attempt steps. The rail is persisted
       **incrementally**: after each invocation append to the rail and rewrite
       `invocations.json` atomically (so an interrupted run keeps its rail).
3. **Finalization tail** (normal completion and recovery; idempotent):
   a. validate the record (`validate_attempt_record`);
   b. if a seal already exists (should not under the lock) → replay/conflict per
      step 2;
   c. write `attempt_record.json` atomically (only if no seal exists);
   d. **lessons idempotent**: build the entry; if `lessons_learned.jsonl` already
      has an entry for this request/attempt with `recorded_at ==
      record.verdict.decided_at` (and equal outcome/verdict summary) → skip;
      else append once;
   e. ensure `invocations.json` final write (if absent on a legacy recovery, write
      the current rail list);
   f. if outcome is terminal and the rail has no `clear-request` entry for this
      attempt → invoke `runner.clear_request` (supported path, idempotent) and
      append the rail entry;
   g. write `attempt_seal.json` (exclusive; record sha256, payload sha256,
      outcome, terminal, sealed_at);
   h. update `request_status.json` atomically: `attempts["<n>"] = {state:
      "sealed", legacy: false, ...}`; if terminal → `status: "closed"`,
      `closed_at`, `close_reason: "terminal:<outcome>"`,
      `closed_by_attempt: n`; else keep `status: "open"`; initialize
      `opened_at` on first write; append history events on transitions.

### 4.5 CLI surface (`cli.py`)

- `run` gains `--actor ACTOR` and `--authorize-attempt REASON` (used per §4.4).
- `corpus-architect status --request-dir DIR [--format md|json]` (read-only): prints
  request status, attempts (state/sealed/outcome/terminal/legacy), authorizations,
  and whether `tombstone_reconciliation.json` exists. If `request_status.json` is
  absent: derived view + a note to run `reconcile`; exit 0; bounded error on a bad
  dir/status.
- `corpus-architect abandon --request-dir DIR --actor ACTOR --reason REASON`:
  only on an existing **open** request (bounded error if closed/missing/status
  absent); sets `status: "closed"`, `close_reason: "abandoned"`, `closed_at`,
  `closed_by_actor`, `close_note`, history event; atomic; exit 0.
- `corpus-architect reconcile --request-dir DIR --harvester PATH
  [--adopt-legacy] [--close-local-markers --actor ACTOR --reason REASON]` (§4.6).

### 4.6 Reconciliation (`reconcile`) and legacy adoption

- For every `attempt-<n>` dir under the request dir:
  - read `attempt_record.json` (valid? outcome/terminal), `attempt_seal.json`
    (present?), `request.json` (payload sha);
  - **probe the local Harvester tombstone via the supported CLI only**:
    `[python, harvester, "--config", <attempt_dir/categories.yaml>,
    "--list-requests"]` with cwd = the CA process cwd (the generated config's
    paths are relative to it), capturing output and parsing `REQUEST <id>
    opened_at=<ts>` (or "No open request tombstones") → `local_tombstone:
    open|absent|unknown` (`unknown` when the config is missing or the CLI fails),
    recording `opened_at`, exit code and the trimmed output. The CA never opens
    the Harvester SQLite file directly.
- `--adopt-legacy` (for requests lacking `request_status.json`): create
  `request_status.json` from the attempt records (attempts `state:
  "legacy_unsealed"` → then sealed through §4.3/§4.5's tail: a valid legacy
  record is sealed; lessons skipped when the matching entry already exists;
  terminal attempts close the request, `closed_by_attempt` = the latest terminal
  attempt; non-terminal → open). Invalid/absent records stay recorded but
  unsealed (`record_valid: false`), attempt status reported in the receipt.
  Without `--adopt-legacy`, `reconcile` only writes the reconciliation receipt
  (read-only otherwise).
- `--close-local-markers` (requires `--actor` + `--reason`, and the request-level
  status must be `closed` — existing or adopted — else bounded error): for each
  attempt whose probed `local_tombstone == "open"`, invoke the supported
  `[python, harvester, "--config", <attempt config>, "--clear-request",
  request_id]`; record `{attempt, argv, exit_code, elapsed_s, actor, reason,
  acted_at, post_state}`. Non-zero exit → record and exit 1 with a bounded error
  naming the attempt/rc. Only the supported CLI path is used.
- Write `<request_dir>/tombstone_reconciliation.json` (atomic, UTF-8/LF,
  `allow_nan=False`): `schema_version: 1`, `request_id`, `generated_at`,
  `harvester_path`, `ca_version`, `request_status_after` (status/attempts),
  `attempts` (`attempt, config_path, record_valid, record_outcome, terminal,
  sealed, local_tombstone, opened_at, list_requests_exit_code, listed_via`),
  `close_actions`, `adopt_legacy` bool, `operator: {actor, reason}`.

### 4.7 Documentation language update

- `docs/DESIGN_CLI_WRAPPER_V1.md`: update §3 step 12 and the D4 paragraph
  (~:110-112) — the Harvester tombstone is an **attempt-local** marker; the
  request-level lifecycle is the CA `request_status.json` + attempt seals;
  request continuation is tracked by CA status; remove "The tombstone stays open
  across attempts of a continuing request".
- `docs/CONTRACT.md` (~:199): the Harvester keeps a per-attempt local request
  marker in each attempt's state DB; the authoritative request-level status is
  owned by the Corpus Architect.
- `docs/HARVEST_HANDOFF.md` (~:421): same clarification wherever it calls the
  tombstone the request-state authority.

### 4.8 G2 fences / expected files

- New: `corpus_architect/lifecycle.py`; `tests/test_lifecycle.py`;
  coder/QAQC/auditor reports.
- Modified: `corpus_architect/loop.py`, `corpus_architect/cli.py`,
  `corpus_architect/errors.py` (`LifecycleError`), `pyproject.toml` +
  `corpus_architect/__init__.py` (0.9.0), `tests/test_cli_wrapper.py` (shared
  harness helpers only if needed), the three docs in §4.7.
- Fenced: `schemas/` (byte-identical), fixtures, README/LICENSE, the Harvester
  repo.

---

## 5. Acceptance themes (detail in the coder handoffs)

- **G1:** exact-key matching only; unknown revision/unlisted contributor stays
  unresolved; `block` decision wins (`BLOCKED/DECISION_BLOCK`); conflict/partial/
  verify failure blocks finalization with a bounded error and receipt; absence of
  the snapshot changes nothing; the receipt and frozen snapshot pin the exact DB
  and reports; lessons `license_policy` block; no schema change; version 0.8.0.
- **G2:** request status open/closed; terminal closes the request; non-terminal
  stays open; sealed attempt replay (identical payload) and refusal (conflicting
  payload); recovery of a valid unsealed record without re-harvest; incomplete
  attempt re-run; authorization required for new attempts and closed requests;
  abandon; status CLI; reconcile via the Harvester supported paths only; legacy
  adoption + local-marker closure only for closed requests with actor/reason;
  no duplicate lessons/publication; docs language updated; version 0.9.0.
- Each task runs the full cycle (coder → QAQC → auditor) with executable probes
  and copy-based mutants, per the established protocol.

---

## 6. Follow-ups (not in G1/G2)

- **G3** Project Architect caller + `architect_decision` persistence + downstream
  acknowledgement/transport (owner/CA).
- **G4** whole-view release gate (Harvester + release operator).
- **G5** evidence/locking/rollback operating rule, config-secret redaction (the
  generated `categories.yaml` currently carries `api_key`), frozen evidence.
- Optional Harvester contract-pin task for the orchestrated `--decide-license`
  combos if QAQC finds an uncovered CLI case (no production change expected).
