# Coder Handoff — `CA-V2-SCHEMA-HARDEN` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `b65f399`, baseline 167 passed)
> **Working tree at issue:** CLEAN
> **Authority:** the CA-V2-SCHEMA auditor's 74-mutation sweep (30 live unpinned
> constraints) + findings 2, 3, 5, 8 (`qa_qc/reports/CA-V2-SCHEMA_iter1_audit.md`).
> **Schema is FENCED** (no schema change in this task — the constraints already
> exist; this task pins them and fixes two comments + one fixture string).

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: close the 30-constraint
pin gap and the two semantic gaps (assessed coupling, finite score), fix the
fixture arithmetic, and refresh two stale comments. You do not verify your own
work — an independent QAQC pass follows (and the auditor will re-run its mutation
sweep).

Rules: TESTS + two comment lines + one fixture string; **no schema change**; no
behavior change; no new dependencies; no commits; UTF-8/LF (CR=0); tests offline;
harvester READ-ONLY.

---

## 2. Objective

**Acceptance criteria (verbatim):**

> **H1 (30 live constraints pinned).** Add anchored negatives so that a repeat of
> the auditor's systematic keyword sweep leaves ONLY the two harmless survivors
> (`aspects.minItems: 0`, which has no effect; `verifier`, guarded by its enum).
> Cover every class the auditor listed: `type` (each scalar/object field that
> carries one, including `assessed`, `judge_model`, `score`, `reviewed_at`,
> `rationale`, aspect fields, `proposed_shape` and its fields), `minLength`
> (`judge_model`, aspect `name`/`assessment`/`evidence`, `reviewed_at`,
> `rationale`, `proposed_shape.modality`), the two aspect `required` entries
> (`name`, `assessment`), `proposed_shape.minProperties: 1`, and
> `proposed_shape.seq_len.minimum: 1`. Each negative must be pinned to the exact
> validator keyword AND instance path, and must be non-vacuous (the mutated record
> is otherwise valid). You may build them as table entries (the existing
> `_set/_delete/_assert_rejected` machinery) or grouped parametrizations; the
> count and coverage matter, not the shape.
>
> **H2 (assessed coupling pinned).** Add a semantic pin: `assessed is True` iff
> (`judge_model` and `score` are non-null) — i.e. the review is conclusive. Add a
> schema-legal COUNTER-WITNESS (`assessed: true` with null judge AND score
> validates the schema but the predicate rejects it) and a coherent positive. The
> existing `score is None iff judge_model is None` pin stays.
>
> **H3 (finite score pinned).** Add a semantic pin that the score is FINITE: a
> JSON-Schema-legal `float("nan")` (or a constructed record through the same
> predicate) must be REJECTED by the predicate, with the counter-witness recorded
> (the schema's `minimum`/`maximum` do not reject NaN). Document that the future
> writer must use `json.dumps(..., allow_nan=False)` (the judge task will enforce
> it; this task pins the predicate).
>
> **H4 (fixture arithmetic).** `tests/fixtures/valid_attempt_record_refine_proposal.json`
> line ~111: the evidence claims `43 / (43 + 163) = 0.211`; the true value is
> `0.209`. Correct the string to match the numbers (do not change the fixture's
> numbers; only the stated result).
>
> **H5 (two stale comments).** `corpus_architect/loop.py:13-15` still calls the
> schema "byte-fenced" (it is now additive); `:88-91` says evaluation is
> deterministic only (the v2 judge layer adds advisory suitability). Refresh both
> to the current truth. COMMENT-ONLY edits; no code change.
>
> **H6 (battery + scope).** 167 prior tests unweakened + the new pins (exact
> count); pyflakes 0; both schemas compile and are BYTE-IDENTICAL to base (no
> schema change); `corpus_architect/` differs only in the two comments; the
> fixture diff is the one string; CR = 0; harvester UNTOUCHED; no orphans/temp
> dirs; version stays 0.3.0 (no behavior change). Falsification: the new
> H2/H3 counter-witnesses fail against the base state for the right reason (the
> base lacks the predicates) in a worktree; the H1 negatives are regression pins
> that the base schema already rejects (state that explicitly — they are not
> falsifiable by design, like the C3/C7 pins).

---

## 3. Binding context

- The auditor's sweep: 74 mutations, 32 distinct unpinned keywords, 2 harmless
  (see the audit report §6 table). The 30 live constraints are the target.
- Existing test machinery: `_set(keys, value)` / `_delete(keys)` /
  `_assert_rejected(validator, doc, name, keyword, prefix)` in
  `tests/test_schemas.py`; the request/record negative tables. Follow the file's
  style; keep the tables tidy (e.g. a separate `SUITABILITY_NEGATIVES` /
  `REFINE_NEGATIVES` if that reads better).
- The schema is FENCED: do NOT add an `if/then` overlay here (the auditor noted
  it is possible; it is a separate decision — the predicate tests are the pin).
- H2/H3 are protocol predicates (like the existing `_score_nullity_matches_judge`
  helper) — pure Python functions over a record, used only by tests.

---

## 4. Expected file set

- Modified: `tests/test_schemas.py`, `tests/fixtures/valid_attempt_record_refine_proposal.json`
  (one string), `corpus_architect/loop.py` (two comment blocks ONLY).
- New: `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md`.
- Fenced byte-identical: `schemas/*.json` (BOTH), `docs/`, README, LICENSE,
  .gitattributes, .gitignore, ci.yml, pyproject.toml, the other fixtures, the
  cycle log, the harvester repo.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff b65f399 --numstat -- schemas   # must be EMPTY
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Plus: a coverage statement mapping each of the 30 constraints to its negative
name; the H2/H3 predicates; falsification worktree at `b65f399`; CR byte scan.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md`; end
it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN — 30-constraint pin closure + assessed/finite predicates
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b65f399
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.3.0 | FAIL
  schemas-compile:  PASS | FAIL
  schemas-unchanged: PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  H1 .. H6          MET | UNMET — <one-line evidence each>
CONSTRAINT_COVERAGE:
  - <keyword @ path> — <negative name>   (each of the 30)
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.

---

## 7. Definition of done

- H1–H6 met with named evidence; the 30 constraints each have a non-vacuous
  anchored negative; the assessed coupling and finite score have predicates plus
  counter-witnesses; the fixture string is true; the two comments are current;
  the schema is byte-identical; battery green; CR=0; harvester untouched.
