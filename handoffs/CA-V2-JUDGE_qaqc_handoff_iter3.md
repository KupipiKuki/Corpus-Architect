# QAQC Handoff — `CA-V2-JUDGE` (iteration 3, narrow)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `7a568e3`)
> **Working tree at issue:** 3 modified (the unchanged iteration-2 code) + the
> iteration-2 coder report; the probe instrument and your iteration-2 report are
> committed.
> **Open item only:** the iteration-2 material finding — J10(c) was a false-positive
> kill because the probe's mutant (c) was a `SyntaxError` and the runner counted any
> nonzero exit as a kill. **The product code was not at fault and is unchanged.**

---

## 1. Your role

You are **QAQC**. Verify the repaired instrument and close J10, then issue the
final verdict. Do not re-litigate J1–J9/K1–K3 unless the re-run contradicts them.
Write only under `qa_qc/reports/`; no commits; no task-file edits; harvester
READ-ONLY; tests offline.

---

## 2. What changed (architect's instrument fix — audit it)

`qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py`:

1. **Mutant (c) is now a valid program.** The genexpr is parenthesised before
   `, reverse=True` — `sorted(((digest, index) for ...), reverse=True)` — so the
   mutation reverses the rank instead of raising
   `SyntaxError: Generator expression must be parenthesized`.
2. **`py_compile` guard.** Each mutated file is compiled before the test runs; a
   syntax error is reported as a probe defect and is NOT counted as a kill.
3. **Kill criterion tightened.** A kill now requires pytest exit code **1** (the
   targeted tests ran and failed) AND `failed` in the output. Exit 2/3/4/5
   (collection/internal/usage/no-tests) is no longer a kill. The control requires
   exit 0 for all four selectors.

The product code (`corpus_architect/judge.py`, `loop.py`, tests) is byte-identical
to the iteration-2 state you already verified; only the probe changed.

---

## 3. Required verification

1. Run the repaired probe:
   `python qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py`
   and paste the full output. Expected: `SUMMARY: 29 passed, 0 failed` with
   - `pristine control ... exit codes=[0, 0, 0, 0]`
   - `(a) ... rc=1 FAILED tests/test_cli_wrapper.py::test_advisory_invariance_judge_score_zero_keeps_verdict`
   - `(b) ... rc=1 FAILED tests/test_judge.py::test_review_attempt_unconfigured_j1_caller_never_invoked`
   - `(c) ... rc=1 FAILED tests/test_judge.py::test_sample_records_pinned_indices_match_documented_rank`
   - `(d) ... rc=1 ... DID NOT RAISE`
2. Confirm the mutant (c) replacement text in the probe is now syntactically valid
   (compile the resulting snippet yourself) and that the failure is an assertion
   mismatch, not a collection error.
3. Confirm the product code is unchanged since your iteration-2 inspection
   (`git diff 2ec68da -- corpus_architect tests` shows only the probe? — the coder
   files were dirty at `2ec68da`, so instead confirm `git diff` of the three task
   files matches the state you verified: judge.py guard + the two tests).
4. Re-run the battery once more (`pytest`, `pyflakes`, `--version`, schemas compile).

---

## 4. Verdict rules

PASS if the repaired probe reproduces 29/29 with the four valid kills (rc=1, intended
test), the control is 0/0/0/0, and the battery is green. FAIL only on a material
defect or an unreproduced check, with a reproduction. There is no other open item.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-JUDGE_iter3_qa.md` and end with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C), iteration 3
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter3_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
PROBE:
  probe_judge.py:   PASS 29/29 | FAIL <n>
  control:          PASS [0,0,0,0] | FAIL
MUTANTS:
  (a) — PASS rc=1 FAILED <test> | FAIL
  (b) — PASS rc=1 FAILED <test> | FAIL
  (c) — PASS rc=1 FAILED <test> | FAIL
  (d) — PASS rc=1 FAILED <test> | FAIL
CRITERIA:
  J10               MET | UNMET — <one-line evidence>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
