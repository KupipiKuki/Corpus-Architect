# QAQC Handoff — `CA-SCHEMA-1` (iteration 3, FINAL)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`
> **Base commit (HEAD):** `c9902ab`
> **Working tree at issue:** DIRTY — iterations 1–3 delivery + evidence
> **Budget:** iteration 3 of 3. A FAIL here exhausts the cap → BLOCKED + owner
> escalation. Verify with the usual rigor; the budget is not a reason to soften.

---

## 1. Your role

You are **QAQC**, iteration 3 (MiniMax M3.1 Flash; coder: Qwen3.8 Flash).
Iteration 2 passed you but the auditor REJECTED with two material findings;
iteration 3 closes them plus four promoted observations. Verify the closures
firsthand and confirm no regression in the accepted iteration-1/2 work. Write
only under `qa_qc/reports/`; no commits; harvester repo read-only.

---

## 2. Binding inputs

- `handoffs/CA-SCHEMA-1_coder_handoff_iter3.md` — auditor REQUIRED-CHANGES
  verbatim, architect adjudications (RC1 retire `accept`; RC2 prose pin;
  RC3–RC6 promoted), expected files, fences.
- Auditor report: `qa_qc/reports/CA-SCHEMA-1_iter1_audit.md` (REJECT; findings
  1–2 material, 3–7 observations; 14-mutation sweep).
- Your iteration-2 report: `qa_qc/reports/CA-SCHEMA-1_iter2_qa.md` (PASS).
- Coder iteration-3 report: `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md`
  (verbatim in §3 below).

**Architect adjudication to apply:** CONTRACT.md left byte-identical is
RATIFIED — its "accept" mentions are generic responsibility prose, not the enum
value; the §4.1 retirement note labels the distinction. Do not fail on it.

---

## 3. Coder's iteration-3 report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md`:

# Evidence Report — CA-SCHEMA-1 (iteration 3, CODER)

| Field | Value |
|---|---|
| Task | CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3: auditor REJECT fixes) |
| Role | CODER |
| Iteration | 3 (FINAL under the 3-iteration cap) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `6205227` (recorded handoff base) |
| Dispatch HEAD | `c9902ab` (iter-3 handoff-issue commit) — unchanged, **no commit made** |
| Working tree at return | 4 modified + 5 untracked top-level entries (same shape as at dispatch) |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0 |
| Suite | **59 passed**, exit 0 (47 prior, none weakened + 12 new) |
| Verdict | **DONE** |

Binding contract: `handoffs/CA-SCHEMA-1_coder_handoff_iter3.md` (§2 auditor
REQUIRED-CHANGES verbatim, §3 architect adjudications RC1–RC6, §4 file set,
§5 battery, §6 return contract). Context read first:
`qa_qc/reports/CA-SCHEMA-1_iter1_audit.md` (findings F1–F7, §8 required changes)
and `qa_qc/reports/CA-SCHEMA-1_iter2_qa.md` (PASS, flags 1–8). Iterations 1–2
accepted work was not redone.

Evidence dir: `qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence/` (probes + raw
outputs + `mutation_sandbox/` with four COPIES — the task tree was never mutated).

---

## 1. What was done (iteration 3 only)

1. **RC1** — retired `accept` from the `outcome` enum:
   `["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]`.
   The schema change is one byte-substitution (−10 bytes), proven by rollback
   (§5.1). Added `test_outcome_enum_has_retired_accept` (pins the SCHEMA enum, not
   a literal), two named negatives — `outcome_accept_retired`, and
   `outcome_accept_at_full_confidence` carrying the auditor's exact probe shape
   (confidence 1.0 + `accept`) — plus `test_gate_routing_predicate_rejects_the_bypass_shapes`
   so no other outcome is legal at/above the gate. Swept both docs for the retired
   ENUM value and recorded a dated retirement note where the vocabulary is
   documented (§4.3).
2. **RC2** — pinned rule (d)'s normative prose with three new tests:
   `test_handoff_docs_carry_no_inverse_gate_route` (the phrase "regardless of
   confidence" — plus three sibling inverse phrasings — absent from BOTH docs),
   `test_handoff_doc_gate_block_routes_the_gate` (extracts the §4.1 fenced block,
   groups it into `>=`/`<` route segments, pins the routes, whitespace-tolerant),
   and `test_handoff_doc_rule_d_prose_states_the_one_rule` (both prose statements).
   Proved on a copy: restoring the contradicted sentence fails the suite (§6.2).
3. **RC3** — documented `submit` ⇒ ≥ 1 approved dataset in §4.1 rule (f) (and in
   the protocol enumeration), pinned by
   `test_submit_rules_name_at_least_one_approved_dataset` over every valid record,
   with `test_submit_with_no_approvals_fails_the_semantic_check` constructing the
   `submit` + `[]` variant (schema-legal, semantically rejected) and showing
   `return-for-archival` keeps `[]` coherent.
4. **RC4** — defined the `accepted`/`confidence`/`outcome` triple in §4.1
   (measure / suitability judgement / routing) and pinned
   `accepted == (confidence >= 0.75)` on the valid record set by
   `test_accepted_equals_the_gate_judgement`; the below-gate fixture's `accepted`
   was already `false` (no fix needed, now asserted).
5. **RC5** — reworded the provenance comment (was `tests/test_schemas.py:295`,
   now `:446`) to "option B, architect adjudication of the owner rule, 2026-12-11".
6. **RC6** — diverged the below-gate fixture's `acceptance` thresholds from its
   `criteria` bars (acceptance 150 rows / 0.6 dup vs criteria 200 rows / 0.5 dup,
   measured 175 rows / 0.194) so the attempt clears `acceptance` yet misses C-01;
   fixture re-validated, arithmetic re-checked, and the §6 doc pointer states it.

No new dependencies (pytest/jsonschema/pyflakes only). No commits. Harvester repo
untouched (0 dirty lines, HEAD `4342841`).

---

## 2. Commands run + trimmed output (verbatim, `battery_*.out.txt`)

```text
$ python -m pytest tests -q
...........................................................              [100%]
59 passed in 0.35s
exit=0                                     (battery_pytest.out.txt; the file records
                                            the argv with the absolute interpreter path)

$ python -m pytest tests -q --collect-only | census
total 59  positives 8  doc-examples 2  negatives 26 (request 11 / record 15)
semantic + doc-pins 23                     (battery_pytest_collect.out.txt: "59 tests collected")

$ python -m pyflakes tests
(no output)
exit=0                                     (battery_pyflakes.out.txt)

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
exit=0                                     (battery_compile.out.txt; cwd resolved to
                                            C:\Git\Corpus Architect — verified by printing os.getcwd())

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
exit=0                                     (battery_git_status.out.txt)

$ git log --oneline -1
c9902ab handoff: issue CA-SCHEMA-1 iteration 3 FINAL (...)
exit=0                                     (battery_git_log.out.txt — no coder commit)
```

Test census reconciliation: iteration-2 suite was 47 = 8 positive + 2 doc-example +
24 negatives + 13 semantic. Iteration 3 adds 2 negatives (`outcome_accept_retired`,
`outcome_accept_at_full_confidence`) and 10 functions (1 enum pin, 4 doc pins,
2 RC3, 1 RC4, 1 RC6, 1 rule-(d) predicate) → 47 + 12 = **59** ✓.

---

## 3. Acceptance criteria — per-item verdict

| Criterion (auditor §8 / handoff §3) | Verdict | Evidence (observed) |
|---|---|---|
| **RC1** "a >=0.75 + outcome 'accept' record is rejected by a test OR accept's exact legal conditions are documented and enforced" | **MET** | Enum retired; `test_record_negative_cases[outcome_accept_at_full_confidence]` and `[outcome_accept_retired]` reject at `enum @ ['outcome']`; §4.1 "Outcome vocabulary" documents the five values + retirement (`docs/HARVEST_HANDOFF.md:214-227`) |
| **RC1** "mutating the permission back must fail the suite" | **MET** | M-accept copy: `4 failed, 55 passed`, exit 1 — both negatives + `test_outcome_enum_has_retired_accept` + `test_handoff_doc_documents_the_outcome_enum` (§6.1) |
| **RC1** "include the auditor's exact probe shape (confidence 1.0 + accept) as a named negative case" | **MET** | `RECORD_NEGATIVES["outcome_accept_at_full_confidence"]` → `_accept_at_full_confidence` sets confidence 1.0 + outcome `accept` (`tests/test_schemas.py:300-306`) |
| **RC1** "sweep both docs for the retired ENUM value … dated retirement note where the vocabulary is documented" | **MET** | Sweep: `probe_doc_pins.out.txt` §F — the only `accept` enum-shaped text left in `HARVEST_HANDOFF.md` is the retirement note itself (`:217-226`) and the swept §6 comment (`:387`); `CONTRACT.md` hits are generic prose (§1 item 5 `:24`, §4.5 `:92`), explicitly permitted by handoff §3.1 and now labelled as such in the note. Dated note: `docs/HARVEST_HANDOFF.md:216-227` |
| **RC2** "restoring 'regardless of confidence' (or any contradicting route) makes the suite fail" | **MET** | M-prose copy: `2 failed, 57 passed`, exit 1 (`test_handoff_doc_rule_d_prose_states_the_one_rule`, `test_handoff_docs_carry_no_inverse_gate_route`); M-route copy (>= 0.75 rewritten to `refine`): `1 failed, 58 passed`, exit 1 (§6.2, §6.3) |
| **RC2** "honest suite stays green" | **MET** | Honest control copy: `59 passed in 0.59s`, exit 0; task tree: `59 passed`, exit 0 |
| **RC2** "extract the gate-routing fenced block and pin its route lines … whitespace-tolerant" | **MET** | `_gate_block` / `_route_segments` (`tests/test_schemas.py:160-191`); extracted segments printed in `probe_doc_pins.out.txt` §B |
| **RC3** "document in §4.1 … and pin semantically on every valid record with decision == 'submit'; a constructed submit+[] variant must fail the semantic check" | **MET** | Doc: rule (f) `docs/HARVEST_HANDOFF.md:263-268`; tests `test_submit_rules_name_at_least_one_approved_dataset` + `test_submit_with_no_approvals_fails_the_semantic_check` (`tests/test_schemas.py:584-609`) |
| **RC4** "define the accepted/confidence/outcome triple in §4.1 … pin accepted == (confidence >= 0.75) … check the below-gate fixture's accepted is false" | **MET** | Doc: "The verdict triple" `docs/HARVEST_HANDOFF.md:229-238`; `test_accepted_equals_the_gate_judgement` (`:574-581`); probe §D: triple-holds=True for all three valid records, below-gate `accepted=False` (was already false; no fix required) |
| **RC5** "reword the test comment" | **MET** | `tests/test_schemas.py:446` now reads `# 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):` |
| **RC6** "vary acceptance vs criteria thresholds … keeping the fixture valid and coherent" | **MET** | Fixture `e342f20f08569f07`: acceptance 150/0.6 vs criteria 200/0.5, measured 175/0.194; `probe_accept_and_negatives.out.txt` §E: `C-01 met acceptance? True | C-01 met criteria? False | reported satisfied: [False, True, True, False] | confidence: 0.5 = 2/4 -> True`; `test_below_gate_fixture_exercises_the_acceptance_criteria_duality` |
| **Fence** "schemas/attempt_record.schema.json — outcome enum ONLY, every other byte unchanged" | **MET** | Rollback proof §5.1: re-inserting `"accept", ` restores sha256 `ce6c513940f0c52c` (the iteration-2 value) exactly |
| **Fence** "all 47 prior tests stay green / no weakening" | **MET** | AST diff vs the pristine iteration-2 copy (`probe_no_test_weakening.out.txt`): `removed: NONE`; only 2 existing functions touched, both `[OK (comment-only)]`; assertions 26 → 62; skip/xfail/try-except 0 |
| **Fence** "all other fenced files byte-identical" | **MET** | §5 — 10/10 fenced files sha256-identical to the iteration-2 baseline, incl. `docs/CONTRACT.md` (untouched by choice, see §7.1) |
| **Fence** "CR = 0 in every new/modified file" | **MET** | §5.2 CR scan: CR=0, no BOM, UTF-8, LF-terminated for all 4 task files + this report + 25 evidence files (88 including the four sandbox copies) |
| Battery (handoff §5) | **MET** | §2 above: 59 passed / pyflakes 0 / "schemas compile" / git status as expected |

---

## 4. Firsthand checks

### 4.1 RC1 — the enum and the bypass (observed)

```text
$ python qa_qc\reports\CA-SCHEMA-1_iter3_coder_evidence\probe_accept_and_negatives.py

outcome enum now: ['refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
enum at iter-2  : ['accept', 'refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect'] (reconstructed, rollback-proven)
  confidence=0.0  iter-2 schema: VALID (the bypass)   iter-3 schema: enum @ ['outcome'] :: 'accept' is not one of [...]
  confidence=0.5  iter-2 schema: VALID (the bypass)   iter-3 schema: enum @ ['outcome'] :: 'accept' is not one of [...]
  confidence=0.75 iter-2 schema: VALID (the bypass)   iter-3 schema: enum @ ['outcome'] :: 'accept' is not one of [...]
  confidence=0.9  iter-2 schema: VALID (the bypass)   iter-3 schema: enum @ ['outcome'] :: 'accept' is not one of [...]
  confidence=1.0  iter-2 schema: VALID (the bypass)   iter-3 schema: enum @ ['outcome'] :: 'accept' is not one of [...]

C. The auditor's exact probe shape (confidence 1.0 + outcome 'accept')
valid under the ITERATION-2 schema (audit finding 1): True
valid under the ITERATION-3 schema                   : False
named as a suite negative                            : True
```

The iteration-2 schema used above is reconstructed from the shipped file by the
single enum substitution (see §5.1), so the comparison isolates exactly the value
that was retired: the bypass existed at every confidence, and it is now closed at
the schema (keyword `enum`, path `['outcome']`), not merely routed around.

Negative non-vacuity over the whole set: `probe_accept_and_negatives.out.txt` §A —
`negatives failing to reject / anchor: NONE`, `counts: request = 11 record = 15
total = 26` (both new negatives `REJECT anchor=True`).

### 4.2 RC1 — rule (d) covers the whole enum, not just the named value

Retiring `accept` removes the audited escape, but the same *class* is any non-pass
outcome at/above the gate. Because the record schema has no conditional keywords,
this stays protocol; it is now pinned by a predicate applied to constructed records:

```text
D2. RC1: no non-pass outcome is gate-legal at/above 0.75 (rule (d) predicate)
  confidence=1.0 outcome=blocked         schema-legal=True   gate-legal=False
  confidence=1.0 outcome=exhausted       schema-legal=True   gate-legal=False
  confidence=1.0 outcome=refine          schema-legal=True   gate-legal=False
  confidence=1.0 outcome=request-more    schema-legal=True   gate-legal=False
  confidence=0.5 outcome=refine/request-more/exhausted/blocked  gate-legal=True
  confidence=0.5 outcome=pass-to-architect                     gate-legal=False
  confidence=1.0 outcome=accept          schema-legal = False (the iteration-1 bypass class is closed at the schema)
```

`test_gate_routing_predicate_rejects_the_bypass_shapes` asserts the last two blocks
of that table; `test_gate_routes_records` (unchanged) asserts it on the valid set.

### 4.3 RC1 — doc sweep (observed)

`probe_doc_pins.out.txt` §F classifies every `accept` occurrence in both docs:

- `docs/HARVEST_HANDOFF.md`: `:217`, `:221`, `:223`, `:225`, `:226` = the retirement note (and
  the pin names it references); `:387` = the swept §6 comment, now
  `// refine | request-more | exhausted | blocked | pass-to-architect  (accept retired 2026-12-11, §4.1)`;
  everything else is the `acceptance` request field, the `accepted` verdict field,
  or generic English ("the harvester already accepts", §4 heading).
- `docs/CONTRACT.md`: `:24` (§1 item 5) and `:92` (§4.5) are responsibility prose,
  which handoff §3.1 rules "fine; the ENUM value is not"; `:232` is the
  `{accept: bool}` LLM-verdict table row (a different object). No enum listing
  exists there → `docs/CONTRACT.md` left byte-identical (§7.1 records the call).

The vocabulary line is pinned against the **schema enum** rather than a literal, so
either side moving alone turns the suite red (`test_handoff_doc_documents_the_outcome_enum`).

### 4.4 RC2 — what the prose pins actually read

```text
A. The extracted 4.1 gate-routing block (verbatim)
  | confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
  |                                                           submit | return-for-archival
  | confidence <  0.75  ->  refine or request-more, with exhausted/blocked
  |                         as terminal routes when neither is viable
  fenced blocks found in 4.1: 1
B. Route segments after grouping (whitespace-normalised)
  GE: confidence >= 0.75 -> outcome "pass-to-architect" -> primary architect rules: submit | return-for-archival
  LT: confidence < 0.75 -> refine or request-more, with exhausted/blocked as terminal routes when neither is viable
C. Route assertions
  GE has pass-to-architect: True     GE has submit + return-for-archival: True
  GE rivals absent: {'refine': False, 'request-more': False, 'exhausted': False, 'blocked': False, 'accept': False}
  LT required routes: {'refine': True, 'request-more': True, 'exhausted': True, 'blocked': True}
  LT has pass-to-architect: False
D. Pinned prose fragments: 14/14 [OK] (1 hit each), incl. the outcome-vocabulary line
   derived from the schema enum, the dated retirement note, both rule-(d) prose
   statements, the triple definition, the submit coupling and both pin names
E. Inverse-route phrases: 'regardless of confidence' HARVEST_HANDOFF.md=0 CONTRACT.md=0
   (also 0 for 'irrespective of', 'independent of', 'no matter the confidence')
```

The block is selected by "0.75" + "->", deliberately **not** by the presence of
`pass-to-architect`, so a rewritten route fails the route assertion rather than
merely becoming unfindable (proved by M-route, §6.3).

### 4.5 RC3/RC4 — coupling and triple on the valid record set

```text
D. Gate outcomes / triple / coupling on the valid record set
  REQ-2026-12-11-001  outcome=pass-to-architect confidence=0.75 accepted=True  triple-holds=True  submit+[]-incoherent=False  approvals=2
  REQ-2026-12-11-002  outcome=refine            confidence=0.5  accepted=False triple-holds=True  submit+[]-incoherent=False  approvals=1
  REQ-2026-12-09-001  outcome=pass-to-architect confidence=0.75 accepted=True  triple-holds=True  submit+[]-incoherent=False  approvals=1
```

Two of the three valid records carry a `submit` ruling, so the RC3 positive loop is
not vacuous (`assert submissions, "no submit ruling is exercised…"` guards it); the
constructed `submit` + `[]` variant is schema-valid (proved in-test by
`RECORD_VALIDATOR.validate(record)`) and predicate-invalid.

### 4.6 RC5/RC6

- RC5: `git grep`-equivalent shows the old string "owner ruling 2026-12-11" is gone
  from `tests/test_schemas.py` (the only occurrence was line 295); the new wording
  is at `:446`.
- RC6: `probe_accept_and_negatives.out.txt` §E prints the fixture's acceptance,
  criteria, measured values and the satisfied vector `[False, True, True, False]`
  (= confidence 0.5, unchanged); the embedded request still validates against
  `harvest_request.schema.json` (`embedded request: True`), and
  `test_below_gate_record_fixture_validates` / `test_below_gate_record_sits_below_the_gate`
  remain green without modification.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 The schema change is the enum only

```text
$ python qa_qc\reports\CA-SCHEMA-1_iter3_coder_evidence\probe_schema_rollback.py
current sha256[:16]        : 6ed33c9a3fe6d686
current contains NEW enum  : True
current contains OLD enum  : False
rollback (one substitution) sha256[:16]: ce6c513940f0c52c
== iteration-2 recorded prefix         : True
byte-length delta (new - iter2)        : -10
CR bytes in current file   : 0
```

`ce6c513940f0c52c` is the iteration-2/iteration-1 hash recorded in
`qa_qc/reports/CA-SCHEMA-1_iter2_qa.md` §4.7; re-inserting `"accept", ` restores it
byte-for-byte, so no other byte of `attempt_record.schema.json` moved.

### 5.2 Fences (sha256 prefixes vs the iteration-2 baseline read at dispatch)

```text
  FENCE OK  schemas/harvest_request.schema.json   075f28e74a97603d
  FENCE OK  pyproject.toml                        0a8a1681b1141d66
  FENCE OK  .github/workflows/ci.yml              b4f73330e06271f1
  FENCE OK  .gitignore                            572cde6dcb336c7a
  FENCE OK  tests/fixtures/valid_request.json      e1b94110d43a6dfb
  FENCE OK  tests/fixtures/valid_attempt_record.json 99983df65260e0da
  FENCE OK  README.md                             7b9aed8fa23d8a6f
  FENCE OK  LICENSE                               1eb85fc97224598d
  FENCE OK  .gitattributes                        0a84e88e3b9f7698
  FENCE OK  docs/CONTRACT.md                      92b76a315d160098
  fenced files that moved: NONE
  CHANGED   schemas/attempt_record.schema.json    ce6c513940f0c52c -> 6ed33c9a3fe6d686
  CHANGED   docs/HARVEST_HANDOFF.md               ef60a65df662da64 -> cfe231634782eb96
  CHANGED   tests/test_schemas.py                 028489e83831ab51 -> 4ee65aca4d4b0834
  CHANGED   tests/fixtures/valid_attempt_record_below_gate.json 72875c344d394ed7 -> e342f20f08569f07
```

Exactly the four files the handoff §4 declares as expected-modified changed; nothing
else. `valid_attempt_record.json` did **not** need the change RC4 flagged as
possible — `accepted` is already `true` at 0.75 (§4.5 line 1).

### 5.3 EOL / encoding (CR byte-scan)

```text
docs/HARVEST_HANDOFF.md                              CR=0  BOM=no  utf8=ok  endLF=yes  19164B
schemas/attempt_record.schema.json                   CR=0  BOM=no  utf8=ok  endLF=yes   4893B
tests/fixtures/valid_attempt_record_below_gate.json  CR=0  BOM=no  utf8=ok  endLF=yes   4490B
tests/test_schemas.py                                CR=0  BOM=no  utf8=ok  endLF=yes  28141B
```

plus this report and all evidence files (`probe_fences.out.txt` §B, full listing):
25 files outside `mutation_sandbox/`, 88 including the four sandbox copies — all
`CR=0`, no BOM, UTF-8, LF-terminated.

### 5.4 Prior evidence and the harvester repo

```text
CA-SCHEMA-1_iter1_evidence     files=119  newest mtime 2026-12-11T19:40:01  agg_sha256[:32]=8BDC87C4A81BAE33C63C0A1A24483C82
CA-SCHEMA-1_iter2_evidence     files=26   newest mtime 2026-12-11T19:48:57  agg_sha256[:32]=A7B290478D703B1210C852459ABC679D
CA-SCHEMA-1_iter2_qa_evidence  files=40   newest mtime 2026-12-11T19:56:36  agg_sha256[:32]=FAEAB7E8DDFF8EAB11D43A782028BD50
prior reports (5 .md)          newest mtime 20:02:42 (the auditor's own report)
my first write                 2026-12-11T20:06:49
harvester: git status --porcelain -> 0 dirty lines ; HEAD 4342841
```

All prior-role artefacts predate my first write: none was modified; the aggregate
hashes are recorded so the next role can verify them unchanged.

---

## 6. Falsification results (mutations on COPIES under `qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence/mutation_sandbox/`)

Driver: `probe_mutations_iter3.py` (copies `schemas/`, `docs/`, `tests/`,
`pyproject.toml`; asserts each mutated needle occurs exactly once before replacing).

### 6.1 M-accept (RC1) — re-adding `"accept"` to the enum

```text
VARIANT honest_control: exit=0
59 passed in 0.59s

VARIANT M_accept: exit=1
...............................FF.................FF.......              [100%]
E       AssertionError: outcome_accept_retired: the schema accepted a document it must reject
E       AssertionError: outcome_accept_at_full_confidence: the schema accepted a document it must reject
E       AssertionError: assert 'accept' not in ['accept', 'refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']
E       AssertionError: assert 'The `outcome` enum is exactly `accept | refine | request-more | exhausted | blocked | pass-to-architect`' in '# Harves...
FAILED tests/test_schemas.py::test_record_negative_cases[outcome_accept_retired]
FAILED tests/test_schemas.py::test_record_negative_cases[outcome_accept_at_full_confidence]
FAILED tests/test_schemas.py::test_outcome_enum_has_retired_accept - Assertio...
FAILED tests/test_schemas.py::test_handoff_doc_documents_the_outcome_enum - A...
4 failed, 55 passed in 0.64s
```

Full text: `mutation_M_accept.out.txt`. The honest control copy of the same tree is
green, so the failure is caused by the mutation alone.

### 6.2 M-prose (RC2) — restoring "regardless of confidence"

Auditor's own mutation reproduced on a copy: `**below the gate**` →
`**regardless of confidence**` in the §4.1 rule-(d) paragraph.

```text
VARIANT M_prose: exit=1
.....................................................FF....              [100%]
>       assert "`exhausted` and `blocked` are terminal routes **below the gate**" in doc
E       AssertionError: assert '`exhausted` and `blocked` are terminal routes **below the gate**' in '# harvest handoff ...
______________ test_handoff_docs_carry_no_inverse_gate_route ________________
E               AssertionError: HARVEST_HANDOFF.md reintroduced 'regardless of confidence'
FAILED tests/test_schemas.py::test_handoff_doc_rule_d_prose_states_the_one_rule
FAILED tests/test_schemas.py::test_handoff_docs_carry_no_inverse_gate_route
2 failed, 57 passed in 0.62s
```

Full text: `mutation_M_prose.out.txt`. In iteration 2 this exact mutation reported
`47 passed` (uncaught, audit finding F2). **Now caught by two tests.**

### 6.3 M-route (RC2, extra) — rewriting the gate's above-gate destination

```text
VARIANT M_route: exit=1
E       assert 'pass-to-architect' in 'confidence >= 0.75 -> outcome "refine" -> primary architect rules: submit | return-for-archival'
FAILED tests/test_schemas.py::test_handoff_doc_gate_block_routes_the_gate - a...
1 failed, 58 passed in 0.62s
```

### 6.4 No weakening of the existing battery

`probe_no_test_weakening.out.txt` (AST diff vs the pristine iteration-2 copy,
sha256 `028489e83831ab51`):

```text
iteration-2 test functions: 32 -> iteration-3: 50
removed: NONE
CHANGED EXISTING TESTS: test_approved_datasets_allow_empty  [OK (comment-only)]
                        test_below_gate_terminal_routes_are_legal  [OK (comment-only)]   # the RC5 reword
'@pytest.mark.skip' 0  'xfail' 0  'pytest.skip(' 0  'try:' 0   ('except' 1 = the word "exception" in a comment)
assertions total: 26 -> 62
```

`test_gate_routes_records`, `test_record_fixture_sits_exactly_on_the_gate` and all
24 prior negatives are byte-identical to the iteration-2 bodies; the two files where
existing tests changed did so in comments only.

---

## 7. Findings / judgement calls (nothing blocking)

### 7.1 `docs/CONTRACT.md` deliberately NOT touched

Handoff §4 permits editing it "only if the outcome vocabulary is named there (check;
dated note if touched)". Checked: CONTRACT.md names `accept` only as responsibility
prose (§1 item 5 `:24`, §3 `:67`, §4.5 `:92`, §4.6-adjacent `:149`) and as the
`{accept: bool}` LLM-verdict table row (`:232`) — there is no outcome-enum listing.
Handoff §3.1 rules the §4.5-style generic English acceptable. Rather than edit a file
the fence list nearly pins, the retirement note in §4.1 now states the distinction
explicitly ("Generic English \"accept\" in responsibility prose — `CONTRACT.md` §1
item 5 and §4.5 — is not this value"). If the architect wants a dated note inside
CONTRACT.md §4.5 as well, that is a one-line follow-up, not a defect in this delivery.

### 7.2 Beyond the letter of RC1/RC2 (deliberate, cheap, in-scope)

`test_gate_routing_predicate_rejects_the_bypass_shapes` + the `_routes_through_the_gate`
predicate, the doc↔enum coupling in `test_handoff_doc_documents_the_outcome_enum`, and
the M-route variant are not literally demanded by the handoff; they close the
remaining drift vectors of the same defect class (a new/renamed outcome, a rewritten
route) without touching any fenced file. `test_gate_routes_records` was left exactly
as shipped.

### 7.3 Still protocol-only by construction

Rule (d)'s cross-field constraint and the `submit` ⇒ non-empty-approvals coupling
cannot be schema-expressed with a flat enum and no conditional keywords (§4.1
"Protocol rules" says so, and the tests demonstrate "schema-legal, protocol-illegal"
in both directions). A future schema version with `if`/`then` could move them
server-side; that is a new task, not this one.

---

## 8. Open flags for QAQC / auditor

1. **CONTRACT.md call (§7.1)** — needs ratification or a follow-up instruction; I did
   not touch a file the handoff makes conditional.
2. **Iteration cap** — this is iteration 3 of 3. A QAQC FAIL or auditor REJECT here
   exhausts the cap → BLOCKED + owner escalation. If any item is graded PARTIAL, say
   explicitly whether it is in-scope for the cap or a new task.
3. **Re-running my mutation driver** regenerates `mutation_sandbox/**` (4 copies) and
   rewrites `mutation_*.out.txt` inside *my* evidence dir; it never writes the task
   tree (it asserts exactly-one occurrence of each needle first).
4. **Fixture semantics changed, tests did not**: the below-gate fixture's rows/dup
   numbers moved from 143/0.227/250 to 175/0.194/200-acceptance-150. QAQC's
   iteration-2 probe (§4.2) prints the OLD numbers; those are frozen evidence of a
   past state, not a current claim (same class as the auditor's observation F7 about
   stale iter-1 literals).
5. **CI on ubuntu-latest remains ASSERTED** — no push; `ci.yml` fenced byte-identical
   (`b4f73330e06271f1`, 416 B).
6. **GATE_OUTCOMES is a hard-coded constant in the test module** alongside the
   schema-enum pin. That is intentional: the pin compares the schema to the
   adjudicated vocabulary, so a schema-only widening fails; if the constant and the
   pin were both derived from the schema, retiring a value would not be pinned.

---

## 9. === HANDOFF RETURN ===

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3, final)
ROLE: CODER
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 6205227
DISPATCH_HEAD: c9902ab
HEAD_AT_RETURN: c9902ab (no commit made)
TREE_AT_RETURN: 4 modified (docs/CONTRACT.md, docs/HARVEST_HANDOFF.md, schemas/attempt_record.schema.json, schemas/harvest_request.schema.json — the first and last are iteration-1/2 edits, not this iteration's) + 5 untracked top-level entries (.github/, .gitignore, pyproject.toml, qa_qc/, tests/)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter3_coder.md
PRIOR_ITEMS:
  - RC1 (auditor)  CLOSED — outcome enum is now ['refine','request-more','exhausted','blocked','pass-to-architect'] (single substitution: ce6c513940f0c52c -> 6ed33c9a3fe6d686, rollback restores the iteration-2 bytes, delta -10 B); named negatives test_record_negative_cases[outcome_accept_retired] and [outcome_accept_at_full_confidence] (the auditor's confidence-1.0 + accept probe shape) reject at keyword enum @ ['outcome']; §4.1 documents the vocabulary with the dated retirement note (docs/HARVEST_HANDOFF.md:214-227) and the §6 enum comment is swept (:387); M-accept proof on a copy: "4 failed, 55 passed" exit=1 (both negatives + test_outcome_enum_has_retired_accept + test_handoff_doc_documents_the_outcome_enum), honest control copy "59 passed" exit=0
  - RC2 (auditor)  CLOSED — three new doc pins: test_handoff_docs_carry_no_inverse_gate_route (0 hits for "regardless of confidence" and three sibling phrasings in BOTH docs), test_handoff_doc_gate_block_routes_the_gate (extracts the §4.1 fenced block, groups >=/<= segments whitespace-tolerantly, pins >= 0.75 -> pass-to-architect with submit|return-for-archival and no rival outcome, < 0.75 -> refine/request-more with exhausted/blocked), test_handoff_doc_rule_d_prose_states_the_one_rule (both prose statements, "this is the one rule (d)" count == 1); M-prose proof on a copy: "2 failed, 57 passed" exit=1, quoted "AssertionError: HARVEST_HANDOFF.md reintroduced 'regardless of confidence'"; extra M-route proof: rewriting the >= destination to refine -> "1 failed, 58 passed"; honest suite "59 passed" exit=0
  - RC3  CLOSED — documented in §4.1 rule (f) ("a **`submit`** ruling names **at least one** approved dataset — `approved_datasets: []` is coherent only with `return-for-archival`") + the protocol enumeration now lists the coupling; pinned by test_submit_rules_name_at_least_one_approved_dataset (2 of 3 valid records are submissions) and test_submit_with_no_approvals_fails_the_semantic_check (constructed submit+[] is schema-valid, predicate False; the sibling return-for-archival keeps [] coherent)
  - RC4  CLOSED — §4.1 "The verdict triple" defines confidence = satisfied fraction, accepted = CA suitability judgement (true iff confidence >= 0.75 and the harvester's mechanical checks passed on the returned package), outcome = routing; pinned by test_accepted_equals_the_gate_judgement over the valid record set (probe §D triple-holds=True x3); the below-gate fixture's accepted was already false, now asserted (tests/test_schemas.py:581) — no fixture fix needed
  - RC5  CLOSED — tests/test_schemas.py:446 comment now reads "# 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):"; old string "owner ruling 2026-12-11" gone (AST diff: that test's only change is comment text, assertions 1 -> 1)
  - RC6  CLOSED — tests/fixtures/valid_attempt_record_below_gate.json now acceptance {min_new_rows 150, max_dup_ratio 0.6} vs criteria {C-01 200, C-02 0.5}, measured {175, 0.194}; evidence strings/reason rewritten to match (144+31=175 < 200; 42/(42+175)=0.194); still valid + coherent: satisfied vector [False,True,True,False] -> confidence 0.5, accepted False, outcome refine; pinned by test_below_gate_fixture_exercises_the_acceptance_criteria_duality; §6 pointer states the duality (docs/HARVEST_HANDOFF.md:290-294)
BATTERY:
  pytest:           PASS 59 passed in 0.35s (exit 0) = 47 prior (none removed, none weakened) + 12 new (10 functions + 2 negatives); census 8 positive + 2 doc-example + 26 negatives (11 request / 15 record) + 23 semantic/doc-pins
  pyflakes:         PASS exit 0 (no output, `python -m pyflakes tests`)
  schemas-compile:  PASS "schemas compile" exit 0 (handoff §5 one-liner, cwd verified as C:\Git\Corpus Architect)
  git-status:       4 modified + 5 untracked (same shape as at dispatch); no commit
  scope:            CLEAN — only the four expected-modified files changed; no new dependencies
  byte-identity:    CLEAN — 10/10 fenced files sha256-identical to the iteration-2 baseline (harvest_request schema, pyproject, ci.yml, .gitignore, both other fixtures, README, LICENSE, .gitattributes, docs/CONTRACT.md); prior evidence dirs untouched (newest mtimes 19:40:01/19:48:57/19:56:36 < my first write 20:06:49; aggregate sha256 recorded)
  eol:              CLEAN — CR=0, no BOM, UTF-8, LF-terminated in all 4 task files + this report + 25 evidence files (88 incl. the 4 sandbox copies)
  mutation-proofs:  M-accept exit=1 "4 failed, 55 passed"; M-prose exit=1 "2 failed, 57 passed"; M-route exit=1 "1 failed, 58 passed"; honest control exit=0 "59 passed"; all on copies under qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence/mutation_sandbox/
  harvester:        CLEAN — git -C "C:\Git\Dataset Harvester" status --porcelain = 0 lines, HEAD 4342841
FILES_CHANGED:
  - schemas/attempt_record.schema.json — outcome enum ONLY: "accept" retired (6 -> 5 values); every other byte unchanged (rollback-proven)
  - docs/HARVEST_HANDOFF.md — §4.1: outcome-vocabulary line + dated retirement note; verdict-triple definition; rule (d) prose now names both gate pins; protocol enumeration extended with the (f) submit coupling; rule (f) bullet extended; §6 enum comment swept to the 5-value vocabulary; §6 fixture pointer records the acceptance/criteria duality
  - tests/test_schemas.py — +10 test functions (enum pin, 4 doc pins, 2 RC3, RC4, RC6, rule-(d) predicate), +2 named negatives, 5 new helpers (_norm/_section_41/_fenced_blocks/_gate_block/_route_segments) + _routes_through_the_gate + _submit_rule_names_an_approved_dataset + _accept_at_full_confidence, GATE_OUTCOMES/INVERSE_GATE_PHRASES constants, CONTRACT_DOC path; RC5 comment reword; docstring negative count 24 -> 26; two existing tests changed in comments only
  - tests/fixtures/valid_attempt_record_below_gate.json — RC6 threshold divergence + coherent measured/evidence/reason rewrite
  - qa_qc/reports/CA-SCHEMA-1_iter3_coder.md — this evidence file
  - qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence/ — 25 files: probe_schema_rollback.py, probe_accept_and_negatives.py(+out), probe_doc_pins.py(+out), probe_no_test_weakening.py(+out), probe_fences.py(+out), probe_report_citations.py(+out), probe_anchors.py, probe_mutations_iter3.py, run_probe.py, run_battery.py, 6 battery_*.out.txt, 4 mutation_*.out.txt, mutation_sandbox/ (4 copies only, 63 files)
TESTS_ADDED: 12  # test_outcome_enum_has_retired_accept, test_handoff_doc_documents_the_outcome_enum, test_handoff_doc_gate_block_routes_the_gate, test_handoff_doc_rule_d_prose_states_the_one_rule, test_handoff_docs_carry_no_inverse_gate_route, test_gate_routing_predicate_rejects_the_bypass_shapes, test_accepted_equals_the_gate_judgement, test_submit_rules_name_at_least_one_approved_dataset, test_submit_with_no_approvals_fails_the_semantic_check, test_below_gate_fixture_exercises_the_acceptance_criteria_duality, + RECORD_NEGATIVES[outcome_accept_retired], RECORD_NEGATIVES[outcome_accept_at_full_confidence]
DECISIONS_NEEDED:
  - docs/CONTRACT.md §4.5/§1 generic-English "accept": left untouched per handoff §3.1 ("§4.5-style generic English is fine"), and §4.1 now says so; ratify, or instruct a dated note inside CONTRACT.md §4.5
RISKS_FOR_AUDITOR:
  - rule (d) and the submit coupling stay protocol (flat enum, no conditional keywords); the suite pins them on the valid record set + constructed variants, not on arbitrary future records
  - GATE_OUTCOMES is intentionally a hard-coded constant compared against the schema enum, so a widening of the enum fails; the doc line is compared against the enum, so a narrowing/widening of the schema fails the doc pin
  - iteration 3 of 3: a FAIL/REJECT here exhausts the cap (BLOCKED + owner escalation)
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (no push; file fenced byte-identical b4f73330e06271f1, 416 B)
VERDICT: DONE
=== END RETURN ===


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
```

Expected: **59 passed** (47 prior, none weakened, + 12 new); pyflakes 0; schemas
compile; CR = 0 in every new/modified file.

**Architect-observed at dispatch (compare, do not trust):** 59 passed (0.39 s);
pyflakes 0; enum now `['refine','request-more','exhausted','blocked','pass-to-architect']`;
verdict required trio and architect_decision enum intact; the architect
reproduced BOTH mutation proofs on temp copies — control 59 green, M-accept
(enum re-widened) 4 failed/55 passed, M-prose (inverse phrase restored) 2
failed/57 passed; harvester repo clean at 4342841.

---

## 5. Firsthand requirements

1. **RC1 closure:** the enum has exactly the 5 values; the auditor's bypass
   probe (confidence 1.0 + outcome "accept") is a named REJECTED negative
   (keyword enum @ outcome); `test_outcome_enum_has_retired_accept` pins the
   schema enum; the §4.1 vocabulary line + dated retirement note exist and the
   doc pin compares them against the schema; the §6 enum comment is swept;
   re-run the M-accept mutation on a COPY and quote the failure.
2. **RC2 closure:** the prose pins exist and are real — "regardless of
   confidence" (and sibling phrasings) absent from BOTH docs; the gate-routing
   fenced block is extracted and its routes pinned whitespace-tolerantly;
   re-run the M-prose mutation on a COPY and quote the failure; optionally the
   M-route variant (rewrite the >= destination) as the coder did.
3. **RC3:** rule (f) documents submit ⇒ ≥1 approved dataset ([] coherent only
   with return-for-archival); the semantic pin fires on the valid set; the
   constructed submit+[] variant is schema-valid but fails the semantic check.
4. **RC4:** the verdict triple is defined in §4.1 (measure / judgement /
   routing); `accepted == (confidence >= 0.75)` pinned on the valid record set;
   the below-gate fixture's accepted is false.
5. **RC5:** the test comment reads "architect adjudication of the owner rule";
   the old "owner ruling" string is gone; that test's assertions unchanged.
6. **RC6:** the below-gate fixture's acceptance thresholds differ from criteria
   (150/0.6 vs 200/0.5); measured/evidence strings coherent (144+31=175 < 200;
   42/217 ≈ 0.194); satisfied vector [F,T,T,F] → 0.5, accepted false, refine.
7. **No regression:** all 24 prior negatives still anchored/non-vacuous
   (spot-check ≥5); the 47 prior tests unweakened (diff the test file: only
   additions, the RC5 comment, and comment-only touches allowed — verify the
   two "comments only" claims by reading the diffs); falsification both ways
   still holds; doc examples still extracted-and-validated; exact-0.75 boundary
   intact; both gate branches exercised.
8. **Fences:** harvest_request schema, pyproject, ci.yml, .gitignore,
   valid_request.json, valid_attempt_record.json, README, LICENSE,
   .gitattributes, CONTRACT.md byte-identical to the iteration-2 state (your
   iter-2 evidence recorded hashes); prior evidence untouched; attempt_record
   schema changed ONLY in the outcome enum (verify by comparing the full schema
   against your iter-1/iter-2 records or the coder's rollback evidence).
9. **Truthfulness sweep:** read the entire iteration-3 diff. Every new sentence
   true; the retirement note's claims match the schema/tests; no new unsourced
   claim; the issuer-design-carry note is accurate.

---

## 6. Verdict rules

FAIL if any RC is not closed per its acceptance test, any regression, any fence
violation, any false sentence, any weakened test, or any overclaim. PASS only
when all clean. Non-blocking judgments → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter3_qa.md`; end it and your chat reply with
the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3)
ROLE: QAQC
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 6205227
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter3_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - RC1 (auditor)  CLOSED | OPEN | PARTIAL — <evidence incl. M-accept re-run>
  - RC2 (auditor)  CLOSED | OPEN | PARTIAL — <evidence incl. M-prose re-run>
  - RC3..RC6       CLOSED | OPEN | PARTIAL — <one line each>
FIRSTHAND:
  - <item 1..9>    PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; FAIL requires numbered FAILURES
with evidence and an acceptance-testable required change.
