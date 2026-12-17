# Coder Handoff — `DBF-G2-LIFECYCLE` (iteration 1, DRAFT — awaiting owner sign-off)

> **STATUS: DRAFT.** Do not dispatch until the owner signs the agreement rows in
> `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` and the G2
> design choices in `docs/DESIGN_DATABASE_FINALIZATION.md` §2. **Sequenced after
> `DBF-G1-POLICY`** (G2's base is the G1 task commit; the design-time code
> baseline is `ced76ba`, v0.7.0; G1 bumps to 0.8.0, G2 to 0.9.0).
>
> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (Harvester `e6daa72` / handoff `0294cff`,
> READ-ONLY)
> **Working tree at issue:** CLEAN
> **Task:** G2 — explicit CA-owned request-level status, attempt seals and
> `(request_id, attempt)` keying with replay/recovery/conflict refusal, caller
> authorization for new attempts, an `abandon` command, and a reconciliation
> receipt over the Harvester's supported CLI paths; update the wrapper design
> language so tombstones are documented as attempt-local markers.

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter, or the roster's
current primary coder). Implement exactly **one** task: the G2 lifecycle layer and
its tests/docs. You do not verify your own work — an independent QAQC pass
follows.

Rules: no schema change (`schemas/` byte-identical); only the three named docs in
§L8 change; fixtures/README/LICENSE unchanged; the Harvester repo is READ-ONLY;
no new dependencies (stdlib: `msvcrt`/`fcntl`, `hashlib`, `json`, `os`); no
commits; UTF-8/LF (CR=0); tests offline (fake-harvester `_Harness` extended for
`--list-requests`/`--clear-request` fixtures or a new stub); never write the
checkout's state/output dirs; no duplicate lessons/publication.

---

## 2. Acceptance criteria (verbatim — each needs named evidence)

> **L1 — request status store.** New `corpus_architect/lifecycle.py` owning
> `<request_dir>/request_status.json` (atomic temp+`os.replace`, UTF-8/LF,
> `allow_nan=False`) and a bounded `LifecycleError(CorpusArchitectError)` in
> `errors.py`. Shape: `schema_version: 1`, `request_id`, `category`,
> `status: "open"|"closed"`, `opened_at`, `updated_at`, `closed_at`,
> `close_reason` (`null` | `"terminal:<outcome>"` | `"abandoned"`),
> `closed_by_attempt`, `closed_by_actor`, `close_note`, `attempts` (map
> attempt-string → `{attempt, state: "sealed"|"legacy_unsealed", legacy: bool,
> sealed_at, outcome, terminal, record_sha256, payload_sha256, record_path}`),
> `authorizations` (list of `{attempt, actor, reason, authorized_at}`), `history`
> (list of `{event: "closed"|"reopened", at, reason, attempt, actor?}`). Strict
> validation on read (unknown/wrong-type/missing fields → bounded
> `LifecycleError`; never guess). `request_status.request_id` must equal the
> incoming request's `request_id` (mismatch → bounded `LifecycleError`).
>
> **L2 — payload fingerprint + attempt key.** Attempt key =
> `(request_id, attempt)` from `resolve_dirs` (`attempt-<n>`). Define
> `payload_sha256 = sha256(json.dumps(payload, sort_keys=True,
> separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()` where
> `payload` is the request mapping as issued (the object written to
> `request.json`). Pinned by tests: key order/whitespace independent; any value
> change (including a nested one) alters the hash.
>
> **L3 — attempt seal.** `<attempt_dir>/attempt_seal.json` atomic and **exclusive
> creation** (a seal is never overwritten): `{schema_version: 1, request_id,
> attempt, sealed_at, outcome, terminal, record_sha256, payload_sha256,
> record_path}`; `record_sha256` = sha256 of the exact `attempt_record.json` bytes.
> The seal is the durable completion point.
>
> **L4 — run flow.** `run_attempt` gains keyword-only lifecycle hooks/params and
> `cli.py` `run` gains `--actor ACTOR` and `--authorize-attempt REASON`.
> `run_attempt` (and the replay/abandon/reconcile helpers) acquires a per-request
> advisory lock on `<request_dir>/.request.lock` for the run (Windows
> `msvcrt.locking`, POSIX `fcntl.flock`; bounded wait, e.g. 60 s; timeout →
> bounded `LifecycleError` "request busy"; OS releases on crash). Then:
> 1. **Seal present** for the key: equal payload sha → **replay**: verify
>    `attempt_record.json` exists, sha256 == `seal.record_sha256`, validates;
>    ensure `request_status.json` reflects the seal (idempotent update if
>    missing/stale); return the existing record (no new invocations/lessons/writes;
>    `rail` = existing `invocations.json` if present); CLI exit 0 with a replay
>    note. Different payload → bounded `LifecycleError` "conflicting payload for
>    (request_id, attempt)", exit 1, no mutation. Missing/corrupt/mismatched
>    record → bounded `LifecycleError` (sealed-record integrity failure; never
>    re-run).
> 2. **No seal:** an existing `request.json`/record for this attempt key with a
>    different payload fingerprint → bounded `LifecycleError` conflicting
>    payload, exit 1, no mutation. A valid `attempt_record.json` whose `handoff`
>    matches the incoming payload → **recovery**: run the idempotent
>    finalization tail (§L5) on that record without re-harvest. Otherwise (fresh
>    or incomplete attempt): **authorization check** — if `request_status.json`
>    exists and (status is `closed` OR this attempt number is not an existing key
>    in `attempts` while at least one attempt exists) → require `--actor ACTOR` +
>    `--authorize-attempt REASON`; missing → bounded `LifecycleError` "caller
>    authorization required for another attempt", exit 1, no mutation; provided
>    → append an `authorizations` entry; if the request was closed, reopen
>    (`status: "open"`, history `reopened`, clear `closed_*`). The first attempt
>    of a new request needs no authorization. Execute the existing loop steps;
>    persist the rail **incrementally** (after each invocation append to the rail
>    and rewrite `invocations.json` atomically).
>
> **L5 — idempotent finalization tail** (normal completion and recovery):
> (a) validate the record; (b) if a seal now exists → replay/conflict per L4;
> (c) write `attempt_record.json` atomically only if no seal exists;
> (d) **lessons idempotent**: build the entry; if `lessons_learned.jsonl` already
> has an entry for this request/attempt with `recorded_at ==
> record.verdict.decided_at` (and equal outcome/verdict summary) → skip; else
> append once; (e) ensure `invocations.json` has the final rail list (if absent on
> a legacy recovery, write the current list; never duplicate entries for the same
> invocation); (f) if the outcome is terminal and the rail has no `clear-request`
> entry for this attempt → invoke `runner.clear_request` (supported path,
> idempotent) and append the rail entry; (g) write `attempt_seal.json`
> (exclusive; §L3); (h) update `request_status.json` atomically:
> `attempts["<n>"]` = sealed entry; terminal → `status: "closed"`, `closed_at`,
> `close_reason: "terminal:<outcome>"`, `closed_by_attempt: n` (history `closed`
> event); non-terminal → keep `status: "open"`; initialize `opened_at` on first
> write; `updated_at`. A crash after (g) before (h) self-heals on the next replay
> (status moved from the seal).
>
> **L6 — CLI subcommands + flags.** `run --actor/--authorize-attempt` (L4).
> `corpus-architect status --request-dir DIR [--format md|json]` (read-only: request
> status, attempts/seals/legacy/outcomes, authorizations, whether
> `tombstone_reconciliation.json` exists; if `request_status.json` absent →
> derived view + note to run `reconcile`; exit 0; bounded error on bad
> dir/status). `corpus-architect abandon --request-dir DIR --actor ACTOR --reason
> REASON`: only on an existing open request (bounded error if closed/missing/
> status absent); sets `status: "closed"`, `close_reason: "abandoned"`,
> `closed_at`, `closed_by_actor`, `close_note`, history event; atomic; exit 0.
> `corpus-architect reconcile --request-dir DIR --harvester PATH
> [--adopt-legacy] [--close-local-markers --actor ACTOR --reason REASON]` (§L7).
>
> **L7 — reconciliation (supported Harvester paths only).**
> `reconcile` walks `attempt-<n>` dirs; reads each `attempt_record.json`
> (valid? outcome/terminal), `attempt_seal.json`, `request.json`; probes the
> local Harvester tombstone **only via the supported CLI**:
> `[python, harvester, "--config", <attempt_dir/categories.yaml>,
> "--list-requests"]` with cwd = the CA process cwd (config paths are relative to
> it), capturing output and parsing `REQUEST <id> opened_at=<ts>` (or "No open
> request tombstones") → `local_tombstone: open|absent|unknown` (`unknown` when
> config missing/CLI fails), recording opened_at, exit code, trimmed output.
> **Never open the Harvester SQLite file directly.**
> `--adopt-legacy` (requests lacking `request_status.json`): create
> `request_status.json` from the attempt records; seal every valid unsealed
> attempt via the §L5 tail (lessons skipped when the matching entry exists;
> terminal attempts close the request, `closed_by_attempt` = latest terminal
> attempt; non-terminal → open); invalid/absent records are recorded but left
> unsealed (`record_valid: false`). Without `--adopt-legacy`: receipt only
> (read-only otherwise).
> `--close-local-markers` (requires `--actor` + `--reason`; request-level status
> must be `closed` — existing or adopted — else bounded error): for each attempt
> whose probed `local_tombstone == "open"`, invoke the supported
> `[python, harvester, "--config", <attempt config>, "--clear-request",
> request_id]`; record `{attempt, argv, exit_code, elapsed_s, actor, reason,
> acted_at, post_state}`; non-zero → record and exit 1 with a bounded error naming
> the attempt/rc.
> Write `<request_dir>/tombstone_reconciliation.json` atomically (UTF-8/LF,
> `allow_nan=False`): `schema_version: 1`, `request_id`, `generated_at`,
> `harvester_path`, `ca_version`, `request_status_after`, `attempts` (attempt,
> config_path, record_valid, record_outcome, terminal, sealed, local_tombstone,
> opened_at, list_requests_exit_code, listed_via), `close_actions`, `adopt_legacy`,
> `operator: {actor, reason}`.
>
> **L8 — docs language update.** Update `docs/DESIGN_CLI_WRAPPER_V1.md` (§3 step
> 12 + D4 ~:110-112: the tombstone is an attempt-local marker; request-level
> lifecycle is CA `request_status.json` + attempt seals; remove "The tombstone
> stays open across attempts of a continuing request"), `docs/CONTRACT.md`
> (~:199: the Harvester's tombstone is a per-attempt local marker; the CA owns the
> authoritative request-level status), and `docs/HARVEST_HANDOFF.md` (~:421, the
> same clarification). No other doc change.
>
> **L9 — tests/battery/falsification/fences/version.** New
> `tests/test_lifecycle.py`: status store validation; payload fingerprint
> canonicalization; seal format/exclusive creation; replay (identical payload)
> and conflict refusal; sealed-record corruption refusal; recovery from a valid
> unsealed record (no re-harvest; lessons not duplicated; seal + status written);
> incomplete-attempt re-run; authorization required for a new attempt beyond the
> first and for a closed request (reopen recorded); first attempt needs none;
> abandon (open only) + closed refusal; incremental rail; idempotent lessons;
> lock serialization (two concurrent invocations: second waits/replays, no
> duplicate publication); `status`/`abandon`/`reconcile` CLI (md+json); reconcile
> with a fake-harvester stub for `--list-requests`/`--clear-request` (argv
> assertions; open/absent/unknown probe; adopt-legacy; close-local-markers
> allowed only for a closed request, requires actor/reason; probe never touches
> SQLite — e.g., assert no sqlite import/opening path in the reconcile module).
> Full prior suite green (including the G1 tests); pyflakes 0; both schemas
> compile; version **0.9.0** both literals + drift pin; CR=0; `schemas/`
> byte-identical; fixtures/README/LICENSE untouched; Harvester clean.
> Falsification on copies: (a) overwrite a sealed record on replay → test red;
> (b) accept a conflicting payload for an existing key → test red; (c) skip the
> authorization check on a closed request/new attempt → test red; (d) append a
> duplicate lessons entry on recovery → test red; (e) treat a valid unsealed
> record as terminal (no seal/recovery) → test red; (f) close a local marker via
> SQLite/direct instead of the Harvester CLI → test red; (g) allow
> `--close-local-markers` on an open request → test red.

---

## 3. Binding context

- Design record: `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §4 (G2 design),
  §5.
- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G2).
- CA code: `loop.py` (`resolve_dirs`, `run_attempt`, `_append_lessons`,
  `TERMINAL_OUTCOMES`, the G1-extended sequence), `cli.py` (subcommands
  `run`/`validate`/`lessons`; `build_parser`/`main`), `runner.py` (`invoke`,
  `open_request`, `harvest_with_retry`, `export_check`, `clear_request`),
  `errors.py`, existing tests (`tests/test_cli_wrapper.py` fake-harvester
  `_Harness`; `tests/test_judge.py`, `tests/test_refine.py`,
  `tests/test_feedback.py`, `tests/test_license_policy.py`).
- Live scratch references (read-only): `attempts/REQ-2026-12-15-002/attempt-{1,3,4}`
  (attempt-1 and attempt-3 local tombstones open; attempt-4 absent; attempts 1
  and 3 `refine`, attempt 4 `exhausted`), `attempts/REQ-2026-12-15-001/attempt-{1,2}`
  (terminal), `attempts/REQ-2026-12-15-003/attempt-1` (request-more, non-terminal,
  no clear). Their `categories.yaml` has relative `state_db`/`output_dir` paths
  resolved from the CA process cwd.
- Harvester supported paths (verified): `--list-requests` output
  (`OPEN REQUESTS (n):` / `REQUEST <id> opened_at=<ts>` / `No open request
  tombstones - the harvester holds no open requests.`), `--clear-request <id>`
  (idempotent). The CA never imports the Harvester and never opens its SQLite
  files.

---

## 4. Expected file set

- New: `corpus_architect/lifecycle.py`; `tests/test_lifecycle.py`;
  `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md`.
- Modified: `corpus_architect/loop.py`, `corpus_architect/cli.py`,
  `corpus_architect/errors.py` (`LifecycleError`), `pyproject.toml` +
  `corpus_architect/__init__.py` (0.9.0), `tests/test_cli_wrapper.py` (shared
  harness helpers only if needed), and ONLY the three docs in §L8.
- Fenced: `schemas/` (byte-identical), fixtures, README, LICENSE, all other
  docs, the Harvester repo.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain   # must stay CLEAN
```

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md` and end
it and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE — request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: <the G1 task commit (or ced76ba if sequenced first)>
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.9.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  L1 .. L9          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
DOCS_CHANGED:
  - <file:lines> — <the lifecycle language update>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) overwrite sealed record on replay — KILLED by <test> | SURVIVED
  - (b) accept conflicting payload — KILLED by <test> | SURVIVED
  - (c) skip authorization check — KILLED by <test> | SURVIVED
  - (d) duplicate lessons on recovery — KILLED by <test> | SURVIVED
  - (e) unsealed valid record treated as terminal — KILLED by <test> | SURVIVED
  - (f) close local marker via SQLite/direct — KILLED by <test> | SURVIVED
  - (g) close-local-markers on open request — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
