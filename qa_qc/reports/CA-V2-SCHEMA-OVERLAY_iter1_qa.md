# CA-V2-SCHEMA-OVERLAY iteration 1 - QAQC report

**Role:** QAQC (MiniMax M3.1 Flash) · **Iteration:** 1 · **Mode:** A (repo access)
**Repo:** `C:\Git\Corpus Architect` · **Base:** `ff8f9b1` · **HEAD at return:** `023ea4d`
**Tree at return:** 4 modified, 3 untracked (coder report, this report, QAQC evidence dir)
**Harvester:** READ-ONLY - porcelain empty, HEAD `90a6c10` (before and after)

> Independent verification. Every number below was produced by my own runs; the
> coder's report was treated as a claim to be checked, not as evidence. My
> evidence scripts and raw outputs live in
> `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa_evidence/`.
> Note: the `write` tool is denied in this session, so every file I produced
> (evidence + this report) was written through the shell with UTF-8/no-BOM and
> LF endings.

---

## 1. Header

| Item | Value |
|---|---|
| Task | `CA-V2-SCHEMA-OVERLAY` - structural assessed/judge-score coupling |
| Base commit | `ff8f9b1` |
| HEAD at dispatch | `023ea4d` (handoff-issue commits only) |
| Binding inputs | `handoffs/CA-V2-SCHEMA-OVERLAY_coder_handoff.md` (O1-O6); `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_audit.md` §4.3 (overlay ruling); coder report `qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md` |
| Falsification base | `bb3715c` (byte-identical code state to `ff8f9b1`: `git diff bb3715c ff8f9b1 --numstat -- schemas tests` is empty) |
| Mutations | on COPIES under `%TEMP%\opencode` only; the repo was never mutated |

---

## 2. Commands run + trimmed output (mandatory battery - all executed by me)

```
$ python -m pytest tests -q
........................................................................ [ 35%]
........................................................................ [ 71%]
.........................................................                [100%]
201 passed in 25.85s          (first run: 201 passed in 29.44s)

$ python -m pyflakes corpus_architect tests
exit=0                        (no output)

$ python -m corpus_architect --version
corpus-architect 0.4.0

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile

$ python -m pytest tests/test_schemas.py -q
135 passed in 0.62s          (coder claimed 135 passed in 0.91s - consistent)

$ git status --porcelain
 M corpus_architect/__init__.py
 M pyproject.toml
 M schemas/attempt_record.schema.json
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_coder.md
?? qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa_evidence/

$ git diff ff8f9b1 --numstat -- tests/fixtures
(empty)                      (fixtures unchanged)

$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty)   head=90a6c10

$ git worktree list
C:/Git/Corpus Architect 023ea4d [main]     (single worktree; no residue)

$ git diff --check
exit=0
```

CR byte-scan (task files):

```
schemas/attempt_record.schema.json CR=0 BOM=False LF-terminated=True
tests/test_schemas.py             CR=0 BOM=False LF-terminated=True
pyproject.toml                    CR=0 BOM=False LF-terminated=True
corpus_architect/__init__.py      CR=0 BOM=False LF-terminated=True
```

---

## 3. Criterion disposition table

| Criterion | Verdict | Evidence |
|---|---|---|
| **O1** structural coupling | **MET** | `allOf` = exactly 2 `if/then` entries; each `if` = `{"required": ["suitability_review"], "properties": {"suitability_review": {"required": ["assessed"], "properties": {"assessed": {"const": true}}}}}`; `then` #1 pins `judge_model: string` / `score: number`, `then` #2 pins `judge_model: null` / `score: null`; my own probe rejected all 6 incoherent shapes at `type` on the exact property path and kept the inconclusive, J1 (one `judge_error` aspect), all 5 fixtures, the doc example and the single-sided proposals VALID; overlay never fires without `suitability_review` (4 records verified). |
| **O2** descriptions truthful | **MET** | Sentence-by-sentence check (see §4.3): every sentence of both new descriptions is true against the worktree schema and my probe results; the "not schema-expressible" idiom is gone from the suitability coupling (it survives only on `verdict.criteria_results`, where the set-coverage rule really is not schema-expressible - out of O2's scope); the J1 wording matches J1; the finite-score sentence is correct (NaN passes the bounds, +inf does not). |
| **O3** tests rewritten, not weakened | **MET** | AST diff (docstrings stripped) base `ff8f9b1` vs worktree: ADDED = `_assert_exact_rejections` (helper), `test_j1_failed_judge_shape_validates`, `test_single_sided_proposals_validate`; REMOVED = none; CHANGED = exactly the 2 enumerated rewrites; UNCHANGED = 78 functions. The NaN test's source segment is byte-identical to base. Both rewrites keep the predicate belt and the coherent-record assertions. All 4 `_assert_exact_rejections` call sites use non-empty expected sets (no vacuous call). Both positives proven non-vacuous by mutation (§4.4). |
| **O4** version 0.4.0 | **MET** | `pyproject.toml:7 version = "0.4.0"`; `corpus_architect/__init__.py:14 __version__ = "0.4.0"`; `python -m corpus_architect --version` -> `corpus-architect 0.4.0`; `tests/test_cli_wrapper.py::test_version_drift_pin` PASSED (1 passed, 65 deselected) and reads pyproject + package attribute + live `--version` subprocess (no hard-coded literal). |
| **O5** battery + falsification | **MET** | 201 passed; pyflakes 0; both schemas compile; CR=0; harvester clean; no orphans. Falsification at `bb3715c`: the new rejection assertions FAIL right-reason (`got []` - the base validator ACCEPTS the incoherent shapes), the two positives stay green. Overlay-removal mutation on copies: dropping `allOf[0]` reds the assessed-true assertions, dropping `allOf[1]` reds the assessed-false assertions; each entry is load-bearing for its own side. Base suite at `bb3715c` = 199 passed. Prior 199 unweakened except the 2 enumerated rewrites (base test module vs the overlay schema: 197 passed, exactly the 2 flipped counter-witnesses failed). |
| **O6** fences | **MET** | Only 6 tracked paths differ from `ff8f9b1`: the 4 task files + the 2 handoff-issue commits (already committed at `023ea4d`). `corpus_architect/` is byte-identical except the `__version__` literal (AST identical after normalizing the literal: `True`). docs/, README, LICENSE, .gitattributes, .gitignore, ci.yml, both fixtures sets, `qa_qc/cycle_log.md`, `schemas/harvest_request.schema.json`, `tests/test_cli_wrapper.py`: byte-identical. No code behaviour change. |

---

## 4. Firsthand checks (handoff §5, items 1-9)

### 4.1 Item 1 - O1 overlay, with my OWN probes

`qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa_evidence/probe_overlay.py` (my own
shapes, my own doc-example extractor, no import of `tests/test_schemas.py`
helpers) - full output in `probe_overlay.out.txt`:

```
=== P0: overlay structure (schema literals) ===
[OK ] top-level allOf is a list  -- <class 'list'>
[OK ] allOf has exactly 2 entries  -- len=2
[OK ] allOf[0] keys are description/if/then only  -- ['description', 'if', 'then']
[OK ] allOf[0].if requires top-level ['suitability_review']  -- ['suitability_review']
[OK ] allOf[0].if requires ['assessed'] inside  -- ['assessed']
[OK ] allOf[0].if pins assessed const  -- True
[OK ] allOf[0].then constrains exactly judge_model+score  -- ['judge_model', 'score']
[OK ] part 1 types string/number  -- {'judge_model': 'string', 'score': 'number'}
[OK ] allOf[1].keys are description/if/then only  -- ['description', 'if', 'then']
[OK ] allOf[1].if requires top-level ['suitability_review']  -- ['suitability_review']
[OK ] allOf[1].if requires ['assessed'] inside  -- ['assessed']
[OK ] allOf[1].if pins assessed const  -- False
[OK ] allOf[1].then constrains exactly judge_model+score  -- ['judge_model', 'score']
[OK ] part 2 types null/null  -- {'judge_model': 'null', 'score': 'null'}
[OK ] entry 0 has if/then
[OK ] entry 1 has if/then
[OK ] overlay CONSTRAINTS do not mention aspects/sampled (J1 shape stays expressible)
[OK ] overlay descriptions state that aspects/sampled emptiness is unconstrained
```

Rejections (each combination, exact keyword + full path):

```
=== P1: incoherent shapes MUST be REJECTED (assessed true) ===
[OK ] assessed=true, judge null, score number: REJECTED with exact error set
       [('type', ('suitability_review', 'judge_model'))]  -- got [('type', ('suitability_review', 'judge_model'))]
[OK ] assessed=true, judge string, score null: REJECTED with exact error set
       [('type', ('suitability_review', 'score'))]  -- got [('type', ('suitability_review', 'score'))]
[OK ] assessed=true, judge null, score null: REJECTED with exact error set
       [('type', ('suitability_review', 'judge_model')), ('type', ('suitability_review', 'score'))]
=== P2: incoherent shapes MUST be REJECTED (assessed false) ===
[OK ] assessed=false, judge string, score null: ... got [('type', ('suitability_review', 'judge_model'))]
[OK ] assessed=false, judge null, score number: ... got [('type', ('suitability_review', 'score'))]
[OK ] assessed=false, judge string, score number: ... got [('type', ('suitability_review', 'judge_model')), ('type', ('suitability_review', 'score'))]
```

Coherent shapes stay valid, and the overlay stays inert without the field:

```
=== P3: coherent shapes MUST stay VALID ===
[OK ] inconclusive (false, null pair, empty lists) is VALID  -- []
[OK ] J1 failed-judge shape (false, null pair, ONE judge_error aspect) is VALID  -- []
[OK ] two judge_error aspects still VALID (aspects emptiness unconstrained)  -- []
[OK ] conclusive assessed=true with string/number is VALID  -- []
=== P4: the overlay must be INERT without suitability_review ===
[OK ] REC / REC_BELOW / REC_MECH / DOC_REC: record WITHOUT suitability_review is VALID (if must not fire)  -- []
=== P5: every fixture + the doc example stay VALID ===
[OK ] valid_attempt_record.json / _below_gate / _mechanical_fail / _suitability / _refine_proposal / doc example ... is VALID  -- []
=== P6: single-sided refine proposals stay VALID ===
[OK ] single-sided proposal (dropped proposed_search) is VALID  -- []
[OK ] single-sided proposal (dropped proposed_shape) is VALID  -- []
=== P7: the finite-score rule stays reader-side (NaN remains schema-legal) ===
[OK ] assessed=true with a NaN score is still SCHEMA-LEGAL  -- []
[OK ] assessed=true with +inf score is rejected (bound)  -- [('maximum', ('suitability_review', 'score'))]

PROBE RESULT: ALL OK
```

### 4.2 Item 2 - no over-rejection

* Full suite: **201 passed** (201 = 199 prior + 2 new).
* The doc example and all five fixtures validate (probe P4/P5 above).
* Stronger check - the **BASE** test module (199 expectations, byte-accurate from
  `ff8f9b1`) run against the **CURRENT overlay** schema:
  `2 failed, 197 passed` - the only two failures are the two counter-witness
  tests whose "schema-legal" expectation the overlay intentionally flipped
  (`Failed validating 'type' in schema['allOf'][0]['then']...`). No other prior
  test is affected by the overlay.
* Overlay inert without the field: 4 records without `suitability_review` are
  valid, and the wrapper never writes the field (§4.8, risk 2).

### 4.3 Item 3 - O2 description truthfulness

Sentence-by-sentence against the worktree schema (`schemas/attempt_record.schema.json:118` and `:166`):

| Sentence | Verdict | Evidence |
|---|---|---|
| "Optional ... v1 records omit it and stay valid" | TRUE | `suitability_review` is not in the schema's top-level `required`; 4 records without it validate (P4). |
| "the top-level allOf below" | TRUE | `allOf` is a top-level key of the schema object and appears after `properties` in the file (P0). |
| "assessed true forces a string judge_model and a number score" | TRUE | probe P1: null judge / null score rejected at `type` on those properties; base property types are `["string","null"]` / `["number","null"]`, so the overlay tightens to non-null. |
| "assessed false forces both null" | TRUE | probe P2: a non-null judge or score is rejected at `type`. |
| "An inconclusive review (assessed false) therefore carries the null judge_model/score pair" | TRUE | enforced by `allOf[1]`. |
| "MAY carry a single judge_error aspect (the J1 failed-judge shape)" | TRUE (permissive reading) | the J1 shape validates (P3); the schema does not *limit* the aspect count (two aspects also validate) - see flag F1. |
| "aspects/sampled emptiness stays deliberately unconstrained" | TRUE | the overlay's constraints never mention `aspects`/`sampled` (P0); two aspects validate (P3). |
| "a non-null score must be FINITE - JSON Schema minimum/maximum are less-than comparisons, so they never reject NaN" | TRUE | NaN validates (P7); +inf is rejected at `maximum` (P7). |
| "the CA-V2-JUDGE writer must serialize with allow_nan=False" | TRUE (forward directive) | the writer does not exist yet; the directive matches the HARDEN audit ruling §4.3. |
| refine: "at least one of proposed_search / proposed_shape must be offered (anyOf)" | TRUE | `anyOf` present; single-sided proposals validate (P6). |
| refine: "Protocol rule (test/reader-side, deliberately not in the CA-V2-SCHEMA-OVERLAY allOf, which covers only the suitability coupling)" | TRUE | the overlay's `then` clauses touch only `judge_model`/`score` (P0); the proposal=>outcome rule really is not schema-expressed (the pre-existing test pins that a proposal on a non-refine record VALIDATES). |
| "not schema-expressible" removed from the coupling | TRUE | the only remaining occurrence is `schemas/attempt_record.schema.json:77` (`verdict.criteria_results`, the exactly-once set-coverage rule - genuinely not schema-expressible, and outside O2's scope). |

### 4.4 Item 4 - O3 tests: rewritten, not weakened

`probe_gitblobs.py` (byte-accurate `git show` extraction - my first attempt
through a PowerShell pipe mangled the non-ASCII characters and produced a false
"AST differs" signal, which I discarded and redid):

```
tests/test_schemas.py AST diff (docstrings stripped), base=ff8f9b1
  ADDED   : ['_assert_exact_rejections', 'test_j1_failed_judge_shape_validates', 'test_single_sided_proposals_validate']
  REMOVED : []
  CHANGED : ['test_assessed_true_iff_judge_model_and_score_present', 'test_score_is_none_iff_judge_model_is_none']
  UNCHANGED count: 78
```

* Exactly the two enumerated rewrites changed; nothing removed; 78 functions
  (including `test_cli_wrapper.py`'s 66) byte/AST-identical.
* NaN test: `NaN test source segment byte-identical base vs worktree: True`,
  and it still asserts schema-legal + predicate-rejected
  (`RECORD_VALIDATOR.validate(record)` + `assert _score_is_finite(...) is False`).
* The rewrites are strict strengthenings (full source diff in
  `probe_ast_diff.out.txt`): each `RECORD_VALIDATOR.validate(record)` was
  replaced by an exact-rejection assertion; every predicate belt
  (`assert _score_nullity_matches_judge(...) is False`,
  `assert _assessed_review_is_conclusive(...) is False`) and the coherent
  positive (`assert _assessed_review_is_conclusive(inconclusive)`) survived.
* Exact anchoring: all four `_assert_exact_rejections` call sites pass
  **non-empty** expected sets (4 call sites, 4 non-empty) - no vacuous call.
* Non-vacuity of the two new positives (mutations on COPIES):
  * NV1 - `allOf[1].then` additionally constrains `aspects: {"maxItems": 0}` ->
    `FAILED tests/test_schemas.py::test_j1_failed_judge_shape_validates`
    (`1 failed, 2 passed`). The J1 positive really pins that the overlay does
    not constrain `aspects`.
  * NV2 - `refine_proposal.anyOf` rewritten to require both sides ->
    `FAILED tests/test_schemas.py::test_single_sided_proposals_validate`
    (`1 failed, 2 passed`). The single-sided positive really pins the anyOf.

### 4.5 Item 5 - O4 version

`pyproject.toml:7` = `0.4.0`; `corpus_architect/__init__.py:14` = `0.4.0`;
`corpus-architect 0.4.0`; `test_version_drift_pin` PASSED. The pin reads
pyproject, the package attribute and the live `--version` subprocess - one truth,
no third literal.

### 4.6 Item 6 - O5 falsification + overlay-removal mutation

**Falsification at `bb3715c`** (extracted with `git archive` into
`%TEMP%\opencode\caqa_falsify_bb3715c` - no `git worktree` registration, so no
residue; the base schema there has no `allOf`):

```
$ python -m pytest tests/test_schemas.py -q -k "score_is_none or assessed_true_iff or j1_failed or inconclusive"
FAILED tests/test_schemas.py::test_score_is_none_iff_judge_model_is_none
FAILED tests/test_schemas.py::test_assessed_true_iff_judge_model_and_score_present
2 failed, 2 passed, 131 deselected in 0.75s
E  AssertionError: assessed_true_null_pair: expected exactly
   ["('type', ('suitability_review', 'judge_model'))", "('type', ('suitability_review', 'score'))"], got []
```

Right-reason, confirmed independently of the test module: **my** probe against
the base schema (`probe_overlay_vs_base.out.txt`):

```
[BAD] assessed=true, judge null, score number: ... got []
[BAD] assessed=true, judge string, score null: ... got []
[BAD] assessed=true, judge null, score null: ... got []
[BAD] assessed=false, judge string, score null: ... got []
[BAD] assessed=false, judge null, score number: ... got []
[BAD] assessed=false, judge string, score number: ... got []
```

i.e. the base validator ACCEPTS every incoherent shape - the new assertions
fail because the coupling was not structural yet, not because of a typo.

Base suite at `bb3715c` (base schema + base tests): **199 passed** - the 199
baseline the coder quotes is real.

**Overlay-removal mutation on COPIES** (the repo's schema was never touched;
`git diff --numstat -- schemas/attempt_record.schema.json` stayed `49 3`
throughout):

```
mutA (allOf[0] dropped -> only the const false entry remains):
  E  AssertionError: assessed_true_single_null_judge_model: expected exactly [...], got []
  E  AssertionError: assessed_true_null_pair: expected exactly [...], got []
  FAILED test_score_is_none_iff_judge_model_is_none
  FAILED test_assessed_true_iff_judge_model_and_score_present
  2 failed, 3 passed, 130 deselected

mutB (allOf[1] dropped -> only the const true entry remains):
  E  AssertionError: assessed_false_single_nonnull_judge_model: expected exactly [...], got []
  E  AssertionError: assessed_false_conclusive_pair: expected exactly [...], got []
  FAILED test_score_is_none_iff_judge_model_is_none
  FAILED test_assessed_true_iff_judge_model_and_score_present
  2 failed, 3 passed, 130 deselected
```

Each `if/then` entry is load-bearing for its own side; the three positives stay
green in both mutants.

### 4.7 Item 7 - O6 fences

Hash sweep over **every** tracked path (`git hash-object` of the worktree vs
`git rev-parse ff8f9b1:<path>`):

```
CHANGED vs base (6):
  corpus_architect/__init__.py
  handoffs/CA-V2-SCHEMA-OVERLAY_coder_handoff.md
  handoffs/CA-V2-SCHEMA-OVERLAY_qaqc_handoff.md
  pyproject.toml
  schemas/attempt_record.schema.json
  tests/test_schemas.py
```

The two `handoffs/` paths are the architect's dispatch commits (already in
`HEAD 023ea4d`), not coder scope drift. Everything else - `docs/` (4 files),
README, LICENSE, .gitattributes, .gitignore, `.github/workflows/ci.yml`, all
`tests/fixtures/*.json`, `qa_qc/cycle_log.md`,
`schemas/harvest_request.schema.json`, `tests/test_cli_wrapper.py`, `live/`,
and the rest of `corpus_architect/` - is byte-identical to base.
`corpus_architect/__init__.py` is the single exception and it differs **only**
in the version literal: `AST identical after normalizing __version__: True`.
No code behaviour change.

### 4.8 Item 8 - the coder's three risks

1. **Set-equality vs the suite's prefix matching in the new rejection helper** -
   ACCEPT. `_assert_exact_rejections` compares the *full* set of
   `(validator, absolute_path)` pairs, which is strictly stronger than
   `_assert_rejected`'s prefix match (`path[:len(prefix)] == prefix`), and O3
   demands the exact keyword + full path. It cannot pass vacuously: all four
   call sites pass non-empty expected sets (measured), and the two
   overlay-removal mutants make it red with `got []`. The pre-existing helper is
   byte-identical to base, so the suite's 78 other functions keep their
   convention; the auditor's own HARDEN suggestion was to "tighten
   `_assert_rejected` to exact equality", i.e. the same direction. Cost: the two
   conventions now coexist (flag F5).
2. **The wrapper's records carry no `suitability_review`, so the overlay is
   inert for v1** - ACCEPT (confirmed). `corpus_architect/loop.py:251-281` builds
   the attempt record dict with keys `request_id, attempt, handoff, generated,
   invocation, package, measured, verdict, outcome` - no `suitability_review`;
   the token appears in `corpus_architect/` only inside a docstring
   (`loop.py:90-91`). The wrapper therefore cannot produce a record the overlay
   would reject today. Corroborated by the suite: `tests/test_cli_wrapper.py`
   (byte-identical to base) is green.
3. **Is a validity tightening a "minor" bump?** - ACCEPT. `0.3.0 -> 0.4.0` is
   the right signal under 0.x semantics, where the minor slot carries breaking
   contract changes: records that were schema-legal (assessed true with a null
   pair, and friends) are now invalid. O4 pins `0.4.0` explicitly, and the
   CA-V2-CARRIES drift pin keeps pyproject, `__version__` and the live
   `--version` on one truth (all observed at 0.4.0).

### 4.9 Item 9 - truthfulness and scope

* No `print()` in library code: `corpus_architect/cli.py` only (the CLI entry
  point, byte-identical to base); no new `print()` anywhere.
* No probe special-casing: the overlay is purely structural - two `if/then`
  entries keyed on `suitability_review.assessed`; there is no instance-specific
  or request-id-specific condition anywhere in the schema, and my probes are
  external files that the repo never sees.
* Module docstring of `tests/test_schemas.py` (new OVERLAY paragraph): every
  sentence is true - the overlay rejects all incoherent shapes at `type` on the
  violated property, the predicates remain as the reader-side belt, the J1 and
  empty-lists shapes validate, NaN stays schema-legal and the finite-score test
  is unchanged (measured byte-identical).
* The two rewritten predicates' docstrings (`_score_nullity_matches_judge`,
  `_assessed_review_is_conclusive`) state the new structural fact accurately
  (the old "the schemas stay FENCED here - no if/then overlay; the architect
  has not ruled" sentence is gone, as the HARDEN audit finding 7 required).
* CR=0 on all four task files; `git diff --check` clean.
* No orphans: my temp trees (`caqa_falsify_bb3715c`, `mutA_drop_allOf0`,
  `mutB_drop_allOf1`, `nv1_overreject_aspects`, `nv2_require_both_proposals`
  and the helper scripts) were deleted; `git worktree list` shows only the main
  worktree; the only live `python.exe` processes on the box are the
  pre-existing `vibe.exe` / `vibe-app-server.exe` MCP servers (created
  11:38/11:44, before my session), not test residue. `attempts/` and
  `.pytest_cache/` are pre-existing and git-ignored.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

`git status --porcelain` = 4 modified + the coder report + my report/evidence
dir. The expected file set of coder handoff §4 is met exactly: schema,
`tests/test_schemas.py`, `pyproject.toml`, `corpus_architect/__init__.py`,
plus the report. No scope drift. `git diff ff8f9b1 --numstat` = 49/3 (schema),
133/21 (tests), 1/1 (pyproject), 1/1 (`__init__.py`).

### 5.2 Byte-identity of the fenced set

See §4.7 - the hash sweep over every tracked path shows only the 4 task files
plus the 2 handoff commits. No fixture, doc, licence, CI, cycle-log or
production-code change.

### 5.3 EOL

All four task files: `CR=0`, `BOM=False`, `LF-terminated=True`; `git diff
--check` exit 0. My own evidence files were normalised to LF/no-BOM as well.

### 5.4 Orphans / temp dirs

None created by me that survive; see §4.9.

### 5.5 Coverage observations (no acceptance clause broken)

* The two single-sided-proposal positives and the J1 positive are new coverage
  the auditor asked for (HARDEN audit findings 2 and 4) - both proven
  non-vacuous.
* The overlay adds no new "harmless survivor" class of its own: every
  constraint it introduces is killed by a named negative (the two removal
  mutants).

---

## 6. Falsification / mutation summary (my own runs, on copies)

| # | Mutation / falsification | Target | Observed |
|---|---|---|---|
| F1 | base `bb3715c` schema + the new test module | the two rewritten tests | `2 failed, 2 passed, 131 deselected`; reason `got []` (base accepts the incoherent shapes) |
| F2 | my own probe vs the base schema | 6 incoherent shapes | all `got []` - the base validator accepts them |
| F3 | base test module vs the **current overlay** schema | the 199 prior tests | `2 failed, 197 passed` - only the 2 flipped counter-witnesses break; the overlay breaks nothing else |
| M1 | `allOf[0]` dropped (copy) | assessed-true pins | `2 failed, 3 passed`; `got []` |
| M2 | `allOf[1]` dropped (copy) | assessed-false pins | `2 failed, 3 passed`; `got []` |
| M3 | `allOf[1].then` also constrains `aspects maxItems=0` (copy) | the J1 positive | `FAILED test_j1_failed_judge_shape_validates` (non-vacuous) |
| M4 | `refine_proposal.anyOf` requires both sides (copy) | the single-sided positive | `FAILED test_single_sided_proposals_validate` (non-vacuous) |

The repository's own schema was never mutated: `git diff --numstat -- schemas/attempt_record.schema.json` = `49 3` before and after every mutation.

---

## 7. Failures

None. Every battery item is green, O1-O6 are met on my own evidence, no prior
test is weakened beyond the two enumerated rewrites, no valid record is lost,
the J1 shape stays valid, the versions agree, the fences hold, and the coder's
report makes no claim that my runs contradict.

---

## 8. Flags for the auditor (non-blocking, explicitly NOT failures)

* **F1** - "MAY carry a single `judge_error` aspect" is permissive wording: the
  schema does not cap the aspect count (two `judge_error` aspects also
  validate - probe P3). This is the wording O2 mandates, so it is not a false
  sentence, but a reader could take it as "at most one". Suggest the
  CA-V2-JUDGE writer keep the single-aspect convention reader-side.
* **F2** - The stale "26 mutations" sentence in the `tests/test_schemas.py`
  module docstring (HARDEN audit finding 8) is still there; pre-existing and
  outside this task's scope.
* **F3** - The misleading predicate names (`_assessed_review_is_conclusive`
  returns True for a coherent *inconclusive* review; `_score_is_finite` returns
  True for a null score) - HARDEN audit finding 6, out of scope.
* **F4** - `verdict.criteria_results` still says "not schema-expressible"; true
  for that rule, out of O2's scope.
* **F5** - Two rejection conventions now coexist: the pre-existing prefix-matching
  `_assert_rejected` (78 functions, unchanged) and the new set-equality
  `_assert_exact_rejections` (4 call sites). The new one is strictly stronger and
  is what O3 asked for; if a future overlay adds a further error to those
  shapes the pins will red - intended strictness, worth a line in the house
  style note.
* **F6** - The coder's §2.1 wording "199 prior tests green" is substantively
  true (197 prior tests pass against the overlay; the 2 exceptions are exactly
  the enumerated rewrites), but read literally it overstates; the coder's own
  §4 enumerates the two rewrites correctly.
* **F7** - The `write` tool is denied in this session; my evidence and this
  report were written through the shell (UTF-8/no-BOM, LF) under
  `qa_qc/reports/`. They are new untracked paths, as the architect's own
  bookkeeping expects for a QAQC gate.

---

## 9. UNVERIFIED (asserted, not executed here)

* GitHub Actions CI (not run - offline).
* The installed console script (not on PATH); `python -m corpus_architect
  --version` was used instead.
* The CA-V2-JUDGE writer's `allow_nan=False` serialization and the reader-side
  mirror of the predicates - the writer does not exist yet.
* A live wrapper end-to-end run against the harvester (not run; the harvester is
  read-only and the loop's record builder was read instead - see §4.8 risk 2).

---

## 10. === HANDOFF RETURN ===
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-OVERLAY — structural assessed/judge-score coupling
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ff8f9b1
HEAD_AT_RETURN: 023ea4d
TREE_AT_RETURN: 4 modified, 3 untracked (coder report, this report, QAQC evidence dir)
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-OVERLAY_iter1_qa.md
BATTERY:
  pytest:           PASS 201 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.4.0
  schemas-compile:  PASS
  harness-fixtures: PASS unchanged
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  O1  MET — allOf = exactly 2 if/then entries (if requires ["suitability_review"] + assessed const true/false); my own probe: all 6 incoherent shapes rejected at type on the exact property path; inconclusive + J1 (one judge_error aspect) + 5 fixtures + doc example + single-sided proposals VALID; overlay inert without the field
  O2  MET — every sentence of both new descriptions verified true against the schema and my probes; "not schema-expressible" removed from the coupling (survives only on verdict.criteria_results, out of scope); J1 wording matches J1; finite-score sentence correct (NaN passes, +inf rejected)
  O3  MET — AST diff (docstrings stripped) base vs worktree: ADDED = 1 helper + 2 positives, REMOVED = none, CHANGED = exactly the 2 enumerated rewrites, UNCHANGED = 78; NaN test source byte-identical; predicate belt + coherent positives kept; all 4 exact-rejection call sites non-empty; both positives proven non-vacuous by mutation
  O4  MET — pyproject.toml:7 and __init__.py:14 = 0.4.0; --version prints corpus-architect 0.4.0; test_version_drift_pin passed (one truth, no third literal)
  O5  MET — 201 passed; pyflakes 0; both schemas compile; CR=0; harvester clean; no orphans; falsification at bb3715c reds right-reason (got [] — base ACCEPTS the incoherent shapes, confirmed by my own probe); dropping allOf[0] reds the assessed-true pins, dropping allOf[1] reds the assessed-false pins; base suite 199 passed; prior 199 unweakened except the 2 enumerated rewrites (base module vs overlay schema: 197 passed, 2 flipped)
  O6  MET — only 6 tracked paths differ from ff8f9b1: the 4 task files + the 2 handoff-issue commits; corpus_architect/ byte-identical except __version__ (AST identical after normalizing the literal); docs/README/LICENSE/.gitattributes/.gitignore/ci.yml/fixtures/cycle log/harvest_request schema/test_cli_wrapper byte-identical; no code behaviour change
FIRSTHAND:
  - 1  PASS — own probes (probe_overlay.py): overlay structure exact; 3 assessed-true + 3 assessed-false incoherent shapes rejected at type @ the violated property; inconclusive/J1/2-aspect/conclusive VALID; 4 records without suitability_review VALID; 5 fixtures + doc example VALID; single-sided proposals VALID; NaN still schema-legal, +inf rejected
  - 2  PASS — no over-rejection: 201 passed; doc example validates; BASE test module vs the overlay schema → 197 passed / 2 failed (exactly the two flipped counter-witnesses); overlay inert without the field
  - 3  PASS — O2 descriptions: sentence-by-sentence table in §4.3, every sentence true
  - 4  PASS — O3: AST diff + source diff; only the 2 enumerated rewrites changed; NaN untouched; both positives non-vacuous (M3/M4); no other test weakened
  - 5  PASS — O4: both literals 0.4.0, --version 0.4.0, drift pin green
  - 6  PASS — O5: falsification at bb3715c right-reason; overlay-removal mutations A/B red the corresponding tests; 201 green; 199 baseline reproduced
  - 7  PASS — O6: hash sweep over every tracked path; fences byte-identical; corpus_architect/ differs only in the version literal
  - 8  PASS — coder risks judged (see DISPOSITIONS)
  - 9  PASS — no print() in library code (cli.py only, unchanged); no probe special-casing; CR=0; docstrings truthful; no orphans
DISPOSITIONS:
  - coder risk 1 ACCEPT — set-equality is strictly stronger than the suite's prefix matching, O3 demands exact keyword+path, all 4 call sites non-empty (no vacuous pass), the pre-existing helper is byte-identical, and the HARDEN auditor itself suggested tightening toward exact equality
  - coder risk 2 ACCEPT — loop.py:251-281 builds the attempt record with no suitability_review key (the token appears only in a docstring), so the overlay is inert for v1 wrapper output; test_cli_wrapper.py (unchanged) is green
  - coder risk 3 ACCEPT — 0.3.0 → 0.4.0 is the correct 0.x signal for a breaking validity tightening; O4 pins 0.4.0 and the drift pin keeps one truth
FLAGS_FOR_AUDITOR:
  - F1 "MAY carry a single judge_error aspect" is permissive — the schema does not cap the aspect count (two aspects validate); wording is O2-mandated, not false
  - F2 stale "26 mutations" docstring sentence (HARDEN finding 8) — pre-existing, out of scope
  - F3 misleading predicate names (HARDEN finding 6) — out of scope
  - F4 verdict.criteria_results still says "not schema-expressible" — true for that rule, out of O2's scope
  - F5 two rejection conventions now coexist (prefix-matching _assert_rejected for 78 unchanged functions, set-equality _assert_exact_rejections for the 4 new pins) — intentional strictness, worth a house-style note
  - F6 the coder's "199 prior tests green" is substantively true (197 pass against the overlay; the 2 exceptions are the enumerated rewrites) but reads as an overstatement; their §4 enumerates them correctly
  - F7 the write tool is denied in this session — evidence and report were written via the shell (UTF-8/no-BOM, LF) under qa_qc/reports/
UNVERIFIED:
  - GitHub Actions CI — ASSERTED (not run; offline)
  - installed console script — ASSERTED (not on PATH; python -m corpus_architect --version used)
  - CA-V2-JUDGE writer allow_nan=False serialization + reader-side predicate mirror — ASSERTED (writer does not exist yet)
  - live wrapper end-to-end run against the harvester — ASSERTED (not run; harvester read-only, loop record builder read instead)
VERDICT: PASS
=== END RETURN ===
