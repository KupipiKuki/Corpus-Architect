# CA-V2-SCHEMA-OVERLAY iteration 1 — CODER report

**Task:** CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
**Role:** CODER · **Mode:** A (repo access) · **Date:** 2026-12-13
**Repo:** `C:\Git\Corpus Architect` · **Dispatch base:** `3ae91bf` (recorded base `ff8f9b1`)
**Tree at start:** CLEAN · **Baseline observed at start:** `199 passed` (`python -m pytest tests -q`, 27.80s)

---

## 2. Commands run + trimmed output

### 2.1 Full suite (final)

```
$ python -m pytest tests -q
........................................................................ [ 35%]
........................................................................ [ 71%]
.........................................................                [100%]
201 passed in 25.90s
```

199 prior tests green (the two counter-witness tests keep their ids and pass with
their deliberately rewritten assertions) + 2 new positive tests.
`tests/test_schemas.py` alone: `135 passed in 0.91s`.

### 2.2 pyflakes

```
$ python -m pyflakes corpus_architect tests
(exit 0, no output)
```

### 2.3 Version

```
$ python -m corpus_architect --version
corpus-architect 0.4.0
```

### 2.4 Schemas compile (handoff one-liner)

```
$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
```

### 2.5 Scope

```
$ git status --porcelain
 M corpus_architect/__init__.py
 M pyproject.toml
 M schemas/attempt_record.schema.json
 M tests/test_schemas.py
```

(plus the untracked report file at return) — exactly the handoff §4 expected file set.

```
$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty — CLEAN; HEAD 90a6c10 unchanged)
```

### 2.6 CR byte scan

```
schemas/attempt_record.schema.json CR= 0 BOM= False LF-terminated= True
tests/test_schemas.py CR= 0 BOM= False LF-terminated= True
pyproject.toml CR= 0 BOM= False LF-terminated= True
corpus_architect/__init__.py CR= 0 BOM= False LF-terminated= True
CR_SCAN: CLEAN        (report file re-scanned after write: CR=0)
git diff --check exit: 0
```

---

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| O1 structural coupling | MET | `schemas/attempt_record.schema.json` top-level `allOf`, two `if/then` entries; each `if` requires `["suitability_review"]` top-level and `["assessed"]` inside (`const true` / `const false`); then-clauses pin `judge_model`/`score` to string/number and null/null. Probes §5.1: incoherent shapes rejected, J1 shape + all fixtures + doc example valid (201 passed incl. `_all_valid_records` sweeps). |
| O2 descriptions truthful | MET | `suitability_review` description: coupling stated as SCHEMA-EXPRESSED by the allOf; inconclusive sentence now matches J1 ("MAY carry a single judge_error aspect"); finite-score rule kept test/reader-side with the NaN-bound reason. `refine_proposal` description: proposal⇒outcome rule kept test/reader-side; "not schema-expressible" idiom removed from both. |
| O3 tests rewritten, not weakened | MET | Both counter-witness halves flipped from `validate()` to `_assert_exact_rejections` pinning `type` at full instance path (§4); predicates + coherent-record asserts kept; NaN test byte-unchanged (outside the diff hunks); positives: `test_inconclusive_review_validates` (pre-existing, green), `test_j1_failed_judge_shape_validates` (new), `test_single_sided_proposals_validate` (new). |
| O4 version 0.4.0 | MET | `pyproject.toml:7` and `corpus_architect/__init__.py:14` = `0.4.0`; §2.3 prints `corpus-architect 0.4.0`; `test_version_drift_pin` green inside §2.1. |
| O5 battery + falsification | MET | §2.1 (201), §2.2, §2.4, §2.6; harvester clean (§2.5); no orphans (§5.5); falsification at `bb3715c` (§6.1); overlay-removal mutation on copies (§6.2). |
| O6 fences | MET | `git status --porcelain` shows ONLY the four task files; fixtures, docs/, README, LICENSE, .gitattributes, .gitignore, ci.yml, cycle log untouched (no diff hunks exist for them); no code behavior change (only `__version__` literal in `corpus_architect/`). |

---

## 4. Changed tests (enumerated, O5)

Rewritten (both were "schema-legal but predicate-rejected"; now "validator rejects,
predicate asserts kept as the reader-side belt"):

1. `tests/test_schemas.py::test_score_is_none_iff_judge_model_is_none`
   - OLD: for `(judge=None, score=0.62)` and `(judge="google/gemini-3-flash", score=None)`
     on the assessed-true fixture: `RECORD_VALIDATOR.validate(record)` (accepted) +
     predicate False.
   - NEW: same two shapes → `_assert_exact_rejections(..., {("type",
     ("suitability_review", "judge_model"))})` resp. `{("type",
     ("suitability_review", "score"))}` (exactly one error each), predicate assert
     kept; PLUS the two assessed-false mirror single-sided shapes, rejected at the
     same anchors by the second if/then.
2. `tests/test_schemas.py::test_assessed_true_iff_judge_model_and_score_present`
   - OLD: assessed-true null-pair and assessed-false non-null-pair both
     `RECORD_VALIDATOR.validate(record)` (accepted) + predicate False.
   - NEW: both → `_assert_exact_rejections` with exactly
     `{("type", ("suitability_review","judge_model")), ("type", ("suitability_review","score"))}`;
     predicate asserts and the coherent inconclusive positive kept.

New tests (3):
- `test_j1_failed_judge_shape_validates` — assessed false, null pair, ONE
  `judge_error` aspect, empty sampled → VALID; both predicates hold.
- `test_single_sided_proposals_validate` — search-only and shape-only proposals
  on the refine fixture → VALID (auditor finding 2 closure).

Unchanged (pinned by the task): `test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate`
(NaN still schema-legal — probe P-NaN below), `test_inconclusive_review_validates`,
all SUITABILITY_NEGATIVES / REFINE_NEGATIVES / RECORD_NEGATIVES / semantic sweeps.

Non-assertion edits in the same task file: module docstring (HARDEN paragraph
history fixed, OVERLAY paragraph added), `_score_nullity_matches_judge` and
`_assessed_review_is_conclusive` docstrings (audit finding 7's stale "no if/then
overlay; the architect has not ruled" sentence replaced with the ruling), new
helper `_assert_exact_rejections` (set-equality form: every error pinned AND no
extras).

---

## 5. Firsthand checks

### 5.1 Shape probes (six incoherent/coherent, validator-level)

```
P1 incoherent assessed-true null-pair   -> [('type', ('suitability_review','judge_model')), ('type', ('suitability_review','score'))]
P2 incoherent assessed-false non-null-pair -> [('type', ('suitability_review','judge_model')), ('type', ('suitability_review','score'))]
P3 coherent inconclusive (empty lists)   -> VALID
P4 coherent J1 failed-judge (one judge_error aspect) -> VALID
P5 coherent assessed-true full review (fixture) -> VALID
P6 single-sided assessed-true j-null     -> [('type', ('suitability_review','judge_model'))]
NaN assessed-true                        -> VALID
```

Additional probes (single-sided assessed-false halves) rejected likewise at the
violated property only; all three v1 fixtures, both new fixtures and the doc
example validate (the 201-pass suite, incl. `test_v1_records_validate_with_neither_new_field`,
`test_doc_record_example_validates`, `_all_valid_records` sweeps).

### 5.2 Overlay structure (schema literals)

`allOf` has exactly 2 entries; each `if` = `{"required": ["suitability_review"],
"properties": {"suitability_review": {"required": ["assessed"], "properties":
{"assessed": {"const": true|false}}}}}`; the `then`s carry only the two
`"type"` constraints. `if/then` reports the inner keyword (`type`) with
`absolute_path` at the property — verified in §5.1, exactly as the handoff pinned.

### 5.3 Version drift pin

`test_cli_wrapper.py::test_version_drift_pin` reads pyproject, `__version__` and
the live `--version` output; green in §2.1; §2.3 shows 0.4.0.

### 5.4 Harvester (read-only)

porcelain empty; `HEAD` = `90a6c10` before and after the run.

### 5.5 Orphans

No processes started beyond the foreground test runs; the two temp trees
(`ca-falsify-bb3715c`, `ca-overlay-mut`) were removed; `git worktree list` shows
only the main worktree.

---

## 6. Falsification results

### 6.1 Worktree at base `bb3715c` (no overlay, old tests)

`git worktree add --detach <temp> bb3715c`; only the NEW `tests/test_schemas.py`
copied in. `rg -c allOf schemas/attempt_record.schema.json` → no match (base
schema has no overlay). Run:

```
$ python -m pytest tests/test_schemas.py -q -k "score_is_none or assessed_true_iff or j1_failed or inconclusive"
FAILED tests/test_schemas.py::test_score_is_none_iff_judge_model_is_none - As...
FAILED tests/test_schemas.py::test_assessed_true_iff_judge_model_and_score_present
2 failed, 2 passed, 131 deselected
E  AssertionError: assessed_true_null_pair: expected exactly
   ["('type', ('suitability_review', 'judge_model'))", "('type', ('suitability_review', 'score'))"], got []
```

Right reason: the base schema ACCEPTS the incoherent shapes (`got []`); the two
positives (inconclusive, J1 shape) pass on the base too — the flip is overlay-only.

### 6.2 Overlay-removal mutation (on COPIES under %TEMP%\opencode; repo untouched)

Variant A (`allOf[0]`, the `const true` entry, removed):

```
FAILED test_score_is_none_iff_judge_model_is_none (assessed_true_single_null_judge_model: expected [...type...], got [])
FAILED test_assessed_true_iff_judge_model_and_score_present
2 failed, 2 passed (j1_failed, inconclusive stay GREEN)
```

Variant B (`allOf[1]`, the `const false` entry, removed):

```
FAILED test_score_is_none_iff_judge_model_is_none (assessed_false_single_nonnull_judge_model: expected [...], got [])
FAILED test_assessed_true_iff_judge_model_and_score_present
2 failed, 2 passed (positives stay GREEN)
```

Each if/then entry is load-bearing for its own rejection assertions; removing
either reddens the corresponding rejection tests at `_assert_exact_rejections`
(tests/test_schemas.py:480) with `got []`.

---

## 7. Failures

None. All battery items green; both falsification modes behaved as required.

## 8. Open flags for the next role / auditor

- `_assert_exact_rejections` uses SET EQUALITY (no-extra-errors); the pre-existing
  `_assert_rejected` keeps prefix matching. Both forms are used in the rewritten
  tests as appropriate — check the distinction is acceptable.
- The `verdict.criteria_results` description still says "not schema-expressible" —
  correct for THAT rule (set-coverage exactly once) and outside O2's scope.
- `corpus_architect/loop.py:91` docstring mentions the suitability layer; loop.py
  is fenced and constructs no `suitability_review` (no writer yet) — the overlay
  cannot reject anything loop.py produces today (all its records lack the field;
  verified by test_cli_wrapper's RECORD_VALIDATOR validations passing).
- The CA-V2-JUDGE writer must still serialize with `allow_nan=False` (finite-score
  rule stays reader-side; documented in the schema description).
- Version semantics: 0.3.0 → 0.4.0 is a MINOR bump for a schema-validity
  tightening (incoherent records now rejected); per handoff, intended.

---

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ff8f9b1
HEAD_AT_RETURN: 3ae91bf
TREE_AT_RETURN: 4 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md
BATTERY:
  pytest:           PASS 201 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.4.0
  schemas-compile:  PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  O1  MET — allOf overlay: incoherent shapes rejected (probes P1/P2/P6), J1 + all valid records still validate (201 passed)
  O2  MET — suitability description schema-expressed + J1 truth; refine_proposal description keeps proposal⇒outcome test/reader-side; "not schema-expressible" removed from both
  O3  MET — both counter-witness halves assert validator rejection pinned type @ full paths; predicates kept; NaN test untouched; +2 positives (j1_failed, single_sided)
  O4  MET — pyproject.toml + __init__.py = 0.4.0; --version prints corpus-architect 0.4.0; drift pin green
  O5  MET — 201 passed; pyflakes 0; falsification at bb3715c red right-reason (got []); overlay-removal mutation A/B reds the rejection tests; CR=0; harvester clean; no orphans
  O6  MET — git status: only the 4 task files + report; fixtures/docs/README/LICENSE/ci/cycle-log byte-identical; no behavior change
REWRITTEN_TESTS:
  - test_score_is_none_iff_judge_model_is_none — 2 single-sided shapes RECORD_VALIDATOR.validate (schema-legal, predicate-rejected) -> _assert_exact_rejections {type @ (suitability_review, judge_model|score)} + 2 assessed-false mirrors added, predicate belt kept
  - test_assessed_true_iff_judge_model_and_score_present — assessed-true null-pair and assessed-false non-null-pair validate() -> _assert_exact_rejections {type @ (suitability_review, judge_model), type @ (suitability_review, score)} each, predicate belt kept
FILES_CHANGED:
  - schemas/attempt_record.schema.json — top-level allOf (2 if/then entries) + suitability_review/refine_proposal descriptions
  - tests/test_schemas.py — helper _assert_exact_rejections; 2 tests rewritten; +test_j1_failed_judge_shape_validates; +test_single_sided_proposals_validate; docstrings (module + pins a/e)
  - pyproject.toml — version 0.3.0 -> 0.4.0
  - corpus_architect/__init__.py — __version__ 0.3.0 -> 0.4.0
TESTS_ADDED: 2
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - set-equality vs prefix matching in the two rejection helpers (section 7.6 conventions vs the new exactness)
  - confirm loop.py/test_cli_wrapper records never carry suitability_review today (overlay inert for the wrapper)
  - minors-bump semantics for a validity tightening
VERDICT: DONE
=== END RETURN ===
```
