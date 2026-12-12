# CA-SCHEMA-1 iteration 2 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 2 defect fixes) |
| Role | QAQC (independent verifier; different model family from the coder — MiniMax M3.1 Flash vs Qwen3.8 Flash) |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` (Corpus Architect, **not** the harvester) |
| BASE_COMMIT | `966398a` (task base recorded by the handoffs) |
| HEAD at return | `4cf61b5` (`git rev-parse --short HEAD`) |
| Tree at return | 4 modified, 171 untracked (of which 36 are my own QAQC iteration-2 evidence artefacts + this report; see §5) |
| Date | 2026-12-11 |
| Platform | Windows / PowerShell 5.1, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0 |
| Verdict | **PASS** — 0 failures; 5 prior items (FAILURE 1, FAILURE 2, RC3, RC4, RC5) all CLOSED |
| Evidence dir | `qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence/` (probes + raw outputs + mutation sandbox) |

**Scope of my own writes:** only `qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence/**` and this
report. No schema, doc, test, config or fixture was modified; no commit was made; the
harvester repo was read-only (0 dirty lines, HEAD `4342841` — §5). All mutations were
applied to **copies** under my evidence dir.

---

## 2. Commands run + trimmed output (mandatory battery)

```text
$ python -m pytest tests -q
...............................................                          [100%]
47 passed in 0.36s
PYTEST_EXIT=0
(re-run at report time: 47 passed in 0.35s, PYTEST_EXIT=0)

$ python -m pyflakes tests
PYFLAKES_EXIT=0                       (no output)

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
COMPILE_EXIT=0

$ git status --porcelain
 M docs/CONTRACT.md
 M docs/HARVEST_HANDOFF.md
 M schemas/attempt_record.schema.json
 M schemas/harvest_request.schema.json
?? .github/
?? .gitignore
?? pyproject.toml
?? qa_qc/
?? tests/

$ git diff --stat 966398a
 docs/CONTRACT.md                            |  55 +++-
 docs/HARVEST_HANDOFF.md                     | 214 ++++++++++++-
 handoffs/CA-SCHEMA-1_coder_handoff_iter2.md | 157 +++++++++
 handoffs/CA-SCHEMA-1_qaqc_handoff_iter2.md  | 481 ++++++++++++++++++++++++
 schemas/attempt_record.schema.json          |  46 ++-
 schemas/harvest_request.schema.json         |  69 ++-
 6 files changed, 1001 insertions(+), 21 deletions(-)

$ git log --oneline -3
4cf61b5 handoff: issue CA-SCHEMA-1 QAQC iteration 2 (prior FAIL items verbatim, architect mutation re-runs recorded)
dd572b5 handoff: issue CA-SCHEMA-1 iteration 2 (QAQC FAIL: rule-d doc/pin conflict + dead below-gate branch; architect ruling B, promoted flags RC3-RC5)
966398a handoff: issue CA-SCHEMA-1 QAQC gate (iter1, coder report verbatim, deviation adjudications recorded)
```

The two `handoffs/` rows are the architect's issue commits, not coder work. **No commit
was made by the coder** (HEAD is still the architect's `4cf61b5`).

---

## 3. Prior-item disposition table

| Prior item | Verdict | Evidence (firsthand) |
|---|---|---|
| **FAILURE 1** — rule (d) stated twice incompatibly | **CLOSED** | `"regardless of confidence"` = **0 hits** in `docs/HARVEST_HANDOFF.md` and `docs/CONTRACT.md`; §4.1 now states the gate as unconditional at ≥ 0.75 with `exhausted`/`blocked` terminal **only below the gate** (`:198-203` block, `:205-209` prose, `:226-228` bullet (d)); `test_gate_routes_records` body **byte-identical to iteration 1** (`probe_iter2d.out.txt` §23); the 0.75+`exhausted` probe case is now rejected by the pin and no longer doc-permitted (`probe_iter2.out.txt` §3). |
| **FAILURE 2** — below-gate branch had no data coverage (M6 survived) | **CLOSED** | New fixture `tests/fixtures/valid_attempt_record_below_gate.json` (confidence 0.5 = 2/4, outcome `refine`) flows through `_all_valid_records()` (`tests/test_schemas.py:99`); it satisfies rules (a)–(f) and the arithmetic; branch coverage over the three records is now `{GE, LT}`; **my own M6-class mutation on a copy FAILS**: `FAILED tests\test_schemas.py::test_gate_routes_records — AssertionError: assert 'refine' == 'pass-to-architect'` / `1 failed, 46 passed` (`probe_mutations_iter2.out.txt`). |
| **RC3** — `return-for-archival` never exercised (M8 survived) | **CLOSED** | `test_architect_decision_enum_is_owner_vocabulary` (`:326-330`) reads the **schema** enum `ATTEMPT_SCHEMA[...]["decision"]["enum"]` (not a hard-coded set); `test_return_for_archival_variant_validates` (`:333-345`) validates a `return-for-archival` record through `RECORD_VALIDATOR`; **my own M8-class mutation on a copy FAILS** with **2** failures: `assert {'submit'} == {'return-for-...al', 'submit'}` and `ValidationError: 'return-for-archival' is not one of ['submit']` / `2 failed, 45 passed`. |
| **RC4** — three truthfulness wording fixes | **CLOSED** | (a) `"machine-readable mirror"` = **0 hits**; §6 now says "Machine-readable companion fixtures live in … a sibling variant of this example (different request, package and timestamps, not a byte-for-byte mirror)" — **verified true** (request_id / package.manifest / timestamps all differ). (b) CONTRACT §9b marker extended over the surviving sentence **and** its table (marker `:223-227`, sentence `:228`, table header `:230`), history preserved (the sentence and the 3-row table are still there; `"What 75% measures is still open"` still present). (c) §4.1 enumeration now reads "(a), (b), (d), (e) — nor the (f) precondition …; only (f)'s `submit` \| `return-for-archival` vocabulary is schema-expressed, via the `architect_decision.decision` enum" — **verified accurate**: the schema has no `if`/`then`/`dependentSchemas`/`allOf`/`oneOf`/`anyOf`/`not` construct, so the (f) precondition is not schema-expressible while the enum is. |
| **RC5** — minimal `.gitignore` | **CLOSED** | `.gitignore` = 46 bytes, CR=0, exactly four lines: `__pycache__/`, `*.pyc`, `.pytest_cache/`, `*.egg-info/`. After **several** pytest runs in this session, `git status --porcelain -uall` lists **0** lines matching `.pyc`/`__pycache__`/`.pytest_cache`/`egg-info`; `git check-ignore -v` confirms all four patterns fire. |
---

## 4. Firsthand checks (handoff §5, items 1–8)

### 4.1 Item 1 — FAILURE 1 closure: one rule (d) in doc and pin — **PASS**

```text
$ grep sweep
  'regardless of confidence' in HARVEST_HANDOFF.md : 0
  'regardless of confidence' in CONTRACT.md        : 0
  'machine-readable mirror' in HARVEST_HANDOFF.md  : 0
```

`docs/HARVEST_HANDOFF.md` §4.1, final state (verbatim):

```
confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
                                                          submit | return-for-archival
confidence <  0.75  ->  refine or request-more, with exhausted/blocked
                        as terminal routes when neither is viable
```

> At confidence ≥ 0.75 the route to `pass-to-architect` is **unconditional** (owner
> rule, `CONTRACT.md` §9b/§9d). `exhausted` and `blocked` are terminal routes
> **below the gate** — when confidence < 0.75 and neither refine nor request-more
> is viable. This is the one rule (d), stated here and pinned by
> `test_gate_routes_records` in `tests/test_schemas.py`.

Rule (d) bullet (`:226-228`):

> - **(d)** confidence ≥ 0.75 routes the outcome to `pass-to-architect`
>   unconditionally; below the gate, refine or request-more — with
>   exhausted/blocked terminal only there, when neither is viable;

The shipped pin is **byte-identical to iteration 1** (`probe_iter2d.out.txt` §23,
`iteration-1 body == iteration-2 body: True`):

```python
def test_gate_routes_records() -> None:
    for record in _all_valid_records():
        confidence = record["verdict"]["confidence"]
        if confidence >= CONFIDENCE_GATE:
            assert record["outcome"] == "pass-to-architect"  # rule (d)
        else:
            assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}
```

The iteration-1 QAQC probe case (0.75 + `exhausted`) is now doc-consistent
(`probe_iter2.out.txt` §3):

```text
schema accepts a 0.75+exhausted record   : True
test_gate_routes_records would accept it  : False  (>= branch asserts outcome == 'pass-to-architect')
doc permits it? 'regardless of confidence': 0 hits -> NOT permitted
```

Whole-doc sweep — the **only** remaining `exhausted`/`blocked` occurrences in
`docs/HARVEST_HANDOFF.md` are `:201` (gate block), `:206` (prose), `:228` (bullet (d)) and
`:350` (the schema's outcome-enum comment inside the §6 `jsonc` block — an enum listing,
not a routing rule). `docs/CONTRACT.md`'s three hits are unrelated (request loop `:25`,
attempt cap `:94`, export-gate table `:234`). **No conflicting canonical sentence
remains.** The architect's option-B adjudication is consistent with `CONTRACT.md` §9d
("at confidence ≥ 0.75 the Corpus Architect passes the dataset(s) to the primary architect
— outcome `pass-to-architect` … below, refine or request more. The gate is an owner rule,
**not** a tunable") and with §7.3's note `:373-376`.

### 4.2 Item 2 — FAILURE 2 closure: below-gate coverage, M6 re-run — **PASS**

`tests/fixtures/valid_attempt_record_below_gate.json` — my independent semantic check
(`probe_iter2.out.txt` §4):

```text
(a) declared {'C-01': 1, 'C-02': 1, 'C-03': 1, 'C-04': 1} == reported {...} -> True
(b) confidence=0.5  satisfied/declared = 2/4 = 0.5 -> True
(c) C-04 min_test_pass_rate satisfied=False has_EXEC-1=True mentions_verifier=True
      evidence: Test-execution verifier unavailable (harvester task EXEC-1 not built); criterion cannot be proven, reported unsatisfied - it never silently passes.
(d) confidence 0.5 < 0.75 -> outcome='refine' (below-gate branch)
(e) approved_datasets=['kaggle:some-org/py-drills']   qualified-key spelling violations: NONE
(f) architect_decision present: False -> None          (rule (f) applies to pass-to-architect only)
schema validates the below-gate record and its embedded request: True
measured.new_rows=143  measured.dup_ratio=0.227  providers=['huggingface', 'kaggle']
C-01 min_new_rows 250 <= new_rows 143 -> False        (criterion NOT satisfied)
C-02 max_dup_ratio 0.5 >= dup_ratio 0.227 -> True
C-03 require_providers ['huggingface','kaggle'] subset of measured.providers -> True
record.request_id 'REQ-2026-12-11-002' == embedded request_id -> True
```

Fixture arithmetic verified by hand from the fixture's own evidence strings:
`112 + 31 = 143 < 250` (C-01 false); `42 / (42 + 143) = 0.227027… -> 0.227 <= 0.5`
(C-02 true); providers present (C-03 true); C-04 unsatisfied with EXEC-1 evidence →
`satisfied = 2/4 = 0.5`. `approved_datasets = ["kaggle:some-org/py-drills"]` is the
qualified spelling of the request's own kaggle pin `some-org/py-drills`.

Branch coverage over `_all_valid_records()` — the dead branch is alive
(`probe_iter2.out.txt` §4b):

```text
FIXTURE valid_attempt_record.json              confidence=0.75   branch=GE
FIXTURE valid_attempt_record_below_gate.json   confidence=0.5    branch=LT
DOC    HARVEST_HANDOFF.md section 6            confidence=0.75   branch=GE
branches exercised: ['GE', 'LT'] -> both sides covered: True
```

**My own M6-class mutation, on a copy** (`qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence/mutation_sandbox/M6_invert_below_gate_branch/`):

```text
VARIANT honest_control: exit=0
...............................................                          [100%]
47 passed in 0.39s

VARIANT M6_invert_below_gate_branch: exit=1
.....................................F.........                          [100%]
    def test_gate_routes_records() -> None:
        for record in _all_valid_records():
            confidence = record["verdict"]["confidence"]
            if confidence >= CONFIDENCE_GATE:
                assert record["outcome"] == "pass-to-architect"  # rule (d)
            else:
>               assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)
E               AssertionError: assert 'refine' == 'pass-to-architect'
tests\test_schemas.py:276: AssertionError
FAILED tests\test_schemas.py::test_gate_routes_records - AssertionError: asse...
1 failed, 46 passed in 0.49s
```

Iteration 1: the same mutation reported `41 passed` (uncaught). **Now caught.**

### 4.3 Item 3 — RC3: enum pin reads the schema, `return-for-archival` exercised, M8 re-run — **PASS**

```python
def test_architect_decision_enum_is_owner_vocabulary() -> None:
    enum = ATTEMPT_SCHEMA["properties"]["architect_decision"]["properties"]["decision"]["enum"]
    assert set(enum) == {"submit", "return-for-archival"}
```

The pin reads the **schema's** enum (a narrowed schema makes the *source of truth*
wrong), not a hard-coded set. `test_return_for_archival_variant_validates` builds a
`return-for-archival` decision on a `pass-to-architect` copy of the fixture and validates
it through `RECORD_VALIDATOR`.

**My own M8-class mutation, on a copy** (enum narrowed to `["submit"]`):

```text
VARIANT M8_narrow_architect_decision_enum: exit=1
E               AssertionError: assert {'submit'} == {'return-for-...al', 'submit'}
tests\test_schemas.py:330: AssertionError
E           jsonschema.exceptions.ValidationError: 'return-for-archival' is not one of ['submit']
tests\test_schemas.py:343: ValidationError
FAILED tests\test_schemas.py::test_architect_decision_enum_is_owner_vocabulary
FAILED tests\test_schemas.py::test_return_for_archival_variant_validates - js...
2 failed, 45 passed in 0.51s
```

Iteration 1: the same mutation reported `41 passed` (uncaught, QAQC flag 1). **Now
caught by two independent tests.**
### 4.4 Item 4 — RC4: three wording fixes — **PASS**

* **(a) §6 "mirror" claim.** `docs/HARVEST_HANDOFF.md:251-257` now reads: "Machine-readable
  companion fixtures live in `tests/fixtures/valid_attempt_record.json` — a sibling
  variant of this example (different request, package and timestamps, not a byte-for-byte
  mirror) — and `tests/fixtures/valid_attempt_record_below_gate.json` (the below-gate
  case: confidence 0.5, outcome `refine`, §4.1d)." `"machine-readable mirror"` = 0 hits;
  the single remaining "mirror" occurrence is the *negation* inside the new sentence.
  **Claim verified true** (`probe_iter2c.out.txt` §19):
  `request_id` doc `REQ-2026-12-09-001` vs fixture `REQ-2026-12-11-001`;
  `package.manifest` paths differ; `invocation.started` `2026-12-09T14:02:11Z` vs
  `2026-12-11T09:15:04Z`; `verdict.decided_at` `2026-12-09T14:44:02Z` vs
  `2026-12-11T09:24:47Z`. The below-gate pointer is accurate (confidence 0.5,
  outcome `refine`).
* **(b) CONTRACT §9b superseded marker.** `:223-227` now reads: "*(Superseded 2026-12-11 —
  resolved, see the decision below and §9d. This marker extends over the sentence that
  follows **and the table it introduces**: "No confidence figure exists anywhere in the
  chain today" was true as of 2026-12-10; since CA-SCHEMA-1 the attempt record's verdict
  carries `confidence`. The table describes that superseded 2026-12-10 landscape.)*"
  The marked-off sentence survives at `:228` and the 3-row table at `:230-234`
  (**history preserved, nothing deleted**); `"What 75% measures is still open"` still
  present (1 hit). The marker precedes the sentence (223 < 228) and the table follows the
  sentence (230 > 228) — the marker genuinely covers both.
* **(c) §4.1 protocol enumeration.** Now: "JSON Schema cannot express the cross-field
  rules (a), (b), (d), (e) — nor the (f) precondition that `architect_decision` follows a
  pass-to-architect verdict; only (f)'s `submit` | `return-for-archival` vocabulary is
  schema-expressed, via the `architect_decision.decision` enum. The rest are protocol,
  pinned by the semantic tests in `tests/test_schemas.py` where testable:"
  **Verified accurate**: the record schema's top level contains only
  `$schema, $id, title, description, type, additionalProperties, required, properties` and
  contains **no** `if`/`then`/`else`/`dependentSchemas`/`allOf`/`oneOf`/`anyOf`/`not` —
  so no cross-field rule (a)/(b)/(d)/(e) or the (f) precondition is expressible, while
  `architect_decision.decision.enum = ['submit','return-for-archival']` **is**. The
  residual rules (c) and the (f) precondition are exactly "the rest", and both are pinned
  (`test_min_test_pass_rate_never_silently_passes`, `test_architect_decision_uses_owner_vocabulary`).

### 4.5 Item 5 — RC5: `.gitignore` and post-pytest noise — **PASS**

```text
.gitignore  46 bytes  CR=0
  |__pycache__/|
  |*.pyc|
  |.pytest_cache/|
  |*.egg-info/|

git status --porcelain -uall lines: 173
lines mentioning .pyc / __pycache__ / .pytest_cache / egg-info: 0
git check-ignore -v:
  tests/__pycache__/test_schemas.cpython-314.pyc  -> .gitignore:1:__pycache__/
  .pytest_cache/CACHEDIR.TAG                      -> .gitignore:3:.pytest_cache/
  corpus_architect.egg-info/PKG-INFO              -> .gitignore:4:*.egg-info/
```

The zero-noise result was obtained **after** several pytest/probe runs in this session
(including runs that imported the task's test module), so the ignore rules are effective
in practice, not just declared.

### 4.6 Item 6 — no regression — **PASS**

* **All 24 negatives still keyword- AND path-anchored and non-vacuous.** I re-ran the
  **unmodified iteration-1 probe** (`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/probe_nonvacuity.py`,
  replayed into my evidence dir — the iteration-1 file itself was not written to):
  `request negatives failing to reject / anchor: NONE`,
  `record negatives failing to reject / anchor: NONE`,
  `counts: request negatives = 11  record negatives = 13  total = 24` — every case
  `REJECT` with `anchor-ok = True` (requirement was ≥ 5 spot-checked; I checked all 24).
  Spot-checks quoted: `missing_criteria -> required @ []`; `confidence_below_zero ->
  minimum @ ['verdict','confidence']`; `unknown_check_type -> oneOf @ ['criteria',0,'check']`;
  `malformed_criterion_id -> pattern @ ['criteria',0,'id']`; `malformed_approved_dataset_id ->
  pattern @ ['verdict','approved_datasets',0]`; `unknown_architect_decision -> enum @
  ['architect_decision','decision']`.
* **Falsification both ways still holds** (same replay, section C): new valid REQUEST vs
  BASE `b8f8474` -> `additionalProperties @ [] :: 'criteria' was unexpected`; new valid
  RECORD vs BASE -> `'architect_decision' was unexpected`; new fixtures vs EVOLVED ->
  ACCEPTED; base-style REQUEST vs EVOLVED -> `'criteria' is a required property`;
  base-style RECORD vs EVOLVED -> `'confidence' is a required property`; base-style
  REQUEST/RECORD vs BASE -> ACCEPTED (old shape legal). Identical to iteration 1.
* **Doc examples still extracted-and-validated from the real markdown**: §2 request and
  §6 record both parse and validate; `doc_record['handoff'] == doc_request` -> True;
  `doc record == fixture record` -> False (it is a sibling variant, as the new §6 text
  says).
* **Exact-0.75 boundary pin intact**: `VALID_RECORD['verdict']['confidence'] == 0.75 ==
  CONFIDENCE_GATE` -> True, `outcome == 'pass-to-architect'`; `test_record_fixture_sits_exactly_on_the_gate`
  unchanged.
* **No existing test weakened, deleted, skipped or made vacuous.** Unified diff of
  `tests/test_schemas.py` against the iteration-1 copy shows **only**: (i) one added
  fixture load line, (ii) the `_all_valid_records()` set extension, (iii) **6 new test
  functions**. `iteration-1 test functions: 19 -> iteration-2: 25`, `removed: NONE`,
  `added: [test_below_gate_record_fixture_validates, test_below_gate_record_embeds_a_valid_request,
  test_below_gate_record_sits_below_the_gate, test_below_gate_terminal_routes_are_legal,
  test_architect_decision_enum_is_owner_vocabulary, test_return_for_archival_variant_validates]`.
  `skip/xfail markers: NONE`; `except-swallow: NONE`; `tests/` did not exist at base
  `b8f8474`, so no pre-existing test could be weakened.
* **Test census reconciles with the coder's claim**: 47 collected = 24 `*_negative_cases`
  + 2 doc-example + 8 positive/fixture + 13 semantic (9 iteration-1 + 4 new) = **47**.

### 4.7 Item 7 — fences — **PASS**

The 9 fenced paths, compared against the **iteration-1** state. For the five files that
have an iteration-1 sandbox copy (the iteration-1 mutation sandbox holds pristine copies
of the iteration-1 tree), sha256 is identical:

```text
schemas/attempt_record.schema.json           iter1=ce6c513940f0c52c now=ce6c513940f0c52c  IDENTICAL to iter1
schemas/harvest_request.schema.json          iter1=075f28e74a97603d now=075f28e74a97603d  IDENTICAL to iter1
pyproject.toml                               iter1=0a8a1681b1141d66 now=0a8a1681b1141d66  IDENTICAL to iter1
tests/fixtures/valid_attempt_record.json     iter1=99983df65260e0da now=99983df65260e0da  IDENTICAL to iter1
tests/fixtures/valid_request.json            iter1=e1b94110d43a6dfb now=e1b94110d43a6dfb  IDENTICAL to iter1
```

`.github/workflows/ci.yml` has no iteration-1 sandbox copy; it is verified by **size +
mtime + hash**: size **416 bytes** — exactly the byte count recorded in my iteration-1
report §5 — and mtime `2026-12-11T19:28:30`, i.e. inside the **iteration-1** work
window, while every iteration-2 deliverable carries an mtime of `19:46:54`-`19:50:50`.
sha256 `b4f73330e06271f1b2b33da312d295b22d01550828a5c2503c94932d089caa85`.

`README.md`, `LICENSE`, `.gitattributes`: `git diff --stat b8f8474 -- README.md LICENSE
.gitattributes` -> `''` (empty); sha256 identical to `b8f8474`
(`README.md 7b9aed8f...`, `LICENSE 1eb85fc9...`, `.gitattributes 0a84e88e...`).

**Iteration-1 evidence untouched**: 121 files under `qa_qc/reports/CA-SCHEMA-1_iter1_evidence/`
plus the two iteration-1 reports; newest mtime among them = **2026-12-11T19:41:53**,
i.e. *before* the first iteration-2 write (`docs/HARVEST_HANDOFF.md` at 19:46:54).
Aggregate sha256 of the sorted (path, sha256) list =
`350fa1ee7cffd043b900a2fe3bd315457a82fadef57201d27dc220194d866291` (recorded for the
next iteration). I did not write to any iteration-1 artefact; the iteration-1 probe
replays were executed with output redirected into **my** evidence dir.
### 4.8 Item 8 — truthfulness sweep of the entire iteration-2 diff — **PASS**

I read the complete iteration-2 diff (docs + tests + fixture + `.gitignore`) line by line.
Every new sentence is true and sourced:

* §4.1 gate block + prose + rule (d) bullet — one rule, matching the pin and
  `CONTRACT.md` §9b/§9d. **True.**
* "At confidence ≥ 0.75 the route to `pass-to-architect` is **unconditional** (owner
  rule, `CONTRACT.md` §9b/§9d)." — §9b's flow has no exception branch above the gate and
  §9d states the same; §7.3's note calls the gate "an owner rule (`CONTRACT.md` §9b/§9d),
  not a tunable request field". **True.**
* "This is the one rule (d), stated here and pinned by `test_gate_routes_records`." —
  `test_gate_routes_records` does enforce both branches. **True.**
* Protocol enumeration — **true** (§4.4c above).
* §6 companion-fixtures paragraph — **true** (§4.4a above); the below-gate pointer
  ("confidence 0.5, outcome `refine`, §4.1d") matches the fixture and rule (d) exists.
* CONTRACT §9b marker — **true**, history preserved.
* Test comments: "Mirror of the boundary pin for the < branch (FAILURE 2): rule (d)'s
  below-gate direction is exercised on real data, not a dead branch." — **true** (the
  branch now fires on the below-gate fixture; M6 proves it).
  "RC3 / iter-1 M8: pin the schema enum ITSELF, not a hard-coded set — narrowing it to
  ["submit"] must fail this suite." — **true** (M8 re-run: 2 failures).
  "4.1d (option B, owner ruling 2026-12-11): exhausted/blocked are terminal routes only
  BELOW the gate." — the *rule* is true; see FLAG 1 for the attribution nuance.
* Below-gate fixture prose (`verdict.reason`, evidence strings) — arithmetic verified
  against the fixture's own counters (§4.2); the C-04 reason ("cannot be proven until
  EXEC-1 lands") matches `CONTRACT.md` §9c/§9d (EXEC-1 queued, not built).
* **No probe-specific special-casing**: the doc-pinning tests read the real markdown
  (heading anchor -> jsonc fence -> comment strip -> JSON parse); the semantic tests
  iterate `_all_valid_records()`, so fixture and doc example are checked by the same
  assertions; the below-gate fixture is independently schema-validated and
  semantically checked. No `except` swallow, no `skip`, no hard-coded fixture identity
  used as a stand-in for the doc.
* **Issuer-defect note**: the architect recorded the S5(d) ambiguity as an issuer defect
  in `handoffs/CA-SCHEMA-1_coder_handoff_iter2.md` §3.1; the repo carries the *corrected*
  rule and does not restate the defect history. No repo sentence mischaracterises it;
  the only references are the internal cycle markers "(FAILURE 2)" and "option B" in test
  comments (accurate).
* **Coder report fidelity**: the block reproduced verbatim in `handoffs/CA-SCHEMA-1_qaqc_handoff_iter2.md`
  §3 is **byte-for-byte identical** to `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md`
  (18 519 chars each, unified diff = 0 lines). Every line reference in the coder's report
  that I checked resolves exactly (`:99`, `:118`, `:122`, `:270-276`, `:285`, `:294`,
  `:326-330`, `:333-345`, doc `:198-209`, `:211-216`, `:226-228`, `:251-257`,
  `CONTRACT.md :223-227`, `:228`).

---

## 5. Scope / byte-identity / EOL / coverage

**Scope.** `git status --porcelain` -> 4 modified (`docs/CONTRACT.md`,
`docs/HARVEST_HANDOFF.md`, `schemas/attempt_record.schema.json`,
`schemas/harvest_request.schema.json`) and 5 untracked top-level entries
(`.github/`, `.gitignore`, `pyproject.toml`, `qa_qc/`, `tests/`). The non-evidence
untracked file set is exactly the declared iteration-2 set:

```text
?? .github/workflows/ci.yml
?? .gitignore
?? pyproject.toml
?? tests/fixtures/valid_attempt_record.json
?? tests/fixtures/valid_attempt_record_below_gate.json
?? tests/fixtures/valid_request.json
?? tests/test_schemas.py
```

plus `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md` and
`qa_qc/reports/CA-SCHEMA-1_iter2_evidence/**` (coder) and
`qa_qc/reports/CA-SCHEMA-1_iter2_qa.md` + `qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence/**`
(mine). **No scope drift.** No commit was made (`git log` head is still the architect's
`4cf61b5`).

**EOL / byte scan** (CR byte-scan, UTF-8, BOM, LF terminator) of every iteration-2
new-or-modified file:

```text
docs/HARVEST_HANDOFF.md                                      16634 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
docs/CONTRACT.md                                             17283 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
tests/test_schemas.py                                        14726 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
tests/fixtures/valid_attempt_record_below_gate.json           4304 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
.gitignore                                                      46 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
qa_qc/reports/CA-SCHEMA-1_iter2_coder.md                     18655 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.py    2473 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.out.txt 4542 bytes  CR=0  utf8=ok  BOM=no  LF-end=yes
```

**Harvester repo untouched (read-only).** `git -C "C:\Git\Dataset Harvester" status
--porcelain` -> **0 lines**; HEAD `4342841`. The owner-decision entry
`## OWNER DECISION — the two §8.1 blockers resolved; next line queued — 2026-12-11` is
still present in `qa_qc/cycle_log.md` (read-only check), so `CONTRACT.md` §9d's
attribution remains sourced.

**Coverage.** 47 tests collected: 8 positive/fixture + 2 doc-example + 24 keyword- and
path-anchored negatives + 13 semantic (9 iteration-1 + 4 new). Every iteration-1
acceptance (S1–S10) still holds: the schemas are **byte-identical** to the iteration-1
state (fence above), so S1/S2 cannot have regressed; the docs still carry the §2/§6
machine-validated examples, the dated §9 decision records, and the (a)–(f) protocol
rules.

---

## 6. Falsification / mutation summary (my own runs, on copies)

| Probe | Result |
|---|---|
| honest control copy (unmutated) | **47 passed**, exit 0 |
| M6-class (below-gate branch inverted) | **exit 1 — 1 failed, 46 passed** (`test_gate_routes_records`: `assert 'refine' == 'pass-to-architect'`) — CAUGHT (iteration 1: uncaught) |
| M8-class (decision enum -> `["submit"]`) | **exit 1 — 2 failed, 45 passed** (enum pin + `return-for-archival` ValidationError) — CAUGHT (iteration 1: uncaught) |
| 24 negatives vs evolved schemas | **24/24 REJECT**, expected keyword **and** path present (`anchor-ok = True` for all 24) |
| new fixtures vs BASE `b8f8474` schemas | REJECTED (`'criteria' was unexpected` / `'architect_decision' was unexpected`) |
| new fixtures vs EVOLVED schemas | ACCEPTED (correct) |
| base-style request/record vs EVOLVED | REJECTED (`'criteria' is a required property` / `'confidence' is a required property`) |
| base-style request/record vs BASE | ACCEPTED (old shape was legal) |

---

## 7. Failures

**None.** No numbered FAILURES. All five prior items are CLOSED per their acceptance
tests, the mandatory battery is green, there is no scope drift, no fence violation, no
EOL violation, no weakened test, and no false canonical sentence in the iteration-2 diff.
---

## 8. Flags for the auditor (non-blocking, explicitly not failures)

1. **Attribution nuance in a test comment.** `tests/test_schemas.py:295` labels the
   rule "(option B, owner ruling 2026-12-11)". The *rule* is correct and matches
   `CONTRACT.md` §9b/§9d and §4.1's own heading "(owner rule, 2026-12-11)". Strictly,
   the option-B *scoping* of `exhausted`/`blocked` is the **architect's adjudication**
   of the owner rule (recorded as an issuer defect in
   `handoffs/CA-SCHEMA-1_coder_handoff_iter2.md` §3.1), not itself a fresh human-owner
   decision. The comment is defensible as it stands; if the auditor wants the chain of
   provenance exact, the comment could say "option B (architect adjudication of the
   owner rule, 2026-12-11)". No canonical contract sentence is affected.
2. **Rule (d) is now stated in three places in §4.1** (gate block `:198-203`, prose
   `:205-209`, bullet (d) `:226-228`). All three are mutually consistent today and the
   prose explicitly announces "This is the one rule (d)", but a future edit must move
   all three together. M6-class (below-gate direction) and M7-class (above-gate
   direction) coverage both hold; the doc text itself is still unpinned by a test that
   reads it, so a future doc-only edit could in principle drift from the pin without
   the suite noticing.
3. **`approved_datasets` package-membership is still not machine-checkable**
   (carried over from iteration-1 flag 4): the record schema carries no list of the
   returned package's datasets, so rule (e)'s "from the returned package" half is
   documentation-only; only the spelling half is pinned. The new below-gate fixture
   names `kaggle:some-org/py-drills`, which matches the request's own kaggle pin.
4. **`acceptance` vs `criteria` thresholds in the new fixture** (carried-over flag 6):
   the below-gate fixture declares `acceptance.min_new_rows = 250` and
   `criteria C-01 min_new_rows = 250` (identical here), but the fixture's *record*
   `measured.new_rows = 143` fails the criterion — consistent with the "criteria is
   authoritative" statement and with the record's `verdict.reason`.
5. **`approved_datasets` pattern remains S2-verbatim** and cannot enforce a lowercase HF
   `org/name` nor reject a namespaced `HF:org/name` (carried-over flag 8; correct as
   specified).
6. **CI on a GitHub-hosted runner** — still ASSERTED, not executed (no push;
   `.github/workflows/ci.yml` fenced and byte-unchanged at 416 bytes). The three CI steps
   were replayed locally in iteration 1 in a clean Python 3.14 venv; iteration 2 changed
   no CI-relevant file.
7. **Stale hard-coded conclusions inside the iteration-1 probe scripts.**
   `qa_qc/reports/CA-SCHEMA-1_iter1_evidence/probe_semantics.py` prints hard-coded
   sentences ("=> the 'confidence < 0.75' branch … is exercised by NO record" and "=> doc
   says exhausted/blocked are terminal 'regardless of confidence'"). Both strings are
   now **false** because the iter-2 state changed; the probe's *measurements* (the DOC
   lines it prints, the confidence values) are correct and are what I relied on. I did
   not modify the iteration-1 evidence (fence). My own `probe_iter2.py` §3/§4b supersedes
   it. No task-file consequence — noted so a future reader does not misread the stale
   literals.
8. **Chronology note on the coder's §7 diff-stat.** The coder reported
   `git diff --stat 966398a` without the `handoffs/CA-SCHEMA-1_qaqc_handoff_iter2.md` row
   because the architect's QAQC handoff commit (`4cf61b5`) was created *after* the
   coder's report was written. My measured diff-stat (quoted in §2) includes that row.
   The coder's numbers are otherwise identical; this is not an overclaim.

---

## 9. === HANDOFF RETURN ===

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 2)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 966398a
HEAD_AT_RETURN: 4cf61b5
TREE_AT_RETURN: 4 modified, 171 untracked (36 of them are my own qa_qc/reports/CA-SCHEMA-1_iter2_qa_evidence/** + this report; the task deliverables are 7 untracked files + the coder's iteration-2 report and evidence dir)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter2_qa.md
BATTERY:
  pytest:           PASS 47 passed in 0.36s (re-run 47 passed in 0.35s), exit 0
  pyflakes:         PASS exit 0 (no output)
  schemas-compile:  PASS "schemas compile", exit 0
  scope:            CLEAN — 4 modified + the declared untracked set; no coder commit (HEAD still 4cf61b5)
  byte-identity:    CLEAN — 9/9 fenced files unchanged vs the iteration-1 state (5 sha256-identical to the iteration-1 sandbox copies, ci.yml 416 bytes/mtime 19:28:30, README/LICENSE/.gitattributes sha256-identical to b8f8474); iteration-1 evidence untouched (newest mtime 19:41:53 < first iteration-2 write 19:46:54)
  eol:              CLEAN — CR=0, UTF-8, no BOM, LF-terminated in all 8 iteration-2 new/modified files
PRIOR_ITEMS:
  - FAILURE 1    CLOSED — "regardless of confidence" = 0 hits in both docs; §4.1 :198-203/:205-209 and rule (d) :226-228 state ONE rule (gate unconditional at >= 0.75; exhausted/blocked terminal only below the gate); test_gate_routes_records body byte-identical to iteration 1; the 0.75+exhausted case is rejected by the pin and no longer doc-permitted
  - FAILURE 2    CLOSED — tests/fixtures/valid_attempt_record_below_gate.json (confidence 0.5 = 2/4, outcome refine, rules (a)-(f) + arithmetic + EXEC-1 evidence all verified) flows through _all_valid_records (tests/test_schemas.py:99); branch coverage now {GE, LT}; my own M6-class mutation on a COPY: "FAILED tests\test_schemas.py::test_gate_routes_records - AssertionError: assert 'refine' == 'pass-to-architect'" / "1 failed, 46 passed" (honest control copy: 47 passed, exit 0)
  - RC3          CLOSED — test_architect_decision_enum_is_owner_vocabulary (:326-330) reads the SCHEMA enum; test_return_for_archival_variant_validates (:333-345) validates the second ruling; my own M8-class mutation on a COPY: "2 failed, 45 passed" — enum pin "assert {'submit'} == {'return-for-...al', 'submit'}" + "ValidationError: 'return-for-archival' is not one of ['submit']"
  - RC4          CLOSED — (a) §6 :251-257 "companion fixtures ... sibling variant ... not a byte-for-byte mirror" (verified true: request_id/package/timestamps differ), "machine-readable mirror" = 0 hits; (b) CONTRACT.md :223-227 marker extended over the surviving sentence (:228, preserved) and its table (:230-234, preserved); (c) §4.1 :211-216 enumeration now lists (a),(b),(d),(e) + the (f) precondition and notes (f)'s vocabulary is schema-expressed via the enum — accuracy verified against the schema (no if/then/allOf/oneOf/dependentSchemas/anyOf/not constructs)
  - RC5          CLOSED — .gitignore (46 bytes, CR=0): __pycache__/, *.pyc, .pytest_cache/, *.egg-info/; after several pytest runs git status --porcelain -uall lists 0 .pyc/__pycache__/.pytest_cache/egg-info lines; git check-ignore -v confirms all four patterns
FIRSTHAND:
  - 1 FAILURE 1 closure   PASS — one rule (d) in doc and pin; 0 hits for the contradicted sentence; pin body unchanged since iteration 1; 0.75+exhausted rejected by the pin, not doc-permitted
  - 2 FAILURE 2 closure   PASS — below-gate fixture satisfies (a)-(f) + arithmetic; branch coverage {GE, LT}; M6-class mutation re-run on a copy FAILS (1 failed, 46 passed) quoted
  - 3 RC3                 PASS — enum pin reads the schema enum; return-for-archival variant validates; M8-class mutation re-run on a copy FAILS (2 failed, 45 passed) quoted
  - 4 RC4                 PASS — (a) mirror claim gone and the replacement claim is true; (b) marker covers the surviving sentence and its table, history preserved; (c) enumeration accurate vs the schema
  - 5 RC5                 PASS — .gitignore has the four patterns; a pytest run leaves no untracked .pyc noise
  - 6 no regression       PASS — all 24 negatives re-verified keyword+path anchored and non-vacuous (unmodified iteration-1 probe replayed: "failing to reject / anchor: NONE"); falsification both ways unchanged; doc examples still extracted-and-validated; exact-0.75 pin intact; tests/test_schemas.py diff vs iteration 1 = set extension + 6 new tests only (removed: NONE, no skip/xfail, no except-swallow)
  - 7 fences              PASS — 9/9 fenced files byte-identical to the iteration-1 state; iteration-1 evidence untouched (mtimes and aggregate sha256 recorded); harvester 0 dirty lines, HEAD 4342841
  - 8 truthfulness sweep  PASS — every new sentence verified true; no unsourced claim; the iteration-2 coder report is byte-identical to the copy embedded in the QAQC handoff (diff = 0 lines) and every line reference I checked resolves exactly
FLAGS_FOR_AUDITOR:
  - test comment "4.1d (option B, owner ruling 2026-12-11)" attributes the option-B scoping to the owner; it is the architect's adjudication of the owner rule (issuer defect recorded in the iter-2 handoff §3.1) — defensible as written, but could be phrased "architect adjudication of the owner rule" for exact provenance
  - rule (d) is now stated in three consistent places inside §4.1 (:198-203, :205-209, :226-228); the doc text itself is still unpinned by a test, so a future doc-only edit could drift from the pin
  - rule (e) package-membership still not machine-checkable (carried over from iteration-1 flag 4); only the spelling half is pinned
  - acceptance/criteria thresholds and the approved_datasets pattern caveats carried over from iteration-1 flags 6 and 8
  - CI on a GitHub-hosted runner — ASSERTED (no push); ci.yml fenced and byte-unchanged
  - the iteration-1 probe_semantics.py still prints two hard-coded conclusion strings that iteration 2 made false ("branch exercised by NO record", "regardless of confidence"); its measurements are correct, my probe_iter2.py supersedes it, and the iteration-1 evidence was deliberately NOT edited (fence)
  - the coder's §7 diff-stat omits the qaqc_handoff_iter2 row only because that architect commit post-dates the coder's report; my measured diff-stat (quoted in §2) includes it — chronology, not an overclaim
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (not executed; no push; file fenced byte-unchanged)
VERDICT: PASS
=== END RETURN ===