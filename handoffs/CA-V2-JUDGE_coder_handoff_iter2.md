# Coder Handoff — `CA-V2-JUDGE` (iteration 2, small)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `1ca668c`, baseline **279 passed**, version 0.5.0)
> **Working tree at issue:** CLEAN
> **Trigger:** QAQC iteration 1 (`qa_qc/reports/CA-V2-JUDGE_iter1_qa.md`) FAILED for
> incomplete independent evidence, but correctly flagged one boundary: `review_attempt`
> reads/samples the finalized splits **outside** the failure guard, so a corrupt split
> aborts an otherwise-successful attempt. That contradicts the advisory invariant.

---

## 1. Your role

You are the **CODER**. Implement exactly **one small fix**: make the judge's
row-read/sample step degrade to the J1 shape instead of raising, so the judge can
never break an attempt. Add the two regression tests. Do not change anything else.
An independent QAQC pass follows.

Rules: no schema change (`schemas/` byte-identical); no docs/fixtures/README/LICENSE
change; no new dependency; no commits; UTF-8/LF (CR=0); tests offline; harvester
READ-ONLY.

---

## 2. Architect ruling (binding)

The judge is **advisory**: a judge-side failure of ANY kind (config already
resolved, but the split files are corrupt/unreadable, or the caller/parse fails)
must yield the J1 shape — `assessed:false`, `judge_model:null`, `score:null`,
`sampled:[]`, **exactly one** aspect named `judge_error` — and the attempt record
must still persist. The excluded D3 case (judge `None`) must keep returning before
any file read (no egress, no file access).

---

## 3. Acceptance criteria

> **K1 — no judge-side raise.** In `corpus_architect/judge.py`
> `review_attempt`, the `load_split_rows(...)` + `sample_records(...)` step runs
> inside the failure guard (the same `try/except Exception` that already wraps the
> caller + `parse_judgement`, or an equivalent guard) and a read/sample fault
> returns `_unassessed(...)` with exactly one `judge_error` aspect and bounded
> evidence naming the exception type/message. The `judge is None` D3 path must
> still return BEFORE any file read (keep its position). The success and
> caller/parse-failure behavior is unchanged.
>
> **K2 — regression tests.** Add exactly two tests (in `tests/test_judge.py` and/or
> `tests/test_cli_wrapper.py`):
> 1. a unit test: a configured judge with a corrupt `train.jsonl` (a non-JSON or
>    non-object line) → `review_attempt` returns `assessed:false`, null pair,
>    `sampled:[]`, exactly one `judge_error` aspect, and the caller is never invoked;
> 2. an end-to-end loop test: a **successful** harvest with a corrupt split still
>    persists a schema-valid `attempt_record.json` (the judge did not abort the
>    attempt) and the verdict fields are identical to the same run without a judge
>    (accepted/confidence/outcome/reason/criteria_results/approved_datasets).
>
> **K3 — battery + fences.** 279 prior tests still pass plus the 2 new (report the
> exact total); pyflakes 0; version 0.5.0 unchanged; schemas compile; `schemas/`
> byte-identical to `1ca668c`; CR=0; harvester UNTOUCHED; no new dependency.

---

## 4. Binding context

- Current code: `corpus_architect/judge.py` `review_attempt` (~:395-437); the
  `judge is None` return is at ~:414-415; `load_split_rows` is called at ~:416;
  the `try` around the caller/parse is at ~:425-429.
- `load_split_rows` raises the base bounded `CorpusArchitectError` on a non-JSON /
  non-object line (~:170-178). Catching `Exception` in the guard covers it.
- Keep the existing behavior on `judge is None` and on empty pools.
- Tests: the existing twin-run and J1 tests are the pattern; reuse the `_Harness`
  fake harvester in `tests/test_cli_wrapper.py` and write the corrupt split into the
  attempt's `<output_dir>/<category>/train.jsonl` after the fake harvest (or extend
  the fake spec to write a corrupt line).

---

## 5. Expected file set

- Modified: `corpus_architect/judge.py`, `tests/test_judge.py` and/or
  `tests/test_cli_wrapper.py`.
- New: `qa_qc/reports/CA-V2-JUDGE_iter2_coder.md`.
- Everything else byte-identical (especially `schemas/`, docs, fixtures, the
  harvester repo). No version bump.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-JUDGE_iter2_coder.md` and end it
and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — judge-side read/sample faults degrade to J1 (iteration 2)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 1ca668c
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  K1 .. K3          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
