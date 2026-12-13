# CA-V2-SCHEMA-OVERLAY iteration 1 — AUDITOR report

**Auditor:** GLM via `opencode-go/glm-5.4` · Iteration 1 · Mode A · 2026-12-13
**Repo:** `C:\Git\Corpus Architect` · base `ff8f9b1` · HEAD at return `97e1180`
**Tree at return:** 4 modified, 5 untracked (the 4 task files; coder report; QAQC report and evidence; this report and its evidence)
**Harvester:** read-only; porcelain empty before and after (HEAD `90a6c10`).
**Precondition:** QAQC PASS (`qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa.md`), re-checked.

> **Persistence note:** the auditor's `write` tool was denied; this report and the
> evidence were written through the shell (UTF-8, no BOM, LF) under
> `qa_qc/reports/`. Mutations ran on copies under
> `%LOCALAPPDATA%\Temp\opencode\ca_overlay_audit_iter1`, removed afterwards. The
> repo was never mutated: schema blob `90705fe5` and numstat `49/3` are identical
> before and after every run.

## 2. Commands run + trimmed output

```
$ python -m pytest tests -q
201 passed in 23.93s                                          (exit 0)
$ python -m pyflakes corpus_architect tests
(no output)                                                   (exit 0)
$ python -m corpus_architect --version
corpus-architect 0.4.0
$ python -c "... Draft202012Validator.check_schema ..."
schemas compile                                               (jsonschema 4.26.0, python 3.14.6)
$ git status --porcelain
 M corpus_architect/__init__.py
 M pyproject.toml
 M schemas/attempt_record.schema.json
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa.md
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa_evidence/
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_audit_evidence/   (this gate)
$ git diff ff8f9b1 --numstat -- . ':!handoffs'
1 1 corpus_architect/__init__.py · 1 1 pyproject.toml · 49 3 schemas/attempt_record.schema.json · 133 21 tests/test_schemas.py
$ git diff ff8f9b1 --numstat -- tests/fixtures
(empty)
$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty)                                                       HEAD 90a6c10
$ git worktree list
C:/Git/Corpus Architect 97e1180 [main]                        (single worktree)
$ git diff --check
(exit 0)
```

Hash sweep: all 702 tracked paths of `ff8f9b1` compared (`git hash-object
--no-filters`) with the worktree - only the 4 task files differ. The three
`handoffs/CA-V2-SCHEMA-OVERLAY_*.md` files are the architect's dispatch commits.

CR scan: `CR=0 BOM=False LF-terminated=True` on all four task files.

Evidence: `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_audit_evidence/probe_overlay_audit.py`
and its `.out.txt` (82 checks, 0 BAD). The probe imports nothing from `tests/`.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| **O1** structural coupling | **MET** | `allOf` is a list of exactly 2 entries, each `description/if/then` only; each `if` requires `["suitability_review"]` and, inside, `["assessed"]` with `const` true / false; the `then` clauses carry only `judge_model` / `score` types. Differential sweep of 640 review shapes against the base schema: every one of the 120 incoherent base-valid shapes is rejected at `type` on exactly the violated property; all 40 coherent ones stay valid; the overlay never removes a base error. Schema minus `allOf` minus the two description strings equals the base schema. |
| **O2** descriptions truthful | **MET** | Sentence-by-sentence in section 4.5: every sentence true against the probes. "not schema-expressible" is gone from both changed descriptions (it survives only at `:77`, where it is true). |
| **O3** tests rewritten, not weakened | **MET** | My own AST diff (docstrings stripped) against `ff8f9b1`: ADDED = `_assert_exact_rejections` + 2 positives, REMOVED = none, CHANGED = exactly the 2 enumerated tests, UNCHANGED = 78. NaN test byte-identical; both predicates changed in docstring only. Both positives killed their non-vacuity mutants. |
| **O4** version 0.4.0 | **MET** | `pyproject.toml:7` and `corpus_architect/__init__.py:14` = 0.4.0; live `--version` prints `corpus-architect 0.4.0`; `test_version_drift_pin` green (it reads all three, no hard-coded literal). |
| **O5** battery + falsification | **MET** | 201 passed; pyflakes 0; both schemas compile; CR=0; harvester clean; no residue. With the whole `allOf` removed (the base behaviour) the two rewritten tests go red with `got []` and the 133 others pass. Dropping either entry reds only its own side (section 6). |
| **O6** fences | **MET** | Only the 4 task files differ from base. `corpus_architect/` differs only in the version literal; `loop.py` is byte-identical. No code behaviour change. |

## 4. Firsthand checks (handoff section 3, items 1-7)

### 4.1 Item 1 - overlay fidelity to the ruling

This is the structural coupling I specified, and nothing more.

- `if` placement is correct: `required: ["suitability_review"]` at the top level,
  then `required: ["assessed"]` with a `const` inside. `then` placement is
  correct: `properties.suitability_review.properties` for `judge_model` and
  `score` only - no `required`, no bounds, no `aspects` / `sampled`.
- The overlay cannot fire into a record that has no review: for the v1 fixture,
  the refine fixture and the suitability fixture with its review removed, the
  error list is empty and identical to base. It is also inert on already-invalid
  records (`suitability_review` = null / string / array / number / `{}`, a review
  without `assessed`, a non-boolean `assessed`): the error list is identical to
  base, multiplicity included.
- Nothing in the `if` / `then` clauses mentions `aspects` or `sampled`, so the
  J1 shape stays expressible.

### 4.2 Item 2 - load-bearing

Full suite, on copies (control copy first: 201 passed).

| Mutation | Result |
|---|---|
| drop `allOf[0]` | 2 failed / 199 passed; red assertions `assessed_true_single_null_judge_model`, `assessed_true_null_pair`; shape level: exactly the 3 assessed-true shapes are accepted again, no coherent shape rejected |
| drop `allOf[1]` | 2 failed / 199 passed; red assertions `assessed_false_single_nonnull_judge_model`, `assessed_false_conclusive_pair`; shape level: exactly the 3 assessed-false shapes are accepted again |
| swap `if` / `then` in `allOf[0]` | 44 failed / 157 passed - a misplaced overlay is caught loudly |
| weaken each of the 4 `type` constraints to the base nullable type (4 mutants) | each killed by its own single-sided assertion (2 failed / 133 passed in `tests/test_schemas.py`) |
| `const` true -> 1, `const` false -> 0 (2 mutants) | each killed on its own side |

The coder's and QAQC's mutation evidence is confirmed. The assessed-false
single-sided shapes the coder added beyond the literal O3 text are what make
each of the four type constraints individually pinned; I count that as a
strengthening inside an enumerated test, not as scope drift.

### 4.3 Item 3 - non-over-rejection

All of these validate against the worktree schema:

- the five attempt-record fixtures and the doc example (own extractor from
  `docs/HARVEST_HANDOFF.md`; it carries no `suitability_review`);
- the inconclusive shape (null pair, empty lists);
- the J1 failed-judge shape (one `judge_error` aspect), also with a non-empty
  `sampled`, with two `judge_error` aspects and with an ordinary aspect;
- the conclusive review, including integer scores 0 and 1 and a NaN score
  (still schema-legal, as intended);
- the single-sided search-only and shape-only proposals;
- the one persisted wrapper record on disk
  (`attempts/REQ-2026-12-12-001/attempt-1/attempt_record.json`), valid under the
  base and the overlay schema and accepted by the production validator
  `request.validate_attempt_record`.

`corpus_architect/loop.py` is byte-identical to base. Its record builder
(`loop.py:251-281`) emits the keys `request_id, attempt, handoff, generated,
invocation, package, measured, verdict, outcome` and no `suitability_review`, so
the overlay is inert for v1 output; the 66 wrapper tests (unchanged file) are
green, and nine `RECORD_VALIDATOR.validate` call sites in that file check
wrapper-built or wrapper-persisted records against the overlay schema.

### 4.4 Item 4 - test flips

- Both rewritten tests assert rejection through `_assert_exact_rejections`
  (`tests/test_schemas.py:472`), which compares the full set of
  `(validator, absolute_path)` pairs - keyword and full path, no prefix, no
  extra errors. All 4 call sites pass a non-empty expected set.
- The predicate assertions and the coherent inconclusive positive are kept.
- `test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate` is
  byte-identical to base, as is `test_inconclusive_review_validates`.
- Every module-level statement outside functions (tables and constants) is
  AST-identical to base.
- The two positives are non-vacuous: a `maxItems: 0` on `aspects` in
  `allOf[1].then` reds `test_j1_failed_judge_shape_validates`; making the
  `refine_proposal` `anyOf` require both sides reds
  `test_single_sided_proposals_validate`.
- No weakening: with docstrings stripped only the two enumerated tests differ
  from base, and each is strictly stronger than before.

### 4.5 Item 5 - descriptions

| Sentence (`schemas/attempt_record.schema.json:118` unless noted) | Verdict | Evidence |
|---|---|---|
| v1 records omit the review and stay valid | TRUE | not in the top-level `required`; v1 fixture, doc example and persisted record valid |
| the coupling is schema-expressed by the top-level `allOf`: assessed true forces a string judge_model and a number score; assessed false forces both null | TRUE | 10 shape probes and the 120-shape sweep |
| an inconclusive review therefore carries the null pair and MAY carry a single `judge_error` aspect | TRUE as a permission | J1 shape valid; the schema caps neither `aspects` nor `sampled` (F1, section 4.7) |
| aspects / sampled emptiness stays deliberately unconstrained | TRUE | the clauses never mention them; non-empty variants validate |
| a non-null score must be finite; JSON Schema bounds never reject NaN | TRUE in substance | NaN validates; +inf is rejected at `maximum` |
| the CA-V2-JUDGE writer must serialize with `allow_nan=False` | directive for a writer that does not exist yet | matches the HARDEN overlay ruling and the cycle log's CA-V2-JUDGE scope |
| `:166` at least one of proposed_search / proposed_shape must be offered | TRUE | both single-sided proposals validate |
| `:166` the proposal-implies-refine rule is deliberately not in this `allOf` | TRUE | the `then` clauses touch only `judge_model` and `score`; the rule is still pinned reader-side at `tests/test_schemas.py:1183-1193` |
| `:203`, `:225` the two `allOf` descriptions | TRUE | as the rows above |

No false sentence. Two wording nits are recorded as finding 6.

### 4.6 Item 6 - version

Both literals are 0.4.0 and the drift pin is green. The minor bump is the right
signal: records that were schema-legal at 0.3.0 are now rejected, which is a
breaking validity tightening, and under 0.x that belongs in the minor slot (the
same slot the additive schema change used for 0.3.0).

### 4.7 Item 7 - rulings on F1-F7

| Flag | Ruling |
|---|---|
| F1 "MAY carry a single judge_error aspect" | **Observation, not material.** The wording is O2-mandated and true as a permission; the schema does not cap the aspect count. A reader could infer "at most one". |
| F2 stale "26 mutations" sentence | Pre-existing carry (HARDEN finding 8). |
| F3 misleading predicate names | Pre-existing carry (HARDEN finding 6). |
| F4 `verdict.criteria_results` still says "not schema-expressible" | True for that rule and outside O2. No action. |
| F5 two rejection conventions coexist | **Observation, not material.** `_assert_exact_rejections` is strictly stronger than the prefix form and is what O3 demands; `_assert_rejected` is byte-identical to base, so the 78 other functions keep their convention. |
| F6 "199 prior tests green" wording | Report wording only; the coder's own section 4 enumerates the two rewrites correctly. |
| F7 write tool denied | Process note; my evidence was written the same way. |

## 5. Scope / byte-identity / EOL / coverage

- Scope clean: 4 modified files, exactly the contract's expected file set.
- Byte-identity: all other tracked paths identical to `ff8f9b1`, including both
  fixture sets, `docs/`, README, LICENSE, `.gitattributes`, `.gitignore`, `ci.yml`
  and the cycle log.
- EOL: CR=0, no BOM, LF-terminated on the four task files and on my evidence
  files; `git diff --check` clean.
- No orphans: the copy root is deleted, `git worktree list` shows only the main
  worktree, and the only `python.exe` processes on the box predate this session.

## 6. Falsification results

| # | Mutation (on a copy) | Target | Observed |
|---|---|---|---|
| 1 | whole `allOf` removed (= base behaviour; `bb3715c` is byte-identical to `ff8f9b1` for schemas, tests and package) | the new tests against the base schema | `2 failed, 133 passed`; `got []` - the base validator accepts the incoherent shapes; both positives pass on the base too |
| 2 | drop `allOf[0]` | assessed-true pins | `2 failed, 199 passed` |
| 3 | drop `allOf[1]` | assessed-false pins | `2 failed, 199 passed` |
| 4 | `allOf[1].then` also caps `aspects` | J1 positive | `2 failed, 199 passed` (`test_j1_failed_judge_shape_validates` and the exact error set of `assessed_false_conclusive_pair`) |
| 5 | `allOf[1].then` also caps `sampled` | over-reach | `1 failed, 200 passed` (only through the exact error set of `assessed_false_conclusive_pair`; see finding 3) |
| 6 | top-level `required` removed from both `if`s | structure | `201 passed` - validity-equivalent, see finding 2 |
| 7 | inner `required: ["assessed"]` removed from both `if`s | structure | `201 passed` - validity-equivalent (the base schema requires `assessed`) |
Two self-corrections. My first probe run reported 3 BAD lines, all of them
expectation errors in the probe itself (jsonschema emits one `required` error
per missing property, and the two predicates are identical to base once
docstrings are stripped); I corrected the expectations and re-ran to 0 BAD. I
predicted mutant 5 would survive; it is killed, though only indirectly.

## 7. Findings (all `[observation]`; none material)

1. `[observation]` `schemas/attempt_record.schema.json:118` — F1: true as a
   permission; the schema caps neither `aspects` nor `sampled`.
2. `[observation]` `schemas/attempt_record.schema.json:204-212`, `:226-234` —
   the `required` keywords inside each `if` are validity-equivalent: removing
   them changes no record's validity because every `then` constraint sits under
   `properties.suitability_review`. Harmless by construction and good for
   intent; they are pinned only by structure probes, not by the suite.
3. `[observation]` `tests/test_schemas.py:1151-1175` — the J1 positive pins a
   non-empty `aspects` but uses an empty `sampled`. "Assessed false with a
   non-empty sampled stays valid" has no positive; an over-reach there is killed
   only indirectly (`tests/test_schemas.py:1274-1278`).
4. `[observation]` `tests/test_schemas.py:461-483` — F5: two rejection
   conventions coexist. Accepted; the direction is the one the HARDEN audit
   suggested.
5. `[observation]` `corpus_architect/loop.py:282` — consequence for
   CA-V2-JUDGE: once the writer adds a review, an incoherent one raises
   `RecordError` there (caught at `corpus_architect/cli.py:64`) after the
   harvest has already run, so the attempt ends without a persisted record.
   Fail-closed and intended; the writer task should carry it as an acceptance
   item.
6. `[observation]` `schemas/attempt_record.schema.json:118`, `:225` — wording
   nits: `maximum` is a greater-than comparison (the NaN conclusion is still
   true), and "Remaining protocol rule" is singular while J2's model-id spelling
   rule is also not schema-expressed.
7. `[observation]` `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md:111` — the
   heading "New tests (3)" lists two tests; the true count is +2 (199 to 201),
   as the return block says.
8. `[observation]` `tests/test_schemas.py:6`, `:1219`, `:1282`;
   `schemas/attempt_record.schema.json:77`, `:135` — pre-existing carries (F2,
   F3, F4), plus the `aspects` description, which does not mention J1's
   `judge_error` entry.

## 8. Open flags for the next role

- CA-V2-JUDGE builds on this overlay: the writer must emit the J1 shape on a
  failed judge, or `loop.py:282` will refuse to persist the record.
- The writer must still serialize with `allow_nan=False`; the finite-score rule
  is reader-side only (NaN is schema-legal under `assessed: true`).
- Whether "a single `judge_error` aspect" is a writer invariant is undecided
  (J1 says "one aspect"; the schema does not enforce it).

=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ff8f9b1
HEAD_AT_RETURN: 97e1180
TREE_AT_RETURN: 4 modified, 5 untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_audit.md
BATTERY:
  pytest:           PASS 201 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.4.0
  schemas-compile:  PASS
  fixtures-unchanged: PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  O1  MET — allOf = exactly 2 if/then entries, each if requires suitability_review and an assessed const; differential sweep of 640 shapes: all 120 incoherent base-valid shapes rejected at type on the violated property, all 40 coherent ones valid; J1 shape valid
  O2  MET — every sentence of the changed descriptions is true against my probes (NaN schema-legal, +inf rejected at maximum, single-sided proposals valid, then-clauses touch only judge_model and score); no false sentence found
  O3  MET — AST diff with docstrings stripped vs ff8f9b1: CHANGED = exactly the 2 rewritten tests, REMOVED none, ADDED = helper + 2 positives; NaN test byte-identical; predicates kept; both positives non-vacuous
  O4  MET — 0.4.0 at pyproject.toml:7 and __init__.py:14, live --version prints corpus-architect 0.4.0, drift pin green; a minor bump is the right 0.x signal for a validity tightening
  O5  MET — 201 passed; pyflakes 0; both schemas compile; CR=0; harvester clean; with the allOf removed (= base behaviour) the 2 rewritten tests go red with an empty error set; each drop mutant reds only its own side
  O6  MET — 702 tracked paths hash-compared with ff8f9b1: only the 4 task files differ; fixtures, docs, README, LICENSE, .gitattributes, .gitignore, ci.yml, cycle log and loop.py byte-identical; no code behaviour change
MUTATIONS:
  - drop allOf[0] — KILLED: test_score_is_none_iff_judge_model_is_none (assessed_true_single_null_judge_model) and test_assessed_true_iff_judge_model_and_score_present (assessed_true_null_pair); 2 failed, 199 passed; exactly the 3 assessed-true shapes are accepted again
  - drop allOf[1] — KILLED: the same two tests at assessed_false_single_nonnull_judge_model and assessed_false_conclusive_pair; 2 failed, 199 passed; exactly the 3 assessed-false shapes are accepted again
FINDINGS:
  1. [observation] schemas/attempt_record.schema.json:118 — F1: "MAY carry a single judge_error aspect" is true as a permission; the schema caps neither aspects nor sampled. Not false, not material.
  2. [observation] schemas/attempt_record.schema.json:204-212, 226-234 — the required keywords inside each if are validity-equivalent (both removed: 201 passed); harmless by construction, pinned only by structure probes.
  3. [observation] tests/test_schemas.py:1151-1175 — the J1 positive pins non-empty aspects but uses an empty sampled; an over-reach on sampled is killed only indirectly (tests/test_schemas.py:1274-1278).
  4. [observation] tests/test_schemas.py:461-483 — F5: two rejection conventions coexist (prefix matching for 78 unchanged functions, set equality for the 4 new pins). The new form is strictly stronger and is what O3 demands.
  5. [observation] corpus_architect/loop.py:282 — for CA-V2-JUDGE: an incoherent review will raise RecordError there (caught at corpus_architect/cli.py:64) after the harvest ran, leaving the attempt without a persisted record. Fail-closed and intended; needs a writer-side acceptance item.
  6. [observation] schemas/attempt_record.schema.json:118, 225 — wording nits: maximum is a greater-than comparison (the NaN conclusion is true); "Remaining protocol rule" is singular while J2's model-id spelling is also not schema-expressed.
  7. [observation] qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md:111 — "New tests (3)" lists two; the true count is +2 (199 to 201), as its return block says. F6 is likewise wording only.
  8. [observation] tests/test_schemas.py:6, 1219, 1282; schemas/attempt_record.schema.json:77, 135 — pre-existing carries (F2, F3, F4), plus the aspects description, which does not mention J1's judge_error entry.
REQUIRED-CHANGES: none
SUGGESTIONS:
  - In the CA-V2-JUDGE handoff: state whether a single judge_error aspect is a writer invariant, and add an acceptance item that a failed judge (J1) still yields a persisted, schema-valid record — Architect
  - Parametrize the J1 positive with a non-empty sampled; fold the two rejection helpers into one exact form, or record the convention — Coder (next test touch)
  - Say explicitly that the aspect count is not schema-capped, name J1's judge_error entry in the aspects description, and use "< / > comparisons" — Coder (next schema touch)
UNVERIFIED:
  - GitHub Actions CI — ASSERTED (not run; offline)
  - installed console script — ASSERTED (not on PATH; python -m corpus_architect --version used)
  - CA-V2-JUDGE writer allow_nan=False serialization and reader-side predicate mirror — ASSERTED (writer does not exist yet)
  - live wrapper end-to-end run against the harvester — ASSERTED (not run; harvester read-only; the persisted 2026-12-12 attempt record was validated instead)
VERDICT: APPROVE
=== END RETURN ===
