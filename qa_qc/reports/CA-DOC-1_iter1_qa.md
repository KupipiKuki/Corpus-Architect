# CA-DOC-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation |
| Role | QAQC (MiniMax M3.1 Flash) |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `2d956a5` |
| HEAD at QAQC | `d0e5fac` (base + the two handoff-issue commits) |
| Tree at QAQC | 2 modified (`docs/HARVEST_HANDOFF.md`, `tests/test_schemas.py`) + 2 untracked (`tests/fixtures/valid_attempt_record_mechanical_fail.json`, `qa_qc/reports/CA-DOC-1_iter1_coder.md`) + this report |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, pyflakes 4.x, jsonschema 4.26.0 |
| Read in full | `handoffs/CA-DOC-1_qaqc_handoff.md` (binding gate), `handoffs/CA-DOC-1_coder_handoff.md` (D1–D4), `qa_qc/reports/CA-LOOP-1_iter1_audit.md` (flag a), `qa_qc/reports/CA-DOC-1_iter1_coder.md` |
| Rule applied | The three architect adjudications are ACCEPTED (fixture in `_all_valid_records()` = intended strengthening; no prose-pin required; fixture's `min_test_pass_rate` omission = rule-c coherence). **Not failed on.** |

---

## 2. Mandatory battery (observed by me, final tree)

```text
$ python -m pytest tests -q
116 passed in 17.39s                                        exit=0

$ python -m pyflakes corpus_architect tests
(no output)                                                 exit=0   zero findings

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile                                             exit=0

$ git status --porcelain
 M docs/HARVEST_HANDOFF.md
 M tests/test_schemas.py
?? qa_qc/reports/CA-DOC-1_iter1_coder.md
?? tests/fixtures/valid_attempt_record_mechanical_fail.json

$ git diff 2d956a5 --stat -- corpus_architect schemas
(empty)                                                     fenced byte-identical

$ CR byte scan
docs/HARVEST_HANDOFF.md CR=0
tests/test_schemas.py CR=0
tests/fixtures/valid_attempt_record_mechanical_fail.json CR=0
```

Base reference (disposable worktree at `2d956a5`, since removed): `115 passed`
(`tests/test_schemas.py` alone: 65). Current: `116 passed`
(`tests/test_schemas.py` alone: 66). Delta = +1.

---

## 3. Firsthand checks (handoff §5, items 1–6)

### 3.1 Item 1 — D1 §4.1 sentence (read 242–254) — **PASS**

`docs/HARVEST_HANDOFF.md:242-254` as it now stands (verbatim):

```text
242  **The verdict triple.** `confidence`, `accepted` and `outcome` answer three
243  different questions and must not be read as one signal. `confidence` is the
244  **measure**: the satisfied fraction of the declared criteria (rule (b)).
245  `accepted` is this layer's **suitability judgement**: `true` if and only if
246  `confidence >= 0.75` and the harvester's mechanical checks passed on the returned
247  package — this layer cannot accept what the harvester refused to export
248  (`CONTRACT.md` §3). `outcome` is the **routing** the gate produces (rule (d)):
249  who decides next, not whether the data was judged good. Hence
250  `accepted == (confidence >= 0.75 AND mechanical-pass)` on every well-formed
251  record: a mechanically-failed record at or above the gate has `accepted: false`
252  while its `outcome` stays `pass-to-architect` — rule (d) routes on confidence
253  alone and the mechanical veto lands on `accepted`. Pinned, with the
254  mechanical-fail case exercised, by `test_accepted_equals_the_gate_judgement`.
```

Checks I made myself:

- **Conjunct restored** — line 250 states `accepted == (confidence >= 0.75 AND
  mechanical-pass)`; the dropped conjunct is back and the mechanical clause is
  spelled out (not merely implied).
- **Veto-at-gate case stated** — lines 251–252: "a mechanically-failed record at
  or above the gate has `accepted: false` while its `outcome` stays
  `pass-to-architect`".
- **Rule-d routing stated** — line 252–253: "rule (d) routes on confidence alone
  and the mechanical veto lands on `accepted`".
- **Pin referenced** — lines 253–254 name `test_accepted_equals_the_gate_judgement`.
- **Definition intact** — lines 242–248 are unchanged (the doc diff has a single
  hunk `@@ -247,8 +247,11 @@`; only two lines were removed, both from the
  "Hence" sentence). Removed lines, verbatim:

```text
-`accepted == (confidence >= 0.75)` on every well-formed record, pinned by
-`test_accepted_equals_the_gate_judgement`.
```

- **No other §4.1 change** — `git diff HEAD -- docs/HARVEST_HANDOFF.md` is ONE
  hunk, `5 insertions / 2 deletions` (`git diff --numstat`: `5  2`). Nothing
  outside the "Hence" sentence moved; the rule-(a)–(f) block, the outcome
  vocabulary note and the protocol-rules prose are untouched.
- **No inverse-gate phrase reintroduced** — the file's `INVERSE_GATE_PHRASES`
  guard (`test_handoff_docs_carry_no_inverse_gate_route`) and the rule-(d)/
  gate-block/outcome-enum prose pins are in the 116 green; the new wording
  contains none of them.

### 3.2 Item 2 — D2 pin strengthened (and my own mutation) — **PASS**

`tests/test_schemas.py:714-739` (verbatim, the pin):

```python
714  def test_accepted_equals_the_gate_judgement() -> None:
...
726      for record, mechanical_pass in _records_with_mechanical_pass():
727          gate = record["verdict"]["confidence"] >= CONFIDENCE_GATE
728          assert record["verdict"]["accepted"] is (gate and mechanical_pass), record["request_id"]
729      assert VALID_RECORD["verdict"]["accepted"] is True  # exactly on the gate
730      assert VALID_RECORD_BELOW_GATE["verdict"]["accepted"] is False
...
734      fail = VALID_RECORD_MECHANICAL_FAIL
735      assert fail["verdict"]["confidence"] >= CONFIDENCE_GATE
736      assert fail["verdict"]["accepted"] is False
737      assert fail["outcome"] == "pass-to-architect"
738      assert fail["verdict"]["approved_datasets"] == []  # a BLOCKED export approves nothing
739      assert (fail["verdict"]["confidence"] >= CONFIDENCE_GATE) is not fail["verdict"]["accepted"]
```

- **Per-record modelling** — `mechanical_pass` is a test-side attribute, not a
  schema field: `_records_with_mechanical_pass()` (`:140-146`) yields
  `(record, mechanical_pass)` pairs. Runtime probe (my own):

```text
fixture in _all_valid_records(): ['REQ-2026-12-11-001', 'REQ-2026-12-11-002', 'REQ-2026-12-12-003', 'REQ-2026-12-09-001']
_records_with_mechanical_pass(): [('REQ-2026-12-11-001', True), ('REQ-2026-12-11-002', True), ('REQ-2026-12-12-003', False), ('REQ-2026-12-09-001', True)]
```

  The schema stays closed (`additionalProperties:false`) — the fixture validates
  with zero extra keys (§3.3), so the veto is protocol state, exactly as D2
  requires.
- **The mechanical-fail witness is exercised** — the pair list contains
  `REQ-2026-12-12-003 → False`, and the witness asserts (735–739) that
  confidence ≥ gate is True while `accepted` is False, with
  `outcome == "pass-to-architect"` and `approved_datasets == []`.
- **MY OWN mutation (drop the conjunct) FAILS the pin.** In a disposable
  worktree copy of the updated test file I replaced
  `is (gate and mechanical_pass)` with `is gate` (repo files untouched):

```text
>           assert record["verdict"]["accepted"] is gate, record["request_id"]
E           AssertionError: REQ-2026-12-12-003
E           assert False is True
tests\test_schemas.py:728: AssertionError
1 failed, 65 passed in 0.58s                                exit=1
```

  Right reason: the veto record is the one that breaks it.
- **Old clean-fixture sweep preserved** — all three original records
  (`valid_attempt_record.json`, `valid_attempt_record_below_gate.json`, the
  doc example) remain in `_all_valid_records()` and are swept with
  `mechanical_pass=True`; the two boundary asserts survive **verbatim** at
  729–730 (they are context lines in the diff, not re-written).
- **Removed lines audited** — exactly four lines left the file, all replaced by
  stronger equivalents:

```text
-    return [VALID_RECORD, VALID_RECORD_BELOW_GATE, _doc_example(RECORD_HEADING)]
-    for record in _all_valid_records():
-        judgement = record["verdict"]["confidence"] >= CONFIDENCE_GATE
-        assert record["verdict"]["accepted"] is judgement, record["request_id"]
```

  No assertion relaxed, skipped, xfail'd or deleted (see §5.4 for the
  before/after test-id diff).

### 3.3 Item 3 — D3 fixture is schema-valid and coherent with all 9 loops — **PASS**

Independent validation (my own script, fenced schema, not the new test):

```text
attempt_record errors: 0
handoff errors: 0
top-level keys: ['attempt', 'generated', 'handoff', 'invocation', 'measured', 'outcome', 'package', 'request_id', 'verdict']
schema top-level props: ['architect_decision', 'attempt', 'generated', 'handoff', 'invocation', 'measured', 'outcome', 'package', 'request_id', 'verdict']
extra top-level keys: []
confidence 1.0 accepted False outcome pass-to-architect approvals []
criteria types ['min_new_rows', 'max_dup_ratio', 'require_providers']
criteria_results [('C-01', True), ('C-02', True), ('C-03', True)]
has architect_decision: False
```

- **Schema-valid, no new fields** — 0 errors against the fenced
  `attempt_record.schema.json`; the embedded `handoff` validates against the
  fenced `harvest_request.schema.json`; the key set is a subset of the schema's
  properties (`extra top-level keys: []`).
- **Shape as specified** — confidence 1.0, `accepted: false`,
  `outcome: pass-to-architect`, `approved_datasets: []`, no `architect_decision`
  (a `submit` ruling with `[]` is the incoherent shape rule (f) pins against).
- **Coherent with all 9 semantic loops now sweeping it.** `_all_valid_records()`
  is consumed by exactly nine `for record in _all_valid_records()` loops
  (`:521` rule (a) coverage, `:528` rule (b) confidence, `:535` rule (c)
  never-silently-pass, `:547` rule (d) routing, `:560` gate-bypass predicate,
  `:598` rule (e) key spelling, `:613` rule (f) decision vocabulary, `:747`+
  `:751` rule (f) submit coupling) — all green (116 passed).
  To prove the fixture is not merely *present* but **load-bearing** in each of
  them, I mutated the fixture in memory (repo untouched) so it violates one rule
  at a time and checked that the corresponding loop then FAILS:

```text
=== coherence: fixture passes every loop unmutated ===
  rule (a) coverage           : PASS
  rule (b) confidence          : PASS
  rule (c) never-silently-pass : PASS
  rule (d) routing             : PASS
  gate bypass predicate        : PASS
  rule (e) key spelling        : PASS
  rule (f) decision vocabulary : PASS
  (f) submit coupling          : FAIL AssertionError('no submit ruling is exercised by the valid record set')
=== load-bearing: each loop must FAIL when the fixture violates its rule ===
  rule (a) coverage           : DETECTED
  rule (b) confidence          : DETECTED
  rule (c) never-silently-pass : DETECTED
  rule (d) routing             : DETECTED
  gate bypass predicate        : DETECTED (REQ-2026-12-12-003)
  rule (e) key spelling        : DETECTED (Bad Key)
  rule (f) decision vocabulary : DETECTED
  (f) submit coupling          : DETECTED (REQ-2026-12-12-003)
loops checked: 8 | undetected: 0
```

  8/8 mutatable loops detect their violation from the fixture alone, and the
  canonical pin detects the conjunct-drop (F2c) → the fixture is load-bearing in
  all nine. The single "FAIL" line above is an **artifact of my isolation probe**
  (I replaced the whole valid set with the fixture alone; that loop asserts the
  *set* contains a `submit` ruling, which the pre-existing `valid_attempt_record.json`
  supplies — the fixture correctly carries no `architect_decision`). In the real
  set the loop is green (116 passed).

### 3.4 Item 4 — D4 battery + falsification at `2d956a5` — **PASS**

All falsification ran in a **detached worktree** at `2d956a5`
(`C:\Users\jmc53\AppData\Local\Temp\opencode\ca-doc1-qa-falsify`), never a
stash, never a mutation of the task tree. Observed:

```text
A    base battery @2d956a5            -> 115 passed  (tests/test_schemas.py alone: 65 passed)
F1   OLD pin rule (verbatim @2d956a5) over base records + the new fixture
     records swept: ['REQ-2026-12-11-001', 'REQ-2026-12-11-002', 'REQ-2026-12-09-001', 'REQ-2026-12-12-003']
     -> AssertionError REQ-2026-12-12-003     exit=1
     = the old rule "accepted is (confidence >= gate)" is falsified by the new
       mechanical-fail record -- right reason (the rule, not a missing file).
F1b  base tests/test_schemas.py + fixture file only  -> 65 passed
     = the fixture is INERT at base; it only bites where the updated pin adopts it.
F2a  updated test file at base WITHOUT the fixture
     -> ERROR tests/test_schemas.py - FileNotFoundError:
        '...\\tests\\fixtures\\valid_attempt_record_mechanical_fail.json'    exit=2
     = the fixture is new; the failure is the new-file dependency, right reason.
F2b  updated test file + fixture at base -> 66 passed   exit=0
     = the updated pin is protocol-side: it passes against the (already correct,
       fenced) base CODE; the defect was the doc sentence + the pin's scope.
F2c  MUTATION in the worktree copy: "is (gate and mechanical_pass)" -> "is gate"
     -> FAILED test_accepted_equals_the_gate_judgement
        AssertionError: REQ-2026-12-12-003 / assert False is True
        tests\\test_schemas.py:728            1 failed, 65 passed     exit=1
     = the updated pin FAILS if the mechanical conjunct is dropped (D2).
```

Cleanup: `git worktree remove --force` → `git worktree list` shows
`C:/Git/Corpus Architect d0e5fac [main]` only; `Test-Path <worktree>` → False;
`@(Get-Process python).Count` → 0.

### 3.5 Item 5 — no regression / no scope drift — **PASS**

- **The 115 prior tests are unweakened.** I diffed the collected test IDs at the
  base commit against the current tree:

```text
base_ids=115 current_ids=116
=== ONLY IN BASE (removed/renamed) ===
(none)
=== ONLY IN CURRENT (added) ===
tests/test_schemas.py::test_mechanical_fail_record_fixture_validates
```

  Zero removals, zero renames, zero skips/xfails introduced; the canonical pin
  was **updated/strengthened**, not weakened.
- **The fenced set is byte-identical.** `git diff 2d956a5 --stat --` over
  `corpus_architect schemas docs/CONTRACT.md docs/DESIGN_CLI_WRAPPER_V1.md
  README.md LICENSE .gitattributes .gitignore pyproject.toml .github
  tests/fixtures/valid_attempt_record.json
  tests/fixtures/valid_attempt_record_below_gate.json
  tests/fixtures/valid_request.json tests/test_cli_wrapper.py
  qa_qc/cycle_log.md` → **empty**. The wrapper code and both schemas are
  untouched (no new schema fields, no code behaviour change).
- **Working-tree scope is exactly the expected file set**: 2 modified
  (`docs/HARVEST_HANDOFF.md` `+5/-2`, `tests/test_schemas.py` `+55/-4`) + 1 new
  fixture + the coder's report (+ this QAQC report). Full diff vs base
  (committed part) = the two handoff commits plus those two files only.
- **Harvester read-only**: `git -C "C:\Git\Dataset Harvester" status --porcelain`
  → empty (clean), unchanged by me; I never wrote there.
- **The three adjudicated flags** are applied as instructed and are consistent
  with what I observed: (1) the fixture in `_all_valid_records()` is the
  strengthening it claims (proven load-bearing in §3.3, no semantic loop had to
  be relaxed — the removed-line audit shows no assertion changed); (2) no
  prose-pin exists for the reworded sentence (no test in the file ever pinned
  the old "Hence" wording, and none pins the new one — architect-adjudicated,
  not failed on); (3) the fixture omits `min_test_pass_rate` deliberately and
  coherently (3 deterministic criteria, all satisfied → confidence 1.0, the D3
  exemplar; the live rule-(c) pin is unmodified and green).

### 3.6 Item 6 — truthfulness of the new sentence — **PASS**

The reworded sentence matches the fenced code I read myself:

- `corpus_architect/loop.py:200-209`: `if confidence >= evaluate.CONFIDENCE_GATE:
  outcome = "pass-to-architect"` (unconditional at the gate) and
  `accepted = confidence >= evaluate.CONFIDENCE_GATE and mechanical`.
- `corpus_architect/evaluate.py:172-194`: `mechanical_pass()` — False on a
  BLOCKED contributor or a view failure; a missing export report cannot clear
  it.
- The doc's rule (d) block (`:272-274`, "confidence ≥ 0.75 routes the outcome to
  `pass-to-architect` unconditionally") and the outcome-vocabulary note
  (`:231-232`) remain consistent with the new sentence: the outcome enum is
  closed, `accepted` carries the veto, the two are not collapsed.
- No false clause in the new wording: every clause is either the code's formula
  or the fixture's observed shape; the em dash is UTF-8 and the file is CR=0.

Complementary (pre-existing, unmodified) guard still in place:
`tests/test_cli_wrapper.py:631 test_mechanical_fail_blocked_export_falsifies_accepted`
asserts `accepted is False` **and** `outcome == "pass-to-architect"` at
confidence 1.0 with a BLOCKED contributor (green in the 116).

---

## 4. Falsification / mutation summary (my own runs)

| ID | Mutation | Expected | Observed | Verdict |
|---|---|---|---|---|
| F1 | old pin rule over base records + new fixture | fails on the veto record | `AssertionError REQ-2026-12-12-003` (exit 1) | PASS |
| F1b | fixture added at base | inert | 65 passed | PASS |
| F2a | updated test file at base, no fixture | file-not-found | `ERROR ... FileNotFoundError` (exit 2) | PASS |
| F2b | updated test file + fixture at base | passes (protocol-side pin) | 66 passed | PASS |
| F2c | drop the conjunct in the pin | pin FAILS | `AssertionError: REQ-2026-12-12-003 / assert False is True` at `test_schemas.py:728`; 1 failed, 65 passed | PASS |
| M1–M8 | fixture violates each semantic rule in memory | each loop detects it | 8/8 DETECTED, 0 undetected | PASS |

All mutation artefacts lived in the disposable worktree / temp dir; the repo
tree was never mutated by a falsification step.

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

```text
 M docs/HARVEST_HANDOFF.md                          (+5/-2)  §4.1 "Hence" sentence only
 M tests/test_schemas.py                            (+55/-4) canonical pin + 1 validation test
?? tests/fixtures/valid_attempt_record_mechanical_fail.json   NEW (schema-valid veto record)
?? qa_qc/reports/CA-DOC-1_iter1_coder.md            NEW (coder report)
?? qa_qc/reports/CA-DOC-1_iter1_qa.md                NEW (this report)
```

### 5.2 Byte-identity (fences)

`git diff 2d956a5 --stat -- corpus_architect schemas` → **empty**.
The wider fenced list (CONTRACT.md, DESIGN_CLI_WRAPPER_V1.md, README, LICENSE,
.gitattributes, .gitignore, pyproject.toml, .github, the three pre-existing
fixtures, tests/test_cli_wrapper.py, qa_qc/cycle_log.md) → **empty**.
No schema field added; no wrapper-code change.

### 5.3 EOL / CR bytes

`docs/HARVEST_HANDOFF.md` CR=0 (429 LF) · `tests/test_schemas.py` CR=0 (786 LF) ·
`tests/fixtures/valid_attempt_record_mechanical_fail.json` CR=0 (117 LF) ·
`qa_qc/reports/CA-DOC-1_iter1_coder.md` CR=0 (213 LF). LF-only throughout.

### 5.4 Coverage

- 116 tests, 0 skipped, 0 xfailed, 0 errors (pytest `-q` run; the base run was
  115/0 skipped for comparison).
- Semantic coverage added: the verdict-triple split is now pinned on a
  schema-valid mechanical-fail record (rule (d) routing vs the mechanical veto),
  and the fixture additionally exercises rules (a), (b), (c), (d), (e), (f) and
  the gate-bypass predicate — 9 loops, all load-bearing on it (§3.3).
- The pin now asserts the *general* rule (confidence AND mechanical-pass) over
  per-record pairs rather than a rule that only held on clean data.

### 5.5 Hygiene

`git worktree list` → main checkout only (falsification worktree removed) ·
`@(Get-Process python).Count` → 0 (no orphans) · no scratch directory added to
the repo by me (my evidence scripts lived in the approved temp dir and were
deleted with the worktree) · harvester repo clean.

---

## 6. Failures

None. D1–D4 all met on my own evidence; no battery item failed; no regression;
no scope drift; no false sentence; EOL clean; the pin survives neither the
conjunct-drop mutation nor the old rule.

---

## 7. Flags for the auditor (non-blocking, explicitly not failures)

1. **Coder side-claim "`Test-Path attempts` → False" is inaccurate.**
   `attempts/REQ-2026-12-12-001/attempt-1/` **exists** in the repo (gitignored
   scratch, `.gitignore:6`). It is **not** a CA-DOC-1 artefact: it is the
   CA-LOOP-1 live-e2e workspace (documented at `qa_qc/cycle_log.md:37` and
   `qa_qc/reports/CA-LOOP-1_E2E_2026-12-13.md`), its request id is
   `REQ-2026-12-12-001` (the task's fixture uses `REQ-2026-12-12-003`), and its
   file mtimes are 08:15–08:32 while the task files are 11:20. The claim is a
   stale side-observation, not a leak and not a D-criterion failure; the
   tracked scope is clean. (QAQC note: I did not delete it — it is base-commit
   state, not mine to remove.)
2. **The reworded sentence has no dedicated prose-pin test** (architect
   adjudication (2) — accepted, not failed on). The file pins other §4.1 phrases
   but never pinned the old "Hence" wording, so no existing pin regressed; the
   *semantic* pin is the substantive guard and it is now load-bearing.
3. **`is not` in the witness assert** (`tests/test_schemas.py:739`) — deliberate
   bool-identity style mirroring the asserts above; pytest-rewrite-safe.
4. **The fixture omits `min_test_pass_rate`** (architect adjudication (3)) — it
   is coherent: the live rule-(c) pin would force `satisfied:false` + EXEC-1
   evidence on such a criterion, which would cap confidence at 0.75 and defeat
   the "≥0.75 mechanical-fail" shape D2/D3 require; three deterministic
   criteria all satisfied yield the D3 exemplar confidence 1.0.
5. **The pin's `mechanical_pass` is test-side state keyed by `request_id`**, not
   a field on the record. That is exactly what D2 prescribes ("model
   `mechanical_pass` per record … NOT a schema field"); the schema stays closed
   and the wrapper-level equivalent is pinned separately at
   `tests/test_cli_wrapper.py:631`.

---

## 8. Unverified

- A live run against the REAL harvester with network/model — ASSERTED (out of
  scope; this task is doc + test only and touches no code path).
- The mechanical-fail fixture's `export_report` contents (the BLOCKED
  contributor) are described in the record's `reason`/evidence prose but there is
  no export-report fixture file in the repo — the fixture is a *record*, not a
  package; ASSERTED as faithful to `evaluate.mechanical_pass`'s veto semantics
  (BLOCKED contributor → mechanical-pass False), verified only through the
  schema/protocol layer.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2d956a5
HEAD_AT_RETURN: d0e5fac
TREE_AT_RETURN: 2 modified, 3 untracked (fixture + coder report + this QAQC report)
REPORT_PATH: qa_qc/reports/CA-DOC-1_iter1_qa.md
BATTERY:
  pytest:           PASS 116 passed (base 115; +1 new; pin strengthened)
  pyflakes:         PASS exit 0 (no output)
  schemas-compile:  PASS
  scope:            CLEAN — porcelain = 2 M (docs/HARVEST_HANDOFF.md +5/-2, tests/test_schemas.py +55/-4) + fixture + coder report (+ this report)
  byte-identity:    CLEAN — `git diff 2d956a5 --stat -- corpus_architect schemas` empty; wider fenced list empty
  eol:              CLEAN — CR=0 on all three task files (LF-only)
CRITERIA:
  D1 MET — §4.1:250-254 states accepted == (confidence >= 0.75 AND mechanical-pass) + the veto-at-gate case (accepted:false, outcome pass-to-architect) + rule-(d) routing on confidence alone + the pin reference; definition 242-248 intact; diff = one hunk, 2 lines removed, both from the Hence sentence
  D2 MET — pin asserts `accepted is (gate and mechanical_pass)` over per-record pairs (mechanical_pass test-side, not a schema field); MY OWN conjunct-drop mutation FAILS the pin (AssertionError REQ-2026-12-12-003, assert False is True, test_schemas.py:728); old clean sweep + both boundary asserts preserved verbatim; exactly 4 lines removed, all replaced by stronger forms
  D3 MET — tests/fixtures/valid_attempt_record_mechanical_fail.json: 0 schema errors vs the fenced schema, extra top-level keys [], conf 1.0, accepted False, outcome pass-to-architect, approvals [], 3 deterministic criteria satisfied, no architect_decision; load-bearing in all 9 semantic loops (8/8 in-memory rule mutations DETECTED + the pin)
  D4 MET — 116 passed / pyflakes 0 / schemas compile / fenced diff empty / CR 0-0-0; falsification at 2d956a5 in a removed worktree: F1 old rule -> AssertionError REQ-2026-12-12-003, F1b fixture inert (65 passed), F2a FileNotFoundError, F2b 66 passed, F2c mutation -> 1 failed 65 passed
FIRSTHAND:
  - item 1 (D1 sentence 242-254)     PASS — conjunct restored, veto-at-gate case, rule-d routing, pin referenced, definition intact, one hunk only (5+/2-)
  - item 2 (D2 pin strengthened)     PASS — my conjunct-drop mutation fails the pin; old sweep + boundary asserts preserved; removed lines audited (4)
  - item 3 (D3 fixture)              PASS — schema-valid, no new fields, conf 1.0/accepted false/pass-to-architect/approvals [], coherent with and load-bearing in all 9 loops
  - item 4 (D4 battery + falsify)    PASS — 116 green; worktree at 2d956a5: old pin fails right-reason, fixture inert at base, mutation fails; worktree removed
  - item 5 (no regression / scope)    PASS — base_ids=115 vs current_ids=116, zero removals/renames; corpus_architect + schemas + all other fenced files byte-identical; three flags applied as adjudicated
  - item 6 (truthfulness)             PASS — loop.py:201-209 (accepted = confidence >= GATE and mechanical; outcome pass-to-architect unconditional at the gate) + evaluate.py:172-194 match the reworded sentence; no false clause; CR=0
FLAGS_FOR_AUDITOR:
  - Coder side-claim "Test-Path attempts -> False" is inaccurate (attempts/REQ-2026-12-12-001 exists) — it is the base-commit CA-LOOP-1 live-e2e gitignored scratch (mtimes 08:15 vs task 11:20, different request id), NOT a CA-DOC-1 leak; tracked scope clean
  - No prose-pin for the reworded sentence (architect adjudication (2) — accepted, not failed on); the semantic pin is the substantive guard
  - Fixture omits min_test_pass_rate (architect adjudication (3)) — rule-c coherence for the 1.0 exemplar
UNVERIFIED:
  - A live run against the REAL harvester — ASSERTED (out of scope; doc+test only, no code path touched)
  - The fixture's export_report BLOCKED contributor — ASSERTED as faithful to evaluate.mechanical_pass's veto semantics; verified only at the schema/protocol layer (no export-report fixture file exists)
VERDICT: PASS
=== END RETURN ===
```