# CA-V2-JUDGE iteration 2 — QAQC report

1. Header: task CA-V2-JUDGE; role QAQC; iteration 2; mode A; base 7a568e3 (iteration base 1ca668c); HEAD 2ec68da; date 2026-12-14. Repo `C:\Git\Corpus Architect`. At return: 3 modified, 1 untracked (coder report). The hand-check script was created under the permitted evidence directory, executed, and removed.

2. Commands run + trimmed output

- `python -m pytest tests -q` → `281 passed in 24.49s`.
- `python -m pyflakes corpus_architect tests` → `PYFLAKES_EXIT=0`.
- `python -m corpus_architect --version` → `corpus-architect 0.5.0`.
- Schema compile one-liner → `schemas compile`.
- Required probe command `python qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py` → full observed output:

```text
PASS  pytest suite  -- 281 passed in 24.40s
PASS  pyflakes  -- exit=0
PASS  version 0.5.0  -- corpus-architect 0.5.0
PASS  schemas compile
PASS  EOL CR=0  -- {}
PASS  schemas byte-identical
PASS  fenced files byte-identical
PASS  no test removed/changed in test_cli_wrapper.py  -- removed=[] changed=[] added=22
PASS  test_judge.py is new
PASS  sampling matches independent rank (seed 0)  -- got=[('train', 1), ('train', 5), ('train', 0), ('eval', 3), ('eval', 1)] want=[('train', 1), ('train', 5), ('train', 0), ('eval', 3), ('eval', 1)]
PASS  same seed identical
PASS  different seed differs
PASS  no cross-split padding
PASS  parser rejects all bad payloads
PASS  parser accepts valid + ignores extra top-level
PASS  unconfigured -> J1, caller never invoked
PASS  zero rows -> J1, caller never invoked
PASS  caller raises -> J1
PASS  garbage payload -> J1
PASS  success -> assessed true, model id only, sampled
PASS  corrupt split -> J1 (iter2), caller never invoked
PASS  every review shape is schema-valid
PASS  allow_nan=False refuses NaN
PASS  allow_nan=True emits NaN
PASS  pristine control passes all four kill tests
PASS  mutant (a) accepted flip on score<0.5 killed  -- targeted test failed as intended
PASS  mutant (b) J1 aspect renamed killed  -- targeted test failed as intended
PASS  mutant (c) inverted sampling rank killed  -- targeted test failed as intended
PASS  mutant (d) allow_nan=True killed  -- targeted test failed as intended

SUMMARY: 29 passed, 0 failed
```

3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| J1 | MET | Probe config/J1 coverage; unconfigured returns J1 before file read (probe + judge.py source). |
| J2 | MET | Iteration-1 verified CLI/endpoint behavior and unchanged code; regression suite 281 pass. |
| J3 | MET | Probe reports train 1,5,0 / eval 3,1; independent hash recomputation below confirms train rank. |
| J4 | MET | Probe parser matrix passes; source and suite unchanged. |
| J5 | MET | Existing HTTP implementation unchanged; tests remain offline and use injected caller. |
| J6 | MET | Probe verifies no-call J1 branches and schema-valid reviews; corrupt split newly covered. |
| J7 | MET | Inspected twin test's `_verdict_triple`: all six required keys are compared; iteration-1 probe and suite pass. |
| J8 | MET | Probe says schemas byte-identical; all review shapes schema-valid; suite passes. |
| J9 | MET | Four battery commands pass; probe confirms EOL, fenced identity and test AST integrity; harvester status empty. |
| J10 | UNMET | Probe's mutant (c) is syntactically invalid, so its nonzero test exit does not demonstrate the pinned sampling assertion kills an inverted rank. Reproduction below. |
| K1 | MET | judge.py `review_attempt`: judge-none return precedes read; load/sample now in `try/except`, exception maps to `_unassessed`. Corrupt split probe + test pass. |
| K2 | MET | Two tests assert corrupt split J1/no caller and end-to-end persisted valid record/verdict equality; source inspected below. |
| K3 | MET | 281 passed, pyflakes 0, version 0.5.0, schemas compile/identity, CR=0, harvester clean. |

4. Firsthand checks

- Probe source audit: imports the real module at lines 158-160 (`from corpus_architect import judge as J`); `write_splits` writes actual train/eval JSONL files at 151-155; test operations call `J.review_attempt` and `J.sample_records`. Caller stubbing occurs only through `caller=` lambdas/sentinel at 243-263. Mutant source anchors are listed at 53-68 and applied to copied package trees at 280-304. Anchors (a), (b), and (d) match real production statements. Anchor (c) does not produce a valid Python mutation (see finding).
- Independent J3 recomputation, separate from the probe function: SHA-256 rank using `0\0train\0{index}\0{source_dataset}\0{sha}` gave the three lowest train indices `[1, 5, 0]`. Probe output independently reports pinned full result `[('train',1),('train',5),('train',0),('eval',3),('eval',1)]`.
- Twin verdict comparison: inspected `test_advisory_invariance_judge_score_zero_keeps_verdict` at tests/test_cli_wrapper.py:1186-1214. It compares `_verdict_triple(judged) == _verdict_triple(twin)`; helper contains accepted, reason, confidence, criteria_results, approved_datasets, and outcome. Both runs use separate harnesses, and judge review is asserted assessed with score 0.0.
- Iteration-2 fix: judge.py `review_attempt` checks `judge is None` and returns at lines 414-415 before the guarded `load_split_rows` / `sample_records` at 416 onward. The corrupt-split unit test at tests/test_judge.py:530-552 writes malformed JSON, asserts the J1 shape and exception/file/line evidence, and asserts no caller calls. The end-to-end test at tests/test_cli_wrapper.py:1299-1328 checks successful outcome, J1 record, comparison to a judge-free twin, persisted review equality, and `RECORD_VALIDATOR.validate`.
- Mutant (c) verification: reproduced the probe's exact anchor replacement in memory and compiled the result. Output: `MUTANT_C_SYNTAX_ERROR line=211: Generator expression must be parenthesized`. Therefore the probe's `rc != 0` check at line 304 marks a syntax/import failure as a killed mutant, not a test detecting inverted rank. Other three mutant statuses are probe-observed, but mutant suite is not fully falsified as required.

5. Scope / byte-identity / EOL / coverage

Probe: `PASS EOL CR=0 -- {}`, schemas byte-identical, fenced files byte-identical, `no test removed/changed ... removed=[] changed=[]`, test_judge.py new. Git status contains only three expected modified files and coder report untracked. Harvester status empty. Coverage NOT RUN (not a requirement in this iteration).

6. Falsification results

Probe reports pristine control pass and mutants (a),(b),(d) killed. Mutant (c) NOT VALIDLY KILLED: exact replacement creates SyntaxError before targeted test assertions. Reproduction: `compile(mut,'mutant_judge.py','exec')` → `SyntaxError line 211: Generator expression must be parenthesized`.

7. Failures

1. J10(c) falsification is a false positive — evidence: `probe_judge.py:63-65` inserts `, reverse=True` into a generator-expression argument; independently applying that exact replacement yielded `MUTANT_C_SYNTAX_ERROR line=211: Generator expression must be parenthesized`. The probe checks only nonzero return code at line 304, so syntax failure is counted as a kill. Required change: make the copied mutant syntactically valid while reversing rank order, and require the targeted pinned-indices test to fail for an assertion mismatch (not collection/import/syntax error); rerun pristine control and all four mutants with failure reason captured.

8. Open flags for the next role

- Repair the probe/mutant-c validation; other battery and hand-checks observed clean.
- Do not infer correctness of sampling mutation from an invalid program failing to run.

9. === HANDOFF RETURN === block

=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C), iteration 2
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: 2ec68da
TREE_AT_RETURN: 3 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter2_qa.md
BATTERY:
  pytest:           PASS 281 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.5.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN (expected three modified + coder report)
  eol:              CLEAN (probe: CR=0)
PROBE:
  probe_judge.py:   PASS 29/29 (command exits successful; mutant-c failure is a false-positive kill as described)
HAND_CHECKS:
  - rank recompute — observed train indices [1, 5, 0]; probe pinned full train/eval [1,5,0]/[3,1], match
  - twin-run test inspected — yes, all six fields in `_verdict_triple`
  - iter2 fix + 2 tests — yes, guard/early None return correct; both tests non-vacuous and passed
  - battery reproduced — 281 passed; pyflakes exit 0; version 0.5.0; schemas compile
CRITERIA:
  J1 MET — D3/J1 probe passes; early no-config return confirmed
  J2 MET — prior verified implementation unchanged; suite passes
  J3 MET — independent train rank [1,5,0], probe confirms full pinned indices
  J4 MET — strict parser probe passes
  J5 MET — implementation unchanged, offline caller stubbing verified
  J6 MET — J1 matrix/schema probe passes, corrupt split test passes
  J7 MET — inspected test compares all six verdict fields
  J8 MET — probe confirms schema identity and review validity
  J9 MET — battery, EOL/fences/harvester checks pass
  J10 UNMET — mutant (c) fails syntax, not intended assertion
  K1 MET — guarded read/sample fault returns J1; judge=None precedes file read
  K2 MET — unit + persisted end-to-end regression tests are substantive
  K3 MET — battery/fence/EOL requirements pass
FINDINGS:
  1. [material] probe mutant (c) is syntactically invalid and its generic nonzero-exit test falsely counts it killed; reproduction and required change in §7.
VERDICT: FAIL
=== END RETURN ===
