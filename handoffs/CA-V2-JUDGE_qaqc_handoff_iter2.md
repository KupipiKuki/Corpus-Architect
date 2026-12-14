# QAQC Handoff — `CA-V2-JUDGE` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `7a568e3`; iter2 base `1ca668c`)
> **Working tree at issue:** DIRTY — 3 modified (judge.py, tests x2) + the iter2
> coder report + the probe instrument (§4).
> **Why iteration 2:** your iteration 1 report (`qa_qc/reports/CA-V2-JUDGE_iter1_qa.md`)
> FAILED because the executable probes were not run. That is fixed two ways:
> (1) the coder closed the one real boundary you flagged — judge-side split
> read/sample faults now degrade to J1 instead of aborting the attempt; (2) this
> handoff ships a self-contained probe instrument so the gate is mechanical, not
> discretionary.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify the full task **and the
iteration-2 fix** independently. Do not trust the coder's report or the probe
blindly: run the instrument, then hand-check at least three of its checks yourself
(§5) and inspect the code it exercises. Write only under `qa_qc/reports/`; no
commits; never modify task files; harvester READ-ONLY; tests offline.

---

## 2. Binding inputs

- Contract: `handoffs/CA-V2-JUDGE_coder_handoff.md` (J1–J10, D1/D3).
- Iteration-2 contract: `handoffs/CA-V2-JUDGE_coder_handoff_iter2.md` (K1–K3:
  judge-side read/sample faults degrade to J1; two regression tests).
- Coder reports: `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md`,
  `qa_qc/reports/CA-V2-JUDGE_iter2_coder.md`.
- Your iteration-1 report: `qa_qc/reports/CA-V2-JUDGE_iter1_qa.md` (its findings
  are the starting checklist; resolve each).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §2.

---

## 3. Changed set at issue (verify EXACTLY this)

Modified vs `1ca668c`: `corpus_architect/judge.py`, `tests/test_judge.py`,
`tests/test_cli_wrapper.py`. New: `qa_qc/reports/CA-V2-JUDGE_iter2_coder.md`, and
the instrument `qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py`
(architect-provided, committed at issue). Nothing else.

---

## 4. The probe instrument (run it, then audit it)

```powershell
cd "C:\Git\Corpus Architect"
python qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py
```

It performs 29 checks: full pytest, pyflakes, version, schema compile, EOL CR=0 on
every changed file, `schemas/` + fenced byte-identity vs `7a568e3`, an AST diff of
`tests/test_cli_wrapper.py` (docstrings stripped — no prior function removed or
changed), `tests/test_judge.py` is new, an **independent recomputation** of the
sampling rank and its pinned indices, same-seed identity / different-seed change /
no cross-split padding, the strict parser matrix, the **J1 failure matrix**
(unconfigured, zero rows, caller raises, garbage, corrupt split — caller never
invoked where required), schema validity of every produced review, the
`allow_nan` mechanism, and the four J10 mutants on copies plus a pristine control.

Architect's run at issue: **29 passed, 0 failed**. That is not your verdict — it is
the input you must audit.

**Audit the instrument itself** before relying on it: confirm it imports the real
`corpus_architect.judge`, builds real split files, does not stub the functions under
test (it stubs only the HTTP caller via the injected `caller`), and that each mutant
anchor is the real production line. Then hand-check §5.

---

## 5. Hand-checks (required — do not skip)

1. Recompute the J3 rank for ONE row yourself (a tiny Python one-liner; do not reuse
   the probe's function) and confirm the probe's pinned indices
   `train 1,5,0; eval 3,1` at seed 0 on its 6/4 fixture.
2. Inspect `test_advisory_invariance_judge_score_zero_keeps_verdict` and confirm it
   really compares all six verdict fields (`accepted`, `confidence`, `outcome`,
   `reason`, `criteria_results`, `approved_datasets`) between a judged and a
   judge-free run — not a vacuous assertion.
3. Confirm the iteration-2 fix: `review_attempt` wraps `load_split_rows` +
   `sample_records` in the J1 guard (`judge.py`), the `judge is None` path still
   returns before any file read, and the two new tests are non-vacuous (a corrupt
   split yields J1 and a successful attempt still persists).
4. Run the battery yourself (`pytest`, `pyflakes`, `--version`, schemas compile) and
   report the observed values.

---

## 6. Baseline expectations

- `pytest tests -q` → **281 passed** (201 original + 78 iter1 + 2 iter2).
- `pyflakes` → exit 0. `--version` → `corpus-architect 0.5.0`.
- `schemas/` byte-identical to `7a568e3`; fenced paths byte-identical; harvester clean.
- The probe exits 0 with `SUMMARY: 29 passed, 0 failed`.

Any deviation is a finding. A verdict change, an out-of-scope edit, a weakened
test, a schema-legal record rejected, a J1 path that does not persist, or real
egress when unconfigured is **material**.

---

## 7. Verdict rules

PASS only if the battery and probe reproduce, §5 hand-checks hold, J1–J10 and K1–K3
are met with observed evidence, and no material defect survives. FAIL for a
material defect or an unreproduced check — with a reproduction. Non-material
observations go to the auditor.

---

## 8. Return contract

Write `qa_qc/reports/CA-V2-JUDGE_iter2_qa.md` (shell-write UTF-8/no BOM/LF if the
write tool is denied, or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C), iteration 2
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter2_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PROBE:
  probe_judge.py:   PASS 29/29 | FAIL <n>
HAND_CHECKS:
  - rank recompute — <observed indices, match?>
  - twin-run test inspected — <six fields compared? yes/no>
  - iter2 fix + 2 tests — <non-vacuous? yes/no>
  - battery reproduced — <values>
CRITERIA:
  J1 .. J10         MET | UNMET — <one-line evidence each>
  K1 .. K3          MET | UNMET — <one-line evidence each>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
