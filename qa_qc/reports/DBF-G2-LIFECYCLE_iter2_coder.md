# Coder report — `DBF-G2-LIFECYCLE` iteration 2 (small contract fixes)

> **Role:** CODER (GLM 5.3 via Mistral CLI adapter)
> **Base commit:** `dc1766a` (iteration-1 checkpoint; 445 tests, v0.9.0)
> **Date:** 2026-12-17
> **Scope:** exactly the three binding fixes from
> `handoffs/DBF-G2-LIFECYCLE_coder_handoff_iter2.md` (F1 strict int typing,
> F2 replay no-write, F3 abandon lock) plus regression tests in
> `tests/test_lifecycle.py`. No commits; tree left dirty; Harvester READ-ONLY.

## What changed

### `corpus_architect/lifecycle.py`

**F1 — strict integer typing (L1/L3).** New helper

```python
def _is_exact_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)
```

used in `_validate_status` and `_validate_seal`. Rejects `bool` (`True`/`False`)
and `float` (`1.0`, which `== 1`) wherever an int is required, with the existing
bounded single-line `LifecycleError` style:

- `_validate_status`: `schema_version` (exact int 1); `closed_by_attempt`
  (null or exact int); `attempts[*].attempt` (exact int AND equal to
  `int(key)` — the pre-existing "must equal the key" message and its test are
  unchanged; the new type check raises `...attempt must be an exact int
  (no bool/float)` first); `authorizations[*].attempt` (exact int);
  `history[*].attempt` (null or exact int).
- `_validate_seal`: `schema_version` (exact int 1); `attempt` (exact int).

No other validation was touched; nothing was weakened. Valid documents
round-trip identically (`test_status_store_roundtrip`, `test_seal_format_and_exclusive_creation`
and the other 445 baseline tests still pass unchanged).

**F2 — replay no-write (L4).** `_ensure_status_after_seal` now computes the
sealed entry up front and returns WITHOUT writing (no `updated_at` bump, no
`write_status`) when the existing store already reflects the seal exactly —
new predicate `_status_reflects_seal`:

- `request_id` matches, and `attempts[key]` already equals the sealed entry;
- terminal seal: `status == "closed"`, `close_reason == "terminal:<outcome>"`,
  `closed_by_attempt == attempt`, and exactly one matching `closed` history
  event (no duplicate);
- non-terminal seal: the request is `open` and the entry is present.

Missing/stale stores keep the previous self-heal/update behavior (create,
repair, close, keep-open) with the write and the `updated_at` bump.

**F3 — abandon lock (L4).** `abandon_request` validates the request dir /
actor / reason FIRST (bounded error messages unchanged, no lock taken for
those), then performs the whole load/validate/status-check/write inside
`with request_lock(request_dir):`. The absent-status and already-closed
bounded refusals now happen under the lock, message text unchanged.

### `tests/test_lifecycle.py` (+10 tests, all offline)

- `test_status_store_rejects_bool_and_float_for_int_fields` (7 parametrized
  cases): status `schema_version` `True`/`1.0`, `closed_by_attempt` `True`,
  attempts entry `attempt` `True`/`1.0`, authorizations entry `attempt`
  `True`, history entry `attempt` `True` — each raises a bounded
  single-line `LifecycleError` (≤400 chars, no newline).
- `test_seal_rejects_bool_and_float_for_int_fields`: seal `schema_version`
  `True`/`1.0` and `attempt` `True`/`1.0` rejected with bounded messages; a
  valid seal still loads (`read_seal` round-trip).
- `test_replay_does_not_rewrite_a_current_status_across_a_clock_change`:
  monkeypatches `runner.utc_now` to `2099-01-01T00:00:00Z` for the replay —
  `request_status.json` bytes stay identical (with the old code the
  `updated_at` bump would change the bytes), record/seal/rail/lessons stay
  byte-identical, no new stub invocations, the existing record is returned;
  then deletes the status and proves the self-heal still writes with the
  changed clock.
- `test_abandon_request_acquires_the_request_lock`: a `SpyLock` wrapper on
  `lifecycle.request_lock` proves the lock is taken (path recorded, no
  hang), that the dir/actor/reason refusals happen BEFORE any lock
  acquisition, that valid abandon behavior is unchanged, and that the
  already-closed refusal also runs under the lock without mutation.

## Battery

- `python -m pytest tests -q` — **455 passed** (445 baseline + 10 new), 0
  failed, no skips added, no baseline test changed/removed.
- `python -m pytest tests/test_lifecycle.py -q` — 77 passed.
- `python -m pyflakes corpus_architect tests` — exit 0, no output.
- `python -m corpus_architect --version` — `corpus-architect 0.9.0`
  (literals + drift pin unchanged; no version bump per rules).
- Both schemas compile (jsonschema Draft202012Validator.check_schema).

## Fences

- `schemas/`, `tests/fixtures/`, `README.md`, `LICENSE`, `.gitattributes`,
  `.gitignore`, `docs/` — byte-identical vs `dc1766a` (`git diff dc1766a
  --name-only -- ...` empty).
- Changed tracked files: `corpus_architect/lifecycle.py`,
  `tests/test_lifecycle.py` only. No new source files; the only new file is
  this report.
- EOL: CR=0 byte-verified (`read_bytes().count(b"\r") == 0`) on both changed
  files; UTF-8.
- Harvester repo `C:\Git\Dataset Harvester`: `git status --porcelain` clean.
- No commits; tree left dirty.

## Findings

- The `attempts[*].attempt` strict-int check raises its own
  "must be an exact int (no bool/float)" message BEFORE the pre-existing
  "must equal the key" check so the iteration-1 test expectation
  (`match="must equal the key"`) stays valid without modification.
- The architect's `probe_g2.py` was not re-run in full here (it embeds its
  own ~2-minute battery plus the mutant matrix); the three contract gaps it
  reported (10 strict-type holes, replay status rewrite, abandon lock) are
  each pinned by the new regression tests above. Independent QAQC follows
  per the process.

=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE — request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: dc1766a
HEAD_AT_RETURN: dc1766a (unchanged — no commits)
TREE_AT_RETURN: 2 modified, 1 untracked
REPORT_PATH: qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md
BATTERY:
  pytest:           PASS 455 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.9.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CHANGES: corpus_architect/lifecycle.py — F1 _is_exact_int helper + strict int checks in _validate_status/_validate_seal; F2 _status_reflects_seal no-write predicate in _ensure_status_after_seal; F3 request_lock around the abandon read-modify-write
CHANGES: tests/test_lifecycle.py — 10 regression tests: strict bool/float rejection (status 7 parametrized + seal 1), replay no-write across a changed clock with self-heal still writing, abandon lock spy with pre-lock validations unchanged
TESTS_ADDED: test_status_store_rejects_bool_and_float_for_int_fields (schema_version True/1.0, closed_by_attempt True, attempts attempt True/1.0, authorizations attempt True, history attempt True — bounded single-line LifecycleError); test_seal_rejects_bool_and_float_for_int_fields (seal schema_version True/1.0 + attempt True/1.0 rejected, valid seal round-trips); test_replay_does_not_rewrite_a_current_status_across_a_clock_change (patched runner.utc_now 2099 — status/record/seal/rail/lessons bytes identical, existing record returned, self-heal still writes); test_abandon_request_acquires_the_request_lock (SpyLock proves lock acquisition; dir/actor/reason refusals precede the lock; abandon + already-closed refusals run under it, no mutation)
FINDINGS: none
VERDICT: DONE
=== END HANDOFF RETURN ===
