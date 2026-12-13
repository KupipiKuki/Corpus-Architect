# Coder Handoff — `CA-V2-SCHEMA-OVERLAY` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `ff8f9b1`, baseline 199 passed)
> **Working tree at issue:** CLEAN
> **Authority:** the CA-V2-SCHEMA-HARDEN auditor's overlay ruling (adopted):
> make the `assessed` / judge-model / score coupling STRUCTURAL **before** the
> CA-V2-JUDGE writer lands — "the last cheap moment".

---

## 1. Your role

You are the **CODER**. Implement exactly **one** small task: add the structural
`if/then` overlay for the suitability coupling, fix the two description
sentences, rewrite the counter-witness tests to assert schema rejection, and bump
the version. You do not verify your own work — an independent QAQC pass follows.

Rules: schema change is INTENTIONAL here (this is the one task where it is
allowed); keep everything else additive/compatible except the incoherent shapes
that become invalid; no code behavior change; no new dependencies; no commits;
UTF-8/LF (CR=0); tests offline; harvester READ-ONLY.

---

## 2. Objective

**Acceptance criteria (verbatim):**

> **O1 (structural coupling).** Add a top-level `allOf` to
> `schemas/attempt_record.schema.json` with two `if/then` entries:
> 1. `if` (suitability_review present AND `assessed` is `true`) `then`
>    `suitability_review.judge_model` has `"type": "string"` and
>    `suitability_review.score` has `"type": "number"` (both non-null);
> 2. `if` (suitability_review present AND `assessed` is `false`) `then`
>    `suitability_review.judge_model` has `"type": "null"` and
>    `suitability_review.score` has `"type": "null"`.
> Each `if` must require `["suitability_review"]` at the top level (and may
> require `["assessed"]` inside). Do NOT constrain `aspects`/`sampled` emptiness:
> the J1 failed-judge shape (`assessed: false`, null judge/score, ONE
> `judge_error` aspect) must remain VALID. All currently valid records
> (fixtures + doc example) must remain valid.
>
> **O2 (descriptions truthful).** Update `suitability_review`'s description: the
> "inconclusive review carries … empty aspects/sampled" sentence must match J1
> (an inconclusive review carries null judge_model/score and MAY carry a single
> `judge_error` aspect). Replace the "not schema-expressible" idiom on the
> coupling rule with the truth (the coupling is schema-expressed by the `allOf`
> overlay; the FINITE-SCORE rule remains protocol/reader-side because JSON
> Schema bounds do not reject NaN). Keep `refine_proposal`'s description accurate
> (its protocol rule — proposal ⇒ outcome refine — remains test/reader-side).
>
> **O3 (tests rewritten, not weakened).** The two counter-witness tests that
> assert "schema-legal but predicate-rejected" for the coupling
> (`test_score_is_none_iff_judge_model_is_none`'s counter-witness half and
> `test_assessed_true_iff_judge_model_and_score_present`'s counter-witness half)
> must now assert the VALIDATOR REJECTS those shapes (pin the keyword AND the
> full instance path — e.g. `type` @ `("suitability_review","judge_model")` and
> `("suitability_review","score")` for the assessed-true case; the assessed-false
> case likewise). Keep the predicates and their coherent-record assertions (the
> reader-side belt). Keep the finite-score NaN test AS IS (NaN remains
> schema-legal — the overlay does not change that). Add positive coverage: the
> inconclusive shape (assessed false, null pair, empty lists) and the J1
> failed-judge shape (assessed false, null pair, one judge_error aspect) both
> VALIDATE. Optionally add the two single-sided proposal positives (search-only,
> shape-only) the auditor suggested — cheap and in scope.
>
> **O4 (version).** Bump BOTH `pyproject.toml` and `corpus_architect/__init__.py`
> `__version__` to **`0.4.0`** (the drift pin from CA-V2-CARRIES must stay green;
> `python -m corpus_architect --version` prints 0.4.0).
>
> **O5 (battery + falsification).** 199 prior tests green except the
> deliberately rewritten counter-witness assertions (enumerate every changed
> test); pyflakes 0; both schemas compile; CR = 0; harvester UNTOUCHED; no
> orphans. **Falsification:** in a worktree at `bb3715c` (which has neither the
> overlay nor its tests), the new rejection assertions FAIL for the right reason
> (the base schema accepts the incoherent shapes). Also prove: removing either
> `if/then` entry from the overlay turns the corresponding rejection test red
> (mutation, on a copy).
>
> **O6 (fences).** `docs/`, README, LICENSE, .gitattributes, .gitignore, ci.yml,
> the fixtures, `corpus_architect/` (except the `__version__` literal), the
> cycle log — byte-identical. No code behavior change. The schemas are the task
> files (this is the ONE task where the schema changes).

---

## 3. Binding context

- The auditor's ruling (CA-V2-SCHEMA-HARDEN audit §4.3): structural coupling
  before the writer; the finite-score rule cannot be structural (jsonschema
  `minimum`/`maximum` are `<`/`>` comparisons; NaN passes).
- The auditor's finding 4: the description's "empty aspects/sampled" conflicts
  with J1 (one `judge_error` aspect).
- Existing tests: `test_score_is_none_iff_judge_model_is_none` (~:999),
  `test_assessed_true_iff_judge_model_and_score_present` (~:1135),
  `test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate` (~:1184).
  The first two must flip their counter-witness halves from "validates" to
  "rejected"; the third stays.
- The suitability fixture (assessed true, non-null pair) and the refine fixture
  (outcome refine) must still validate; the doc example (neither field) too.
- `_all_valid_records()` sweeps fixtures + doc example — the new overlay must not
  reject any of them.
- `if/then` error reporting: a failed `then` reports the failing keyword (e.g.
  `type`) with `absolute_path` at the inner property; pin that exactly.

---

## 4. Expected file set

- Modified: `schemas/attempt_record.schema.json` (the `allOf` + two description
  sentences), `tests/test_schemas.py` (the two rewritten tests + positives + any
  optional single-sided proposals), `pyproject.toml` (0.4.0),
  `corpus_architect/__init__.py` (0.4.0).
- New: `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md`.
- Fenced byte-identical: everything else (both fixtures unchanged, docs, README,
  LICENSE, .gitattributes, .gitignore, ci.yml, the cycle log, the harvester repo).

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Plus: the four (or six) incoherent/coherent shape probes; the overlay-removal
mutation on a copy; falsification worktree at `bb3715c`; CR byte scan.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md`;
end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ff8f9b1
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.4.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  O1 .. O6          MET | UNMET — <one-line evidence each>
REWRITTEN_TESTS:
  - <test id> — <old assertion> -> <new assertion>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.

---

## 7. Definition of done

- O1–O6 met with named evidence; the coupling is structural; the J1 shape and
  all valid records still validate; the descriptions are true; the rewritten
  tests assert rejection with exact anchors; NaN stays schema-legal (predicate
  belt); version 0.4.0; battery green; falsification + overlay-removal mutation
  proven; CR=0; harvester untouched.
