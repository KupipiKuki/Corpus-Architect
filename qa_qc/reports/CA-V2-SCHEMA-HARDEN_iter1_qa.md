# CA-V2-SCHEMA-HARDEN iteration 1 - QAQC report

## 1. Header

- Task: `CA-V2-SCHEMA-HARDEN` - 30-constraint pin closure + assessed/finite predicates
- Role: QAQC (MiniMax M3.1 Flash) - iteration 1 - Mode A (repo access)
- Repo: `C:\Git\Corpus Architect`
- Base commit: `b65f399`; HEAD at return: `2812115`
- Date: 2026-12-13
- Tree at return: 3 modified, 2 untracked (the coder report + this QAQC evidence dir)
- Reference (READ-ONLY): `C:\Git\Dataset Harvester` - verified untouched
- Verdict: **PASS** (0 failures; 4 non-blocking flags for the auditor)

Evidence scripts (all read-only against the repo; outputs in
`qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa_evidence/`):

| script | proves | output |
|---|---|---|
| `probe_negatives.py` | H1 non-vacuity + exact anchoring of all 30 new negatives | `probe_negatives.out.txt` |
| `probe_coverage.py` | H1 completeness (which schema constraints remain unpinned) | `probe_coverage.out.txt` |
| `probe_mutations.py` | H1 mutation sensitivity (30 schema drops on COPIES) | `probe_mutations.out.txt` |
| `probe_semantics.py` | H2/H3/H4 independent re-implementation + counter-witnesses | `probe_semantics.out.txt` |
| `probe_scope.py` | H5/H6 byte-identity, EOL, scope, truthfulness | `probe_scope.out.txt` |
| `probe_unweakened.py` | H6 "prior 167 unweakened" (AST level) | `probe_unweakened.out.txt` |
| `probe_protocol.py` | H5 the PERSISTED `qaqc_protocol.md` is byte-identical | `probe_protocol.out.txt`, `probe_protocol_base.out.txt` |

## 2. Commands run + trimmed output (mandatory battery - all executed by me)

```
> python -m pytest tests -q
199 passed in 18.59s

> python -m pyflakes corpus_architect tests
(no output)
exit 0

> python -m corpus_architect --version
corpus-architect 0.3.0

> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile

> git status --porcelain
 M corpus_architect/loop.py
 M tests/fixtures/valid_attempt_record_refine_proposal.json
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md
?? qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa_evidence/          <- mine (this gate)

> git diff b65f399 --numstat -- schemas
(empty - no schema change)

> git -C "C:\Git\Dataset Harvester" status --porcelain
(empty - the only stderr line was the git config notice
 "warning: untracked cache is disabled on this system or location")
```

Diff vs base (`git diff b65f399 --numstat`):

```
13      3       corpus_architect/loop.py
1       1       tests/fixtures/valid_attempt_record_refine_proposal.json
152     5       tests/test_schemas.py
171     0       handoffs/CA-V2-SCHEMA-HARDEN_coder_handoff.md      (issued, pre-task)
395     0       handoffs/CA-V2-SCHEMA-HARDEN_qaqc_handoff.md       (issued, pre-task)
```

Both handoff files were committed by the architect at `a4b4915` / `2812115`, i.e.
they are issue artifacts, not coder scope.

## 3. Criterion disposition table

| # | Verdict | Evidence |
|---|---|---|
| H1 | MET | All 30 new negatives independently probed: each mutated record yields EXACTLY ONE schema error, at the expected validator keyword, at the EXACT (not prefix) instance path; each pinned keyword is a LIVE constraint in the fenced schema; the 30 constraint identities are DISTINCT. `probe_negatives.out.txt`: `TOTAL NEW NEGATIVES PROBED: 30 / DISTINCT CONSTRAINT IDENTITIES: 30 / PROBE FAILURES: 0`. Completeness re-derived from the schema itself: 54 constraints in the two subtrees, 52 now pinned, exactly 2 unpinned - `aspects.minItems: 0` and `proposed_shape.verifier.type`, i.e. the auditor's two harmless survivors. Mutation sensitivity: 30/30 dropped constraints turn the suite RED (control green). |
| H2 | MET | `_assessed_review_is_conclusive` re-implemented independently: the counter-witness (`assessed: true` + null judge + null score) is SCHEMA-LEGAL (`RECORD_VALIDATOR.validate` -> `errors=[]`) and predicate-REJECTED; the converse incoherence (`assessed: false` + non-null pair) is schema-legal and predicate-rejected; the coherent positive and the inconclusive shape are accepted. Pin (a) `test_score_is_none_iff_judge_model_is_none` (`tests/test_schemas.py:1061`) is AST-identical to base. |
| H3 | MET | `float("nan")` score passes `RECORD_VALIDATOR.validate` (`errors=[]`) and is rejected by the predicate; `+inf` is schema-rejected at `maximum`; `json.dumps` emits the bare token `{"score": NaN}` and `allow_nan=False` raises `ValueError: Out of range float values are not JSON compliant: nan`. The writer guidance is recorded twice (`tests/test_schemas.py:35` and `:1176`). |
| H4 | MET | `43/(43+163) = 0.208738` -> `0.209`; the fixture evidence string now reads `... = 0.209 <= 0.5.`; the fixture's NUMBERS are unchanged vs base (deep compare with the C-02 evidence string masked); the fixture still validates; the diff is `1/1`. |
| H5 | MET | `loop.py` executable code is AST-identical to base with docstrings stripped; exactly 2 docstrings changed (4 string-constant values in/out); the 8 emitted protocol strings are byte-identical; the PERSISTED `qaqc_protocol.md` generated from base and from the working tree are byte-identical (1391 bytes, sha256 `a0faa48a8ed747e918ac1da1e5de277dda18c4f916f4b595a2460a415d561506` on both). Both new docstring claims verified against the artifacts they cite. The architect's H5 adjudication is honoured and is not failed here. |
| H6 | MET | 199 = 167 + 32; the 167 base test IDs are all present (0 missing) and exactly 32 IDs added; every pre-existing top-level function/constant is AST-identical to base; both negative tables' prior entries are AST-identical (13->31 and 9->21, prior entries untouched); no `skip`/`xfail` marker anywhere; CR=0 in all modified files; 16 fenced paths byte-identical to base; version literals still `0.3.0` and both version files untouched; falsification at `b65f399` reproduced (base 167 passed; the two new tests do not exist at base -> exit 5; base schema accepts both counter-witnesses); harvester clean; worktree and scratch removed. |

## 4. Firsthand checks (handoff §5, items 1-8)

### 4.1 Item 1 - H1 coverage: 30 distinct live constraints, anchored, non-vacuous

PASS. `probe_negatives.py` imports `tests/test_schemas.py`, replays each of the
30 new negatives on a deep copy of its base record and asserts (a) exactly ONE
schema error, (b) `error.validator == expected keyword`, (c)
`tuple(error.absolute_path) == expected path` (EQUALITY - the suite's own
`_assert_rejected` matches a path PREFIX, so I did not rely on it),
(d) the pinned keyword exists at that location in the fenced schema, (e) the
constraint identity is distinct.

```
TOTAL NEW NEGATIVES PROBED: 30
DISTINCT CONSTRAINT IDENTITIES: 30
PROBE FAILURES: 0
```

Spot-check by hand (>= 8 required; I did all 30) - sample rows:

```
OK  suit_wrong_type: errors=1 [('type', ('suitability_review',))] expected=('type', ('suitability_review',)) live=True distinct=True
OK  suit_aspect_name_wrong_type: errors=1 [('type', ('suitability_review', 'aspects', 0, 'name'))] ...
OK  suit_reviewed_at_empty: errors=1 [('minLength', ('suitability_review', 'reviewed_at'))] ...
OK  suit_aspect_missing_assessment: errors=1 [('required', ('suitability_review', 'aspects', 0))] ... missing_key=['assessment']
OK  refine_shape_empty_object: errors=1 [('minProperties', ('refine_proposal', 'proposed_shape'))] ...
OK  refine_seq_len_zero: errors=1 [('minimum', ('refine_proposal', 'proposed_shape', 'seq_len'))] ...
```

Exactly-one-error everywhere is the non-vacuity proof: the mutated record is
otherwise valid, so the negative isolates its constraint.

### 4.2 Item 2 - H1 mutation sensitivity (sampled; on COPIES)

PASS. I did not sample - I ran **all 30** (the handoff asked for >= 10). For
each constraint I copied the repo to a scratch dir, DROPPED that one keyword
from the copied `schemas/attempt_record.schema.json` and ran the targeted test
in the copy. Every mutation turned the suite RED.

```
MUTATIONS TESTED: 30   KILLED: 30   SURVIVED: 0
CONTROL (unmutated copy, full test_schemas.py): rc=0 133 passed in 0.61s
scratch removed: True
```

(The real repo was never mutated: the scratch copy lives outside the repo and
was deleted afterwards.)

### 4.3 Item 3 - H2 assessed-coupling predicate

PASS. `probe_semantics.py` re-implements the rule independently (it does not
import the test module's helper) and rebuilds the counter-witnesses:

```
PASS H2.a coherent positive (fixture) accepted
PASS H2.b counter-witness is SCHEMA-LEGAL errors=[]
PASS H2.c counter-witness REJECTED by predicate
PASS H2.d counter-witness assessed is True
PASS H2.e converse incoherence schema-legal errors=[]
PASS H2.f converse incoherence predicate-rejected
PASS H2.g inconclusive shape accepted
```

Pin (a) untouched: `test_score_is_none_iff_judge_model_is_none` exists at
`tests/test_schemas.py:1061` and is AST-identical to base (probe_unweakened U2).

### 4.4 Item 4 - H3 finite-score predicate

PASS.

```
PASS H3.a NaN score is SCHEMA-LEGAL errors=[]
PASS H3.b NaN score REJECTED by predicate
PASS H3.d +inf rejected at maximum errors=[('maximum', ('suitability_review', 'score'))]
PASS H3.e json.dumps writes a bare NaN token dumped='{"score": NaN}'
PASS H3.f allow_nan=False raises ValueError exc=Out of range float values are not JSON compliant: nan
PASS H3.g jsonschema 'number' accepts NaN
PASS H3.i NaN passes the record score bounds is_valid=True
```

The predicate docstring's jsonschema claim ("minimum/maximum are
`instance < minimum` / `instance > maximum`, and every NaN comparison is
False") is TRUE against the installed jsonschema. The writer guidance is
recorded for CA-V2-JUDGE at `tests/test_schemas.py:35` and `:1176`
("the writer MUST serialize with json.dumps(..., allow_nan=False)").

### 4.5 Item 5 - H4 fixture evidence

PASS.

```
PASS H4.a 43/(43+163) rounds to 0.209 true=0.208738
PASS H4.b evidence string states 0.209
PASS H4.c evidence string no longer states 0.211
PASS H4.d fixture NUMBERS unchanged vs base b65f399
PASS H4.e fixture still validates errors=[]
PASS H4.f fixture diff is 1 line
```

### 4.6 Item 6 - H5 docstrings, emitted text, no other loop.py change

PASS (with the architect's accepted deviation applied - the emitted protocol
text was left byte-identical and is NOT failed here).

```
PASS H5.a executable code identical to base (docstrings stripped)
PASS H5.b only the two docstrings changed (4 constant values in/out) changed=4
PASS H5.c emitted protocol strings byte-identical n=8
PASS H5.f CA-V2-SCHEMA extended the schema additively with exactly two optional objects
PASS H5.g the invocation block is unchanged since the pre-CA-V2-SCHEMA base
PASS H5.i DESIGN_CLI_WRAPPER_V2.md has a section 4
PASS H5.j section 4 describes the suitability review
PASS H5.k section 4 declares the field ADDITIVE OPTIONAL
PASS H5.l the schema itself calls the suitability score EVIDENCE, not the decision
PASS H5.m the schema describes the review as a judgement-layer record outside verdict
PASS H5.n DESIGN_CLI_WRAPPER_V2.md is untouched vs base (fenced)
```

Strongest form of the check - the PERSISTED artifact, not the source constant:
I ran `write_protocol` from the base worktree and from the working tree with
the same request and compared the generated files:

```
BASE b65f399   : bytes=1391 sha256=a0faa48a8ed747e918ac1da1e5de277dda18c4f916f4b595a2460a415d561506
CURRENT tree   : bytes=1391 sha256=a0faa48a8ed747e918ac1da1e5de277dda18c4f916f4b595a2460a415d561506
```

The emitted block (unchanged) reads:

```
v1 CLI-wrapper protocol (docs/DESIGN_CLI_WRAPPER_V1.md §1): the declared
criteria ARE the protocol; deterministic evaluation only — the suitability
judgement beyond them is the primary architect's on a pass-to-architect
verdict. Gate: confidence >= 0.75 (owner rule, CONTRACT.md §9b/§9d).
```

The new governing docstring is truthful: the "deterministic evaluation only"
wording IS in the emitted block (v1 artifact text, persisted into
`qaqc_protocol.md`), the v2 judge layer DOES add a suitability review
(`attempt_record.suitability_review`; `docs/DESIGN_CLI_WRAPPER_V2.md` §4
declares it additive+optional), the schema itself calls the score "Evidence,
not the acceptance decision" (the ADVISORY characterization), and the emitted
text itself keeps "the declared criteria ARE the protocol" and the "0.75
(owner rule)" gate. The only other loop.py change is the module docstring
("byte-fenced" -> additive truth), also verified against the schema diff
`a6fd3cb..HEAD` (`+86/-0`, two optional objects, invocation block unchanged).

### 4.7 Item 7 - H6 battery, fences, falsification

PASS - see §5 and §6.

### 4.8 Item 8 - truthfulness and scope

PASS.

- Every new docstring/comment checked against the artifact it asserts
  (H5.i..H5.n above; H3.i for the NaN claim; the HARDEN module paragraph and
  the section banner counts 19/7/2/1/1 = 30 and 22+30 = 52, all correct).
- The module paragraph's claim "These are regression pins: the base schema
  already rejects every mutated record" is TRUE - proven in §6.
- No `print()` added: `print(` appears only in `corpus_architect/cli.py`
  (4 hits, byte-identical to base - the CLI entry module, not library code);
  the task diff adds none.
- Schema unchanged (byte-identical, hash-equal).
- No probe special-casing: the new code is 30 table entries plus two
  predicate functions and two tests; there is no fixture-name or
  value-dependent branching anywhere in the new code.

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

CLEAN. Exactly the expected file set:

| path | state | change |
|---|---|---|
| `tests/test_schemas.py` | modified | +152/-5 - 30 anchored negatives, 2 predicates, 2 tests, docstring/banner |
| `tests/fixtures/valid_attempt_record_refine_proposal.json` | modified | 1/1 - the single evidence string |
| `corpus_architect/loop.py` | modified | +13/-3 - two docstring blocks only |
| `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md` | new (untracked) | the coder report |
| `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa_evidence/` | new (untracked) | this gate's evidence |

No drift: no library file, schema, doc, fixture, config or workflow changed
beyond the three expected paths.

### 5.2 Byte-identity of the fenced set

PASS - 16 fenced paths compared byte-for-byte against base `b65f399`:
both schemas (`attempt_record` sha256 `49d680502cc3…`, `harvest_request`
`99137e31d1b5…`), `docs/HARVEST_HANDOFF.md`, `docs/CONTRACT.md`,
`docs/DESIGN_CLI_WRAPPER_V2.md`, `README.md`, `LICENSE`, `.gitattributes`,
`.gitignore`, `.github/workflows/ci.yml`, `pyproject.toml`, and the five
untouched fixtures. `corpus_architect/__init__.py` and `corpus_architect/cli.py`
are byte-identical to base as well.

### 5.3 EOL

PASS. CR=0 in `corpus_architect/loop.py` (13672 bytes),
`tests/test_schemas.py` (62661 bytes),
`tests/fixtures/valid_attempt_record_refine_proposal.json` (4962 bytes) and
the coder report (16453 bytes). My own evidence files are LF/UTF-8-no-BOM
(CR=0, no BOM).

### 5.4 Orphans / temp dirs

PASS. `git worktree list` shows only the main worktree (my falsification
worktree was created, used and removed with `git worktree remove --force` +
`prune`). My two scratch copies (`ca_v2_schema_harden_base`,
`ca_v2_schema_harden_mut`) are deleted (`Test-Path` -> False for both). The
untracked set is exactly the coder report + my evidence dir; the `!!` ignored
entries (`.pytest_cache/`, `attempts/`, `__pycache__/`) are pre-existing and
gitignored.

### 5.5 Coverage observations (no acceptance clause broken - see §8)

The schema's two subtrees contain 54 keyword constraints; 52 are now pinned and
2 remain unpinned. I verified both survivors are genuinely harmless:

- `suitability_review.aspects.minItems: 0` - dropping the keyword changes
  nothing (`errors=[]` on the valid fixture): it rejects nothing.
- `refine_proposal.proposed_shape.verifier.type` - redundant: with `type`
  dropped, a non-string verifier (7) is still rejected, at `enum`
  (`[('enum', ('refine_proposal','proposed_shape','verifier'))]`).

## 6. Falsification / mutation results

### 6.1 Falsification at `b65f399` (git worktree, never `git stash`)

```
# pristine base worktree at b65f399
> python -m pytest tests -q
167 passed in 17.60s

# the two new H2/H3 test names do not exist at base
> python -m pytest tests -q -k "assessed_true_iff or nan_score_is_schema_legal or harden"
167 deselected in 0.15s
exit=5                       <- no tests collected: the base module lacks the predicates
> Select-String tests/test_schemas.py "assessed_true_iff|nan_score_is_schema_legal|_assessed_review_is_conclusive|_score_is_finite"
0 matches

# base schema + the NEW test module copied in (schema untouched at base)
> python -m pytest tests/test_schemas.py -q -k "negative_cases"
78 passed, 55 deselected in 0.27s       <- ALL 52 table negatives (incl. the 30 new) PASS at base
> python -m pytest tests/test_schemas.py -q -k "assessed_true_iff or nan_score_is_schema_legal"
2 passed, 131 deselected in 0.26s        <- the H2/H3 tests are self-contained
> python -m pytest tests -q
199 passed in 17.22s
```

Reading: the base schema is byte-identical to the working-tree schema
(`sha256 49d680502cc3…` on both), so the base schema ALREADY rejects every one
of the 30 mutated records - the new negatives are regression pins, not
falsifiable-by-design cases. The coder states this explicitly (report §2.4:
"they are regression pins the base schema already rejects (NOT falsifiable by
design, like the C3/C7 pins - stated explicitly per H6)"), and the module
docstring says the same. It is NOT disguised as falsification.

What the base run DOES falsify is the two semantic gaps: the H2/H3 tests do
not exist at base (exit 5 - "the base lacks the predicates"), and their
internal `RECORD_VALIDATOR.validate(counter-witness)` calls SUCCEED against
the base schema, which proves the audit findings 2 and 3 were real (the
counter-witnesses are schema-legal) and that only the new predicates reject
them. I reproduced both statements independently (H2.b, H3.a).

### 6.2 Schema-mutation sweep on COPIES (30 drops, all of the new pins)

See §4.2 - 30/30 KILLED, control green. Per-constraint detail in
`probe_mutations.out.txt`; the MUTATION_SAMPLE block below lists every one.

## 7. Failures

**None.** No FAILURES entry is required for this verdict.

## 8. Flags for the auditor (non-blocking, explicitly NOT failures)

1. **Fixture now carries two different-looking values for the same quantity.**
   `measured.dup_ratio` is still `0.211` (fenced by H4: "do not change the
   fixture's numbers; only the stated result"), while the corrected C-02
   evidence derives `0.209` from the same 43 duplicates. The derivation of
   `0.211` (a different denominator) is not recorded anywhere in the fixture.
   The coder disclosed this in its report (H4 row), so it is not a hidden
   inconsistency - but a reader may read it as a contradiction. Architect
   call: either record the denominator in the evidence string or move the
   `dup_ratio` number to a later doc/fixture task.
2. **Pre-existing stale count in the test module's opening paragraph.**
   `tests/test_schemas.py:8` still says "Negative: 26 mutations that the
   evolved schemas must reject" while the module now holds 78 table
   negatives (26 + 22 + 30). This sentence was ALREADY stale before this task
   (52 negatives at base) and is outside the two H5 docstring blocks, so I do
   not treat it as a task failure; the new HARDEN paragraph and the section
   banner are accurate. A doc sweep should fix it.
3. **`_assert_rejected` still matches a path PREFIX** (auditor's finding 10,
   pre-existing). For the 30 new negatives this masks nothing - my probe
   proved EXACT path equality for all 30 - but the helper itself would accept
   a deeper path than declared.
4. **Carried forward by the architect's H5 adjudication:** the emitted
   protocol line "criteria ARE the protocol; deterministic evaluation only -
   the suitability judgement beyond them ..." is the v1 artifact text and was
   left byte-identical. Updating it is a CA-V2-JUDGE acceptance item. It must
   not be lost between gates; it is recorded here so the auditor sees it.

## 9. UNVERIFIED (asserted, not executed here)

- The auditor's FULL 74-mutation sweep (the 44 mutations outside the 30 live
  constraints - the 2 harmless survivors and the previously pinned keywords) -
  NOT RUN by me; I ran the 30 live-constraint drops plus a control.
- GitHub Actions CI - NOT RUN (offline environment).
- The installed console-script entry point (`corpus-architect --version`) -
  NOT RUN; I ran `python -m corpus_architect --version`.
- The auditor's own session-time claims and the persistence of the
  `CA-V2-SCHEMA_iter1_audit.md` report - ASSERTED, not re-verified.
- Whether `docs/HARVEST_HANDOFF.md` should document the two optional fields
  and the two cross-field rules (auditor finding 9) - a DOC task, not this
  task's scope; the file is fenced and byte-identical to base.

## 10. === HANDOFF RETURN ===

=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN - 30-constraint pin closure + assessed/finite predicates
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b65f399
HEAD_AT_RETURN: 2812115
TREE_AT_RETURN: 3 modified, 2 untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa.md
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
  H1  MET - 30 negatives probed: exactly one error at the exact keyword+full path, 30 distinct LIVE constraints, 0 failures; completeness re-derived: 52/54 schema constraints pinned, 2 harmless survivors left
  H2  MET - counter-witness (assessed true + null judge/score) validates then is predicate-rejected; converse incoherence also pinned; pin (a) AST-identical to base
  H3  MET - NaN score validates against the fenced schema and is predicate-rejected; +inf rejected at maximum; allow_nan=False guidance recorded (:35 and :1176)
  H4  MET - 43/206 = 0.208738 -> 0.209; fixture numbers unchanged vs base; fixture still validates; diff 1/1
  H5  MET - two docstrings refreshed and verified against the artifacts they cite; emitted protocol byte-identical (persisted qaqc_protocol.md sha256 a0faa48a8ed7... on both base and current); no other loop.py change
  H6  MET - 199 = 167 + 32 (0 base IDs missing, 32 added); all pre-existing functions AST-identical to base; no skip/xfail; CR=0; 16 fenced paths byte-identical; version 0.3.0 unchanged; base falsification reproduced (167 passed, exit 5 for the absent H2/H3 tests, counter-witnesses schema-legal at base); harvester clean; no orphans
FIRSTHAND:
  - item 1 H1 coverage          PASS - 30/30 non-vacuous, exactly one error at the exact keyword+full path, distinct live constraints, 0 probe failures
  - item 2 H1 mutation sample   PASS - 30/30 constraints dropped on COPIES turn the suite RED; control 133 passed; scratch removed
  - item 3 H2 assessed coupling PASS - independent re-implementation; counter-witness schema-legal and predicate-rejected; pin (a) untouched
  - item 4 H3 finite score      PASS - schema-legal NaN rejected by the predicate; +inf rejected at maximum; writer guidance recorded
  - item 5 H4 fixture           PASS - evidence string TRUE (0.208738 -> 0.209); numbers unchanged; fixture validates; diff 1/1
  - item 6 H5 docstrings        PASS - docstrings current and truthful; emitted text byte-identical (generated file sha256 equal); no other loop.py change
  - item 7 H6 battery/falsify   PASS - 199 green, schemas byte-identical, prior 167 unweakened, version 0.3.0, base falsification right-reason, CR=0, harvester untouched
  - item 8 truthfulness/scope   PASS - all new docstrings true; no print() added outside the pre-existing CLI module; schema unchanged; no probe special-casing
MUTATION_SAMPLE:
  - type @ suitability_review - killed? yes - test_suitability_review_negative_cases[suit_wrong_type]
  - type @ suitability_review.assessed - killed? yes - test_suitability_review_negative_cases[suit_assessed_wrong_type]
  - type @ suitability_review.judge_model - killed? yes - test_suitability_review_negative_cases[suit_judge_model_wrong_type]
  - type @ suitability_review.aspects - killed? yes - test_suitability_review_negative_cases[suit_aspects_wrong_type]
  - type @ suitability_review.aspects.items - killed? yes - test_suitability_review_negative_cases[suit_aspect_wrong_type]
  - type @ suitability_review.aspects.items.name - killed? yes - test_suitability_review_negative_cases[suit_aspect_name_wrong_type]
  - type @ suitability_review.aspects.items.assessment - killed? yes - test_suitability_review_negative_cases[suit_aspect_assessment_wrong_type]
  - type @ suitability_review.aspects.items.evidence - killed? yes - test_suitability_review_negative_cases[suit_aspect_evidence_wrong_type]
  - type @ suitability_review.sampled - killed? yes - test_suitability_review_negative_cases[suit_sampled_wrong_type]
  - type @ suitability_review.sampled.items - killed? yes - test_suitability_review_negative_cases[suit_sampled_item_wrong_type]
  - type @ suitability_review.reviewed_at - killed? yes - test_suitability_review_negative_cases[suit_reviewed_at_wrong_type]
  - type @ refine_proposal - killed? yes - test_refine_proposal_negative_cases[refine_wrong_type]
  - type @ refine_proposal.rationale - killed? yes - test_refine_proposal_negative_cases[refine_rationale_wrong_type]
  - type @ refine_proposal.based_on_criteria - killed? yes - test_refine_proposal_negative_cases[refine_based_on_criteria_wrong_type]
  - type @ refine_proposal.based_on_criteria.items - killed? yes - test_refine_proposal_negative_cases[refine_criteria_item_wrong_type]
  - type @ refine_proposal.proposed_search - killed? yes - test_refine_proposal_negative_cases[refine_search_wrong_type]
  - type @ refine_proposal.proposed_shape - killed? yes - test_refine_proposal_negative_cases[refine_shape_wrong_type]
  - type @ refine_proposal.proposed_shape.modality - killed? yes - test_refine_proposal_negative_cases[refine_modality_wrong_type]
  - type @ refine_proposal.proposed_shape.seq_len - killed? yes - test_refine_proposal_negative_cases[refine_seq_len_wrong_type]
  - minLength @ suitability_review.judge_model - killed? yes - test_suitability_review_negative_cases[suit_judge_model_empty]
  - minLength @ suitability_review.aspects.items.name - killed? yes - test_suitability_review_negative_cases[suit_aspect_name_empty]
  - minLength @ suitability_review.aspects.items.assessment - killed? yes - test_suitability_review_negative_cases[suit_aspect_assessment_empty]
  - minLength @ suitability_review.aspects.items.evidence - killed? yes - test_suitability_review_negative_cases[suit_aspect_evidence_empty]
  - minLength @ suitability_review.reviewed_at - killed? yes - test_suitability_review_negative_cases[suit_reviewed_at_empty]
  - minLength @ refine_proposal.rationale - killed? yes - test_refine_proposal_negative_cases[refine_rationale_empty]
  - minLength @ refine_proposal.proposed_shape.modality - killed? yes - test_refine_proposal_negative_cases[refine_modality_empty]
  - required(name) @ suitability_review.aspects.items - killed? yes - test_suitability_review_negative_cases[suit_aspect_missing_name]
  - required(assessment) @ suitability_review.aspects.items - killed? yes - test_suitability_review_negative_cases[suit_aspect_missing_assessment]
  - minProperties @ refine_proposal.proposed_shape - killed? yes - test_refine_proposal_negative_cases[refine_shape_empty_object]
  - minimum @ refine_proposal.proposed_shape.seq_len - killed? yes - test_refine_proposal_negative_cases[refine_seq_len_zero]
FLAGS_FOR_AUDITOR:
  - fixture measured.dup_ratio (0.211, fenced by H4) vs the corrected C-02 evidence (0.209) - disclosed by the coder; architect call on the denominator
  - pre-existing stale sentence tests/test_schemas.py:8 ("26 mutations" vs 78 today) - outside this task's H5 scope, non-blocking
  - _assert_rejected still matches a path PREFIX (pre-existing finding 10); the 30 new negatives are exactly anchored anyway
  - the emitted "deterministic evaluation only" protocol line stays byte-identical per the architect's H5 adjudication - carry it to CA-V2-JUDGE
UNVERIFIED:
  - the auditor's full 74-mutation sweep (the 44 mutations outside the 30 live constraints) - ASSERTED (not executed by me)
  - GitHub Actions CI - ASSERTED (not executed; offline)
  - the installed console-script entry point - ASSERTED (only `python -m corpus_architect --version` executed)
VERDICT: PASS
=== END RETURN ===