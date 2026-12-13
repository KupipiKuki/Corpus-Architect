# QAQC Handoff — `CA-V2-SCHEMA` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `a6fd3cb`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Working tree at issue:** DIRTY — 4 modified (schema, tests, pyproject, __init__)
> + 2 new fixtures + coder report
> **Task:** the additive judgement-layer schema fields (`suitability_review` +
> `refine_proposal`) — schema only, no code behavior change.

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash). Verify S1–S7 against
the exact shapes in the handoff. Skepticism, not repair. Write only under
`qa_qc/reports/`; no commits; never modify task files; harvester READ-ONLY;
tests offline.

---

## 2. Binding inputs

- `handoffs/CA-V2-SCHEMA_coder_handoff.md` (the exact field table + S1–S7).
- `docs/DESIGN_CLI_WRAPPER_V2.md` §4.
- Coder report: `qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md` (verbatim §3).

No architect adjudications are pending; the handoff is the contract. Note the
coder's three RISK items in its return (the 2 deliberate base-passing additive
guards; the protocol predicates living in tests; proposal-criteria cross-validation
deferred) — judge them.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md`:

# CA-V2-SCHEMA iteration 1 — CODER report

## 1. Header

- Task: `CA-V2-SCHEMA` — additive `suitability_review` + `refine_proposal` schema fields
- Role: CODER · Iteration 1 · Mode A (repo access)
- Binding contract: `handoffs/CA-V2-SCHEMA_coder_handoff.md`
- Repo: `C:\Git\Corpus Architect` · recorded base `a6fd3cb` · dispatch base / `HEAD` at
  work time: `ed4beba` (its only diff vs `a6fd3cb`: the handoff file — pinned below)
- Tree at start: CLEAN (134 passed baseline confirmed before any edit)
- Tree at return: DIRTY — 4 modified, 3 untracked (2 new fixtures + this report)
- Date: 2026-12-13
- Scope executed: handoff §2 objective only — two optional top-level objects added to
  `schemas/attempt_record.schema.json`, tests + 2 new fixtures in `tests/`, version
  `0.2.0 -> 0.3.0` in the two literals. No code change; no existing fixture edited.

## 2. Commands run + trimmed output

### 2.1 Baseline (before edits)

```
> python -m pytest tests -q
134 passed in 41.69s
> git -C "C:\Git\Corpus Architect" status --porcelain
(empty)
```

### 2.2 Full suite (main tree, after all edits)

```
> python -m pytest tests -q
167 passed in 50.31s        # 134 prior unweakened + 33 new
```

### 2.3 Pyflakes / version / schema compile / help

```
> python -m pyflakes corpus_architect tests
(no output)
exit 0
> python -m corpus_architect --version
corpus-architect 0.3.0
> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
> python -m corpus_architect --help > $null
help exit: 0
```

### 2.4 Tree state (before this report was written)

```
> git status --porcelain
 M corpus_architect/__init__.py
 M pyproject.toml
 M schemas/attempt_record.schema.json
 M tests/test_schemas.py
?? tests/fixtures/valid_attempt_record_refine_proposal.json
?? tests/fixtures/valid_attempt_record_suitability.json
> git rev-parse --short HEAD
ed4beba
> git diff --name-only a6fd3cb HEAD
handoffs/CA-V2-SCHEMA_coder_handoff.md          # dispatch-base delta = handoff only
```

### 2.5 Per-file diff numstat vs HEAD (additive-only proof)

```
> git diff --numstat
1       1       corpus_architect/__init__.py     # the __version__ literal only
1       1       pyproject.toml                   # the version literal only
86      0       schemas/attempt_record.schema.json   # pure insertion
230     0       tests/test_schemas.py                # pure insertion
```

### 2.6 Harvester repo (fence)

```
> git -C "C:\Git\Dataset Harvester" status --porcelain
(empty; exit 0 — clean before and after all work)
```

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| **S1** `suitability_review` added exactly as specified | **MET** | schema diff §2.5 (+86/-0); `required ["assessed","judge_model","score","aspects","sampled","reviewed_at"]`, closed; judge_model `["string","null"]` minLength 1; score `["number","null"]` 0..1; aspects closed required `[name,assessment,evidence]` all minLength 1 with minItems 0; sampled pattern equals `verdict.approved_datasets` verbatim (pinned by `test_sampled_pattern_is_the_qualified_dataset_key_spelling`); reviewed_at string minLength 1 |
| **S2** `refine_proposal` added exactly as specified | **MET** | same diff; required `[rationale,based_on_criteria]` + `anyOf [required proposed_search, required proposed_shape]`; rationale minLength 1; based_on_criteria minItems 1 pattern `^C-[0-9]{2,}$` (pinned equal to `criteria.id` spelling by `test_based_on_criteria_pattern_is_the_criterion_id_spelling`); proposed_shape closed `additionalProperties:false` `minProperties:1`; verifier enum = the five harvest_request spellings |
| **S3** ADDITIVE: no required-list change; three existing fixtures byte-identical and valid; v1 record with neither field validates | **MET** | §2.5 numstat 0 deletions in schema/tests; `test_extension_is_additive_required_lists_unchanged` pins top-level and verdict `required` arrays verbatim; `test_v1_records_validate_with_neither_new_field` (3 fixtures + doc example carry neither field and validate); `test_new_judgement_fields_are_optional` strips both fields from the new fixtures and validates; fixture `git hash-object` identical at session start and end: `3c21a48a…` / `461ebdd1…` / `d49c3d5a…`; `git status` shows them unmodified |
| **S4** Tests: 2 positives, ≥12 anchored negatives, 4 semantic pins | **MET** | `tests/test_schemas.py` §CA-V2-SCHEMA block: positives `test_suitability_review_fixture_validates` / `test_refine_proposal_fixture_validates`; **22** anchored negatives (`SUITABILITY_NEGATIVES` 13 + `REFINE_NEGATIVES` 9, each name → keyword @ path, §9 list); semantic pins (a) `test_score_is_none_iff_judge_model_is_none`, (b) `test_inconclusive_review_validates`, (c) `test_refine_proposal_implies_refine_outcome`, (d) drift pin `test_proposed_shape_verifier_enum_equals_harvest_request_verifier_enum` (reads BOTH schemas, asserts set equality + 5 distinct) |
| **S5** Version 0.3.0 in both literals; drift pin green; `--version` prints 0.3.0 | **MET** | §2.5 hunks; `python -m corpus_architect --version` → `corpus-architect 0.3.0` (§2.3); `tests/test_cli_wrapper.py::test_version_drift_pin` passes inside the 167 (§2.2) |
| **S6** Battery green + falsification at a6fd3cb | **MET** | 167 passed (§2.2); pyflakes exit 0 (§2.3); both schemas compile (§2.3); CR=0 all six files (§5); harvester clean (§2.6); no orphans/temp (§5); falsification: 31 of 33 new tests FAIL at base, right-reason `additionalProperties` at root (§6) |
| **S7** Fences byte-identical | **MET** | `git diff HEAD --name-only` = the 4 permitted files only; docs/, README, LICENSE, .gitattributes, .gitignore, ci.yml, cycle log, other code files, and the three existing fixtures never appear in status (§2.4, §5); `measured` and `verdict` untouched (schema diff is pure insertion after `architect_decision`) |

## 4. Firsthand checks

### 4.1 Schema shape

Both objects are appended after `architect_decision` inside the top-level `properties`
(the top schema's `additionalProperties:false` makes declaration mandatory and makes the
base falsification fail at the root — §6). `suitability_review.required` is exactly the
six handoff keys; `refine_proposal.required` the two, with
`anyOf: [{required:[proposed_search]},{required:[proposed_shape]}]`. The `proposed_shape.verifier`
enum literal and `harvest_request.shape.verifier` enum literal were compared by test (d)
and by hand: both `{python_ast_exec, python_io_exec, java_static, sympy_symbolic, factual_qa}`.

### 4.2 New fixtures (declared)

- `tests/fixtures/valid_attempt_record_suitability.json` — REQ-2026-12-13-001,
  pass-to-architect + submit, carries `suitability_review{assessed:true, judge_model:
  "google/gemini-3-flash", score:0.82, aspects:2, sampled:2, reviewed_at}`; verdict triple
  protocol-consistent (confidence 0.75 = 3/4, C-04 EXEC-1 evidence).
- `tests/fixtures/valid_attempt_record_refine_proposal.json` — REQ-2026-12-13-002,
  outcome `refine` (confidence 0.5 = 2/4), carries `refine_proposal` with BOTH proposal
  sides (`proposed_search` + `proposed_shape{modality,seq_len:256,verifier:python_io_exec}`).

Both were added to `_all_valid_records()`, so every pre-existing semantic sweep (criteria
coverage, confidence fraction, gate routing, accepted==gate∧mechanical, qualified keys,
submit coupling, outcome vocabulary) now runs on them too — no pre-existing test was
weakened (numstat shows 0 deletions in the test file).

### 4.3 Negative anchoring

All 22 negatives use the existing `_assert_rejected(validator, doc, name, keyword, prefix)`
anchor — each asserts the expected validator keyword AT the expected instance path, so a
wrong-reason rejection fails the test. The `anyOf` witness `_drop_both_proposals` deletes
both proposal sides and expects `anyOf @ ('refine_proposal',)`; on any other failure mode
the anchor prints the actually-seen `(keyword, path)` set.

## 5. Scope / byte-identity / EOL

- Modified vs HEAD (`git diff --name-only`): `schemas/attempt_record.schema.json`,
  `tests/test_schemas.py`, `pyproject.toml`, `corpus_architect/__init__.py` — exactly the
  handoff §4 expected file set. Untracked: the 2 declared fixtures (+ this report).
- Everything else untouched — docs/ (CONTRACT, HARVEST_HANDOFF, both design records),
  README, LICENSE, .gitattributes, .gitignore, ci.yml, `qa_qc/cycle_log.md`, all other
  `corpus_architect/` files, `tests/fixtures/valid_attempt_record*.json` (3 existing) and
  `valid_request.json`: absent from `git status --porcelain`; fixture hashes re-computed at
  return match the session-start values (§3 S3).
- EOL: CR byte-scan (byte 13) of every created/modified file:
  `schemas/attempt_record.schema.json` CR=0 · `tests/test_schemas.py` CR=0 ·
  `pyproject.toml` CR=0 · `corpus_architect/__init__.py` CR=0 ·
  `valid_attempt_record_suitability.json` CR=0 · `valid_attempt_record_refine_proposal.json` CR=0.
- No new dependencies (tests use the already-imported `jsonschema`, `copy`, `pytest`).
- Harvester repo: never opened for write; `git status --porcelain` empty exit 0 before and
  after (§2.6).
- Orphans/temp: the falsification worktree (only temp artifact) removed —
  `git worktree list` shows only `C:/Git/Corpus Architect`; `Test-Path` on the worktree
  dir → `False`. All commands foreground; no background processes remain.

## 6. Falsification at base `a6fd3cb`

`git worktree add %TEMP%\opencode\ca-falsify-a6fd3cb a6fd3cb`, then ONLY the new test file
and the 2 new fixtures were overlaid (base schema/old fixtures untouched):

```
> python -m pytest tests/test_schemas.py -q -rf
31 failed, 70 passed in 3.21s
```

- All 70 pre-existing tests in the file still pass at base (prior suite unweakened).
- All 31 failures are new-CA-V2-SCHEMA tests failing RIGHT-REASON: the base schema does not
  know the fields and rejects any record carrying them at the ROOT under
  `additionalProperties:false`:
  - positives/semantics: `jsonschema.exceptions.ValidationError: Additional properties are
    not allowed ('suitability_review' was unexpected)`
  - anchored negatives: e.g.
    `AssertionError: refine_missing_rationale: expected 'required' anchored at
    ('refine_proposal',), got [('additionalProperties', ())]`
  - schema-reading pins (a)-(d) + spelling pins: `KeyError: 'suitability_review'` /
    `KeyError: 'refine_proposal'` (fields absent from the base schema).
- The 2 new tests that PASS at base are by design the additive guards
  (`test_v1_records_validate_with_neither_new_field`,
  `test_new_judgement_fields_are_optional`): they assert base-legal v1 behaviour.
- Existing fixtures unchanged at base: `git status` inside the worktree (before overlay)
  showed only `M tests/test_schemas.py` + the 2 `??` fixtures; nothing else.

## 7. Failures

None. (The only failing run in this report is the intentional base falsification.)

## 8. Open flags for the next role

- `test_schemas.py` docstring now states "26 mutations … + 22 further anchored negatives";
  total anchored record-side negatives in the file = 15+22 = 37. QAQC can enumerate the 22
  via `pytest tests/test_schemas.py -q -k "negative_cases and (suit_ or refine_)"`
  (22 collected); the looser `-k "suit_ or refine_"` selector collects 24 (it also catches
  `test_refine_proposal_fixture_validates` and `test_refine_proposal_implies_refine_outcome`).
- The inconclusive-path pin (b) constructs the shape in-test rather than as a third fixture
  (handoff named only one required fixture + optional refine fixture; both declared in §4.2).
- Version bump to 0.3.0 is asserted live only via `--version` and the dynamic drift pin
  (no hard-coded literal anywhere), per the CA-V2-CARRIES V2 design.

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: a6fd3cb
HEAD_AT_RETURN: ed4beba
TREE_AT_RETURN: 4 modified, 3 untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md
BATTERY:
  pytest:           PASS 167 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.3.0
  schemas-compile:  PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  S1  MET — closed suitability_review, 6 required keys, exact type table; sampled pattern verbatim-equal to approved_datasets (test-pinned)
  S2  MET — refine_proposal with anyOf[search|shape], closed minProperties:1 proposed_shape, five-value verifier enum
  S3  MET — schema/test diffs 0 deletions of existing structure; 3 fixtures hash-identical (3c21a48/461ebdd/d49c3d5) and valid; v1-with-neither-field test + field-strip optionality test pass
  S4  MET — 2 positives + 22 anchored negatives + 4 semantic pins incl. cross-schema verifier drift pin; 33 new tests, none of the 134 prior changed
  S5  MET — pyproject.toml:7 and __init__.py:14 now 0.3.0; --version prints 0.3.0; test_version_drift_pin green in the 167
  S6  MET — 167 passed / pyflakes 0 / schemas compile / CR=0 / harvester clean / falsification at a6fd3cb: 31 new fail, right-reason ('suitability_review' was unexpected @ root additionalProperties)
  S7  MET — git status shows only the 4 expected modifications; docs/README/LICENSE/ci/fixtures/code all absent; verdict + measured untouched (pure append after architect_decision)
FILES_CHANGED:
  - schemas/attempt_record.schema.json — +86/-0: optional top-level suitability_review and refine_proposal objects exactly per handoff §2
  - tests/test_schemas.py — +230/-0: 2 fixture loads, _all_valid_records sweep, 2 positives, 22 anchored negatives, 4 semantic pins, 5 additive/spelling guards, docstring note
  - tests/fixtures/valid_attempt_record_suitability.json — NEW (declared): pass-to-architect record with assessed review (judge+score 0.82, 2 aspects, 2 sampled)
  - tests/fixtures/valid_attempt_record_refine_proposal.json — NEW (declared): refine record with both proposal sides
  - pyproject.toml — version 0.2.0 -> 0.3.0 (one line)
  - corpus_architect/__init__.py — __version__ 0.2.0 -> 0.3.0 (one line)
  - qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md — this report (new)
NEGATIVES: 22  # suit_missing_assessed -> required @ ('suitability_review',); suit_missing_judge_model -> required @ ('suitability_review',); suit_missing_score -> required @ ('suitability_review',); suit_missing_aspects -> required @ ('suitability_review',); suit_missing_sampled -> required @ ('suitability_review',); suit_missing_reviewed_at -> required @ ('suitability_review',); suit_extra_key -> additionalProperties @ ('suitability_review',); suit_aspect_extra_key -> additionalProperties @ ('suitability_review','aspects',0); suit_aspect_missing_key -> required @ ('suitability_review','aspects',0); suit_score_above_one -> maximum @ ('suitability_review','score'); suit_score_below_zero -> minimum @ ('suitability_review','score'); suit_score_wrong_type -> type @ ('suitability_review','score'); suit_sampled_malformed_id -> pattern @ ('suitability_review','sampled',0); refine_missing_rationale -> required @ ('refine_proposal',); refine_missing_based_on_criteria -> required @ ('refine_proposal',); refine_extra_key -> additionalProperties @ ('refine_proposal',); refine_shape_extra_key -> additionalProperties @ ('refine_proposal','proposed_shape'); refine_search_empty -> minLength @ ('refine_proposal','proposed_search'); refine_criteria_bad_pattern -> pattern @ ('refine_proposal','based_on_criteria',0); refine_criteria_empty -> minItems @ ('refine_proposal','based_on_criteria'); refine_unknown_verifier -> enum @ ('refine_proposal','proposed_shape','verifier'); refine_no_proposal_at_all -> anyOf @ ('refine_proposal',)
TESTS_ADDED: 33
APPROACH:
  Both objects were appended inside the existing top-level properties map as a pure
  insertion (86/0), so nothing structural in the verdict triple, measured, or any required
  list moved; the schema still compiles under Draft2020-12. The two declared fixtures model
  the two v2 shapes end-to-end (assessed review on a pass-to-architect record; both-sided
  proposal on a refine record) and join _all_valid_records(), extending every pre-existing
  semantic sweep to them without touching the 134 prior tests. Negatives reuse the file's
  existing _set/_delete/_assert_rejected anchor machinery; the anyOf is witnessed by dropping
  both proposal sides, and the four semantic pins include a cross-schema drift pin that reads
  both enum literals from the schema files. Version truth was the only code-adjacent change:
  one literal in each of the two files, kept green by the CA-V2-CARRIES dynamic drift pin.
  Falsification was done in a disposable worktree at a6fd3cb with only the new test file and
  fixtures overlaid, proving the base rejects the new fields at the root additionalProperties.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Judge whether the 2 base-passing tests (v1-record guard, field-strip guard) belong in the
    falsification "must fail" set; they deliberately assert base-legal additive behaviour.
  - The semantic predicates (score/judge nullity, proposal=>outcome) are Python-side protocol
    checks by design; a reviewer may want the predicates mirrored in loop.py once v2 writes
    these fields (out of scope here — no code change was permitted).
  - based_on_criteria ids in the refine fixture reference that fixture's own handoff criteria
    (C-01/C-04, the unsatisfied pair); nothing cross-validates proposal criteria against
    verdict results — protocol territory, flagged for the next task.
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff a6fd3cb --numstat -- schemas tests/fixtures
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Expected: **167 passed** (134 + 33); pyflakes 0; `corpus-architect 0.3.0`; both
schemas compile; scope = 4 modified + 2 fixtures + report; the schema `+86/-0`;
the three existing fixtures show NO diff; harvester CLEAN; CR = 0; no orphans.

**Architect-observed (compare, do not trust):** 167 passed (46.9 s); pyflakes 0;
`--version` 0.3.0; `suitability_review` + `refine_proposal` present at top level;
`verdict.required` unchanged; `measured` has no `required` (unchanged);
`refine_proposal` required `["rationale","based_on_criteria"]` + the exact
`anyOf`; the two verifier enums equal; schema numstat `86 0`; existing fixtures
untouched; CR=0 in the six files; harvester clean. The semantic pins read in code
(score↔judge nullity with negative witnesses; the `assessed:false` path;
`refine_proposal ⇒ outcome refine` with a schema-legal counter-witness; the
cross-schema verifier drift pin).

---

## 5. Firsthand requirements

1. **S1 exact shape:** read the `suitability_review` object — closed; required the
   six keys; `judge_model` `["string","null"]` minLength 1; `score`
   `["number","null"]` 0..1; `aspects` array of closed
   `{name, assessment, evidence}` (each minLength 1); `sampled` array with the
   qualified-key pattern; `reviewed_at` minLength 1. Compare to the handoff table.
2. **S2 exact shape:** `refine_proposal` — closed; required
   `["rationale","based_on_criteria"]`; the `anyOf` requiring at least one of
   proposed_search/proposed_shape; `proposed_shape` closed, `minProperties: 1`,
   the five-value verifier enum. Compare to the table.
3. **S3 additivity:** the schema diff is pure insertion (`+86/-0`, no deletions of
   existing structure); `verdict` and `measured` untouched; the three existing
   fixtures byte-identical (`git diff` empty) and still valid; a v1 record with
   neither new field validates (the explicit test).
4. **S4 tests:** 2 positives; ≥12 negatives (coder claims 22) each anchored to
   keyword AND instance path — spot-check ≥6 by hand and verify NON-VACUITY (the
   mutated doc is valid at the base schema for the additive negatives, or fails
   for the right additive reason); the four semantic pins exist and are
   non-vacuous (the incoherent-but-schema-legal witnesses are exercised). Verify
   the `anyOf` witness drops BOTH sides.
5. **S5 version:** pyproject and `__version__` both 0.3.0; `--version` prints
   0.3.0; the CA-V2-CARRIES drift pin is green in the 167 (re-run it).
6. **S6 battery + falsification:** 167 green; falsification at `a6fd3cb` — the
   coder reports 31/33 new tests failing right-reason and 2 passing by design
   (the v1-record guard and the field-strip optionality guard). Verify those two
   are legitimate additive guards, not vacuous tests; the other 31 fail for the
   base `additionalProperties` / enum / etc.
7. **S7 fences:** docs/, README, LICENSE, .gitattributes, .gitignore, ci.yml,
   `corpus_architect/` (except the `__version__` literal), the three existing
   fixtures, the cycle log — byte-identical; no behavior change (no non-version
   code edit).
8. **Truthfulness:** the new schema `description` strings are TRUE (the
   "verdict triple stays clean" claim; "score is null iff judge_model is null";
   "a record carrying refine_proposal must have outcome refine" — that is a
   protocol note, verify the pin exists); no overclaim.
9. **The coder's three risks:** judge (a) the 2 base-passing tests, (b) the
   protocol predicates being test-side (no loop.py change permitted), (c)
   proposal-criteria cross-validation deferred — are these acceptable carries or
   gaps?

---

## 6. Verdict rules

FAIL if any S criterion unmet, a wrong field shape vs the handoff, existing
fixtures changed, verdict/measured touched, a vacuous negative, the drift pin
missing, scope drift, a false description sentence, EOL broken, orphans, or
overclaim. PASS only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-V2-SCHEMA_iter1_qa.md`; end it and your chat reply with
the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: a6fd3cb
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.3.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S7          MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..9>     PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES.
