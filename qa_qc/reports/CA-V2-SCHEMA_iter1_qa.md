# CA-V2-SCHEMA iteration 1 — QAQC report

## 1. Header

- Task: `CA-V2-SCHEMA` — additive `suitability_review` + `refine_proposal` schema fields on `attempt_record`.
- Role: **QAQC** (MiniMax M3.1 Flash) · coder: Qwen3.8 Flash · Iteration 1 · Mode A (repo access).
- Binding contract: `handoffs/CA-V2-SCHEMA_qaqc_handoff.md` (the gate) + `handoffs/CA-V2-SCHEMA_coder_handoff.md` (S1–S7) + `docs/DESIGN_CLI_WRAPPER_V2.md` §4.
- Repo: `C:\Git\Corpus Architect` · base `a6fd3cb` · HEAD at dispatch `ed7fdaa`.
- Reference (READ-ONLY): `C:\Git\Dataset Harvester` — verified untouched (clean).
- Date: 2026-12-13.
- Independent skepticism: every claim below was reproduced by me. The coder report was read but NOT trusted; the architect's observations were treated as a hypothesis, not a fact.
- Evidence scripts + raw outputs: `qa_qc/reports/CA-V2-SCHEMA_iter1_qa_evidence/`.
- I modified **no** task file. All mutation/falsification work was done in a disposable `git worktree` at `%TEMP%\opencode\ca-v2-schema-falsify` (base `a6fd3cb`), which was removed at the end (`git worktree list` → main only; `Test-Path` → `False`).

---

## 2. Commands run + trimmed output (mandatory battery — all executed by me)

```
> python -m pytest tests -q
167 passed in 52.46s

> python -m pyflakes corpus_architect tests
(no output)
pyflakes exit=0

> python -m corpus_architect --version
corpus-architect 0.3.0

> python -m corpus_architect --help > $null
help-exit=0

> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile

> git status --porcelain
 M corpus_architect/__init__.py
 M pyproject.toml
 M schemas/attempt_record.schema.json
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md
?? qa_qc/reports/CA-V2-SCHEMA_iter1_qa_evidence/          (QAQC evidence dir — mine)
?? tests/fixtures/valid_attempt_record_refine_proposal.json
?? tests/fixtures/valid_attempt_record_suitability.json

> git diff a6fd3cb --numstat -- schemas tests/fixtures
86      0       schemas/attempt_record.schema.json
(the 2 new fixtures are UNTRACKED -> correctly absent from `git diff`; the 3 EXISTING fixtures show NO diff)

> git -C "C:\Git\Dataset Harvester" status --porcelain
(empty)
harvester-exit=0   (CLEAN)

> git worktree list
C:/Git/Corpus Architect ed7fdaa [main]        (after cleanup; the falsification worktree is gone)
```

Architect-observed vs my own observation — **agreement on every item**:

| Architect observed | Mine | Match |
|---|---|---|
| 167 passed (46.9 s) | 167 passed (52.46 s) | yes |
| pyflakes 0 | exit 0, no output | yes |
| `--version` 0.3.0 | `corpus-architect 0.3.0` | yes |
| both new top-level fields present | both present at `properties.*` | yes |
| `verdict.required` unchanged | byte-equal to base | yes |
| `measured` has no `required` | byte-equal to base | yes |
| `refine_proposal` required + `anyOf` exact | `["rationale","based_on_criteria"]` + exact `anyOf` | yes |
| the two verifier enums equal | list-equal, 5 distinct | yes |
| schema numstat 86/0 | `86 0` | yes |
| existing fixtures untouched | `git diff` empty; hashes `3c21a48a…`/`461ebdd1…`/`d49c3d5a…` | yes |
| CR=0 | CR=0 in all 6 files | yes |
| harvester clean | clean | yes |

---

## 3. Criterion disposition table

| Criterion | Verdict | My evidence |
|---|---|---|
| **S1** `suitability_review` exactly as the handoff table | **MET** | `probe_shape_s1_s2.py`: closed (`additionalProperties:false`); `required` == the six keys in the handoff order; `assessed` boolean; `judge_model` `["string","null"]` + `minLength 1`; `score` `["number","null"]` + `minimum 0` + `maximum 1`; `aspects` array `minItems 0` of closed objects `required ["name","assessment","evidence"]` each `string`+`minLength 1`; `sampled` array of strings with the pattern **string-identical** to `verdict.approved_datasets.items.pattern` and to the handoff literal `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`; `reviewed_at` string `minLength 1`. 24/24 shape checks OK. |
| **S2** `refine_proposal` exactly as the handoff table | **MET** | closed; `required ["rationale","based_on_criteria"]`; `anyOf` == `[{"required":["proposed_search"]},{"required":["proposed_shape"]}]` **exactly** (neither proposal side is in `required`); `rationale` string `minLength 1`; `based_on_criteria` array `minItems 1` of strings with the pattern **string-identical** to `harvest_request.criteria.items.properties.id.pattern` (`^C-[0-9]{2,}$`); `proposed_search` string `minLength 1`; `proposed_shape` closed, `minProperties 1`, `modality` string `minLength 1`, `seq_len` integer `minimum 1`, `verifier` enum **list-equal** to `harvest_request.shape.verifier.enum` (`python_ast_exec, python_io_exec, java_static, sympy_symbolic, factual_qa`), 5 distinct. 22/22 shape checks OK. |
| **S3** ADDITIVE only | **MET** | Schema diff is a **pure insertion**: `git diff a6fd3cb -- schemas/attempt_record.schema.json` = one hunk, `+86/-0`, all added lines are `+`. Programmatic check vs the base blob: `verdict` object **byte-equal**, `measured` object **byte-equal**, every one of the 11 base properties **structurally identical**, top-level `required` list unchanged, top-level `additionalProperties` unchanged, exactly two new properties (`refine_proposal`, `suitability_review`). The three existing fixtures: `git diff a6fd3cb -- tests/fixtures/<each>` **empty**; `git hash-object` = `3c21a48a2f6f761a66d5262f79e6501fa96124b5` / `461ebdd18c0e25a6024a026275d22d3a4f2039c3` / `d49c3d5af0aed120dc77347f548fcf9bb79077d9` — the exact values the coder reported. All three still **validate**; the fenced doc example (HARVEST_HANDOFF.md §6) still validates and carries neither new field (v1-with-neither-field confirmed by `probe_fixtures_valid.py`). |
| **S4** Tests: 2 positives, 22 anchored negatives, 4 semantic pins | **MET** | 33 new test items (base file collected **68** items; new file collects **101**; 68+33=101; whole suite 134→167 = +33). 2 positives (`test_suitability_review_fixture_validates`, `test_refine_proposal_fixture_validates`) — both assert the S4-required shape (assessed true, non-null judge_model + score, ≥1 aspect, ≥1 sampled id, `reviewed_at`; refine outcome, rationale, ≥1 criterion). **22 anchored negatives** = 13 `SUITABILITY_NEGATIVES` + 9 `REFINE_NEGATIVES`; every one is exactly anchored — see §4.4. All four semantic pins exist and are load-bearing — see §6. The `anyOf` witness (`refine_no_proposal_at_all`) drops **both** `proposed_search` and `proposed_shape` (verified in the source: `_drop_both_proposals` deletes both keys) and the observed error is exactly `anyOf @ ('refine_proposal',)`. |
| **S5** Version truth 0.3.0 in both literals | **MET** | `pyproject.toml` `[project] version = "0.3.0"` (diff = 1 line), `corpus_architect/__init__.py` `__version__ = "0.3.0"` (diff = 1 line); `python -m corpus_architect --version` → `corpus-architect 0.3.0`; the CA-V2-CARRIES drift pin `tests/test_cli_wrapper.py::test_version_drift_pin` → **1 passed** (re-run in isolation and inside the 167). No hard-coded version literal anywhere in the new tests. |
| **S6** Battery green + falsification at `a6fd3cb` | **MET** | 167 green; pyflakes 0; both schemas compile; CR=0; harvester clean; no orphans. Falsification reproduced in my own worktree: base suite at `a6fd3cb` = **134 passed** (reproduced the coder's baseline), then with only the new test file + 2 new fixtures overlaid → **31 failed, 70 passed**, and all 31 failures are right-reason (root `additionalProperties` / `KeyError` on the absent field) — see §6. The 2 base-passing tests are **proven load-bearing**, not vacuous — see §6.2 (M1/M2). |
| **S7** Fences byte-identical, no behaviour change | **MET** | `git diff a6fd3cb --name-only` = `corpus_architect/__init__.py`, `pyproject.toml`, `schemas/attempt_record.schema.json`, `tests/test_schemas.py` (+ the two handoff `.md` files, committed after the coder's return). **Zero scope drift.** Per-path check: `docs/`, `README.md`, `LICENSE`, `.gitattributes`, `.gitignore`, `ci.yml`, `qa_qc/cycle_log.md`, `tests/fixtures/valid_attempt_record.json`, `valid_attempt_record_below_gate.json`, `valid_attempt_record_mechanical_fail.json`, `valid_request.json` → all **IDENTICAL** vs base. `corpus_architect/` → only `__init__.py`, and only its `__version__` literal (no behavioural code touched; the diff is `1 1`). The `tests/test_schemas.py` diff is `+230/-0` — **no pre-existing test was deleted, skipped, weakened, or made vacuous**; the only change to a pre-existing construct is `_all_valid_records()` **gaining** 2 entries (strictly strengthening the existing sweeps). |

---

## 4. Firsthand checks (handoff §5, items 1–9)

### 4.1 Item 1 — S1 exact shape vs the handoff table
**PASS.** `probe_shape_s1_s2.py` compares every cell of the S1 table against the working-tree schema: 24/24 checks OK (full output in `probe_shape_s1_s2.out.txt`). Nothing in the handoff table is missing, over-typed, or re-typed. The `sampled` pattern is the *same string* as `verdict.approved_datasets`' pattern (not merely equivalent), and a cross-repo read of the harvester's `qualified_dataset_key` (`gemma_dataset_harvester.py:6509` — HF passthrough `org/name`, otherwise `<provider>:<ns>/<name>`) confirms the pattern accepts exactly the two spellings the harvester mints.

### 4.2 Item 2 — S2 exact shape
**PASS.** 22/22 checks OK. The `anyOf` is byte-for-byte the handoff's `[{required:[proposed_search]},{required:[proposed_shape]}]`; `proposed_shape` is closed with `minProperties: 1`; the verifier enum is **list-equal** (same order, same five values) to `harvest_request.shape.verifier.enum`, with 5 distinct values (no duplicates hiding a drift).

### 4.3 Item 3 — S3 additivity
**PASS.** (i) the schema diff is a single pure-insertion hunk (`+86/-0`); (ii) `verdict` and `measured` are **byte-equal** to the base blob — the verdict triple and the counters-only `measured` are untouched, including their `description` strings; (iii) the three existing fixtures are byte-identical (`git diff` empty) with the hashes the coder reported, and all three still validate; (iv) a v1 record with neither new field validates — confirmed four ways: the explicit `test_v1_records_validate_with_neither_new_field`, the doc example (unmodified, fenced) in `probe_fixtures_valid.py`, and the base-schema behaviour of every mutated doc (see 4.4).

### 4.4 Item 4 — S4 tests: anchoring and non-vacuity of the negatives

`probe_negatives.py` re-derives all 22 negatives from the *source tables* (not from the coder's prose) and applies four independent checks per negative:

1. the unmutated base fixture **validates** (so the mutation is the cause);
2. the mutated doc's error set is **exactly** `[(expected_keyword, expected_path)]` — a single error, the intended one, so no second error can mask the anchor and the anchor cannot be satisfied by an incidental error;
3. the mutated doc **with the new top-level field stripped validates again** — proving the rejection is attributable to the new field's own constraint and not to an unrelated defect in the fixture;
4. the mutated doc at the **base schema** fails with **exactly** `[('additionalProperties', ())]` — the additive reason and nothing else.

Result: **22/22 OK** — see `probe_negatives.out.txt` (full evidence, e.g. `suit_score_above_one: expected maximum @ ('suitability_review','score') / seen = [('maximum', ('suitability_review','score'))]`, `refine_no_proposal_at_all: expected anyOf @ ('refine_proposal',) / seen = [('anyOf', ('refine_proposal',))]`).

Hand-spot-check of the 6+ the handoff asked me to read by hand: `suit_missing_score`, `suit_extra_key`, `suit_aspect_missing_key`, `suit_sampled_malformed_id`, `refine_criteria_bad_pattern`, `refine_no_proposal_at_all` — all anchored to the exact keyword **and** the exact instance path, all with exactly one error.

**The four semantic pins exist and are non-vacuous** (proved by mutation, §6.3):
- (a) `test_score_is_none_iff_judge_model_is_none` — sweeps the valid record set **and** exercises two schema-legal incoherent witnesses (`judge=None,score=0.62` and `judge=str,score=None`), asserting the validator *accepts* them and the protocol predicate *rejects* them;
- (b) `test_inconclusive_review_validates` — the `assessed:false` review with null judge_model/score and empty aspects/sampled **validates**;
- (c) `test_refine_proposal_implies_refine_outcome` — sweeps the record set and exercises a schema-legal counter-witness (a `refine_proposal` attached to a `pass-to-architect` record validates but is protocol-incoherent);
- (d) `test_proposed_shape_verifier_enum_equals_harvest_request_verifier_enum` — reads **both** schemas and asserts set equality + 5 distinct values.

**The `anyOf` witness drops BOTH sides**: source inspection of `_drop_both_proposals` confirms it deletes `proposed_search` *and* `proposed_shape`; the observed error is exactly `anyOf @ ('refine_proposal',)` — i.e. the witness is not satisfied by dropping one side.

### 4.5 Item 5 — S5 version
**PASS.** Both literals read `0.3.0`; `--version` prints `corpus-architect 0.3.0`; the CA-V2-CARRIES drift pin `test_version_drift_pin` re-run alone → `1 passed`. `pyproject.toml`'s dependency list is untouched by the diff (the only hunk is the version line) — the coder's "no new dependencies" claim is verified, not just asserted.

### 4.6 Item 6 — S6 falsification at `a6fd3cb`
**PASS.** Reproduced independently in my own disposable worktree (details and the right-reason table in §6.1). Summary: base suite at `a6fd3cb` = **134 passed**; with the new test file + 2 new fixtures overlaid = **31 failed, 70 passed**; the 31 failures are right-reason; the 2 passes are the deliberate additive guards, and I proved them load-bearing rather than accepting the coder's assertion (M1/M2 in §6.2).

### 4.7 Item 7 — S7 fences
**PASS.** See the S7 row of §3 and §5.2–§5.3 below. No behaviour change: the only non-test, non-schema change is the two version literals; `corpus_architect/` has no other diff.

### 4.8 Item 8 — truthfulness of the new schema descriptions
**PASS.** Every falsifiable sentence in the two new `description` strings was checked against the code/test reality:

| Description sentence | Verified |
|---|---|
| "deliberately OUTSIDE verdict so the verdict triple stays clean" | `verdict` object byte-equal to base ✓ |
| "v1 records omit it and stay valid" | 3 existing fixtures + doc example validate with neither field ✓ |
| "score is null iff judge_model is null" (protocol rule) | pin (a) exists and is load-bearing (F1/F2) ✓ |
| "an inconclusive review (assessed false) carries null judge_model/score and empty aspects/sampled" | pin (b) validates exactly that shape; M11 shows `aspects.minItems 0→1` breaks it ✓ |
| "a record carrying refine_proposal must have outcome 'refine'" (protocol rule) | pin (c) exists and is load-bearing (F3/F4) ✓ |
| "the same enum as harvest_request.shape.verifier (pinned equal by the CA-V2-SCHEMA drift test)" | the drift pin exists and fires on a 6th value (M4) ✓ |
| "same spelling as verdict.approved_datasets" (sampled) | string-identical patterns; M5 shows the pin fires ✓ |
| "same spelling as harvest_request.criteria.id" (based_on_criteria) | string-identical patterns; M6 shows the pin fires ✓ |
| "at least one of proposed_search / proposed_shape must be offered (anyOf)" | M3 (anyOf removed) makes the witness fail ✓ |
| "values mirror harvest_request.shape" | same three keys (`modality`, `seq_len`, `verifier`), same enum; `proposed_shape` adds `minLength 1` on `modality` per the **handoff table** (the binding contract) ✓ |
| "Evidence, not the acceptance decision: verdict.confidence stays the criteria fraction" | `verdict.confidence`'s own (frozen) description says "Fraction of the handoff's declared criteria satisfied" ✓ |

No sentence is false and no claim is overclaimed. The test-file docstring's new paragraph is also accurate: "22 further anchored negatives" (22 exist), "four semantic pins" (4 exist), "The three pre-existing fixtures and the doc example stay byte-identical and validate unchanged" (verified). The pre-existing paragraph's "Negative: 26 mutations that the evolved schemas must reject" remains true (the 26 pre-existing mutation cases still exist and still reject) and is not contradicted by the later "22 **further**" wording.

### 4.9 Item 9 — the coder's three flagged risks

**(a) The 2 base-passing additive guards — ACCEPTED (not vacuous).**
They are legitimate *additive* guards: `test_v1_records_validate_with_neither_new_field` and `test_new_judgement_fields_are_optional` assert base-legal behaviour that must survive the extension. The correct falsification expectation for them is "must still pass at base" — a schema-only task cannot make them fail at base without also breaking additivity. I did not accept the coder's assertion; I proved load-bearingness by mutation: making `suitability_review` (M1) or `refine_proposal` (M2) **required** at the top level makes *both* guards fail (`2 failed, 99 deselected`). **Verdict: legitimate.**

**(b) The protocol predicates living in tests rather than `loop.py` — ACCEPTED (contract-mandated).**
The coder handoff S4 itself says "*Semantic pins* (protocol, JSON Schema cannot express)", so a Python-side predicate in `tests/test_schemas.py` is exactly what the contract asked for, and "no code change was permitted" forecloses moving them into `loop.py` in this task. The predicates are nonetheless real pins, not prose: I proved they reject (F1–F4). **Verdict: acceptable carry, correctly scoped; the mirror-in-`loop.py` work is a legitimate follow-up task, not a defect of this one.**

**(c) `based_on_criteria` cross-validation deferred — ACCEPTED (out of contract).**
No S1–S7 clause requires cross-validating `based_on_criteria` against `verdict.criteria_results`; S2 only fixes the *spelling* (`^C-[0-9]{2,}$`), which is pinned (M6). The fixture is in fact internally coherent: `based_on_criteria = ["C-01","C-04"]` are exactly the two `satisfied: false` criteria of that record (`C-01` missed the 200-row floor, `C-04` blocked on EXEC-1) — I read the fixture to confirm, so the deferral does not leave a *false* record on disk. **Verdict: acceptable deferral; flag to the auditor as a candidate for the next task.**

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope
`git diff a6fd3cb --name-only` → 6 paths: the 4 permitted modifications + the 2 handoff `.md` files (committed after the coder's return, by the architect). Untracked: the 2 declared new fixtures + the coder report + my QAQC evidence dir + this report. **No scope drift.** No new dependency, no new file outside `tests/fixtures/` + `qa_qc/reports/`.

### 5.2 Byte-identity of the fenced set
`docs/`, `README.md`, `LICENSE`, `.gitattributes`, `.gitignore`, `ci.yml`, `qa_qc/cycle_log.md`, the three existing fixtures and `valid_request.json` — all **IDENTICAL** vs `a6fd3cb` (empty `git diff` per path). `corpus_architect/` — only `__init__.py`, `1 1` numstat, and the hunk is the `__version__` literal alone.

### 5.3 EOL
CR byte-scan of all six created/modified files → **CR = 0** in every one (`attempt_record.schema.json` 0/201 LF, `test_schemas.py` 0/1070, `pyproject.toml` 0/27, `__init__.py` 0/14, `valid_attempt_record_suitability.json` 0/151, `valid_attempt_record_refine_proposal.json` 0/137). A repo-wide scan shows CR bytes only in **pre-existing** files untouched by this task (`LICENSE`, older `qa_qc/reports/*_evidence/` artefacts, the gitignored `attempts/` scratch tree, `.pytest_cache/`).

### 5.4 Orphans / temp dirs
`git worktree list` → only `C:/Git/Corpus Architect` (my falsification worktree removed, `worktree remove --force` exit 0, path `Test-Path` → `False`). No `*.orig/*.rej/*.bak` anywhere. No background python processes. `attempts/` and `.pytest_cache/` are gitignored pre-existing scratch, not orphans.

### 5.5 Test-coverage observations (no acceptance clause broken — see §8)

Five schema constraints required by the S1/S2 field tables are **implemented correctly but pinned by no test**: `proposed_shape.minProperties: 1`, `judge_model.minLength: 1`, `reviewed_at.minLength: 1`, `rationale.minLength: 1`, `proposed_shape.seq_len.minimum: 1`. Mutation probes M13–M17 removed each in turn and the whole suite stayed **green** (11–13 passed, 0 failed). None of these five appears in the handoff's enumerated S4 negative list, and all five are present and correct in the schema, so S1/S2/S4 are met — but a future edit could silently drop any of them.

---

## 6. Falsification / mutation summary (my own runs, on copies)

All work in `git worktree add %TEMP%\opencode\ca-v2-schema-falsify a6fd3cb` (disposable, removed afterwards). The real repo was never mutated.

### 6.1 Falsification at `a6fd3cb`

```
# base, untouched
> python -m pytest tests -q
134 passed in 45.40s                      # reproduces the coder's baseline

# overlay ONLY the new test file + the 2 new fixtures (base schema + old fixtures untouched)
> git status --porcelain
 M tests/test_schemas.py
?? tests/fixtures/valid_attempt_record_refine_proposal.json
?? tests/fixtures/valid_attempt_record_suitability.json

> python -m pytest tests/test_schemas.py -q -rf
31 failed, 70 passed in 2.11s
```

Base file collects **68** items; the new file collects **101** → **33 new items** (2 positives + 22 negatives + 4 semantic pins + 5 additive/spelling guards). 31 fail + 2 pass = 33 ✓.

**Right-reason table** (every one of the 31 — from `--tb=line`):

| Failure mode | Count | Example |
|---|---|---|
| `ValidationError: Additional properties are not allowed ('suitability_review' was unexpected)` | 4 (positives + 2 pins) | `test_suitability_review_fixture_validates` |
| `ValidationError: ... ('refine_proposal' was unexpected)` | 1 | `test_refine_proposal_fixture_validates` |
| `ValidationError: ... ('refine_proposal', 'suitability_review' were unexpected)` | 1 | `test_refine_proposal_implies_refine_outcome` |
| `AssertionError: <name>: expected '<kw>' anchored at <path>, got [('additionalProperties', ())]` | 22 (all anchored negatives) | `refine_missing_rationale: expected 'required' anchored at ('refine_proposal',), got [('additionalProperties', ())]` |
| `KeyError: 'suitability_review'` / `KeyError: 'refine_proposal'` | 3 (schema-reading pins) | `test_proposed_shape_verifier_enum_equals_harvest_request_verifier_enum` |

Every failure is the base schema's **root `additionalProperties: false`** rejecting the unknown new field, or the pin reading a field the base schema does not have. **No failure is a syntax error, an import error, or an unrelated defect.** Right-reason confirmed.

### 6.2 Schema-mutation sandbox (17 mutations) — non-vacuity

Run against the post-fix schema + post-fix test file + the 2 new fixtures inside the worktree (baseline: **101 passed, 0 failed**).

| ID | Mutation | Result |
|---|---|---|
| **M1** | top-level `required` += `suitability_review` | **load-bearing** — `test_v1_records_validate_with_neither_new_field` + `test_new_judgement_fields_are_optional` FAIL |
| **M2** | top-level `required` += `refine_proposal` | **load-bearing** — the same two guards FAIL |
| M3 | `refine_proposal.anyOf` removed | load-bearing — `refine_no_proposal_at_all` FAILS |
| M4 | `proposed_shape.verifier` enum gains a 6th value | load-bearing — the cross-schema drift pin FAILS |
| M5 | `sampled` pattern drifts | load-bearing — the sampled spelling pin FAILS |
| M6 | `based_on_criteria` pattern drifts | load-bearing — the criteria-id spelling pin FAILS |
| M7 | `suitability_review.additionalProperties → true` | load-bearing — `suit_extra_key` FAILS |
| M8 | aspect `additionalProperties → true` | load-bearing — `suit_aspect_extra_key` FAILS |
| M9 | `proposed_shape.additionalProperties → true` | load-bearing — `refine_shape_extra_key` FAILS |
| M10 | `score` `minimum`+`maximum` removed | load-bearing — `suit_score_above_one` + `suit_score_below_zero` FAIL |
| M11 | `aspects.minItems 0 → 1` | load-bearing — `test_inconclusive_review_validates` FAILS |
| M12 | `suitability_review.required` drops `score` | load-bearing — `suit_missing_score` FAILS |
| M13 | `proposed_shape.minProperties 1` removed | **GAP** — suite stayed green (11 passed) |
| M14 | `judge_model.minLength` removed | **GAP** — suite stayed green (13 passed) |
| M15 | `reviewed_at.minLength` removed | **GAP** — suite stayed green (13 passed) |
| M16 | `rationale.minLength` removed | **GAP** — suite stayed green (11 passed) |
| M17 | `proposed_shape.seq_len.minimum` removed | **GAP** — suite stayed green (11 passed) |

**M1/M2 are the decisive result for falsification item 6**: the two tests that pass at base are *not* vacuous — they fail the moment the extension stops being additive. The five GAPs are unpinned constraints, not vacuous negatives (see §8).

### 6.3 Fixture-mutation sandbox (4 mutations) — the protocol pins have real sweep coverage

| ID | Fixture mutation | Result |
|---|---|---|
| F1 | suitability fixture `score → null` (judge_model stays a string) | load-bearing — `test_score_is_none_iff_judge_model_is_none` FAILS |
| F2 | suitability fixture `judge_model → null` (score stays 0.82) | load-bearing — the same pin FAILS |
| F3 | refine fixture `outcome 'refine' → 'request-more'` | load-bearing — `test_refine_proposal_implies_refine_outcome` FAILS |
| F4 | suitability fixture gains a `refine_proposal` while `outcome` stays `pass-to-architect` (schema-legal counter-witness on the sweep) | load-bearing — the same pin FAILS |

Fixtures restored to pristine after the run (byte-compare asserted in-script).

---

## 7. Failures

**None.** No S1–S7 criterion is unmet, no battery item failed, no pre-existing test was weakened/deleted/skipped/vacuous, no scope drift, no false description sentence, no EOL or byte-identity violation, no orphan, and no overclaim in the coder's report.

One wording imprecision in the coder report is noted for the record (not a failure): coder report §6 says "*All 70 pre-existing tests in the file still pass at base*" — the 70 passing comprise **68 pre-existing** + the **2 new** additive guards (base file collects 68 items; I measured this). The substantive claim ("prior suite unweakened") is **true**: all 68 pre-existing items pass at base.

---

## 8. Flags for the auditor (non-blocking, explicitly not failures)

1. **FIVE UNPINNED SCHEMA CONSTRAINTS (highest-value flag).** `proposed_shape.minProperties: 1`, `judge_model.minLength: 1`, `reviewed_at.minLength: 1`, `rationale.minLength: 1`, `proposed_shape.seq_len.minimum: 1` are all present and correct per the S1/S2 tables, but M13–M17 show the suite stays green if any is removed. The handoff's S4 enumerated negative list does not require them, so this is not a criterion failure — but a 5-line addition (e.g. `refine_shape_empty` → `minProperties @ ('refine_proposal','proposed_shape')`, `suit_empty_judge_model` → `minLength`, `suit_empty_reviewed_at` → `minLength`, `refine_empty_rationale` → `minLength`, `refine_shape_zero_seq_len` → `minimum`) would close the gap.
2. **`based_on_criteria` cross-validation** (coder risk (c)) remains deferred — out of contract for S1–S7, but the schema-level spelling pin is in place; the semantic cross-check against `verdict.criteria_results` is a candidate for the next task.
3. **Protocol predicates are test-side** (coder risk (b)) — contract-mandated ("JSON Schema cannot express") and now proven load-bearing, but they should be mirrored in `loop.py` when v2 begins writing these fields, or a record could be written that the schema accepts and the protocol rejects.
4. **Docstring arithmetic** — `tests/test_schemas.py` keeps the pre-existing "Negative: 26 mutations" sentence and adds "22 further anchored negatives" (26 + 22 = 48 mutation cases in the file). Accurate as written, but a future reader could mis-read the 26 as the file total; a one-word "further" cross-reference would remove the ambiguity.
5. **Falsification-report arithmetic** (coder report §6) — "All 70 pre-existing tests" should read "68 pre-existing (+2 new additive guards)"; no impact on any criterion.

---

## 9. UNVERIFIED (asserted by the coder, not executed here)

- "fixture `git hash-object` identical at session start and end" — I could not observe the coder's session start; I verified the hashes equal the **base-commit** blobs and equal the values the coder reported.
- "the harvester repo was never opened for write during the coder's session" — I verified the harvester is **clean now** (`git status --porcelain` empty, exit 0, twice: before and after all my work); I cannot observe the coder's file-access history.
- "no background processes remain" (the coder's own environment) — I verified no background python processes in *my* environment at the end of my run; the coder's session is not observable.
- The design doc §4 wording (`sampled: [dataset_id...]`) is looser than the handoff table's qualified-key pattern; I followed the **handoff table** (the binding contract per the coder handoff's own authority clause), and cross-checked the pattern against the harvester's real `qualified_dataset_key` minting (read-only).

---

## 10. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: a6fd3cb
HEAD_AT_RETURN: ed7fdaa
TREE_AT_RETURN: 4 modified, 5 untracked (2 new fixtures + coder report + QAQC evidence dir + this report)
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA_iter1_qa.md
BATTERY:
  pytest:           PASS 167 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.3.0
  schemas-compile:  PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  S1  MET — closed suitability_review; required == the six handoff keys in order; judge_model [string,null]+minLength 1; score [number,null] 0..1; aspects array minItems 0 of closed {name,assessment,evidence} each minLength 1; sampled pattern string-identical to approved_datasets; reviewed_at minLength 1 (24/24 shape checks)
  S2  MET — closed refine_proposal; required [rationale,based_on_criteria]; anyOf exactly [{required:[proposed_search]},{required:[proposed_shape]}] with neither side in required; based_on_criteria pattern string-identical to criteria.id; proposed_shape closed minProperties 1; verifier enum list-equal to harvest_request.shape.verifier (5 distinct) (22/22 shape checks)
  S3  MET — schema diff pure insertion +86/-0; verdict and measured byte-equal to base; 3 existing fixtures git-diff-empty (3c21a48a/461ebdd1/d49c3d5a) and still valid; v1-with-neither-field validates (3 fixtures + fenced doc example)
  S4  MET — 33 new items (68->101 in file, 134->167 suite): 2 positives, 22 anchored negatives (each exactly one error at the exact keyword+path; strip-the-field doc re-validates; base-schema failure == additive reason only), 4 semantic pins all load-bearing; anyOf witness drops BOTH sides
  S5  MET — pyproject.toml:7 and __init__.py:14 both 0.3.0; --version prints corpus-architect 0.3.0; CA-V2-CARRIES test_version_drift_pin green (1 passed)
  S6  MET — 167 passed / pyflakes 0 / both schemas compile / CR=0 / harvester clean / no orphans; falsification at a6fd3cb reproduced: base 134 passed, overlay 31 failed + 70 passed, all 31 right-reason (root additionalProperties / KeyError on the absent field)
  S7  MET — git diff a6fd3cb --name-only = 4 permitted files + the 2 handoff .md; docs/README/LICENSE/.gitattributes/.gitignore/ci.yml/cycle_log/3 existing fixtures/valid_request.json all IDENTICAL; corpus_architect/ changed only in the __version__ literal; no behaviour change
FIRSTHAND:
  - 1  S1 exact shape vs the table        PASS — 24/24 checks OK (probe_shape_s1_s2.py)
  - 2  S2 exact shape                     PASS — 22/22 checks OK; anyOf byte-exact; verifier enums list-equal
  - 3  S3 additivity                      PASS — pure insertion +86/-0; verdict+measured byte-equal; 3 fixtures byte-identical+valid; v1-with-neither validates
  - 4  S4 tests: anchoring + non-vacuity  PASS — 22/22 negatives exactly anchored, single-error, strip-revalidates, base-fails-additively; 4 pins exist and are load-bearing (M3-M12, F1-F4); anyOf witness drops both sides
  - 5  S5 version 0.3.0 both + --version   PASS — both literals 0.3.0; --version 0.3.0; drift pin green
  - 6  S6 falsification at a6fd3cb         PASS — reproduced 31 fail right-reason; the 2 base-passers PROVEN load-bearing (M1/M2), not vacuous
  - 7  S7 fences byte-identical           PASS — all fenced paths empty-diff; no non-version code edit
  - 8  truthfulness of new descriptions    PASS — every falsifiable sentence checked; each protocol claim backed by an existing, load-bearing pin
  - 9  the coder's three risks            PASS — (a) legitimate additive guards (M1/M2), (b) contract-mandated test-side protocol pins, (c) out-of-contract deferral; fixture internally coherent
FLAGS_FOR_AUDITOR:
  - 5 schema constraints implemented but pinned by no test (proposed_shape.minProperties:1, judge_model.minLength, reviewed_at.minLength, rationale.minLength, proposed_shape.seq_len.minimum): M13-M17 leave the suite green
  - based_on_criteria cross-validation still deferred (out of S1-S7 contract; candidate for the next task)
  - protocol predicates should be mirrored in loop.py when v2 starts writing these fields
  - tests/test_schemas.py docstring keeps the pre-existing "26 mutations" wording alongside "22 further"; accurate but could be misread
  - coder report S6 says "All 70 pre-existing tests"; the 70 = 68 pre-existing + 2 new additive guards (all 68 do pass at base)
UNVERIFIED:
  - fixture hash identity "at the coder's session start" — ASSERTED (I verified the hashes equal the base blobs and the coder's reported values)
  - "harvester never opened for write" during the coder's session — ASSERTED (I verified the harvester is clean before and after my own work)
  - "no background processes remain" in the coder's environment — ASSERTED (verified only in mine: none)
VERDICT: PASS
=== END RETURN ===
```
