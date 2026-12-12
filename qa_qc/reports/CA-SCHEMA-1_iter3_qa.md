# CA-SCHEMA-1 iteration 3 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3: auditor REJECT fixes) |
| Role | QAQC (independent verifier; different model family from the coder — MiniMax M3.1 Flash vs Qwen3.8 Flash) |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` (Corpus Architect, **not** the harvester) |
| BASE_COMMIT | `6205227` (recorded handoff base) |
| HEAD at return | `38c2695` (`git rev-parse --short HEAD`) |
| Tree at return | 4 modified, 5 untracked top-level entries (360 untracked with `-uall`; all but the declared task set are prior evidence sandboxes) |
| Date | 2026-12-11 |
| Platform | Windows / PowerShell 5.1, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0 |
| Verdict | **PASS** — 0 failures; RC1, RC2, RC3, RC4, RC5, RC6 all CLOSED |
| Evidence dir | `qa_qc/reports/CA-SCHEMA-1_iter3_qa_evidence/` (probes + raw outputs + mutation sandbox + iteration-2 baseline copy) |

**Scope of my own writes:** only `qa_qc/reports/CA-SCHEMA-1_iter3_qa_evidence/**` and this
report. No schema, doc, test, config or fixture was modified; no commit was made. Every
mutation was applied to a **copy** inside my evidence dir. The prior iteration-1/2/audit
evidence directories were **read** (one probe file was *copied* out and replayed against
the current tree) and were not written to.

**One process note (disclosed for the record):** while writing this report, a single
`[System.IO.File]::WriteAllText` call with a *relative* path resolved against the PowerShell
host's .NET working directory rather than the Corpus Architect tree and created
`C:\Git\Dataset Harvester\qa_qc\reports\CA-SCHEMA-1_iter3_qa.md` (6 990 bytes, a partial
copy of this report). It was detected in the same session and deleted; the harvester's
`git status --porcelain` is **0 lines** again and its HEAD is still `4342841`, so no
harvester file was modified and none was left behind. All of my other writes used absolute
paths. See FLAG 10.

---

## 2. Mandatory battery (observed by me)

```text
$ python -m pytest tests -q
...........................................................              [100%]
59 passed in 0.35s                      (first run)
59 passed in 0.39s                      (re-run at report time)
PYTEST_EXIT=0

$ python -m pyflakes tests
PYFLAKES_EXIT=0                          (no output)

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
GIT_EXIT=0

$ git rev-parse --short HEAD
38c2695
```

All four battery items match the architect's dispatch observation (59 passed, pyflakes 0,
schemas compile, status shape unchanged) **and** the coder's report. CR = 0 in every
iteration-3 new/modified task file (§3.8).

---

## 3. Firsthand checks (handoff §5, items 1–9)

### 3.1 Item 1 — RC1 closure: `accept` retired, the bypass is closed at the schema — **PASS**

**The enum** (my own load of `schemas/attempt_record.schema.json`):

```text
enum         : ['refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
count        : 5
'accept' in? : False
exact 5 set  : True
architect_decision enum: ['submit', 'return-for-archival']
verdict required: ['accepted', 'decided_at', 'confidence', 'criteria_results', 'approved_datasets']
```

**The auditor's exact probe shape, constructed by me** (`probe_rc1_rc2.out.txt` §B):

```text
confidence 1.0 + outcome 'accept' -> errors: 1
  keyword='enum' path=('outcome',) msg='accept' is not one of ['refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
anchored at keyword enum @ ['outcome']: True
  confidence=0.0   outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
  confidence=0.5   outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
  confidence=0.74  outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
  confidence=0.75  outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
  confidence=0.9   outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
  confidence=1.0   outcome=accept -> rejected_by_enum_at_outcome=True (errors=1)
```

The bypass class is closed **at the schema**, at every confidence — not routed around.

**Named rejected negative.** The unmodified iteration-1 probe, replayed against the
current tree (`probe_nonvacuity_iter1_replay.out.txt` §B/§D):

```text
outcome_accept_retired            REJECT  reject  True  enum @ ['outcome'] :: 'accept' is not one of ['refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
outcome_accept_at_full_confidence  REJECT  reject  True  enum @ ['outcome'] :: 'accept' is not one of ['refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
request negatives failing to reject / anchor: NONE
record  negatives failing to reject / anchor: NONE
counts: request negatives = 11  record negatives = 15  total = 26
```

**The enum pin** `test_outcome_enum_has_retired_accept` (`tests/test_schemas.py:514-521`)
reads the **schema** enum, asserts `"accept" not in enum`, `set(enum) == GATE_OUTCOMES` and
`len(enum) == len(set(enum)) == 5` — it fails on a widening *and* on a narrowing.

**The §4.1 vocabulary line + dated retirement note** (`docs/HARVEST_HANDOFF.md:214-227`),
pinned against the schema, not a literal (`tests/test_schemas.py:524-535`): the expected
line is **derived from the schema enum**, so prose and schema cannot drift apart in either
direction. My independent checks: vocabulary line present (derived from the schema enum):
True; dated retirement note present: True; note names the `architect_decision.decision:
"submit"` ruling: True; note distinguishes generic English in `CONTRACT.md`: True.

**The §6 enum comment is swept** (`docs/HARVEST_HANDOFF.md:387`):

```text
"outcome": "pass-to-architect",          // refine | request-more | exhausted | blocked | pass-to-architect  (accept retired 2026-12-11, §4.1)
```

**Doc sweep.** Every standalone `accept` in `docs/HARVEST_HANDOFF.md` (my own scan):
`:217`, `:221`, `:226` (the retirement note), `:234` (generic English, "cannot accept what
the harvester refused to export"), `:387` (the swept §6 comment). `docs/CONTRACT.md`
carries no outcome-enum listing (only §1 item 5 `:24`, §3 `:67`, §4.5 `:92`, `:149`
responsibility prose and the `{accept: bool}` LLM-verdict row `:232`) — consistent with
the architect's ratification (FLAG 1). `docs/CONTRACT.md` is **byte-identical** to the
iteration-2 state (`92b76a315d160098`), so it was not touched in iteration 3.

**M-accept re-run on MY OWN COPY** (`probe_mutations_iter3.out.txt`):

```text
VARIANT honest_control: exit=0
  59 passed in 0.41s
VARIANT M_accept: exit=1
  4 failed, 55 passed in 0.56s
    FAILED tests/test_schemas.py::test_record_negative_cases[outcome_accept_retired]
    FAILED tests/test_schemas.py::test_record_negative_cases[outcome_accept_at_full_confidence]
    FAILED tests/test_schemas.py::test_outcome_enum_has_retired_accept - Assertio...
    FAILED tests/test_schemas.py::test_handoff_doc_documents_the_outcome_enum - A...
```

Same counts as the architect's and the coder's re-runs. **RC1 = CLOSED.**
### 3.2 Item 2 — RC2 closure: rule (d)'s normative prose is pinned — **PASS**

**Inverse phrases absent from BOTH docs** (my own sweep):

```text
HARVEST_HANDOFF.md: regardless of confidence=0, irrespective of confidence=0, independent of confidence=0, no matter the confidence=0
CONTRACT.md:        regardless of confidence=0, irrespective of confidence=0, independent of confidence=0, no matter the confidence=0
```

**The gate-routing fenced block, extracted independently** (`probe_rc1_rc2.out.txt` §H —
my own extractor, not the test module's):

```text
fenced blocks in 4.1: 1
gate blocks (contains 0.75 and ->): 1
   |confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
   |                                                          submit | return-for-archival
   |confidence <  0.75  ->  refine or request-more, with exhausted/blocked
   |                        as terminal routes when neither is viable
GE segment: confidence >= 0.75 -> outcome "pass-to-architect" -> primary architect rules: submit | return-for-archival
LT segment: confidence < 0.75 -> refine or request-more, with exhausted/blocked as terminal routes when neither is viable
GE has pass-to-architect: True | GE has submit + return-for-archival: True
GE rival 'refine' absent: True | 'request-more': True | 'exhausted': True | 'blocked': True | 'accept': True
LT has 'refine': True | 'request-more': True | 'exhausted': True | 'blocked': True
LT lacks pass-to-architect: True
```

**Prose statements pinned** (`tests/test_schemas.py:554-562`): all four normative fragments
present, and `doc.count("this is the one rule (d)") == 1` (my check: 1).

**M-prose re-run on MY OWN COPY** — the auditor's own mutation, `**below the gate**` →
`**regardless of confidence**`:

```text
VARIANT M_prose: exit=1
  2 failed, 57 passed in 0.58s
    FAILED tests/test_schemas.py::test_handoff_doc_rule_d_prose_states_the_one_rule
    FAILED tests/test_schemas.py::test_handoff_docs_carry_no_inverse_gate_route
```

Iteration 2 reported this mutation as **uncaught** (47 passed) — auditor finding F2. **Now
caught by two independent tests.** **RC2 = CLOSED.**

**M-route (extra, on my copy)** — `confidence >= 0.75 -> outcome "refine"`:

```text
VARIANT M_route: exit=1
  1 failed, 58 passed in 0.59s
    FAILED tests/test_schemas.py::test_handoff_doc_gate_block_routes_the_gate - a...
```

**M-ws (the "whitespace-tolerant" claim, positive direction)** — the gate block re-wrapped
with different spacing/line breaks: **59 passed, exit 0**. The pin tolerates re-wrapping
while still failing on a changed route — the claimed behaviour holds in both directions.

### 3.3 Item 3 — RC3: `submit` ⇒ ≥ 1 approved dataset — **PASS**

Doc (`docs/HARVEST_HANDOFF.md:263-268`, rule (f)): "a **`submit`** ruling names **at least
one** approved dataset — `approved_datasets: []` is coherent only with
`return-for-archival`"; also carried in the protocol enumeration (`:240-244`).

My own check (`probe_rc3_rc6_regression.out.txt` §RC3):

```text
submit rulings in the valid record set: ['REQ-2026-12-11-001', 'REQ-2026-12-09-001']
non-vacuous (>=1 submission): True
  REQ-2026-12-11-001 decision=submit approved=2 -> coherent=True
  REQ-2026-12-11-002 decision=None approved=1 -> coherent=True
  REQ-2026-12-09-001 decision=submit approved=1 -> coherent=True
constructed submit+[] schema-valid: True
constructed submit+[] semantic predicate: False
return-for-archival keeps [] coherent: True
```

The constructed `submit` + `[]` variant is **schema-legal** and **semantically failing**,
exactly as RC3 requires (the schema has no conditional keywords — I walked the whole
schema's key set: no `if/then/else/allOf/oneOf/anyOf/not/dependentSchemas`).
**RC3 = CLOSED.**

### 3.4 Item 4 — RC4: the verdict triple — **PASS**

Doc `docs/HARVEST_HANDOFF.md:229-238` defines the triple (measure / suitability judgement /
routing) and states `accepted == (confidence >= 0.75)`. My own measurement on the valid
record set:

```text
REQ-2026-12-11-001     confidence=0.75  accepted=True  outcome=pass-to-architect  accepted==(conf>=0.75): True
REQ-2026-12-11-002     confidence=0.5   accepted=False outcome=refine             accepted==(conf>=0.75): True
REQ-2026-12-09-001     confidence=0.75  accepted=True  outcome=pass-to-architect  accepted==(conf>=0.75): True
below-gate fixture accepted is False: True
```

The pin is load-bearing — **M-triple** (predicate neutered to `True`): `exit=1 — 1 failed,
58 passed` (`test_accepted_equals_the_gate_judgement`). **RC4 = CLOSED.**

### 3.5 Item 5 — RC5: provenance comment — **PASS**

`tests/test_schemas.py:446` reads exactly `# 4.1d (option B, architect adjudication of the
owner rule, 2026-12-11):`; the old string `owner ruling` has **0 occurrences** in the file.
Raw diff of that test against the iteration-2 copy (comment lines only, see §3.7):

```text
-    # 4.1d (option B, owner ruling 2026-12-11): exhausted/blocked are terminal
-    # routes only BELOW the gate. At/above it the pass-to-architect route is
-    # unconditional - see test_gate_routes_records, which has no exception there.
+    # 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):
+    # exhausted/blocked are terminal routes only BELOW the gate. At/above it the
+    # pass-to-architect route is unconditional - see test_gate_routes_records,
+    # which has no exception there.
```

Assertions unchanged (AST-identical, §3.7). **RC5 = CLOSED.**

### 3.6 Item 6 — RC6: acceptance vs criteria duality — **PASS**

`tests/fixtures/valid_attempt_record_below_gate.json` (my own read + computation):

```text
acceptance: {'min_new_rows': 150, 'max_dup_ratio': 0.6, 'require_providers': ['huggingface', 'kaggle']}
criteria  : C-01 min_new_rows 200 | C-02 max_dup_ratio 0.5 | C-03 providers | C-04 min_test_pass_rate 0.9
measured  : {'new_rows': 175, 'dup_ratio': 0.194, 'providers': ['huggingface', 'kaggle']}
acceptance.min_new_rows != C-01.value: True
acceptance.max_dup_ratio != C-02.value: True
acceptance floor met (measured 175 >= 150): True
criteria bar missed (measured 175 < 200): True
dup chain (0.194 <= 0.5 <= 0.6): True
satisfied vector: [False, True, True, False]
confidence == satisfied/declared: True
outcome: refine | accepted: False
evidence arithmetic: 144+31 = 175 (measured 175)
evidence arithmetic: 42/(42+175) = 0.193548 -> rounds to 0.194 (measured 0.194)
embedded request validates: True
doc section 6 pointer states the duality: True
```

The fixture's own evidence strings, the counters and the §6 pointer (`docs/HARVEST_HANDOFF.md:290-294`,
"clears `acceptance` at 150 rows but misses criterion C-01 at 200") are all mutually
consistent. **RC6 = CLOSED.**
### 3.7 Item 7 — no regression — **PASS**

**Every iteration-2 test id survives.** I copied the iteration-2 baseline tree out of my own
iteration-2 evidence (prior evidence untouched) and collected both trees:

```text
iter2 unique ids: 47  iter3 unique ids: 59
iteration-2 ids MISSING from iteration-3: (none)  => all iteration-2 test ids survive
iteration-3 NEW ids (12): test_accepted_equals_the_gate_judgement,
  test_below_gate_fixture_exercises_the_acceptance_criteria_duality,
  test_gate_routing_predicate_rejects_the_bypass_shapes,
  test_handoff_doc_documents_the_outcome_enum, test_handoff_doc_gate_block_routes_the_gate,
  test_handoff_doc_rule_d_prose_states_the_one_rule, test_handoff_docs_carry_no_inverse_gate_route,
  test_outcome_enum_has_retired_accept, test_record_negative_cases[outcome_accept_at_full_confidence],
  test_record_negative_cases[outcome_accept_retired],
  test_submit_rules_name_at_least_one_approved_dataset,
  test_submit_with_no_approvals_fails_the_semantic_check
```

**The 47 prior tests are unweakened.** AST comparison of the iteration-2 test file against
the current one (comments are invisible to the AST, so AST-equality proves the *code* is
unchanged):

```text
iteration-2 test functions: 32 -> iteration-3: 50
removed: NONE
changed (AST-inequivalent): NONE
added  : 18 (8 helpers + 10 test functions)
skip/xfail markers: 0
'except' occurrences in code: ['# which has no exception there.']   (a comment, not code)
assert count: 62 (iter-2: 26 )
```

The coder's two "comment-only" claims, verified by **reading the raw diffs**
(`diff_two_touched_tests.txt`): `test_approved_datasets_allow_empty` gained a 3-line
comment; `test_below_gate_terminal_routes_are_legal` gained the RC5 reword. Both changes
are comment lines only — **verified true**.

**All 26 negatives still keyword- AND path-anchored and non-vacuous** (the unmodified
iteration-1 probe, replayed against the current tree): "request negatives failing to reject
/ anchor: NONE", "record negatives failing to reject / anchor: NONE" (§3.1 above) — all 26
checked, not the ≥ 5 spot-check minimum.

**Falsification both ways still holds** (same replay, section C):

```text
new valid REQUEST vs BASE request schema: additionalProperties @ [] :: 'criteria' was unexpected
new valid RECORD  vs BASE record  schema: additionalProperties @ [] :: 'architect_decision' was unexpected
new valid REQUEST vs EVOLVED request schema: ACCEPTED (correct)
new valid RECORD  vs EVOLVED record  schema: ACCEPTED (correct)
base-style RECORD vs EVOLVED record schema: required @ ['verdict'] :: 'confidence' is a required property
base-style RECORD vs BASE record  schema: ACCEPTED (correct)
base-style REQUEST vs EVOLVED request schema: required @ [] :: 'criteria' is a required property
base-style REQUEST vs BASE request  schema: ACCEPTED (correct)
```

**Doc examples are still extracted from the real markdown and validated** (my own
extractor, `_strip_jsonc` re-implemented):

```text
doc request example validates: True
doc record example validates: True
doc record handoff == doc request: True
doc record != fixture record (sibling variant): True
```

**Exact-0.75 boundary intact, both gate branches exercised:**

```text
VALID_RECORD confidence == 0.75 == GATE: True | outcome: pass-to-architect
BELOW confidence < GATE: True | outcome: refine
doc example confidence >= GATE: True | outcome: pass-to-architect
branches exercised: ['GE', 'LT']
```

**The new tests fail against the pre-fix state.** I ran the **iteration-3 test file**
against the **iteration-2 (pre-fix) code state** (a copy; the dirty task tree was never
touched, no `git stash`):

```text
5 failed, 54 passed in 0.61s
FAILED ...::test_record_negative_cases[outcome_accept_retired]
FAILED ...::test_record_negative_cases[outcome_accept_at_full_confidence]
FAILED ...::test_outcome_enum_has_retired_accept
FAILED ...::test_handoff_doc_documents_the_outcome_enum
FAILED ...::test_below_gate_fixture_exercises_the_acceptance_criteria_duality
```

Each fails **for the right reason** — the pre-fix schema still contains `"accept"`, the
pre-fix doc has no retirement note, and the pre-fix fixture has `acceptance == criteria`
(`assert 250 != 250`). The RC2/RC3/RC4 pins pass against the pre-fix state because those
properties already held there; RC2's pin is a **drift** pin (it catches a future
regression, proven by M-prose above), not a pre-fix detector.

### 3.8 Item 8 — fences — **PASS**

**Iteration-3 changed file set** (iteration-2 baseline vs current, sha256):

```text
docs/CONTRACT.md                                   iter2=92b76a315d160098 now=92b76a315d160098  IDENTICAL
docs/HARVEST_HANDOFF.md                            iter2=ef60a65df662da64 now=cfe231634782eb96  CHANGED
schemas/attempt_record.schema.json                 iter2=ce6c513940f0c52c now=6ed33c9a3fe6d686  CHANGED
schemas/harvest_request.schema.json                iter2=075f28e74a97603d now=075f28e74a97603d  IDENTICAL
tests/test_schemas.py                              iter2=028489e83831ab51 now=4ee65aca4d4b0834  CHANGED
tests/fixtures/valid_attempt_record.json           iter2=99983df65260e0da now=99983df65260e0da  IDENTICAL
tests/fixtures/valid_attempt_record_below_gate.json iter2=72875c344d394ed7 now=e342f20f08569f07  CHANGED
tests/fixtures/valid_request.json                  iter2=e1b94110d43a6dfb now=e1b94110d43a6dfb  IDENTICAL
iteration-3 changed set == handoff §4 expected set: True
```

**The 10 fenced files** (hashes vs my own iteration-2 records; the coder's list agrees
value-for-value):

```text
schemas/harvest_request.schema.json   075f28e74a97603d   pyproject.toml                  0a8a1681b1141d66
.github/workflows/ci.yml             b4f73330e06271f1   .gitignore                      572cde6dcb336c7a
tests/fixtures/valid_request.json    e1b94110d43a6dfb   tests/fixtures/valid_attempt_record.json 99983df65260e0da
README.md                            7b9aed8fa23d8a6f   LICENSE                        1eb85fc97224598d
.gitattributes                       0a84e88e3b9f7698   docs/CONTRACT.md                92b76a315d160098
```

`ci.yml` is 416 bytes and `.gitignore` 46 bytes — both exactly the values my iteration-2
report recorded. `README.md`, `LICENSE` and `.gitattributes` are byte-identical to the
base commit (`git hash-object` == `git rev-parse 6205227:<file>` for all three).
`docs/CONTRACT.md` is byte-identical to the iteration-2 state (architect-ratified).

**`schemas/attempt_record.schema.json` changed ONLY in the outcome enum** — my own byte
proof (`probe_rollback.out.txt`):

```text
iteration-2 enum line: "enum": ["accept", "refine", "request-more", "exhausted", "blocked", "pass-to-architect"]
iteration-3 enum line: "enum": ["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]
rolled-back sha256 == iteration-2 sha256: True
rolled-back sha256[:16] : ce6c513940f0c52c      (the value recorded in my iteration-2 report)
byte delta (iter3 - iter2): -10
JSON equal after rollback: True
```

Re-inserting the literal `"accept", ` (10 bytes) restores the iteration-2 file **byte for
byte** — every other byte of the schema is unchanged, including `required`, the verdict
triple and the `architect_decision` enum. (Note: my *first* rollback attempt substituted
`"refine", ` → `"accept", `, which drops `refine` and therefore does not restore the file;
the correct substitution is `"enum": ["refine", ` → `"enum": ["accept", "refine", `, and
with it the proof closes exactly as claimed.)

**Prior evidence untouched** (my own mtime scan; all predate the iteration-3 delivery,
whose own report is stamped 20:29:30):

```text
CA-SCHEMA-1_iter1_evidence        files=119  newest=2026-12-11T19:40:01
CA-SCHEMA-1_iter2_evidence        files=26   newest=2026-12-11T19:48:57
CA-SCHEMA-1_iter2_qa_evidence     files=40   newest=2026-12-11T19:56:36
CA-SCHEMA-1_audit_evidence        files=1    newest=2026-12-11T20:00:18
CA-SCHEMA-1_iter3_coder_evidence  files=88   newest=2026-12-11T20:29:40
reports: iter1_coder 19:34:17 | iter1_qa 19:41:53 | iter1_audit 20:02:42 | iter2_coder 19:50:50 | iter2_qa 19:58:19 | iter3_coder 20:29:30
```

**Harvester repo read-only:** `git -C "C:\Git\Dataset Harvester" status --porcelain` → **0
lines**; HEAD `4342841` (see the process note in §1 for one transient write that was
detected and removed in the same session).

**EOL / byte scan of the iteration-3 new-or-modified files:**

```text
docs/HARVEST_HANDOFF.md                                  bytes=19164  CR=0 BOM=False utf8=True endLF=True
schemas/attempt_record.schema.json                       bytes=4893   CR=0 BOM=False utf8=True endLF=True
tests/test_schemas.py                                    bytes=28141  CR=0 BOM=False utf8=True endLF=True
tests/fixtures/valid_attempt_record_below_gate.json      bytes=4490   CR=0 BOM=False utf8=True endLF=True
qa_qc/reports/CA-SCHEMA-1_iter3_coder.md                 bytes=36925  CR=0 BOM=False utf8=True endLF=True
```

The coder's evidence dir: 88 files — 25 outside the sandbox (**25/25** CR-free, no BOM,
LF-terminated) and 63 inside the sandbox, of which 48 are CR-clean task-tree copies and
**15 are pytest-generated artifacts** (8 `.pyc` binaries, 7 `.pytest_cache` files) that
are not byte-clean — see FLAG 3.
### 3.9 Item 9 — truthfulness sweep of the entire iteration-3 diff — **PASS**

The iteration-3 diff is exactly the four files above; I read the complete
`docs/HARVEST_HANDOFF.md` diff (`diff_harvest_handoff_iter3.txt`), the complete schema
diff (one line), the complete fixture diff, and the complete test-file diff (AST + raw
function diffs). Every new sentence is true and sourced:

| New sentence | Verdict |
|---|---|
| "The `outcome` enum is exactly `refine \| request-more \| exhausted \| blocked \| pass-to-architect`" | **TRUE** — the schema enum, exactly, in that order |
| "Retired 2026-12-11, CA-SCHEMA-1 iteration 3: the legacy `accept` value is removed." | **TRUE** |
| "at or above the gate the only legal outcome is `pass-to-architect`" | **TRUE** (rule (d), pinned) |
| "final acceptance is the primary architect's `architect_decision.decision: "submit"`" | **TRUE** — the architect's own RC1 ruling; consistent with `CONTRACT.md` §9d decision 1 (`:307-313`) |
| "The schema carries a flat enum with no cross-field conditionals" | **TRUE** — I walked every key in `attempt_record.schema.json`: conditional keywords present: **NONE** |
| "a retained `accept` would be legal at any confidence: an ungoverned escape from the owner's gate" | **TRUE** — the auditor's original finding, reproduced |
| "The enum is pinned by `test_outcome_enum_has_retired_accept`, this line by `test_handoff_doc_documents_the_outcome_enum`, and the auditor's probe shape by the rejected negatives …" | **TRUE** — all four exist and are load-bearing (M-accept fails exactly those four) |
| "Generic English "accept" in responsibility prose — `CONTRACT.md` §1 item 5 and §4.5 — is not this value." | **TRUE as labelled** — `CONTRACT.md` names no outcome-enum listing (architect-ratified; FLAG 1) |
| "This is the one rule (d) … pinned by `test_gate_routes_records` … and `test_gate_routing_predicate_rejects_the_bypass_shapes`" | **TRUE** — both exist and enforce both branches |
| "`confidence` is the **measure**: the satisfied fraction of the declared criteria (rule (b))" | **TRUE** |
| "`accepted` is this layer's **suitability judgement** … this layer cannot accept what the harvester refused to export (`CONTRACT.md` §3)" | **TRUE** — `CONTRACT.md` §3 (lines 65-67): "it cannot accept data the harvester refused to export" |
| "`outcome` is the **routing** the gate produces (rule (d))" | **TRUE** |
| "Hence `accepted == (confidence >= 0.75)` on every well-formed record" | **TRUE on the delivery's data**; the "hence" is a slight overreach relative to the preceding "and the mechanical checks passed" conjunct — FLAG 2 |
| "nor (f)'s coupling of a `submit` ruling to a non-empty `approved_datasets`" | **TRUE** (rule (f), pinned) |
| rule (f) extension + "Pinned by `test_submit_rules_name_at_least_one_approved_dataset`" | **TRUE** |
| §6 pointer: "clears `acceptance` at 150 rows but misses criterion C-01 at 200" | **TRUE** (measured) |
| §6 enum comment sweep | **TRUE** |
| the fixture's reason / evidence strings | **TRUE** (arithmetic re-computed) |
| test comments (GATE_OUTCOMES, INVERSE_GATE_PHRASES, RC1/RC2/RC3/RC4/RC6 notes) | **TRUE** — each names a test or mechanism that exists and behaves as described |

**No probe-specific special-casing.** The doc pins read the real markdown through an
independent extractor (heading anchor → fenced block → comment strip → JSON/text parse);
the semantic tests iterate `_all_valid_records()` (fixture, fixture, doc example) so no
fixture is used as a stand-in for the doc; the gate block is selected by "0.75" + "->"
**and not** by the presence of `pass-to-architect` (a rewritten route therefore fails the
route assertion instead of merely becoming unfindable — proven by M-route). No `except`
swallow, no `skip`/`xfail`, no hard-coded fixture identity used as a proxy for the doc.

**Issuer-design carry recorded.** The architect's ruling (iteration-3 coder handoff §3.1)
records that the hole survived iteration 1 because the architect's own S2 constraint said
"existing values unchanged", and that this iteration supersedes that constraint for the
outcome enum only. The repo does not mischaracterise the defect history; the only
in-repo references are the internal cycle markers ("RC1", "RC2", "option B") in test
comments, which are accurate. Nothing in the repo claims an owner decision that did not
happen — the retirement note is dated 2026-12-11 and attributed to CA-SCHEMA-1 iteration 3.

**Coder-report fidelity.** The block reproduced in `handoffs/CA-SCHEMA-1_qaqc_handoff_iter3.md`
§3 matches `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md`; every line reference I checked
resolves exactly (`:214-227`, `:229-238`, `:263-268`, `:290-294`, `:387`, `:446`, `:514-521`,
`:524-535`, `:554-562`, `:574-581`, `:160-191`, `:581`, fixture `e342f20f08569f07`, the
fence hashes, the census 8 + 2 + 26 + 23 = 59, the assertion counts 26 → 62, the function
counts 32 → 50). The counts I measured independently agree with the coder's: 11 request +
15 record negatives, 26 total, 59 collected, 47 prior ids all surviving.

---

## 4. Falsification / mutation summary (my own runs, on copies)

| Variant | Result |
|---|---|
| honest control copy | **59 passed**, exit 0 |
| **M-accept** — re-insert `"accept"` into the enum | **exit 1 — 4 failed, 55 passed** (both accept negatives + the enum pin + the doc↔enum pin) — CAUGHT |
| **M-prose** — restore "regardless of confidence" (the auditor's own mutation) | **exit 1 — 2 failed, 57 passed** — CAUGHT (iteration 2: uncaught) |
| **M-route** — rewrite the ≥ 0.75 destination to `refine` | **exit 1 — 1 failed, 58 passed** — CAUGHT |
| **M-ws** — re-wrap the gate block (whitespace) | **exit 0 — 59 passed** — the pin is whitespace-tolerant, as claimed |
| **M-doc-enum** — drop a value from the §4.1 vocabulary line | **exit 1 — 1 failed, 58 passed** — the doc line is pinned to the schema |
| **M-submit_unpin** — neuter the submit→approvals predicate | **exit 1 — 1 failed, 58 passed** — the RC3 coupling is load-bearing |
| **M-triple** — neuter the `accepted == (confidence >= 0.75)` judgement | **exit 1 — 1 failed, 58 passed** — the RC4 pin is load-bearing |
| M-submit (first formulation) | 59 passed — **inconclusive**: the mutation `submissions = [] or [...]` is a no-op (same list). Superseded by M-submit_unpin |
| 26 negatives vs the evolved schemas | **26/26 REJECT**, expected keyword **and** path present (`anchor-ok = True` for all) |
| iteration-3 test file vs the **iteration-2 (pre-fix)** code state | **5 failed, 54 passed** — each for the right reason (§3.7) |

---

## 5. Scope / byte-identity / EOL / coverage

**Scope.** `git status --porcelain` → 4 modified (`docs/CONTRACT.md`,
`docs/HARVEST_HANDOFF.md`, `schemas/attempt_record.schema.json`,
`schemas/harvest_request.schema.json` — the first and last are iteration-1/2 edits) + 5
untracked top-level entries (`.github/`, `.gitignore`, `pyproject.toml`, `qa_qc/`, `tests/`).
The non-evidence untracked file set is exactly the declared set
(`tests/test_schemas.py`, 3 fixtures, `pyproject.toml`, `.gitignore`,
`.github/workflows/ci.yml`) plus `qa_qc/reports/**`. **No scope drift.** No commit was made
by the coder: `git log --oneline -1` is the architect's `38c2695` handoff-issue commit
(after the coder's `c9902ab` dispatch commit) — the coder's report's `HEAD_AT_RETURN:
c9902ab` was accurate at return time; the later commit is the architect's, not the coder's.

**Coverage.** 59 tests = 8 positive/fixture + 2 doc-example + 26 keyword/path-anchored
negatives (11 request + 15 record) + 23 semantic/doc-pins. Every iteration-1/2 acceptance
still holds (the schemas other than the outcome enum are byte-identical to iteration 2;
the docs still carry the §2/§6 machine-validated examples and the dated §9 decision
records).

---

## 6. Failures

**None.** No numbered FAILURES. All six promoted items (RC1, RC2, RC3, RC4, RC5, RC6) are
CLOSED against their acceptance tests, the mandatory battery is green, there is no scope
drift, no fence violation, no EOL violation, no weakened test, and no false canonical
sentence in the iteration-3 diff.
---

## 7. Flags for the auditor (non-blocking, explicitly not failures)

1. **`docs/CONTRACT.md` left byte-identical (architect-ratified) — residual prose exposure.**
   The architect ratified this and instructed that it not be failed on, so I do not. For
   the record: `CONTRACT.md` still names "accept" in §1 item 5 (`:24`, "audit — accept,
   refine the category, or request more"), §3 (`:67`), §4.5 (`:92`, "On the verdict:
   **accept**, **refine** …") and `:149` — the CA's audit-iterate vocabulary in prose. It
   names **no outcome-enum listing** (I swept it: no `refine`/`request-more`/`exhausted`
   enum line; §9d/§9b mention only `pass-to-architect`), so the §4.1 retirement note's
   label — "Generic English "accept" in responsibility prose — `CONTRACT.md` §1 item 5 and
   §4.5 — is not this value" — is accurate as written. The auditor's original F1 cited
   `CONTRACT.md:92-95` as still defining `accept` as the "met" outcome, so a future
   implementer could still read §4.5 as a live outcome name; the §4.1 note is the label,
   but the note lives in the other document. A one-line dated note inside `CONTRACT.md`
   §4.5 would close the residual, and is a follow-up task, not a defect in this delivery.
2. **The verdict triple's two clauses are not strictly equivalent.** §4.1 defines
   `accepted` as "`true` if and only if `confidence >= 0.75` **and** the harvester's
   mechanical checks passed on the returned package", then says "Hence `accepted ==
   (confidence >= 0.75)` on every well-formed record". The second clause does not follow
   from the first in the abstract: a record whose mechanical checks failed but whose
   confidence is ≥ 0.75 would satisfy the definition and break the equality. The schema
   does not model "mechanical checks passed" separately (no such field), and the equality
   is pinned on the valid record set only (all three records satisfy both). Both clauses
   are the architect's own RC4 wording, so the delivery implements the spec faithfully —
   flagged for precision, not a failure.
3. **The coder's §5.3 CR claim over-generalises to its own sandbox copies.** The 4 task
   files and all 25 non-sandbox evidence files are CR=0, no BOM, UTF-8, LF-terminated
   (I verified 25/25). Inside the 63 sandbox files, 15 are pytest-generated artifacts
   (8 `.pyc` binaries, 7 `.pytest_cache` files) that are not byte-clean. They are runner
   artefacts in the coder's evidence directory, not deliverables and not task files; the
   wording "25 evidence files (88 including the four sandbox copies) — all CR=0" is
   ambiguous rather than false. My own evidence dir has the same kind of runner artefacts
   (also disclosed in §3.8).
4. **Pre-existing docstring imprecision (not introduced in iteration 3).** The test
   module's docstring still says "the criteria/confidence/outcome negatives are valid under
   the pre-evolution schemas and invalid under the evolved ones". That clause is literally
   true for the criteria/confidence negatives but not for the outcome negatives: the base
   schema rejects the mutated record for the unrelated reason `'architect_decision' was
   unexpected`. The text is unchanged from iteration 1 (only the count "24 → 26" and the
   appended `outcome_accept_*` clause are new, and the appended clause is accurate). No
   canonical contract sentence is affected.
5. **Rule (d) and the submit coupling remain protocol, not schema.** The record schema
   has no conditional keywords (verified: every key in the file was walked), so
   "≥ 0.75 ⇒ only `pass-to-architect`" and "submit ⇒ ≥ 1 approved dataset" are pinned on
   the valid record set plus constructed variants, not on arbitrary future records. This
   is inherent to the flat-enum design and is stated in §4.1's protocol enumeration; a
   future schema version with `if`/`then` could move them server-side — a new task, not
   this one. The `test_gate_routing_predicate_rejects_the_bypass_shapes` test closes the
   *class* of bypass (any non-pass outcome at/above the gate) that retiring `accept`
   alone would have left open.
6. **`GATE_OUTCOMES` is a hard-coded constant** compared against the schema enum
   (deliberate, and correct: deriving both from the schema would make retirement
   unpinning). The cost is that adding a sixth outcome requires editing the constant and
   the doc line in the same change — which is precisely the change the two pins are meant
   to force.
7. **CI on a GitHub-hosted runner — ASSERTED, not executed** (no push;
   `.github/workflows/ci.yml` fenced and byte-unchanged at 416 bytes). The CI steps were
   replayed locally in iteration 1 in a clean Python 3.14 venv; iteration 3 changed no
   CI-relevant file.
8. **Correction to my own iteration-1 report.** It recorded "`LICENSE` carries 201 CR
   bytes". The file in fact has **0** CR bytes; the 201 came from a
   `git show … | Out-String` PowerShell pipeline artefact (the pipe re-joins lines with
   CRLF). `git hash-object LICENSE` == `git rev-parse 6205227:LICENSE`
   (`29f81d812f3e768f…`), so LICENSE is byte-identical to the base commit and was never
   modified — no fence issue, but the earlier note should not be carried forward as fact.
9. **Chronology note on the coder's `HEAD_AT_RETURN`.** The coder recorded `c9902ab`;
   HEAD is now `38c2695` (the architect's QAQC-handoff issue commit, made after the coder
   returned). No coder commit exists — chronology, not an overclaim.
10. **Process note — one transient write into the harvester repo.** While writing this
    report, a `[System.IO.File]::WriteAllText` call with a *relative* path resolved
    against the PowerShell host's .NET working directory instead of the Corpus Architect
    tree and created `C:\Git\Dataset Harvester\qa_qc\reports\CA-SCHEMA-1_iter3_qa.md`
    (6 990 bytes, a partial copy of this report). It was detected in the same session and
    deleted; the harvester's `git status --porcelain` is **0 lines** again and its HEAD is
    still `4342841`, so no harvester file was modified and none was left behind. The
    Corpus Architect task tree was never touched by that call (the report is the only
    deliverable it produced, and it now lives at the correct path). Disclosed for
    completeness; it does not bear on the task verdict.

---

## 8. Unverified

- GitHub-hosted runner execution of `.github/workflows/ci.yml` — **ASSERTED** (not
  executed; no push; the file is fenced and byte-unchanged).
- `pip install -e ".[dev]"` on a GitHub `ubuntu-latest` / Python 3.14 runner — **ASSERTED**
  (win32 local replay only, iteration 1).

---

## 9. === HANDOFF RETURN ===
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3)
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 6205227
HEAD_AT_RETURN: 38c2695
TREE_AT_RETURN: 4 modified, 5 untracked top-level entries (360 untracked with -uall; all but the declared task set are prior evidence sandboxes)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter3_qa.md
BATTERY:
  pytest:           PASS 59 passed in 0.39s (exit 0; first run 59 passed in 0.35s)
  pyflakes:         PASS exit 0 (no output)
  schemas-compile:  PASS "schemas compile" exit 0
  scope:            CLEAN — exactly the four expected-modified files changed in iteration 3; no coder commit (HEAD is the architect's 38c2695 handoff commit)
  byte-identity:    CLEAN — 10/10 fenced files sha256-identical to the iteration-2 state (incl. CONTRACT.md 92b76a315d160098); attempt_record schema rollback-proven (rolled-back sha256 == ce6c513940f0c52c, delta -10)
  eol:              CLEAN — CR=0, no BOM, UTF-8, LF-terminated in all 4 iteration-3 task files and the coder's report
PRIOR_ITEMS:
  - RC1 (auditor)  CLOSED — enum exactly ['refine','request-more','exhausted','blocked','pass-to-architect']; the auditor's probe (confidence 1.0 + outcome 'accept') is a named REJECTED negative at keyword enum @ ['outcome'] and is rejected at EVERY confidence (my own construction); test_outcome_enum_has_retired_accept pins the schema enum; §4.1 vocabulary line + dated retirement note pinned against the schema (not a literal); §6 enum comment swept (:387); M-accept re-run on MY COPY: "4 failed, 55 passed", exit 1 (both accept negatives + the enum pin + the doc-enum pin)
  - RC2 (auditor)  CLOSED — "regardless of confidence" and three sibling phrasings = 0 hits in BOTH docs; the §4.1 gate block extracted (1 fenced block) with GE/LT routes pinned (pass-to-architect + submit|return-for-archival above; refine/request-more/exhausted/blocked below) whitespace-tolerantly; M-prose re-run on MY COPY: "2 failed, 57 passed", exit 1 (prose pin + inverse-route pin) — uncaught in iteration 2, caught now; M-route: "1 failed, 58 passed"; M-ws (re-wrapped block): "59 passed" — tolerance holds
  - RC3  CLOSED — rule (f) documents submit => >=1 approved dataset ([] coherent only with return-for-archival) and the protocol enumeration carries the coupling; 2 of 3 valid records are submissions (non-vacuous guard present); the constructed submit+[] variant is schema-valid and semantically failing, and return-for-archival keeps [] coherent; M-submit_unpin: "1 failed, 58 passed"
  - RC4  CLOSED — §4.1 "The verdict triple" defines measure / suitability judgement / routing and states accepted == (confidence >= 0.75); the equality holds on all three valid records; the below-gate fixture's accepted is False; M-triple (predicate neutered): "1 failed, 58 passed"
  - RC5  CLOSED — tests/test_schemas.py:446 reads "# 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):"; "owner ruling" = 0 hits; the raw diff of that test shows comment lines only (assertions unchanged, AST-identical)
  - RC6  CLOSED — below-gate fixture acceptance 150/0.6 vs criteria 200/0.5, measured 175 rows / 0.194; evidence arithmetic re-computed (144+31=175; 42/(42+175)=0.193548 -> 0.194); satisfied vector [False,True,True,False] -> confidence 0.5, accepted False, outcome refine; the §6 pointer states the duality
FIRSTHAND:
  - 1 RC1 closure      PASS — enum exact; bypass rejected at enum @ ['outcome'] at every confidence; both named negatives non-vacuous; enum pin + doc pin live; §6 comment swept; M-accept "4 failed, 55 passed" quoted
  - 2 RC2 closure      PASS — inverse phrases 0/0 in both docs; gate block extracted independently with routes pinned; M-prose "2 failed, 57 passed" quoted; M-route and M-ws quoted
  - 3 RC3              PASS — rule (f) documents the coupling; 2 submissions exercised; constructed submit+[] schema-valid but semantically failing
  - 4 RC4              PASS — triple defined and pinned; accepted == (confidence >= 0.75) on all 3 valid records; below-gate accepted False
  - 5 RC5              PASS — comment reworded exactly; old string gone; assertions unchanged (raw diff = comment lines only)
  - 6 RC6              PASS — threshold divergence 150/0.6 vs 200/0.5; measured/evidence arithmetic coherent; [F,T,T,F] -> 0.5, accepted False, refine
  - 7 no regression     PASS — all 26 negatives keyword+path anchored and non-vacuous; falsification both ways unchanged; doc examples still extracted-and-validated; exact-0.75 boundary and both gate branches intact; iteration-2 test file vs iteration-3 test file: 32 -> 50 functions, removed NONE, changed NONE (AST), assertions 26 -> 62, 0 skip/xfail/except-swallow; all 47 iteration-2 test ids survive (12 new ids added); the iteration-3 test file run against the iteration-2 pre-fix state fails 5 tests, each for the right reason
  - 8 fences            PASS — 10/10 fenced files sha256-identical to the iteration-2 state; attempt_record schema changed ONLY in the outcome enum (rollback restores ce6c513940f0c52c byte-for-byte, delta -10); prior evidence dirs untouched (newest mtimes 19:40:01 / 19:48:57 / 19:56:36 / 20:00:18, all before the iteration-3 delivery at 20:29:30); harvester 0 dirty lines, HEAD 4342841
  - 9 truthfulness      PASS — full iteration-3 diff read; every new sentence verified true against the schema/tests/other docs (including "no cross-field conditionals" — the schema contains no conditional keyword at all); no unsourced claim; no probe-specific special-casing; no swallowed exception; the issuer-design carry is recorded accurately
FLAGS_FOR_AUDITOR:
  - docs/CONTRACT.md left byte-identical (architect-ratified, not failed on): it still names "accept" in §1 item 5 / §3 / §4.5 / §149 as CA audit-iterate prose and names NO outcome-enum listing, so the §4.1 retirement note's label is accurate; a one-line dated note inside CONTRACT.md §4.5 would close the residual prose exposure (follow-up task, not a defect here)
  - the §4.1 triple's two clauses are not strictly equivalent: "accepted = confidence >= 0.75 AND the mechanical checks passed" vs "Hence accepted == (confidence >= 0.75)"; both clauses are the architect's own RC4 wording, the equality is pinned on the valid set only, and no schema field models the mechanical-check conjunct
  - the coder's §5.3 CR claim over-generalises to its own sandbox: 25/25 non-sandbox evidence files are CR-free, but 15 of the 63 sandbox files are pytest-generated artefacts (8 .pyc, 7 .pytest_cache) that are not byte-clean (same class in my own evidence dir)
  - pre-existing (iteration-1) docstring imprecision: "the criteria/confidence/outcome negatives are valid under the pre-evolution schemas" does not hold literally for the outcome negatives (the base schema rejects them for the unrelated 'architect_decision' reason); only the count and an accurate appended clause changed in iteration 3
  - rule (d) and the submit coupling remain protocol, not schema (the record schema has no conditional keywords); they are pinned on the valid record set plus constructed variants — a future schema version could move them server-side
  - GATE_OUTCOMES is deliberately a hard-coded constant compared against the schema enum; adding a sixth outcome requires editing the constant and the doc line together, which is what the two pins enforce
  - CI on a GitHub-hosted runner — ASSERTED (no push; ci.yml fenced, 416 bytes)
  - correction to my own iteration-1 report: LICENSE has 0 CR bytes (the recorded 201 was a `git show | Out-String` PowerShell artefact); git hash-object LICENSE == the base blob, so the file is byte-identical and untouched
  - chronology: the coder recorded HEAD_AT_RETURN c9902ab; HEAD is now 38c2695, the architect's own QAQC-handoff issue commit made after the coder returned — no coder commit exists
  - process note: one transient write of this report landed in the harvester repo (relative-path .NET quirk), was detected and deleted in the same session; the harvester is back to 0 dirty lines at HEAD 4342841 and no harvester file was modified
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (not executed; no push; file fenced byte-unchanged)
  - pip install -e ".[dev]" on ubuntu-latest / Python 3.14 — ASSERTED (win32 local replay only, iteration 1)
VERDICT: PASS
=== END RETURN ===
