# DBF-G2-LIFECYCLE — coder report (iteration 1)

**Task:** G2 — CA-owned request-level status (`request_status.json`), attempt
seals (`attempt_seal.json`), `(request_id, attempt)` keying with
replay/recovery/conflict refusal, caller authorization, `abandon`, and the
`reconcile` receipt over the Harvester's supported CLI paths; wrapper-design
language updated so tombstones are documented as attempt-local markers.
**Role:** CODER. **Base commit:** `b2f0016` (G1 task commit `bc2de5e` +
ledger; v0.8.0, 378 tests). **Repo:** `C:\Git\Corpus Architect` (Harvester
read-only, ends clean). **No commits made** — the tree is left dirty per the
return contract.

---

## 1. What was built

### New `corpus_architect/lifecycle.py` (the G2 layer)

- **L1 status store** `<request_dir>/request_status.json`: atomic
  temp+`os.replace`, UTF-8/LF, `allow_nan=False`; strict validation on read
  (`load_status`/`load_status_if_exists` — unknown/missing/wrong-type fields
  raise a bounded `LifecycleError`, never guessed); the store's `request_id`
  must equal the incoming request's (`_check_status_request_id` → bounded
  "conflicting request id for the directory").
- **L2 payload fingerprint**: `payload_sha256` = sha256 of
  `json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`
  UTF-8 — key order/whitespace independent; the attempt key is
  `(request_id, attempt)` from `loop.resolve_dirs`.
- **L3 seal** `<attempt_dir>/attempt_seal.json`: exact 9-field shape,
  `record_sha256` = sha256 of the exact `attempt_record.json` bytes, exclusive
  creation (`os.open(O_CREAT|O_EXCL)` — a seal is never overwritten; a second
  `write_seal` raises). A corrupt/partial seal is a bounded integrity error,
  never re-created.
- **L4 advisory lock** `<request_dir>/.request.lock`: `msvcrt.locking`
  (Windows) / `fcntl.flock` (POSIX), non-blocking acquire with a bounded 60 s
  wait polling at 50 ms; timeout → bounded `LifecycleError` "request busy";
  the OS releases it on crash.
- **L4 pre-run check** (`pre_run_check`, under the lock): sealed key +
  identical payload → **replay** (record exists, sha matches the seal, record
  schema-validates; status self-heal; existing record returned with
  `rail` = the persisted `invocations.json`, no new invocations/lessons/writes);
  different payload → bounded conflicting-payload refusal; missing/corrupt/
  hash-mismatched sealed record → bounded sealed-record integrity failure
  (never re-run). No seal: a differing `request.json`/record fingerprint for
  the key is refused; a valid unsealed record whose `handoff` matches →
  **recovery** through the L5 tail without re-harvest; otherwise the
  **authorization check** — status `closed` OR an attempt number that is not
  an existing `attempts` key while at least one attempt exists → require
  `--actor` + `--authorize-attempt` (missing → bounded "caller authorization
  required for another attempt", no mutation, no attempt dir left behind);
  provided → an `authorizations` entry is appended and persisted at
  authorization time, and a closed request is reopened (history `reopened`,
  `closed_*` cleared). The first attempt of a new request needs none.
- **L5 idempotent finalization tail** (`finalize_attempt`): (a) validate the
  record; (b) an existing seal short-circuits (replay/conflict contract);
  (c) write `attempt_record.json` atomically only when no seal exists;
  (d) lessons idempotent — an existing entry with
  `recorded_at == verdict.decided_at` (and equal outcome/accepted summary)
  is never duplicated, else appended once; (e) the final rail is ensured
  (written when absent); (f) a terminal outcome with no `clear-request` rail
  entry invokes `runner.clear_request` (the supported path) and appends;
  (g) the exclusive seal; (h) the atomic status update (attempts entry,
  terminal → closed `terminal:<outcome>`/`closed_by_attempt` + history,
  non-terminal keeps open, `opened_at` initialized on first write). A crash
  between (g) and (h) self-heals on the next replay.
- **L6 `abandon_request`**: only an existing OPEN request; sets
  closed/`abandoned`/`closed_at`/`closed_by_actor`/`close_note` + a history
  `closed` event; atomic; missing dir / absent store / already closed →
  bounded `LifecycleError`.
- **L6 `status_view`/`render_status`**: read-only; the store's
  status/attempts/seals/legacy/outcomes/authorizations + whether
  `tombstone_reconciliation.json` exists; when the store is absent a derived
  view over the `attempt-<n>` dirs plus the note to run `reconcile`.
- **L7 `reconcile`**: walks `attempt-<n>` dirs; reads
  record/seal/`request.json`; probes each local tombstone ONLY via the
  supported `[python, harvester, "--config", <attempt_dir>/categories.yaml,
  "--list-requests"]` with cwd = the CA process cwd, parsing
  `REQUEST <id> opened_at=<ts>` / "No open request tombstones" →
  `local_tombstone: open|absent|unknown` (unknown on missing config / CLI
  failure), recording `opened_at`, exit code, `listed_via` (the argv). The
  Harvester SQLite file is never opened or named. `--adopt-legacy` (store
  absent): creates `request_status.json` from the attempt records, seals
  every valid unsealed attempt via the L5 tail (terminal attempts close with
  `closed_by_attempt` = the latest terminal; non-terminal stays open;
  invalid/absent records recorded as `legacy_unsealed`, `record_valid:
  false`, left unsealed). `--close-local-markers` requires `--actor` +
  `--reason` and a CLOSED request-level status; each probed-open attempt is
  closed via `[python, harvester, "--config", <config>, "--clear-request",
  <id>]`, recording `{attempt, argv, exit_code, elapsed_s, actor, reason,
  acted_at, post_state}` (post_state = re-probe); a non-zero exit records
  the action, writes the receipt, and raises a bounded error naming the
  attempt/rc. The receipt
  `<request_dir>/tombstone_reconciliation.json` (atomic, UTF-8/LF,
  `allow_nan=False`) carries the exact schema_version 1 fields of §L7.

### `corpus_architect/loop.py`

- `run_attempt` gains keyword-only `actor`, `authorize_attempt` and
  `lifecycle` (see deviation 1); under `lifecycle=True` the whole run holds
  the per-request lock and runs the pre-run check (replay returns an
  `AttemptResult` with `replayed=True`; recovery returns the finalized
  record); the rail is persisted **incrementally** (`_note` →
  `lifecycle.write_rail` after every invocation, including the G1
  decide-license invocations); the ending is the L5 tail.
- `TERMINAL_OUTCOMES` is now defined authoritatively in `lifecycle.py` and
  re-exported by `loop` (pinned equal in tests).
- `_lessons_entry` extracted (the legacy `_append_lessons` is byte-identical
  behavior); `recovery_lessons_entry` rebuilds the deterministic lessons
  entry from a persisted record + its own attempt artifacts (manifest /
  export report reload, refine block re-derived from the record's
  outcome/reason, the license block rebuilt from the attempt's frozen
  receipt) so a crash before the lessons append recovers without a
  duplicate and without re-harvest.

### `corpus_architect/cli.py`

- `run` gains `--actor ACTOR` / `--authorize-attempt REASON` and always
  enables the lifecycle (`lifecycle=True`); a replay prints a `replay:` note
  and exits 0.
- New subcommands `status --request-dir DIR [--format md|json]` (read-only),
  `abandon --request-dir DIR --actor ACTOR --reason REASON`, and
  `reconcile --request-dir DIR --harvester PATH [--adopt-legacy]
  [--close-local-markers --actor --reason]`, dispatched before
  `load_request` (no request load, no writes for status).

### Other

- `corpus_architect/errors.py`: `LifecycleError(CorpusArchitectError)`.
- `corpus_architect/license_policy.py`: additive keyword-only `note`
  (persist-only callback) on `match_and_apply` so the G2 incremental rail
  persists each `--decide-license` invocation as it happens (deviation 2).
- Version **0.9.0** in `pyproject.toml` + `corpus_architect/__init__.py`
  (drift pin green).
- `tests/test_cli_wrapper.py`: the fake-harvester stub extended additively
  with `--list-requests` (prints `OPEN REQUESTS (n):` / `REQUEST <id>
  opened_at=<ts>` / the "No open request tombstones" line, filtered by the
  ids cleared per attempt config) and stateful `--clear-request`
  (`cleared_requests.jsonl` keyed by resolved config — each attempt's state
  DB is its own, like the real per-attempt DBs); existing lever behavior is
  unchanged (defaults preserved).

## 2. L8 docs (the ONLY docs changed)

- `docs/DESIGN_CLI_WRAPPER_V1.md:77-83` (§3 step 12) and `:111-118` (D4): the
  Harvester tombstone is an attempt-local marker; request-level lifecycle is
  CA `request_status.json` + attempt seals; request continuation is tracked
  by CA status; the sentence "The tombstone stays open across attempts of a
  continuing request" is removed.
- `docs/CONTRACT.md:199-205`: the Harvester keeps a per-attempt local request
  marker in each attempt's state DB; the authoritative request-level status
  is owned by the Corpus Architect.
- `docs/HARVEST_HANDOFF.md:421-428`: the same clarification.

## 3. L9 tests — `tests/test_lifecycle.py` (67 new tests, all green)

Status-store strict validation (18-way parametrized) + roundtrip + missing/
corrupt + non-finite refusal + request-id mismatch; canonical payload
fingerprint (order/whitespace independence, nested-change sensitivity, indent
independence); seal format + exclusive creation + corrupt-seal integrity;
replay (byte-identical record/lessons, no new invocations) + replay self-heal
of a missing status; conflicting-payload refusal (sealed and unsealed, no
mutation); sealed-record corruption refusal (tampered + deleted, never
re-run); recovery from a valid unsealed record (no re-harvest, no duplicate
lessons, seal + status written) + missing-lessons rebuild once + refine-block
rebuild identical; incomplete-attempt re-run (crash mid-run leaves the
incremental rail; the retry re-runs and finalizes); authorization required
for an attempt beyond the first + closed-request reopen recorded + first
attempt needs none; the shared TERMINAL_OUTCOMES pin; the exclusive lock with
bounded "request busy" timeout; lock serialization (two concurrent
invocations: one publication, second replays); abandon open-only + closed
refusal; CLI status md+json + derived view when the store is absent + bad
dir; CLI abandon; CLI run replay note + authorization flags; reconcile probe
argv pins (supported `--list-requests` on the exact attempt config),
open/absent/unknown probes, exact receipt schema, adopt-legacy (seal +
close + no duplicate lessons, invalid records recorded unsealed, no-valid-
records refusal), close-local-markers (requires closed status + actor +
reason; the exact `--clear-request` argv + post_state absent; non-zero exit
recorded + bounded error naming attempt/rc); the reconcile module never
names sqlite3 / the state DB / the tombstone table; UTF-8/LF on every
lifecycle artifact; and the 7 copy-based falsification mutants (a)-(g) as a
committed probe (control copy green, each single-patch mutant copy red).

## 4. Battery (run 2026-12-17, this iteration)

```
python -m pytest tests -q                     -> 445 passed in 67.17s
python -m pyflakes corpus_architect tests     -> exit 0
python -m corpus_architect --version          -> corpus-architect 0.9.0
schemas Draft202012Validator.check_schema x2  -> schemas compile
git status --porcelain -uall                 -> 10 modified, 2 untracked (below)
git -C "C:\Git\Dataset Harvester" status      -> CLEAN (empty porcelain)
```

- Prior suite: all 378 pre-G2 tests green, none removed/weakned/skipped;
  `tests/test_cli_wrapper.py` changed only additively (the fake-stub
  fixtures). CR=0 (byte-level `\r` count 0) on every changed/new file;
  `git ls-files --eol` = `i/lf w/lf`. `schemas/`, fixtures, README, LICENSE
  untouched.

## 5. Falsification evidence (mutants a-g)

Executed by `tests/test_lifecycle.py::test_falsification_mutant_killed` /
`::test_falsification_control_copy_stays_green` (8 passed in 22.4s): each
mutant is ONE source patch applied to a throwaway copy of the package in
pytest `tmp_path` (never the repo); the named pin test runs against the
mutated copy and must go RED.

| Mutant | Patch (one-line summary) | Killed by |
|---|---|---|
| (a) | replay rewrites the sealed record (fresh `decided_at`, file rewrite) | `test_replay_identical_payload_returns_existing_record` (byte-identical record) |
| (b) | sealed-branch conflicting-payload check disabled (`if False`) | `test_conflicting_payload_refused_no_mutation` |
| (c) | `needs_authorization = False` | `test_authorization_required_for_attempt_beyond_first` |
| (d) | lessons dedup skip disabled (`if False: return`) | `test_recovery_from_valid_unsealed_record` |
| (e) | valid-unsealed recovery branch disabled (`if False`) | `test_recovery_from_valid_unsealed_record` |
| (f) | close-local-marker via direct `harvester_state.db` removal instead of the CLI | `test_reconcile_close_local_markers_via_supported_cli` (argv pin; no `--clear-request` reaches the stub) |
| (g) | closed-status requirement for `--close-local-markers` removed | `test_reconcile_close_local_markers_requires_closed_request_actor_reason` |

All seven KILLED; the unmutated control copy passes all seven pin tests.

## 6. Deviations

1. **`run_attempt` lifecycle is opt-in** (`lifecycle=False` default; the CLI
   `run` always passes `lifecycle=True`). The handoff's hard fence that the
   prior 378-test suite stays green without weakening any existing test
   forces this: existing tests call `loop.run_attempt` directly with
   multi-attempt sequences and no actor flags (e.g.
   `test_lessons_learned_appends_per_attempt`), which the L4 authorization
   gate would refuse; the G1 precedent (`license_policy=None`) is the same
   pattern. The production entry point (the CLI) runs the full L4/L5 flow.
2. **`corpus_architect/license_policy.py` modified** (not in the handoff's
   expected modified list): an additive keyword-only persist-only `note`
   callback on `match_and_apply` (2 lines, no behavior change on any G1
   path — the G1 suite is green) so the L4 incremental rail persists each
   `--decide-license` invocation as it happens.
3. **Mutants executed as a committed pytest probe** rather than an ad-hoc
   temp-dir script: ad-hoc temp-script execution is blocked in this
   environment. The copies are still throwaway (pytest `tmp_path`), no
   mutant copy is left in the repo, and the evidence is now reproducible in
   every suite run.
4. **`reconcile --adopt-legacy` adopts only when `request_status.json` is
   absent** (the spec scopes adoption to "requests lacking
   request_status.json"); with an existing store the command is
   receipt-only, and a valid unsealed record on an adopted request
   self-heals via replay/run.

## 7. Verdict

DONE — L1..L9 met; see the HANDOFF RETURN block below for the per-criterion
evidence lines.

=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE — request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b2f0016 (G1 task commit bc2de5e + ledger)
HEAD_AT_RETURN: b2f0016
TREE_AT_RETURN: 10 modified, 2 untracked
REPORT_PATH: qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md
BATTERY:
  pytest:           PASS 445 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.9.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            DRIFT corpus_architect/license_policy.py (additive keyword-only `note` persist callback on match_and_apply — required for the L4 incremental rail over the G1 decide-license invocations; no G1 behavior change, G1 suite green)
  eol:              CLEAN
CRITERIA:
  L1    MET — lifecycle.py owns request_status.json (atomic os.replace, UTF-8/LF, allow_nan=False); strict validation on read; LifecycleError(CorpusArchitectError) in errors.py; request_id mismatch refused. Evidence: test_status_store_* (21 tests), test_status_request_id_mismatch_refused
  L2    MET — payload_sha256 = sha256 of the canonical json.dumps(sort_keys, (\",\", \":\"), ensure_ascii=False) UTF-8; attempt key (request_id, attempt) from resolve_dirs. Evidence: test_payload_fingerprint_is_canonical
  L3    MET — attempt_seal.json exact 9 fields, record_sha256 = sha256 of the exact record bytes, exclusive O_CREAT|O_EXCL creation, never overwritten. Evidence: test_seal_format_and_exclusive_creation, test_corrupt_seal_is_an_integrity_error
  L4    MET — keyword-only actor/authorize_attempt/lifecycle hooks; .request.lock (msvcrt/fcntl, 60 s bounded wait -> "request busy"); replay/conflict/corruption refusal; recovery; authorization + reopen; incremental rail. Evidence: test_replay_identical_payload_*, test_conflicting_payload_refused_*, test_sealed_record_corruption_refused_*, test_recovery_from_valid_unsealed_record, test_incomplete_attempt_is_rerun, test_authorization_* (3), test_request_lock_*, test_lock_serializes_concurrent_invocations_no_duplicate_publication, test_cli_run_*
  L5    MET — finalize_attempt: validate; seal short-circuit; record write only without a seal; lessons once; final rail; terminal clear-request via runner.clear_request; exclusive seal; atomic status update; crash self-heal pinned. Evidence: test_recovery_* (4), test_replay_self_heals_a_missing_status, test_reconcile_adopt_legacy
  L6    MET — run --actor/--authorize-attempt; status --request-dir [--format md|json] read-only + derived view + note; abandon open-only; reconcile; replay note exit 0. Evidence: test_cli_status_*, test_cli_abandon, test_abandon_*, test_cli_run_replay_note, test_cli_run_authorization_flags
  L7    MET — reconcile probes only via [python, harvester, --config <attempt categories.yaml>, --list-requests] (cwd = CA cwd), parses REQUEST <id> opened_at=/No open request tombstones -> open|absent|unknown; --adopt-legacy seals valid unsealed attempts via the L5 tail (invalid recorded unsealed); --close-local-markers requires closed status + actor + reason, clears via --clear-request, records attempt/argv/exit_code/elapsed_s/actor/reason/acted_at/post_state, non-zero -> bounded error naming attempt/rc; tombstone_reconciliation.json exact schema_version 1 fields, atomic UTF-8/LF. Evidence: test_reconcile_probes_via_the_supported_cli_only, test_reconcile_probe_absent_and_unknown, test_reconcile_adopt_legacy (3), test_reconcile_close_local_markers_* (3), test_reconcile_requires_an_existing_request_dir_and_harvester
  L8    MET — DESIGN_CLI_WRAPPER_V1.md §3 step 12 + D4 (attempt-local marker; request lifecycle = CA status + seals; stale sentence removed), CONTRACT.md ~:199, HARVEST_HANDOFF.md ~:421; no other doc changed
  L9    MET — tests/test_lifecycle.py 67 tests covering every listed item; full prior suite green (445 passed incl. all G1/G0 tests, none weakened); pyflakes 0; schemas compile; version 0.9.0 both literals + drift pin; CR=0; schemas/fixtures/README/LICENSE untouched; Harvester clean; mutants (a)-(g) all KILLED on copies
NEW_TESTS:
  - test_payload_fingerprint_is_canonical — L2 canonicalization + nested-change sensitivity
  - test_status_store_* (21) — L1 strict validation, roundtrip, LF, non-finite refusal, id mismatch
  - test_seal_format_and_exclusive_creation / test_corrupt_seal_is_an_integrity_error — L3
  - test_first_attempt_needs_no_authorization / test_replay_identical_payload_returns_existing_record / test_replay_self_heals_a_missing_status — L4 replay + status self-heal
  - test_conflicting_payload_refused_no_mutation / test_conflicting_unsealed_payload_refused / test_sealed_record_corruption_refused_never_rerun — L4 refusals
  - test_recovery_from_valid_unsealed_record / test_recovery_rebuilds_a_missing_lessons_entry_once / test_recovery_rebuilds_refine_lessons_identically — L5 recovery, lessons once
  - test_incomplete_attempt_is_rerun — incremental rail + fresh re-run
  - test_authorization_required_for_attempt_beyond_first / test_authorization_reopens_a_closed_request / test_terminal_outcome_definition_shared_with_loop — L4 authorization + reopen + the shared terminal set
  - test_request_lock_is_exclusive_with_bounded_timeout / test_lock_serializes_concurrent_invocations_no_duplicate_publication — L4 lock, one publication
  - test_abandon_open_request_only / test_abandon_refuses_a_terminal_closed_request / test_cli_abandon — L6 abandon
  - test_cli_status_md_and_json / test_cli_status_derived_view_when_store_absent / test_cli_run_replay_note / test_cli_run_authorization_flags — L6 CLI
  - test_reconcile_probes_via_the_supported_cli_only / test_reconcile_probe_absent_and_unknown / test_reconcile_module_never_touches_sqlite — L7 probe pins + SQLite fence
  - test_reconcile_adopt_legacy / test_reconcile_adopt_legacy_records_invalid_records_unsealed / test_reconcile_adopt_legacy_without_valid_records_fails — L7 adoption
  - test_reconcile_close_local_markers_requires_closed_request_actor_reason / test_reconcile_close_local_markers_via_supported_cli / test_reconcile_close_local_marker_failure_is_bounded / test_reconcile_requires_an_existing_request_dir_and_harvester — L7 close-local-markers
  - test_lifecycle_writes_are_utf8_lf — EOL fence on every lifecycle artifact
  - test_falsification_mutant_killed[a-g] / test_falsification_control_copy_stays_green — the 7 copy-based mutants + control
DOCS_CHANGED:
  - docs/DESIGN_CLI_WRAPPER_V1.md:77-83 — §3 step 12: tombstone is an attempt-local marker; request lifecycle = CA request_status.json + seals
  - docs/DESIGN_CLI_WRAPPER_V1.md:111-118 — D4: same clarification; removed "The tombstone stays open across attempts of a continuing request"
  - docs/CONTRACT.md:199-205 — per-attempt local marker; CA owns the authoritative request-level status
  - docs/HARVEST_HANDOFF.md:421-428 — same clarification
FILES_CHANGED:
  - corpus_architect/lifecycle.py — NEW: the G2 lifecycle layer (L1-L7)
  - corpus_architect/loop.py — lifecycle hooks (actor/authorize_attempt/lifecycle), lock + pre-run decision, incremental rail, L5 tail ending, TERMINAL_OUTCOMES re-export, _lessons_entry/recovery_lessons_entry extraction, AttemptResult.replayed
  - corpus_architect/cli.py — run --actor/--authorize-attempt + lifecycle=True + replay note; status/abandon/reconcile subcommands
  - corpus_architect/errors.py — LifecycleError
  - corpus_architect/license_policy.py — additive keyword-only `note` persist callback on match_and_apply (scope drift, declared)
  - corpus_architect/__init__.py + pyproject.toml — 0.9.0
  - tests/test_cli_wrapper.py — additive fake-stub fixtures for --list-requests / stateful --clear-request (per-config cleared state)
  - tests/test_lifecycle.py — NEW: 67 tests incl. the copy-based mutant probe
  - docs/CONTRACT.md, docs/DESIGN_CLI_WRAPPER_V1.md, docs/HARVEST_HANDOFF.md — L8 language only
MUTANTS:
  - (a) overwrite sealed record on replay — KILLED by test_replay_identical_payload_returns_existing_record
  - (b) accept conflicting payload — KILLED by test_conflicting_payload_refused_no_mutation
  - (c) skip authorization check — KILLED by test_authorization_required_for_attempt_beyond_first
  - (d) duplicate lessons on recovery — KILLED by test_recovery_from_valid_unsealed_record
  - (e) unsealed valid record treated as terminal — KILLED by test_recovery_from_valid_unsealed_record
  - (f) close local marker via SQLite/direct — KILLED by test_reconcile_close_local_markers_via_supported_cli
  - (g) close-local-markers on open request — KILLED by test_reconcile_close_local_markers_requires_closed_request_actor_reason
DEVIATIONS:
  - run_attempt lifecycle is opt-in (lifecycle=False default; the CLI run always enables it) — forced by the prior-suite-stays-green fence; G1 license_policy=None precedent
  - corpus_architect/license_policy.py modified (additive `note` persist callback, no G1 behavior change) — outside the handoff's expected modified list, declared as scope drift
  - mutants (a)-(g) run as a committed copy-based pytest probe (tmp_path copies, control green) — ad-hoc temp-script execution is blocked in this environment; nothing mutant is left in the repo
  - reconcile --adopt-legacy adopts only when request_status.json is absent (per the spec's scoping); with an existing store it is receipt-only
VERDICT: DONE
=== END RETURN ===
