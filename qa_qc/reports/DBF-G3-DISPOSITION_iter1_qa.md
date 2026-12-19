# DBF-G3-DISPOSITION — QAQC iteration 1

## 1. Header
- Task: DBF-G3-DISPOSITION; MODE A; base `2b7243e`; HEAD at return `d0c55ce`.
- Reviewed artifact: working tree at dispatch; no source, tests, config, or probe edits made by QAQC.
- Report: `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa.md`.

## 2. Independent battery and scope
Commands run in `C:\Git\Corpus Architect`:

```text
python -m pytest tests -q
532 passed in 143.69s (0:02:23)

python -m pyflakes corpus_architect tests
[no output; exit 0]

python -m corpus_architect --version
corpus-architect 0.10.0

python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
```

Fence/scope outputs:

```text
git diff 2b7243e -- schemas tests/fixtures README.md LICENSE
[empty]
git diff 2b7243e --name-only -- docs
docs/HARVEST_HANDOFF.md
git diff 2b7243e --name-only -- tests
[empty]
git status --porcelain -uall
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/errors.py
 M docs/HARVEST_HANDOFF.md
 M pyproject.toml
?? corpus_architect/disposition.py
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md
?? qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md
?? tests/test_disposition.py
git -C "C:\Git\Dataset Harvester" status --porcelain
[empty; git emitted only the untracked-cache informational warning]
```

The working-tree changes match the dispatch's expected artifact set (the two coder reports were added after that dispatch inventory). `git diff 2b7243e --stat` additionally includes two files committed at HEAD by the QAQC dispatch itself (`handoffs/DBF-G3-DISPOSITION_qaqc_handoff_dispatch.md` and the executable probe); these are not working-tree scope drift. CR audit with `read_bytes().count(b'\r')` returned `0` for all nine changed/new working-tree files. No existing test file is modified; `tests/test_disposition.py` is new. Schema, fixtures, README, LICENSE identity checks are clean.

## 3. Executable probe
Ran exactly `python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`. Real output ended:

```text
PASS  mutants: pristine control passes all five kill tests  -- exit codes=[0, 0, 0, 0, 0]
PASS  mutant (a) mutate sealed record on decide killed  -- rc=1 selector=test_decide_never_touches_sealed_record_bytes
PASS  mutant (b) submit with empty approvals accepted killed  -- rc=1 selector=test_submit_with_empty_approvals_refused_rule_f
PASS  mutant (c) rewrite envelope on identical replay killed  -- rc=1 selector=test_replay_is_zero_write
PASS  mutant (d) accept conflicting disposition killed  -- rc=1 selector=test_conflicting_disposition_decision_refused
PASS  mutant (e) skip seal record_sha256 check killed  -- rc=1 selector=test_decide_refuses_tampered_record_sha
SUMMARY: 98 passed, 1 failed
FAILED CHECKS: scope: tracked modified set == expected (new files untracked)
```

All substantive D1-D6, replay/outbox no-partial-write, real live-record return-for-archival trace, and mutant/control checks printed PASS. Probe's only failure is its scope assertion: it treats files added by the dispatch commit since base as tracked modifications. Independent `git status --porcelain -uall` confirms those files are committed at HEAD, not working-tree modifications, and the dirty-tree file set matches the handoff. This is a probe assertion defect, but the required probe result is not the expected 99/0.

## 4. Code and hand-check review
Read the full `corpus_architect/disposition.py`, CLI decide wiring, errors, docs diff, schema property, coder handoffs and both coder reports. The implementation uses the request lock; validates seal, schema, record hash, key and payload hash; rejects non-pass outcomes and empty-submit approvals; validates the composed record with the existing validator; produces the stated 15-key sidecar / 16-key ack; and pins package artifacts. Iteration-2 replay validates ack/envelope/outbox before writes; default-outbox delivery with missing ack prevents redelivery into a different outbox. Existing schema was not changed. Docs changes are limited to `docs/HARVEST_HANDOFF.md` and document immutability/rule (f). No fixture-specific branching or swallowed broad exceptions observed in the reviewed module.

Independent replay/outbox/error checks are evidenced by probe PASS output, including divergent ack + missing envelope no partial write; different outbox with ack present/absent no new envelope; same-outbox self-heal and no-write replay. The probe verifies the live-record copy trace and CLI submit trace. The committed regression suite reports 532 total passing tests. However, no independent execution of the new tests against the pre-fix commit/worktree was performed in this QAQC run; the coder's mutant tests run against injected mutants, not the pre-fix base.

### Hand checks (dispatch §3)
1. Probe run: 98 PASS / 1 FAIL; details above, including D1-D6, trace and mutants.
2. Battery/fences reproduced: 532 pass; pyflakes zero; version 0.10.0; schemas compile; fences/doc scope/EOL/Harvester clean; exact status above.
3. Source/report inspection: D1-D7 implementation and rule (f), composed validation, pins/shapes and iter2 validate-before-write logic reviewed; mutant probe checks PASS. No schema changes.
4. Adversarial cases: probe independently exercised unsealed/corrupt attempt, refine outcome, empty-submit / empty-archival, corrupt disposition, replay/self-heal, divergent ack/envelope, and outbox-switch cases with PASS results. The exact independent hand-check list was not fully reproduced separately (notably independently tampered-but-valid correlation hash and deleted required artifact were probed through corresponding existing tests/probe cases rather than an additional QA-authored harness).
5. Trace: probe PASS for submit and real live-record archival; output explicitly says both JSON ack traces tie to package hashes, and replay/self-heal tests pass. I did not independently create and run a separate trace script.

## 5. Criteria and findings
- D1 MET — integrity matrix/probe PASS; record/seal immutability asserted.
- D2 MET — rule (f), outcomes, input bounds and composed schema PASS.
- D3 MET — exact sidecar/pins/contributors and required-artifact refusal PASS.
- D4 MET — envelope byte identity and ack fields/hashes PASS.
- D5 MET — replay, self-heal, conflicts, validate-before-write/outbox refusal PASS.
- D6 MET — CLI format/bounds/lock/concurrency checks PASS.
- D7 MET — docs/version and schema fences clean.
- D8 UNMET for QA acceptance: full suite/fences/mutants pass, but mandatory executable probe returns 98/1 rather than 99/0; pre-fix regression verification was NOT RUN.

### FAILURES
1. **Probe check failure (false-positive scope assertion):** probe output is `SUMMARY: 98 passed, 1 failed` with `FAILED CHECKS: scope: tracked modified set == expected ...`. Independent status shows no unplanned working-tree files; the unexpected paths are committed dispatch artifacts after base. Required change: correct the probe's scope baseline to distinguish changes committed at dispatch HEAD from task working-tree changes, then rerun and produce `SUMMARY: 99 passed, 0 failed`.
2. **Pre-fix regression falsification not established:** no git worktree run of the new regression tests against the pre-fix commit was performed. Required change: in a disposable git worktree at `2b7243e`, run the new regression selectors against the pre-fix implementation using the probe's copy-based method and record failures by expected assertion (not import/syntax error), then verify pristine control.

## 6. Verdict
FAIL. The implementation evidence is strong, and no source acceptance defect was demonstrated, but the QA acceptance bar requires a clean probe result and firsthand pre-fix regression proof. CR=0; schema/fence and Harvester checks are clean.

=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION — Project Architect disposition persistence + acknowledged transport
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2b7243e + working tree
HEAD_AT_RETURN: d0c55ce
TREE_AT_RETURN: 5 modified, 4 untracked
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter1_qa.md
BATTERY:
  pytest:             PASS 532 passed
  pyflakes:           PASS exit 0
  version:            PASS corpus-architect 0.10.0
  schemas compile:    PASS
  schema-fenced:      PASS byte-identical
  harvester-untouched: PASS clean
  scope:              PASS working-tree expected set; probe scope assertion false-positive (FAIL)
  eol:                PASS CR=0
PROBE: 98 passed, 1 failed (scope assertion); D1-D6/outbox/trace and mutants a-e + pristine control PASS
HAND_CHECKS:
  1. Probe: 98/1; PASS sections and scope failure quoted above.
  2. Battery, schema/doc/test fences, status, EOL, Harvester clean reproduced.
  3. Full disposition + wiring/docs/reports reviewed; D1-D7 findings above.
  4. Probe adversarial cases PASS; full independent dispatch case list not separately rerun.
  5. Probe submit + live-record archival traces PASS; separate QA script NOT RUN.
CRITERIA:
  D1: MET — integrity probe and immutable record/seal checks.
  D2: MET — rule (f), composed schema, input/outcome tests.
  D3: MET — 15-key document, package pins and required artifact cases.
  D4: MET — byte-identical envelope and 16-key ack checks.
  D5: MET — replay/self-heal/conflict and iter2 outbox checks.
  D6: MET — CLI, lock and concurrent identical call checks.
  D7: MET — docs/version, no schema changes.
  D8: UNMET — probe 98/1 and pre-fix worktree regression proof NOT RUN.
MUTANTS:
  a: KILLED; pristine control PASS.
  b: KILLED; pristine control PASS.
  c: KILLED; pristine control PASS.
  d: KILLED; pristine control PASS.
  e: KILLED; pristine control PASS.
FINDINGS:
  1. qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py scope assertion — counts dispatch-committed files as task dirty-tree drift.
  2. Pre-fix regression worktree evidence — NOT RUN.
VERDICT: FAIL
FAILURES:
  1. Fix probe scope assertion to compare working-tree changes against expected task files; rerun with 99 passed, 0 failed.
  2. Prove regression tests fail for the right reason on pre-fix 2b7243e in a disposable worktree; report expected assertion failures and pristine control.
=== HANDOFF RETURN ===
