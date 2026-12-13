# Auditor Handoff — `CA-V2-SCHEMA-OVERLAY` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `ff8f9b1`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC verdict is **PASS**
> (`qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa.md`).
> **Task:** your own overlay ruling, implemented — structural assessed/judge-score
> coupling before the judge writer lands.

---

## 1. Your role

You are the **AUDITOR** — GLM via `opencode-go/glm-5.4`. Final judgment gate,
read-only. This task exists because of your §4.3 ruling; verify the implementation
is faithful, load-bearing and non-over-reaching.

**Write fallback:** the `write` tool has been denied in recent sessions. If it is
denied, either write the report with the shell (UTF-8, no BOM, LF; under
`qa_qc/reports/`) or return the complete body in chat — the architect persists it.
Do not force anything outside `qa_qc/reports/`.

- Harvester READ-ONLY; tests offline; no commits; mutations on copies.

---

## 2. Inputs

Contract: `handoffs/CA-V2-SCHEMA-OVERLAY_coder_handoff.md` (O1–O6). Your ruling:
`qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_audit.md` §4.3. Reports: coder
`qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md`; QAQC `..._iter1_qa.md`
(PASS, flags F1–F7).

**Changed files:** `schemas/attempt_record.schema.json` (`allOf` + two
description sentences; numstat `49/3`), `tests/test_schemas.py` (helper + two
rewrites + two positives), `pyproject.toml` + `corpus_architect/__init__.py`
(0.4.0). Fixtures unchanged.

**Architect decisions of record:** J1 (failed judge = assessed false, null pair,
one `judge_error` aspect), J2, J3. QAQC's F1–F7 are observations; rule on any you
consider material.

---

## 3. Review dimensions

1. **Overlay fidelity to your ruling.** Two `if/then` entries; each `if` requires
   `suitability_review`; assessed true ⇒ string judge_model + number score;
   assessed false ⇒ both null; aspects/sampled emptiness deliberately
   unconstrained (J1 shape must validate). Is this the structural coupling you
   specified, and is the `then`/`if` placement correct (no accidental firing when
   the field is absent; no over-reach into records without a review)?
2. **Load-bearing.** Remove either entry (on a copy) — only that side's
   assertions may red; the other side and all valid records stay green. Confirm
   the coder's and QAQC's mutation evidence.
3. **Non-over-rejection.** All five fixtures, the doc example, the inconclusive
   shape, the J1 failed-judge shape, single-sided proposals, and the wrapper's
   own records (which carry no `suitability_review`) stay VALID. Confirm the
   wrapper's record builder (`loop.py`) is untouched and the overlay is inert
   for v1 output.
4. **Test flips.** The two counter-witness tests now assert REJECTION at exact
   keyword+path (not prefix); predicates + coherent assertions remain; the NaN
   test is byte-identical; the two positives are non-vacuous. Any weakening?
5. **Descriptions.** Every sentence true: coupling schema-expressed; J1 wording;
   finite-score boundary (writer `allow_nan=False`, reader-side predicate).
6. **Version.** 0.4.0 both literals; drift pin green; is the minor bump the right
   signal for a validity tightening?
7. **F1–F7 rulings.** Especially F1 ("MAY carry a single judge_error aspect" is
   permissive — the schema doesn't cap the count; wording is O2-mandated) and F5
   (two rejection conventions now coexist) — material, or observations?

---

## 4. Verdict rules

REJECT only for material problems: the overlay over- or under-rejects, a valid
record is lost, the J1 shape is rejected, an entry is not load-bearing, a false
description, a weakened test beyond the enumerated rewrites, scope drift.
Numbered REQUIRED-CHANGES. Taste/carries → SUGGESTIONS with an owner.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_audit.md` (or return the body in
chat if writes are denied). End with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ff8f9b1
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_audit.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.4.0 | FAIL
  schemas-compile:  PASS | FAIL
  fixtures-unchanged: PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  O1 .. O6          MET | UNMET — <one-line evidence each>
MUTATIONS:
  - drop allOf[0] — <killed? which tests>
  - drop allOf[1] — <killed? which tests>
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

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
