# QAQC Handoff — `CA-V2-SCHEMA-HARDEN` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `b65f399`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Working tree at issue:** DIRTY — 3 modified (test_schemas.py, one fixture
> string, loop.py docstrings) + coder report
> **Task:** the 30-constraint pin closure + assessed/finite predicates + fixture
> arithmetic + two docstring refreshes. Schema fenced.

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash). Verify H1–H6.
Skepticism, not repair. Write only under `qa_qc/reports/`; no commits; never
modify task files; harvester READ-ONLY; tests offline.

---

## 2. Binding inputs

- `handoffs/CA-V2-SCHEMA-HARDEN_coder_handoff.md` (H1–H6).
- The auditor's sweep: `qa_qc/reports/CA-V2-SCHEMA_iter1_audit.md` §6 (74
  mutations; the 30 live constraints table).
- Coder report: `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md` (verbatim §3).

**Architect adjudication (apply):** the H5 deviation is ACCEPTED — `loop.py:88-91`
is the EMITTED protocol text (persisted into `qaqc_protocol.md`), not a comment, so
it stayed byte-identical; the governing docstring records the current truth. The
emitted line's update ("deterministic evaluation only" → mention the advisory
review) is a CA-V2-JUDGE acceptance item, not this task's. Do not fail on it.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md`:

# CA-V2-SCHEMA-HARDEN iteration 1 — CODER report

## 1. Header

- Task: `CA-V2-SCHEMA-HARDEN` — 30-constraint pin closure + assessed/finite predicates
- Role: CODER · Iteration 1 · Mode A (repo access)
- Binding contract: `handoffs/CA-V2-SCHEMA-HARDEN_coder_handoff.md`
- Repo: `C:\Git\Corpus Architect` · recorded base `b65f399` · dispatch base / `HEAD` at
  work time: `a4b4915` (its only diff vs `b65f399`: the handoff file)
- Tree at start: CLEAN (167 passed baseline)
- Tree at return: DIRTY — 3 modified, 1 untracked (this report)
- Date: 2026-12-13
- Scope executed: handoff §2 H1–H6 only — 30 anchored negatives + 2 semantic predicate
  tests in `tests/test_schemas.py`, one fixture string fix, two comment blocks in
  `corpus_architect/loop.py`. Schemas FENCED (byte-identical, verified), no behavior
  change, no new dependencies, no commits, tests offline, harvester READ-ONLY.

## 2. Commands run + trimmed output

### 2.1 Full suite (after all edits)

```
> python -m pytest tests -q
199 passed in 18.67s        # 167 prior unweakened + 32 new (30 parametrized negatives + 2 predicate tests)
```

Per-table counts: `test_suitability_review_negative_cases` 31 items (13 prior + 18 new);
`test_refine_proposal_negative_cases` 21 items (9 prior + 12 new); predicate tests 2 new.

```
> python -m pyflakes corpus_architect tests
(no output)
exit 0
> python -m corpus_architect --version
corpus-architect 0.3.0
> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
> git status --porcelain          # before this report was written
 M corpus_architect/loop.py
 M tests/fixtures/valid_attempt_record_refine_proposal.json
 M tests/test_schemas.py
> git diff b65f399 --numstat -- schemas
(empty — no schema change)
> git -C "C:\Git\Dataset Harvester" status --porcelain
(empty; the only stderr line was "warning: untracked cache is disabled on this system
or location" — a git config notice, not a porcelain entry)
```

### 2.2 Non-vacuity + exact-anchor probe (read-only, temp dir)

All 30 planned mutations over the two positive fixtures: base valid, each mutated record
produces **exactly one** error at the expected keyword and FULL instance path. Output
`PROBE FAILS: 0` (30/30 OK; one line `S <name>: OK -> [(kw, path)]` / `R <name>: OK`
per entry; also recorded: `NaN score schema errors: 0 []`, `inf score schema errors:
1 ['maximum']`, `assessed-true-null-pair schema errors: 0 []`). Probe deleted after the
run (no temp dirs left).

### 2.3 Scope / EOL / byte-identity

```
> git diff b65f399 --numstat -- corpus_architect/loop.py
13      3       corpus_architect/loop.py      # all 16 lines inside two docstrings
> git diff b65f399 --numstat -- tests/fixtures/valid_attempt_record_refine_proposal.json
1       1       ...                           # the single 0.211 -> 0.209 string
python -c "...":
corpus_architect/loop.py CR= 0
tests/test_schemas.py CR= 0
tests/fixtures/valid_attempt_record_refine_proposal.json CR= 0
loop.py executable code identical to base (docstrings stripped): True
emitted protocol strings byte-identical: True | count 1
non-docstring string constants identical: True
docstrings changed: 2 new / 2 old
schemas/attempt_record.schema.json        sha256[:12] 49d680502cc3 == base 49d680502cc3
schemas/harvest_request.schema.json       sha256[:12] 99137e31d1b5 == base 99137e31d1b5
> git worktree list      # after removing the falsification worktree
C:/Git/Corpus Architect a4b4915 [main]      # no stray worktrees
```

### 2.4 Falsification worktree at `b65f399` (created, used, removed)

```
pristine base, -k "assessed_true_iff or nan_score_is_schema_legal or harden":
  101 deselected in 0.25s ; exit 5 (no tests ran)  -> the new H2/H3 predicate tests FAIL
  against the base state for the right reason: the base test module lacks the predicates.
pristine base full suite:  167 passed (control)
base + copied HARDEN tests/test_schemas.py (and fixed fixture):
  negative tables: 52 passed  -> all 30 new anchored negatives PASS at the base schema:
    they are regression pins the base schema already rejects (NOT falsifiable by design,
    like the C3/C7 pins — stated explicitly per H6).
  predicate tests: 2 passed   -> self-contained in the test module (schema-fenced design);
    their internal RECORD_VALIDATOR.validate(counter-witness) calls SUCCEED on the base
    schema, demonstrating the records were schema-legal at base (audit findings 2/3 real)
    while only the predicates reject them.
```

## 3. Criteria evidence

| # | Verdict | Evidence |
|---|---|---|
| H1 | MET | 30 new anchored negatives (`tests/test_schemas.py:969-990` 18 suitability, `:1015-1033` 12 refine); probe §2.2: each EXACTLY one error at keyword + full path, non-vacuous. Sweep survivors reduced to the two harmless ones (see §4); `aspects minItems: 0` documented in-table as the deliberate no-effect survivor; `verifier` type survivor guarded by the existing `refine_unknown_verifier` enum pin. |
| H2 | MET | `_assessed_review_is_conclusive` (`tests/test_schemas.py:1121`) + `test_assessed_true_iff_judge_model_and_score_present` (`:1135`): passes on all valid records, coherent positive (assessed:False/null pair), schema-legal counter-witness (`assessed: true`, null judge AND null score) validates (`RECORD_VALIDATOR.validate`) and predicate rejects; converse incoherence also pinned. `test_score_is_none_iff_judge_model_is_none` unchanged (the score-iff-judge pin stays). |
| H3 | MET | `_score_is_finite` (`:1170`) + `test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate` (`:1184`): `float("nan")` passes `RECORD_VALIDATOR.validate` (minimum/maximum compare False), predicate rejects; contrast witness `+inf` rejected at `maximum` (via `_assert_rejected`); writer rule documented in the predicate docstring: CA-V2-JUDGE must serialize `json.dumps(..., allow_nan=False)`. |
| H4 | MET | `tests/fixtures/valid_attempt_record_refine_proposal.json:111` now `43 / (43 + 163) = 0.209` (true value 0.2087); fixture numbers untouched (`measured.dup_ratio 0.211` and all counts unchanged); diff `1/1` (§2.3); no test asserted the old string (repo grep: only fixture/report/handoff/cycle-log). |
| H5 | MET (with flagged deviation) | loop.py `:13-16` module docstring: "byte-fenced" replaced with the additive truth. The second stale wording `:88-91` (now `:96-99`) is the EMITTED PROTOCOL STRING, not a comment; the handoff's COMMENT-ONLY / no-behavior-change fences (§1, H5, H6, stated three times) win over the line citation, so the emitted block stays byte-identical (verified §2.3) and the governing `write_protocol` docstring was refreshed to current truth (v2 judge layer = ADVISORY suitability on top of deterministic evaluation). Flagged in DEVIATIONS for architect ruling. |
| H6 | MET | 199 = 167 prior unweakened + 32 new (§2.1); pyflakes exit 0; `corpus-architect 0.3.0`; `git diff b65f399 --numstat -- schemas` empty + hash-equal (§2.3); loop.py diff = two docstrings only, executable code identical (§2.3); fixture diff = one string; CR=0 all modified files + this report; harvester porcelain empty; no stray worktrees, probe deleted; version literals untouched (`__init__.py`/`pyproject.toml` not in porcelain). Falsification §2.4 per H6 wording. |

## 4. Constraint coverage — the 30 live unpinned constraints → negative name

Keyword @ JSON-pointer-style instance path → parametrized negative id.
(jsonschema 4.26.0 / Python 3.14.6; anchor verified at FULL path, error-count 1, §2.2.)

type (19):
1. type @ `suitability_review` — `suit_wrong_type`
2. type @ `suitability_review.assessed` — `suit_assessed_wrong_type`
3. type @ `suitability_review.judge_model` — `suit_judge_model_wrong_type`
4. type @ `suitability_review.aspects` — `suit_aspects_wrong_type`
5. type @ `suitability_review.aspects.items` — `suit_aspect_wrong_type`
6. type @ `suitability_review.aspects.items.name` — `suit_aspect_name_wrong_type`
7. type @ `suitability_review.aspects.items.assessment` — `suit_aspect_assessment_wrong_type`
8. type @ `suitability_review.aspects.items.evidence` — `suit_aspect_evidence_wrong_type`
9. type @ `suitability_review.sampled` — `suit_sampled_wrong_type`
10. type @ `suitability_review.sampled.items` — `suit_sampled_item_wrong_type`
11. type @ `suitability_review.reviewed_at` — `suit_reviewed_at_wrong_type`
12. type @ `refine_proposal` — `refine_wrong_type`
13. type @ `refine_proposal.rationale` — `refine_rationale_wrong_type`
14. type @ `refine_proposal.based_on_criteria` — `refine_based_on_criteria_wrong_type`
15. type @ `refine_proposal.based_on_criteria.items` — `refine_criteria_item_wrong_type`
16. type @ `refine_proposal.proposed_search` — `refine_search_wrong_type`
17. type @ `refine_proposal.proposed_shape` — `refine_shape_wrong_type`
18. type @ `refine_proposal.proposed_shape.modality` — `refine_modality_wrong_type`
19. type @ `refine_proposal.proposed_shape.seq_len` — `refine_seq_len_wrong_type`

minLength (7):
20. minLength @ `suitability_review.judge_model` — `suit_judge_model_empty`
21. minLength @ `suitability_review.aspects.items.name` — `suit_aspect_name_empty`
22. minLength @ `suitability_review.aspects.items.assessment` — `suit_aspect_assessment_empty`
23. minLength @ `suitability_review.aspects.items.evidence` — `suit_aspect_evidence_empty`
24. minLength @ `suitability_review.reviewed_at` — `suit_reviewed_at_empty`
25. minLength @ `refine_proposal.rationale` — `refine_rationale_empty`
26. minLength @ `refine_proposal.proposed_shape.modality` — `refine_modality_empty`

required (2):
27. required(name) @ `suitability_review.aspects.items` — `suit_aspect_missing_name`
28. required(assessment) @ `suitability_review.aspects.items` — `suit_aspect_missing_assessment`

minProperties / minimum (2):
29. minProperties:1 @ `refine_proposal.proposed_shape` — `refine_shape_empty_object`
30. minimum:1 @ `refine_proposal.proposed_shape.seq_len` — `refine_seq_len_zero`

Survivors (per design, 2 harmless): `aspects.minItems: 0` (no effect — minItems 0 rejects
nothing); `proposed_shape.verifier` type (guarded by the existing enum pin
`refine_unknown_verifier`). Already-pinned adjacencies unchanged: `score` type
(`suit_score_wrong_type`), `proposed_search` minLength (`refine_search_empty`), aspect
`evidence` required (`suit_aspect_missing_key`).

## 5. Files changed

- `tests/test_schemas.py` — module docstring HARDEN paragraph; `import math`; section
  banner 22→52 negatives / 4→6 semantic pins; +18 `SUITABILITY_NEGATIVES`, +12
  `REFINE_NEGATIVES` entries; `_assessed_review_is_conclusive` +
  `_score_is_finite` predicates and their 2 tests.
- `tests/fixtures/valid_attempt_record_refine_proposal.json` — line 111 evidence string
  `0.211` → `0.209` (one string only).
- `corpus_architect/loop.py` — two docstring blocks only (module docstring "byte-fenced"
  → additive; `write_protocol` docstring refreshed to the v2 advisory-suitability truth,
  emitted protocol text untouched).
- `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md` — this report (new).

## 6. Deviations / flags

1. **H5 line reference vs COMMENT-ONLY fence.** `loop.py:88-91` (audit finding 8) is the
   string block EMITTED into `qaqc_protocol.md`, not a comment. Per the handoff's thrice-
   stated COMMENT-ONLY / no-behavior-change / "differs only in the two comments" fences,
   the emitted block stays byte-identical and the governing `write_protocol` docstring
   was refreshed instead. If the architect wants the persisted protocol prose itself to
   change, that is a behavior change needing its own task (version would then move too).
2. No other deviations: schemas untouched (hash-verified), version stays `0.3.0`,
   no new dependencies, no commits, no xfail/skip added, no prior test modified.

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN — 30-constraint pin closure + assessed/finite predicates
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b65f399
HEAD_AT_RETURN: a4b4915
TREE_AT_RETURN: 3 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md
BATTERY:
  pytest:           PASS 199 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.3.0
  schemas-compile:  PASS
  schemas-unchanged: PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  H1  MET — 30 anchored negatives, probe: exactly one error at keyword+full path, non-vacuous, 30/30
  H2  MET — test_assessed_true_iff_judge_model_and_score_present: counter-witness validates, predicate rejects; pin (a) untouched
  H3  MET — test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate: NaN validates, predicate rejects; allow_nan=False documented
  H4  MET — fixture:111 0.211→0.209, diff 1/1, fixture numbers untouched
  H5  MET — two docstring blocks refreshed; emitted protocol byte-identical (line-citation deviation flagged §6.1)
  H6  MET — 199=167+32; pyflakes 0; schemas hash-identical; falsification worktree: exit 5 base / 52 pass at base (regression pins, stated)
CONSTRAINT_COVERAGE:
  - type @ suitability_review — suit_wrong_type
  - type @ suitability_review.assessed — suit_assessed_wrong_type
  - type @ suitability_review.judge_model — suit_judge_model_wrong_type
  - type @ suitability_review.aspects — suit_aspects_wrong_type
  - type @ suitability_review.aspects.items — suit_aspect_wrong_type
  - type @ suitability_review.aspects.items.name — suit_aspect_name_wrong_type
  - type @ suitability_review.aspects.items.assessment — suit_aspect_assessment_wrong_type
  - type @ suitability_review.aspects.items.evidence — suit_aspect_evidence_wrong_type
  - type @ suitability_review.sampled — suit_sampled_wrong_type
  - type @ suitability_review.sampled.items — suit_sampled_item_wrong_type
  - type @ suitability_review.reviewed_at — suit_reviewed_at_wrong_type
  - type @ refine_proposal — refine_wrong_type
  - type @ refine_proposal.rationale — refine_rationale_wrong_type
  - type @ refine_proposal.based_on_criteria — refine_based_on_criteria_wrong_type
  - type @ refine_proposal.based_on_criteria.items — refine_criteria_item_wrong_type
  - type @ refine_proposal.proposed_search — refine_search_wrong_type
  - type @ refine_proposal.proposed_shape — refine_shape_wrong_type
  - type @ refine_proposal.proposed_shape.modality — refine_modality_wrong_type
  - type @ refine_proposal.proposed_shape.seq_len — refine_seq_len_wrong_type
  - minLength @ suitability_review.judge_model — suit_judge_model_empty
  - minLength @ suitability_review.aspects.items.name — suit_aspect_name_empty
  - minLength @ suitability_review.aspects.items.assessment — suit_aspect_assessment_empty
  - minLength @ suitability_review.aspects.items.evidence — suit_aspect_evidence_empty
  - minLength @ suitability_review.reviewed_at — suit_reviewed_at_empty
  - minLength @ refine_proposal.rationale — refine_rationale_empty
  - minLength @ refine_proposal.proposed_shape.modality — refine_modality_empty
  - required(name) @ suitability_review.aspects.items — suit_aspect_missing_name
  - required(assessment) @ suitability_review.aspects.items — suit_aspect_missing_assessment
  - minProperties:1 @ refine_proposal.proposed_shape — refine_shape_empty_object
  - minimum:1 @ refine_proposal.proposed_shape.seq_len — refine_seq_len_zero
FILES_CHANGED:
  - tests/test_schemas.py — +30 anchored negatives (18 suit / 12 refine), _assessed_review_is_conclusive + _score_is_finite predicates, 2 semantic tests, docstring/banner refresh
  - tests/fixtures/valid_attempt_record_refine_proposal.json — line 111 evidence string 0.211 -> 0.209 (one string)
  - corpus_architect/loop.py — two docstring blocks ONLY (byte-fenced -> additive; deterministic-only truth noted, emitted text unchanged)
  - qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md — new evidence report
TESTS_ADDED: 32 (30 parametrized negatives + 2 predicate tests)
DEVIATIONS: H5 :88-91 is an emitted protocol STRING, not a comment — COMMENT-ONLY fence honored via the governing docstring; architect may rule separately if the persisted prose should change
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
git diff b65f399 --numstat -- schemas   # must be EMPTY
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Expected: **199 passed** (167 + 32); pyflakes 0; `corpus-architect 0.3.0`; schemas
compile + byte-identical; scope = 3 modified + report; harvester CLEAN; CR = 0;
no orphans.

**Architect-observed (compare, do not trust):** 199 passed (18 s); pyflakes 0;
version 0.3.0; schemas diff empty; numstat loop.py `13/3`, fixture `1/1`,
test_schemas `152/5`; the two predicates read with counter-witnesses; the H5
docstring records the emitted-text decision; harvester clean; CR=0.

---

## 5. Firsthand requirements

1. **H1 coverage:** the 30 negatives each map to a distinct live constraint from
   the auditor's table (type ×20, minLength ×7, aspect required ×2,
   `proposed_shape.minProperties`, `seq_len.minimum`); each is pinned to keyword
   AND full instance path; each is non-vacuous. Spot-check ≥8 by hand (mutate,
   validate, confirm exactly one error at the expected keyword+path).
2. **H1 mutation sensitivity (sampled):** on COPIES, drop/loosen ≥10 of the 30
   constraints from the schema and confirm the suite REDS for each (the auditor
   will run the full 74-mutation sweep; you sample). Report which you tested.
3. **H2:** the assessed-coupling predicate (`assessed True` iff judge AND score
   non-null) with the schema-legal counter-witness (assessed true + null pair
   validates, predicate rejects) and the coherent pos/neg; pin (a)
   (score↔judge nullity) untouched.
4. **H3:** the finite-score predicate rejects a schema-legal NaN
   (counter-witness), and the writer guidance (`allow_nan=False`) is recorded for
   the judge task.
5. **H4:** the fixture evidence string is TRUE (43/206 = 0.209) and the fixture
   numbers are unchanged; the fixture still validates.
6. **H5:** the two docstring blocks are current and truthful; the emitted
   protocol text is byte-identical (the accepted deviation); no other loop.py
   change.
7. **H6:** 199 green; schemas byte-identical; prior 167 unweakened (no removed or
   weakened tests); version 0.3.0 unchanged; falsification at `b65f399` (the
   H2/H3 counter-witness tests fail right-reason there; the H1 negatives are
   regression pins the base schema already rejects — confirm that is stated and
   not disguised as falsification); CR=0; harvester untouched.
8. **Truthfulness + scope:** every new docstring/comment true (including the
   predicate docs' claims about jsonschema's NaN behavior and the emitted-text
   decision); no print() in library code; the schema unchanged; no probe
   special-casing.

---

## 6. Verdict rules

FAIL if any H criterion unmet, a negative is vacuous or mis-anchored, a predicate
is vacuous, the fixture string is still false, the schema changed, a prior test
weakened, scope drift, a false docstring, EOL broken, orphans, or overclaim. PASS
only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa.md`; end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN — 30-constraint pin closure + assessed/finite predicates
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b65f399
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa.md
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
FIRSTHAND:
  - <item 1..8>     PASS | FAIL | NOT RUN — <one-line result>
MUTATION_SAMPLE:
  - <constraint> — <killed? yes/no> — <test that reds>
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES.
