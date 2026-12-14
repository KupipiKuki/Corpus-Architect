# Auditor Handoff — `CA-V2-FEEDBACK` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `51474ee`, version 0.7.0)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC iteration 1 is **PASS** (`qa_qc/reports/CA-V2-FEEDBACK_iter1_qa.md`).
> **Dispatch:** `qa_qc/vibe_audit.ps1 -Model mistral-large-4-0` (read-only; read_file +
> grep + bash for a read-only battery).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna). Read-only
final gate for the reference-first lessons summary CLI. Do not repair; return APPROVE
or REJECT with numbered findings.

**Write fallback:** read-only dispatch. Return the full report body in chat; the
architect persists it as `qa_qc/reports/CA-V2-FEEDBACK_iter1_audit.md`. You may run
`python -m pytest tests -q`, `python -m pyflakes ...`, `--version`, the
schema-compile one-liner, and `python -m corpus_architect lessons ...` read-only.

---

## 2. Inputs + decisions

- Contract: `handoffs/CA-V2-FEEDBACK_coder_handoff.md` (F1–F5).
- Coder report: `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md`.
- QAQC: `qa_qc/reports/CA-V2-FEEDBACK_iter1_qa.md` (PASS) + the probe
  `qa_qc/reports/CA-V2-FEEDBACK_iter1_qa_evidence/probe_feedback.py`.
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §6 (reference-first; active category
  selection is CONTRACT §9 q5-deferred).
- Owner decision 2026-12-14: `lessons` subcommand, stdout, lessons-only, no category
  selection.

**Changed files (vs `51474ee`):** `corpus_architect/feedback.py` (new),
`corpus_architect/cli.py`, `corpus_architect/errors.py`, `corpus_architect/__init__.py`
(0.7.0), `pyproject.toml` (0.7.0), `tests/test_feedback.py` (new). `schemas/`, `docs/`,
fixtures, README, LICENSE, `loop.py`, `judge.py`, `refine.py`, `evaluate.py`,
`runner.py`, `configgen.py`, `request.py` byte-identical.

---

## 3. Review dimensions

1. **`feedback.py` correctness.** `load_lessons`: missing file → `([], 0)`, missing/
   non-dir → `FeedbackError`; blank skipped; non-JSON AND non-object lines both
   counted malformed and skipped. `summarize_lessons`: deterministic, defensive over
   partial/mixed-version entries; outcomes/categories/criteria/confidence(min,max,
   last)/approved(unique)/excluded(reason counts)/refine(proposed,skipped,reasons)/
   malformed; `refine` and `confidence` are **None when absent**, never invented.
   `render_markdown`: deterministic + exact footer. `render_json`:
   `allow_nan=False`, sorted keys.
2. **CLI contract.** `lessons --request-dir DIR [--format md|json]` is handled
   **before** `load_request` — no request validation, no `resolve_llm`, no harvester,
   no judge. Prints to stdout, exits 0; missing/non-dir exits 1 with one bounded
   `error:` line (no traceback). `run`/`validate` unchanged.
3. **Read-only, reference-first.** Writes no files, opens no socket, edits nothing,
   never selects a category. Confirm by code + a live byte snapshot over
   `attempts/REQ-2026-12-12-001`.
4. **Determinism.** Same input → byte-identical md and json; JSON round-trips;
   sorted keys/outcomes/categories/criteria/exclusions/reasons.
5. **Test integrity.** 323 passed (302 + 21); `test_cli_wrapper.py` unchanged (AST);
   `test_feedback.py` new; the three F4 mutants are valid programs and killed by the
   intended tests (pristine control green).
6. **Fences/scope/version.** Only the changed set; schema/docs/fixtures/README/
   LICENSE/loop/judge/refine/evaluate/runner/configgen/request byte-identical;
   harvester clean; CR=0; version 0.7.0 both literals + drift pin; pyflakes 0.
7. **Design coherence + residual risks.** Faithful to §6/§9 q5 (reference only, no
   active selection). Rule on: the summary omits the advisory judge score (it reads
   lessons-only by owner decision); the em-dash rendering on a cp1252 console (a
   display artifact vs a real output defect); missing-file vs missing-dir semantics.
8. **Adversarial.** Empty corpus renders "(none)" sections and `attempts: 0`; a
   CRLF lessons file loads (splitlines); a huge/duplicate entry set does not crash;
   `request_id` = first non-empty; a malformed-only file yields `([], n)`.

---

## 4. Verdict rules

**APPROVE** only if the summarizer is correct and deterministic, the CLI is
read-only and dispatches before `load_request`, the reference-first contract holds,
no test is weakened, the fences are clean, and no material defect survives. **REJECT**
for: a wrong/missing summary field, a write/socket, a request/LLM/harvester call in
`lessons`, a weakened/missing test, a fenced change, or non-deterministic output.
Numbered REQUIRED-CHANGES for a REJECT; taste/carries → SUGGESTIONS.

---

## 5. Return contract

Return the full report body in chat (the architect persists it). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-FEEDBACK — reference-first lessons summary CLI
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: 51474ee
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.7.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  F1 F2 F3 F4 F5    MET | UNMET — <one-line evidence each>
INVARIANTS:
  read-only          HOLDS | FAILS — <evidence>
  reference-first    HOLDS | FAILS — <evidence>
  deterministic      HOLDS | FAILS — <evidence>
MUTATIONS:
  (a) flat outcome counts — KILLED | SURVIVED
  (b) no malformed count — KILLED | SURVIVED
  (c) no reference-only footer — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```
