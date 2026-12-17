# QAQC Report — DBF-G2-LIFECYCLE (iteration 1)

## 1. Scope and state

Independent QAQC of G2 against baseline `b2f0016`, iteration-1 checkpoint `dc1766a`, and the iteration-2 fixes in the working tree. Repository: `C:\Git\Corpus Architect`. HEAD at return: `3726e0a`; no commits made. The stated working-tree changes are present: `corpus_architect/lifecycle.py`, `tests/test_lifecycle.py`, plus untracked coder report and this QA report. Harvester was read-only.

## 2. Battery and fences

- `python -m pytest tests -q`: **455 passed in 102.16s**.
- `python -m pyflakes corpus_architect tests`: exit 0, no findings.
- `python -m corpus_architect --version`: `corpus-architect 0.9.0`.
- Both Draft 2020-12 schemas checked with `jsonschema.Draft202012Validator.check_schema`: `schemas compile`.
- `git diff b2f0016 -- schemas tests/fixtures README.md LICENSE`: empty.
- `git diff b2f0016 --name-only -- docs`: exactly `docs/CONTRACT.md`, `docs/DESIGN_CLI_WRAPPER_V1.md`, `docs/HARVEST_HANDOFF.md`. Stale “stays open across attempts” wording absent; all three explain attempt-local markers and CA request-level authority.
- `git diff --check b2f0016`: clean. EOL byte audit on changed lifecycle/test files, iter2 coder report, probe and dispatch handoff: `CR=0` for each.
- `git status --porcelain -uall` at verification: ` M corpus_architect/lifecycle.py`; ` M tests/test_lifecycle.py`; `?? qa_qc/reports/DBF-G2-LIFECYCLE_iter2_coder.md`. Changes from `dc1766a` comprise those fixes/tests and the dispatch/probe handoff updates; no unexpected source/docs/tests. No source/config/test edits made by QAQC.
- Test integrity: AST comparison `tests/test_cli_wrapper.py` vs `b2f0016`: `BASE_TESTS 77 CURRENT_TESTS 77 REMOVED [] CHANGED []`; `tests/test_lifecycle.py` exists as new G2 suite. `python -m pytest tests/test_license_policy.py -q`: **55 passed in 18.53s**.
- Harvester `git -C "C:\Git\Dataset Harvester" status --porcelain`: empty (Git emitted only its untracked-cache warning).

## 3. Probe and falsification

Ran `python qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa_evidence/probe_g2.py` from the CA root. Its output included `PASS L1 strict rejects ... true (bool)` / `1.0 (float)`, `PASS T2: replay leaves an already-current request_status.json byte-identical`, `PASS T7: authorized attempt 2 runs`, `PASS T9/L4: abandon_request acquires the per-request advisory lock`, reconcile adoption/close-local-marker checks, and ended **`SUMMARY: 120 passed, 0 failed`**. The probe’s harness is a generic CLI stub (phase chosen from argv; request/attempt state driven by JSON config), and its assertions inspect artifact bytes, invocation logs, status/seals, and exact CLI argv rather than expected fixture names. It contains copy-based mutants, not production fixture special-cases.

Mutant evidence (each probe result reported `rc=1` for the intended selector): (a) sealed record overwrite; (b) conflicting payload; (c) authorization bypass; (d) duplicate lessons; (e) failure to recover valid unsealed record; (f) direct/non-CLI marker closure; (g) close-local-markers on open request. Pristine control: `exit codes=[0, 0, 0, 0, 0, 0, 0]`.

Additionally used a detached `git worktree` at pre-fix `dc1766a`, copied the current regression test module into that isolated worktree, and ran `python -m pytest tests/test_lifecycle.py -q -k 'rejects_bool_and_float_for_int_fields or replay_does_not_rewrite_a_current_status_across_a_clock_change or abandon_request_acquires_the_request_lock'`. Real output: **10 failed, 67 deselected**. Failures were the expected defects: all strict-int cases accepted, replay changed `request_status.json` bytes, and abandon spy saw `acquired == []`. This confirms the new regression checks fail on the pre-fix implementation for the intended reasons. Worktree was removed afterwards.

## 4. Implementation and adversarial hand-checks

Read `lifecycle.py` validation, lock, `pre_run_check`, `finalize_attempt`, status seal repair, abandon/status/reconcile paths; `loop.py` lifecycle branch, incremental rail, and finalization; CLI run/status/abandon/reconcile dispatch; and the three-doc diff. Status/seal integer validation uses `_is_exact_int`; seals use exclusive `O_CREAT|O_EXCL`; replay verifies record hash/schema and calls status self-heal; current status reflection returns without writing. Abandon validates inputs then performs load/check/write inside `request_lock`. Reconcile uses subprocess CLI calls for `--list-requests`/`--clear-request`; no `sqlite3` or Harvester DB/table reference in lifecycle implementation. No probe-specific fixture ID branch observed.

Adversarial results, from the executable probe plus targeted regression run:
- Duplicate retry after record-before-lessons and after lessons-before-seal: recovery does not re-harvest; lessons deduplicate; no duplicate clear invocation. Probe: `PASS T5: recovery completes from a valid unsealed record without re-harvest`; `PASS T5: recovery with existing lessons/clear-request is fully idempotent`.
- Seal present/status stale or missing: replay repairs stale/missing store; already-current store unchanged. Probe: `PASS T5: replay self-heals a missing status...`; `PASS T5: replay repairs a stale status...`; `PASS T2 ... byte-identical`.
- Corrupt/missing sealed record: bounded integrity refusal; no rerun. Probe `PASS T4: sealed record tamper...` and delete case.
- Different status `request_id`: bounded refusal before invocation. Probe `PASS T1/L4: status request_id mismatch refused before invocation`.
- Legacy terminal/non-terminal attempts: probe adoption reports closed by attempt 4, valid legacy seals; nonterminal cases stay open; lessons unchanged (`lessons 3->3`).
- Missing config / CLI failure: `local_tombstone: unknown`, exit code recorded. Probe `PASS T10: list-requests CLI failure -> local_tombstone unknown...`.
- Open request close-local-markers: bounded refusal and no clear call. Probe `PASS T10: --close-local-markers on an OPEN request refused`.
- Payload fingerprint canonicalization: key-order independent and nested value change changes digest. Probe `PASS L2: payload_sha256 equals canonical formula; key order independent` and `PASS L2: nested value change alters payload_sha256`.
- Supported-CLI reconciliation and exact close argv are covered by the probe; receipt-only/adoption and nonzero clear behavior also pass.
- Live-copy reconciliation was **NOT RUN**: optional; the dispatch warns copied configs resolve relative paths to live scratch DBs, so avoiding that mutation risk was safer. Fake-stub coverage exercised adoption and marker handling.

## 5. Criteria

- **L1 MET** — strict status shape/field validation and exact-integer rules, atomic UTF-8/LF writes, `allow_nan=False`; mismatch refusal evidenced by probe.
- **L2 MET** — canonical JSON fingerprint formula and nested-value sensitivity evidenced.
- **L3 MET** — nine-field seal, strict types, exclusive creation, corrupt-seal errors evidenced.
- **L4 MET** — lock timeout/crash release/concurrency, identical replay/no-write, conflict/integrity refusal, recovery and authorization/reopen evidenced.
- **L5 MET** — record/lessons/rail/clear/seal/status finalization is idempotent; crash windows self-heal; probe and tests pass.
- **L6 MET** — status read-only/derived view and abandon open-only/locked behavior; CLI checks pass.
- **L7 MET** — reconciliation only through supported CLI, unknown/open/absent, adoption, receipts, closed-only actor/reason marker closure; tests/probe pass.
- **L8 MET** — only the three specified docs changed; wording truthful and stale sentence removed.
- **L9 MET** — 455 tests, pyflakes clean, schemas/version/fences/EOL/test integrity pass; pre-fix regression run fails for intended causes; mutants a–g killed/control passes. **CR=0.**

## 6. Findings and verdict

No material findings. Iteration-2 changes address the observed strict typing, replay no-write and abandon-lock gaps; tests are not weakened or removed. Optional live-copy check was not run as stated above; its behavior was exercised against the isolated fake Harvester probe.

## 7. HANDOFF RETURN

=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE — request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: dc1766a + working tree
HEAD_AT_RETURN: 3726e0a
TREE_AT_RETURN: 2 modified, 2 untracked (QA report included)
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G2-LIFECYCLE_iter1_qa.md
BATTERY:
  pytest: PASS 455 passed
  pyflakes: PASS exit 0
  version: PASS corpus-architect 0.9.0
  schemas-compile: PASS
  schema-fenced: PASS byte-identical
  harvester-untouched: PASS clean
  scope: PASS expected code/test/docs and handoff evidence only; no unexpected changes
  eol: PASS CR=0 audited files
PROBE: PASS 120 passed, 0 failed; checks include L1-L7, battery/fences/docs/integrity; mutants a-g each killed by intended test; pristine control passes
HAND_CHECKS:
  §3.1 L1/L2/L3 formats: PASS strict validation, canonical fingerprint, exclusive seal; schema/fences evidence above
  §3.2 L4 replay/conflict/recovery: PASS identical no-write, conflicts/integrity refusal, unsealed recovery
  §3.3 Authorization: PASS required for subsequent/closed request, reopen history, first attempt exempt
  §3.4 L5 idempotent tail: PASS lessons/rail/clear/seal/status and crash self-heal
  §3.5 Locking: PASS timeout, crash release, concurrent serialization, abandon lock
  §3.6 L6 CLI: PASS read-only status, derived view, bounded failures, locked abandon
  §3.7 L7 reconciliation: PASS supported CLI only, adoption/receipts/closed-only marker closure; optional live-copy NOT RUN for safety
  §3.8 L8 docs: PASS three named docs only; stale sentence absent
  §3.9 L9 battery/falsification/fences: PASS 455, pyflakes 0, schemas/version/fences, CR=0, pre-fix regressions fail as intended, mutants/control pass
  §4.1 Probe: PASS 120/0; key PASS lines quoted in §3
  §4.2 Battery/fences: PASS all commands and status verified
  §4.3 Test integrity: PASS 77/77 existing CLI tests AST-identical; license policy 55 passed
  §4.4 Code/docs review: PASS lifecycle/loop/CLI/docs read; supported CLI boundary, no SQLite use or fixture-specific logic found
  §4.5 Independent adversarial cases: PASS all cases listed in §4 evidenced by probe/targeted tests
  §4.6 Live-copy check: NOT RUN (optional; relative state_db paths risk mutating original scratch DBs)
CRITERIA:
  L1 MET — exact int/status validation, atomic store and request-id mismatch probe
  L2 MET — canonical order independence and nested value sensitivity probe
  L3 MET — strict exclusive seal and corrupt-seal refusal probe
  L4 MET — replay/conflict/recovery/authorization/locking evidence
  L5 MET — idempotent tail and crash-window self-heal evidence
  L6 MET — status/abandon read-only and lock tests
  L7 MET — supported Harvester CLI reconciliation and close policy evidence
  L8 MET — only named docs; lifecycle language truthful
  L9 MET — battery/fences/integrity/mutants/pre-fix tests; CR=0
MUTANTS: a KILLED; b KILLED; c KILLED; d KILLED; e KILLED; f KILLED; g KILLED; pristine control PASS
FINDINGS: none
VERDICT: PASS
=== END HANDOFF RETURN ===
