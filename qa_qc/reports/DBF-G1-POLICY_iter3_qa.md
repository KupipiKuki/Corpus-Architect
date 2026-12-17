# DBF-G1-POLICY iteration 3 QAQC

## Inputs and state

Read the iteration-3 handoff in full, the iter2 QA and coder reports, both coder handoffs, iter1 QA report, and the source design references. HEAD=`72442d3`; base=`7ac8d6f`. The worktree has only the reported coder source/test modifications, the two prior reports, and this QA iteration's evidence script/report; architect handoff/probe files are committed after base. No source/test/config edits made by QAQC. The Harvester repository was only queried for status and remained clean.

## Battery and fences

- `python -m pytest tests -q`: **378 passed in 31.76s**.
- `python -m pyflakes corpus_architect tests`: exit 0, no output/findings.
- `python -m corpus_architect --version`: `corpus-architect 0.8.0`.
- Explicit schema validation command returned `schemas compile` for both `harvest_request.schema.json` and `attempt_record.schema.json`.
- `git diff 7ac8d6f -- schemas docs tests/fixtures README.md LICENSE`: empty.
- `git diff 7ac8d6f -- tests/test_cli_wrapper.py`: empty. `git diff 7ac8d6f -- tests/test_license_policy.py`: additions only; no existing tests removed/changed/skipped.
- CR byte counts: `{'corpus_architect/license_policy.py': 0, 'tests/test_license_policy.py': 0}`.
- `git status --porcelain -uall`: `M corpus_architect/license_policy.py`, `M tests/test_license_policy.py`, untracked iter2 coder/QA reports and this iteration's independent evidence script (all expected/report-only paths).
- `git -C C:\Git\Dataset Harvester status --porcelain`: empty. PowerShell emitted only its untracked-cache warning.

## Probe execution and source review

Ran `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py`. Its actual final output was `SUMMARY: 66 passed, 0 failed`. Relevant output included `PASS reference-gated real-Harvester decide-license contract test passes -- 1 passed, 54 deselected in 4.87s`, `PASS pristine control passes all six kill tests -- exit codes=[0, 0, 0, 0, 0, 0]`, and `PASS mutant (a)` through `PASS mutant (f)`; each mutant output identified the intended test/assertion failure, not a SyntaxError.

Ran `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1_adversarial.py`. Actual final output: `SUMMARY: 16 passed, 0 failed`. Per-vector output:
- `PASS A. partial apply raises bounded LicensePolicyError (apply_failed=1)`
- `PASS A. partial apply phases: discovery -> 2 decide -> final, no clear-request`
- `PASS A. partial apply receipt counts/status (applied=1, apply_failed=1, unlisted=1, blocked)`
- `PASS A. partial apply per-entry outcomes (org/a applied exit 0, org/c apply_failed exit 1)`
- `PASS A. partial apply rail has 2 decide calls with exit codes [0, 1]`
- `PASS A. partial apply writes receipt + frozen snapshot + rail; NO record/lessons/clear -- record=False lessons=False`
- `PASS A. partial apply: only org/a decision appended; org/c rejected; reports correct -- decisions=['org/a']`
- `PASS B1. overwritten final verdict/reason -> verify_failed blocks, bounded error`
- `PASS B1. receipt: verify_failed=1 blocked; entry final (ALLOWED, LICENSED)`
- `PASS B1. no record, no lessons, no clear-request, rail has decide+final check`
- `PASS B2. missing final contributor -> verify_failed blocks, no record/lessons/clear`
- `PASS C. duplicate keys rejected by loader (bounded LicensePolicyError)`
- `PASS C. duplicate-key snapshot CLI: exit 1, one bounded line, no workspace/invocation`
- `PASS D. case-differing id never matches: unmatched, no CLI call, unlisted untouched`
- `PASS E. absent revision REV_C is a valid concrete 40-hex revision`
- `PASS E. valid absent 40-hex revision: unmatched, no CLI call, persists as non-failure`

Reviewed probe source, especially `probe_g1_adversarial.py:40-135` (fake CLI), `:297-486` (vector setup/assertions). It uses a self-contained temp-dir stub and explicit per-case state/overrides to simulate required failures, final report overrides and dropped contributors. This is fixture-driven test setup, not a production probe-specific branch: tested production matching/validation calls are the ordinary `LP.load_policy_snapshot`, `loop.run_attempt`, and `LP.match_and_apply`; stub controls do not alter production source. Assertions check log phases, decisions, receipt, frozen bytes, rail, report and record/lessons absence. No swallowed production exception or silent drop observed. The duplicate-CLI assertion checks no attempts workspace; loader path is called before invoking the deliberately nonexistent Harvester.

## Independent hand checks

Created and executed `C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter3_independent.py` (QA evidence only). Exact output:
```
PASS own duplicate-key: LicensePolicyError, single-line <=400: license policy snapshot: duplicate entry key (dataset_id, category, revision)=('org/a', 'python', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
PASS own case-differing: outcome=unmatched, cli_exit_code=None, runner_calls=0
PASS own valid-absent-revision: outcome=unmatched, cli_exit_code=None, runner_calls=0
```
This independently loads snapshots and calls the production exact matching function with a spy replacing `runner.decide_license`, asserting zero invocations for case mismatch and a syntactically valid absent revision. The duplicate key is independently YAML-loaded and asserted to yield bounded `LicensePolicyError`.

A–E confirmed: A multi-entry partial apply blocks with complete specified evidence and no record/lessons/clear; B1 overwritten verdict/reason and B2 missing contributor both block with `verify_failed`; C duplicate entries rejected before workspace/invocation; D case difference is unmatched with no CLI call and unlisted contributors untouched; E valid but absent 40-hex revision is unmatched, no CLI call, and non-failure. Independent spot checks additionally confirmed C, D and E. No source defect found.

## Criteria

- **P1 MET** — malformed decisions and mixed-type keys handled by bounded validation; iter2 regression suite and probe pass; duplicate case additionally independently verified.
- **P2 MET** — full suite/probe pass; adversarial invalid snapshot check reports CLI exit 1, one bounded error line, no workspace/invocation; no-policy flow probe passes.
- **P3 MET** — exact matching behavior supported by probe A/D/E and independent direct checks; case mismatch and absent revision do not invoke runner.
- **P4 MET** — B1 overwritten verdict/reason and B2 missing contributor both yield `verify_failed` and prevent finalization.
- **P5 MET** — A partial apply persists receipt/frozen bytes/rail and does not persist record or lessons or clear request; B block paths similarly do not finalize.
- **P6 MET** — no-policy one-export-check unchanged; invalid/duplicate snapshots fail before invocation; no wildcard/case-fold match.
- **P7 MET** — Harvester clean; reference-gated contract test actually ran: 1 passed, 54 deselected.
- **P8 MET** — 378 tests, pyflakes, schemas, version, fences/EOL, test integrity, six intended-killed mutants/control and all adversarial vectors verified.

## Findings

None. QAQC created only the evidence script and report under `qa_qc/reports/`; no production defect or probe-specific production behavior found.

## Return

=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY — license policy snapshot + pre-export --decide-license application
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 7ac8d6f
HEAD_AT_RETURN: 72442d3
TREE_AT_RETURN: coder changes `corpus_architect/license_policy.py`, `tests/test_license_policy.py`; prior coder/QA reports plus QA iter3 evidence script/report under qa_qc/reports; architect handoff/probe updates committed after base
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter3_qa.md
BATTERY:
  pytest: PASS 378 passed in 31.76s
  pyflakes: PASS exit 0, no findings
  version: PASS corpus-architect 0.8.0
  schemas-compile: PASS both Draft 2020-12 schemas; `schemas compile`
  schema-fenced: PASS diff empty vs 7ac8d6f
  harvester-untouched: PASS porcelain empty; real contract 1 passed, 54 deselected
  scope: expected coder files and reports; architect handoff/probes committed after base
  eol: PASS CR=0 on both changed source/test files
PROBE: `probe_g1.py` SUMMARY 66 passed, 0 failed; `probe_g1_adversarial.py` SUMMARY 16 passed, 0 failed. Mutants a-f killed by intended tests; pristine control exit codes [0, 0, 0, 0, 0, 0]. Reference real-Harvester test ran: 1 passed, 54 deselected.
HAND_CHECKS:
  §5 item 1: both probes executed; summaries and per-vector PASS output quoted in report; source reviewed for fixture special-casing.
  §5 item 2: pytest 378; pyflakes 0; version 0.8.0; schemas compile; fenced diffs empty; CLI wrapper unchanged; license test diff additive; CR=0; Harvester clean.
  §5 item 3: independent script reproduced duplicate bounded error and direct matching checks for case-differing ID and absent valid revision; all passed.
  §5 item 4: reference test 1 passed, 54 deselected, not skipped; final Harvester status empty.
  Vector A: PASS — two-entry partial apply blocked; receipt/frozen snapshot/rail present; no record, lessons, clear; `[0,1]` decide exits.
  Vector B1: PASS — overwritten verdict/reason yields bounded `verify_failed`; no record/lessons/clear.
  Vector B2: PASS — missing final contributor yields `verify_failed`; no record/lessons/clear.
  Vector C: PASS — duplicate snapshot keys bounded loader error; CLI exit 1 one line, no workspace/invocation.
  Vector D: PASS — case-only ID mismatch unmatched, no CLI call, unlisted untouched; independent direct call confirms zero runner calls.
  Vector E: PASS — valid absent 40-hex revision unmatched/no call/non-failure; independent direct call confirms zero runner calls.
CRITERIA:
  P1 MET — bounded malformed-type/mixed-key tests and probe; duplicate-key independently verified.
  P2 MET — CLI prevalidation/no-policy behavior passes probe and tests.
  P3 MET — exact tuple matching; D/E probe and independent calls have no runner invocation.
  P4 MET — overwritten and missing contributor verification failures block.
  P5 MET — partial apply and verification failures preserve evidence and prevent record/lesson/clear.
  P6 MET — explicit fail-closed validation and no-policy unchanged; exact matching confirmed.
  P7 MET — Harvester untouched; real reference contract test passed, not skipped.
  P8 MET — battery, fences, test integrity, mutants/control and adversarial vectors pass; CR=0.
MUTANTS:
  (a) KILLED — exact-key fallback mutant; intended validation/verification assertion.
  (b) KILLED — no block outcomes; conflicting-decision test.
  (c) KILLED — final verification disabled; verify assertion.
  (d) KILLED — auto-allow unlisted; intended test.
  (e) KILLED — extra no-policy export check; intended test.
  (f) KILLED — revision shape disabled; LicensePolicyError assertion.
  control: PASS — six exit codes [0, 0, 0, 0, 0, 0].
FINDINGS: None.
VERDICT: PASS — CR=0.
=== END HANDOFF RETURN ===
