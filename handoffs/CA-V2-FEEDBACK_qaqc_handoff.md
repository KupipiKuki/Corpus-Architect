# QAQC Handoff — `CA-V2-FEEDBACK` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `51474ee`, baseline 302 passed, version 0.6.0)
> **Working tree at issue:** DIRTY — 4 modified, 4 untracked (the coder's work; see §3)
> **Task:** the read-only, reference-first lessons summary CLI (owner decision
> 2026-12-14: `lessons` subcommand, stdout, lessons-only, no category selection).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify F1–F5 independently.
Skepticism, not repair. Write only under `qa_qc/reports/`; no commits; no task-file
edits; harvester READ-ONLY; tests offline; mutations on COPIES.

---

## 2. Binding inputs

- Contract: `handoffs/CA-V2-FEEDBACK_coder_handoff.md` (F1–F5).
- Coder report: `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md` (present).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §6 (reference-first) — active feedback is
  CONTRACT §9 q5-deferred.
- Lessons entry shape: `loop._append_lessons` (read-only reference).

---

## 3. Changed set at issue (verify EXACTLY this)

Modified: `corpus_architect/__init__.py` (0.7.0), `corpus_architect/cli.py`,
`corpus_architect/errors.py`, `pyproject.toml` (0.7.0). New:
`corpus_architect/feedback.py`, `tests/test_feedback.py`, the coder report + its
evidence `mutant_log.txt`, and the instrument
`qa_qc/reports/CA-V2-FEEDBACK_iter1_qa_evidence/probe_feedback.py` (architect-provided,
committed at issue). Nothing else. `schemas/`, `docs/`, fixtures, README, LICENSE,
`loop.py`, `judge.py`, `refine.py`, `evaluate.py`, `runner.py`, `configgen.py`,
`request.py` byte-identical.

---

## 4. The instrument (run it, then audit it)

```powershell
cd "C:\Git\Corpus Architect"
python qa_qc/reports/CA-V2-FEEDBACK_iter1_qa_evidence/probe_feedback.py
```

27 checks: full pytest (**323 passed** = 302 + 21), pyflakes, 0.7.0, schema compile,
EOL CR=0, fenced byte-identity vs `51474ee`, `test_cli_wrapper.py` unchanged (AST),
`test_feedback.py` new, the `LESSONS_FILENAME` pin; `load_lessons` (missing file,
missing dir → `FeedbackError`, blank skipped, malformed counted); the full synthetic
`summarize_lessons` counts (outcomes, categories, criteria, confidence min/max/last,
unique approved, exclusion reasons, refine proposed/skipped/reasons, malformed, plus
the None-when-absent and partial-entry cases); Markdown determinism + the exact
reference-only footer; JSON round-trip; the CLI (md/json/missing-dir/writes-nothing)
and a read-only live smoke over `attempts/REQ-2026-12-12-001`; and the three F4
mutants on copies + a pristine control.

Architect's run at issue: **27 passed, 0 failed**.

---

## 5. Hand-checks (required)

1. Re-derive ONE summary independently (a small inline `summarize_lessons` over a
   synthetic 2–3 entry corpus) and confirm the counts/confidence/approved/excluded/
   refine values match the code's output — do not reuse the probe's helper.
2. Confirm the CLI **dispatches `lessons` before `load_request`** (no request file,
   no LLM, no harvester) by reading `cli.main` and/or a negative probe.
3. Confirm **read-only**: snapshot the live request dir before/after `lessons` and
   assert byte-identity; confirm no socket path exists in `feedback.py`.
4. Confirm the footer is the exact mandated line and the JSON renderer uses
   `allow_nan=False` + sorted keys.
5. Re-run the battery and report observed values.

---

## 6. Adversarial probes

1. **Malformed lines.** Non-JSON and non-object lines are counted, not fatal. Are
   both counted (the coder's mutation covers `malformed += 1` twice)?
2. **Missing file vs missing dir.** A fresh request dir (no lessons file) is an empty
   summary (`attempts: 0`), while a wrong `--request-dir` is exit 1. Is the
   distinction right, and does the CLI print "(none)" sections for an empty corpus?
3. **Defensive summarization.** Partial/mixed-version entries (`ask` non-dict,
   `verdict` null, missing `approved_datasets`) never crash and never invent `refine`
   or `confidence`.
4. **Reference-first.** The summary must not write, mutate, or select a category.
   Confirm no write/network calls and the footer.
5. **Console encoding.** The em-dash renders as `?` on a cp1252 console; the repo
   files are UTF-8. Is this a display artifact only, or a real output-encoding
   defect? Rule.

---

## 7. Verdict rules

PASS if the battery + probe reproduce, §5 hand-checks hold, F1–F5 are met, and no
material defect survives. FAIL for a wrong/missing summary field, a write/socket, a
CLI that loads a request or resolves an LLM for `lessons`, a weakened/missing test,
a fenced change, or a non-deterministic output — with a reproduction.

---

## 8. Return contract

Write `qa_qc/reports/CA-V2-FEEDBACK_iter1_qa.md` (shell-write UTF-8/no BOM/LF if the
write tool is denied, or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-FEEDBACK — reference-first lessons summary CLI
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 51474ee
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-FEEDBACK_iter1_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.7.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PROBE:
  probe_feedback.py: PASS 27/27 | FAIL <n>
HAND_CHECKS:
  - independent summary re-derived — <counts match?>
  - lessons dispatched before load_request — <confirmed?>
  - read-only live snapshot — <byte-identical?>
  - footer + JSON renderer — <exact/finite?>
  - battery reproduced — <values>
CRITERIA:
  F1 .. F5          MET | UNMET — <one-line evidence each>
MUTANTS:
  (a) flat outcome counts — KILLED | SURVIVED
  (b) no malformed count — KILLED | SURVIVED
  (c) no reference-only footer — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
