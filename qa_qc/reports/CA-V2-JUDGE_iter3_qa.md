# CA-V2-JUDGE iteration 3 — QAQC report

1. Header: task CA-V2-JUDGE; role QAQC; iteration 3; mode A; base 7a568e3; HEAD e001f4a; date 2026-12-14. Repo `C:\Git\Corpus Architect`. Worktree has 3 modified product files (unchanged iteration-2 implementation/tests) and 1 untracked iteration-2 coder report. No task files edited.

2. Commands run + output

- `python qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py` → exit 0; full output:

```text
PASS  pytest suite  -- 281 passed in 24.54s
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
PASS  pristine control passes all four kill tests  -- exit codes=[0, 0, 0, 0]
PASS  mutant (a) accepted flip on score<0.5 killed  -- rc=1 FAILED tests/test_cli_wrapper.py::test_advisory_invariance_judge_score_zero_keeps_verdict
PASS  mutant (b) J1 aspect renamed killed  -- rc=1 FAILED tests/test_judge.py::test_review_attempt_unconfigured_j1_caller_never_invoked
PASS  mutant (c) inverted sampling rank killed  -- rc=1 FAILED tests/test_judge.py::test_sample_records_pinned_indices_match_documented_rank
PASS  mutant (d) allow_nan=True killed  -- rc=1 E       Failed: DID NOT RAISE CorpusArchitectError

SUMMARY: 29 passed, 0 failed
```

- `python -m pytest tests -q` → `281 passed in 24.65s`.
- `python -m pyflakes corpus_architect tests` → exit 0 (`PYFLAKES_EXIT=0`).
- `python -m corpus_architect --version` → `corpus-architect 0.5.0`.
- Schema compilation one-liner → `schemas compile`.

3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| J10 | MET | Repaired probe reports 29/29; pristine control exit codes `[0,0,0,0]`; each mutation returns rc=1 with the intended failure, including sampling pinned-indices assertion. |

4. Firsthand checks

- Inspected repaired probe source. Mutant (c) replacement lines 63-68 parenthesizes the generator expression before `, reverse=True`. `compiles()` invokes `python -m py_compile` at lines 293-294, and line 313 rejects compilation failure as a probe defect. Kill acceptance at lines 316-322 requires rc==1 and `failed` in output, rather than any nonzero exit.
- Executed the probe. Observed exact intended failures: (a) `test_advisory_invariance_judge_score_zero_keeps_verdict`; (b) `test_review_attempt_unconfigured_j1_caller_never_invoked`; (c) `test_sample_records_pinned_indices_match_documented_rank`; (d) `DID NOT RAISE CorpusArchitectError`. Control is `[0, 0, 0, 0]`.
- Product code comparison: `git diff 2ec68da -- corpus_architect/judge.py tests/test_judge.py tests/test_cli_wrapper.py` shows the previously verified iteration-2 fix and two regression tests only: guarded row read/sample in judge.py and the two corrupt-split tests. This is the same iteration-2 product diff already inspected; probe diff is isolated to its mutant replacement, py_compile validation, and strict exit/output checks. No new product changes observed.

5. Scope / byte-identity / EOL / coverage

Probe observed schemas and fenced files byte-identical, test AST unchanged (removed=[], changed=[]), and CR=0. Battery and probe are green. Coverage NOT RUN (not required).

6. Falsification results

Pristine control `[0,0,0,0]`. Mutant (a) rc=1 with intended advisory-invariance test; (b) rc=1 with intended unconfigured-J1 test; (c) rc=1 with intended pinned-indices test; (d) rc=1 with intended `DID NOT RAISE CorpusArchitectError` failure. Probe summary: `29 passed, 0 failed`.

7. Failures

None.

8. Open flags for the next role

None for the iteration-2 J10(c) finding. Product-code change set remains the iteration-2 code that was previously verified.

9. === HANDOFF RETURN === block

=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C), iteration 3
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: e001f4a
TREE_AT_RETURN: 3 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter3_qa.md
BATTERY:
  pytest:           PASS 281 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.5.0
  schemas-compile:  PASS
PROBE:
  probe_judge.py:   PASS 29/29
  control:          PASS [0,0,0,0]
MUTANTS:
  (a) — PASS rc=1 FAILED test_advisory_invariance_judge_score_zero_keeps_verdict
  (b) — PASS rc=1 FAILED test_review_attempt_unconfigured_j1_caller_never_invoked
  (c) — PASS rc=1 FAILED test_sample_records_pinned_indices_match_documented_rank
  (d) — PASS rc=1 FAILED DID NOT RAISE CorpusArchitectError
CRITERIA:
  J10               MET — all four valid mutants fail their intended test; pristine control exits 0 four times
FINDINGS:
  1. None.
VERDICT: PASS
=== END RETURN ===
