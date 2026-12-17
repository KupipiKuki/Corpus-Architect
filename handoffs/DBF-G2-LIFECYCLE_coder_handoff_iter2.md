# Coder Handoff — `DBF-G2-LIFECYCLE` (iteration 2, small contract fixes)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base: the iteration-1 checkpoint commit
> immediately preceding this handoff; `tests` baseline **445 passed**, version 0.9.0)
> **Working tree at issue:** CLEAN
> **Trigger:** architect pre-QAQC probe (`qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa_evidence/probe_g2.py`)
> ran **108 passed / 12 failed**: three contract gaps in the iteration-1 code
> (no QAQC verdict yet — found by the architect's executable probe):
> 10 strict-type validation holes (`true`/`1.0` accepted for int fields in the
> status store and seal), replay rewriting an already-current
> `request_status.json` (`updated_at` bump → violates L4 "no new
> invocations/lessons/writes"), and `abandon_request` not taking the per-request
> advisory lock (L4 names abandon among the lock-acquiring helpers).

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter). Implement exactly
these three small fixes and their regression tests. Do not change anything
else. An independent QAQC pass follows.

Rules: no schema change (`schemas/` byte-identical); only the three named docs
may change (no doc change needed for this fix); fixtures/README/LICENSE
untouched; Harvester READ-ONLY; no new dependency; no commits; UTF-8/LF (CR=0);
tests offline; leave the tree dirty.

---

## 2. Binding fixes

### F1 — strict integer typing in status + seal validation (L1/L3)

In `corpus_architect/lifecycle.py` `_validate_status` and `_validate_seal`,
integer fields must be **exact ints** — reject `bool` (`true`/`false`) and
`float` (`1.0`) with the existing bounded single-line `LifecycleError`:

- `_validate_status`: `schema_version` (must be int `1`, not `True`/`1.0`/`"1"`);
  `closed_by_attempt` (null or exact int); `attempts[*].attempt` (must be an
  exact int equal to `int(key)` — reject `True`, `1.0`); `authorizations[*].attempt`
  (exact int); `history[*].attempt` if present (null or exact int — reject `True`).
- `_validate_seal`: `schema_version` (exact int `1`); `attempt` (exact int).
- Valid files keep behaving identically; bounded error messages stay single-line
  ≤400 chars; no validation weakening anywhere else. (A small helper such as
  `_is_exact_int(value)` = `type(value) is int` or `isinstance(value, int) and
  not isinstance(value, bool)` is fine.)

### F2 — replay must not rewrite an already-current `request_status.json` (L4)

`_ensure_status_after_seal` currently always sets `updated_at = now` and calls
`write_status`, so a sealed-identical replay after a ≥1 s gap mutates the
status file even when it already reflects the seal. Make it **no-op without
writing** when the existing store already matches the seal state:

- store exists and `request_id` matches; `attempts[key]` already equals the
  sealed entry; for a terminal seal, `status == "closed"`, `close_reason ==
  "terminal:<outcome>"`, `closed_by_attempt == attempt`, and the corresponding
  history state (no duplicate closed event); for a non-terminal seal, the
  request is already open (not closed) and the entry is present.
- When any of those is missing/stale, keep the current self-heal/update behavior
  (missing store → create; stale status → repair; terminal → close; non-terminal
  → keep/return open as before). Only skip the write (and the `updated_at`
  bump) when nothing would change.
- Pin it with a regression test: run the sealed replay with the clock or wall
  time beyond the first run (e.g., monkeypatch `runner.utc_now` to a later
  timestamp for the replay, or sleep >1 s) and assert `request_status.json`
  bytes are unchanged; keep the existing missing-status/stale-status self-heal
  paths and the byte-identical record/seal/lessons/rail assertions green.

### F3 — `abandon_request` acquires the per-request advisory lock (L4)

`abandon_request` performs a read-modify-write of `request_status.json` without
the `.request.lock`. Validate the request dir exists / actor / reason first
(so the missing-dir bounded error behavior is unchanged), then perform the
load/validate/status-check/write inside `with request_lock(request_dir):`.
Preserve the existing bounded error messages/behavior for absent status and
already-closed requests. Add a regression test proving the lock is taken (e.g.,
a spy/wrapper on `lifecycle.request_lock`, or a holder with a tiny timeout) and
that existing abandon behavior is unchanged.

---

## 3. Acceptance criteria

> **G2-K1 — strict typing.** Every malformed-type case above raises a bounded
> single-line `LifecycleError` (no raw `TypeError`/acceptance): status
> `schema_version` = `true` and `1.0`; `closed_by_attempt` = `true`; attempts
> entry `attempt` = `true` and `1.0`; authorizations entry `attempt` = `true`;
> history entry `attempt` = `true`; seal `schema_version` = `true` and `1.0`;
> seal `attempt` = `true`. Valid documents still load/write/round-trip.
>
> **G2-K2 — replay no-write.** A sealed identical-payload replay with a changed
> clock/time leaves `request_status.json` bytes (and record/seal/lessons/rail,
> stub invocations) untouched while still returning the existing record; the
> missing-status and stale-status self-heal still writes correctly.
>
> **G2-K3 — abandon lock.** `abandon_request` runs under
> `lifecycle.request_lock(request_dir)`; valid abandon behavior and bounded
> errors are unchanged; regression test proves lock acquisition.
>
> **G2-K4 — battery/fences.** Full `python -m pytest tests -q` green with the
> 445 prior tests (no weakening/removal/skip) plus the new regression tests
> (report the exact total); pyflakes 0; `--version` still 0.9.0 (both literals +
> drift pin); both schemas compile; `schemas/`/fixtures/README/LICENSE untouched;
> only the same tracked file set as iteration 1 (no new source file); CR=0;
> Harvester clean; no commits; leave the tree dirty.

---

## 4. Return contract

Write `qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md` and end it and your chat
reply with the exact `=== HANDOFF RETURN ===` block:

```
=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE — request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: <the iteration-1 checkpoint commit short sha>
HEAD_AT_RETURN: <git rev-parse --short HEAD; unchanged — no commits>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.9.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CHANGES: <one line per changed file: what + why>
TESTS_ADDED: <names + what each asserts>
FINDINGS: <none or observation with file:line>
VERDICT: DONE | BLOCKED
=== END HANDOFF RETURN ===
```

TURN BUDGET: small fix; read `corpus_architect/lifecycle.py` around
`_validate_status` (~:194-298), `_validate_seal` (~:371-393),
`_ensure_status_after_seal` (~:460-490), and `abandon_request` (~:864-899), plus
`tests/test_lifecycle.py` helpers; edit in small steps; run targeted
`python -m pytest tests/test_lifecycle.py -q` / `-k` subsets while iterating;
run the full suite ONCE at the end (~70 s); write the report and return block
before running out of turns. Do not poll long commands.
