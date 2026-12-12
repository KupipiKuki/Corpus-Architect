# QAQC Handoff — `CA-SCHEMA-1` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`
> **Base commit (HEAD):** `dd572b5`
> **Working tree at issue:** DIRTY — iteration-1 delivery + iteration-2 fixes +
> evidence under `qa_qc/reports/`

---

## 1. Your role

You are **QAQC**, iteration 2 (MiniMax M3.1 Flash; coder: Qwen3.8 Flash).
Iteration 1 was your FAIL (two rule-(d) defects). The coder returned DONE with
all prior items CLOSED. Verify the fixes firsthand and confirm no regression in
the accepted iteration-1 work. Skepticism, not repair; write only under
`qa_qc/reports/`; no commits; never touch the harvester repo except read-only
untouched-proof.

---

## 2. Binding inputs

- Task contract: `handoffs/CA-SCHEMA-1_coder_handoff.md` (S1–S10, iteration 1).
- Iteration-2 contract: `handoffs/CA-SCHEMA-1_coder_handoff_iter2.md` — the
  prior FAIL items verbatim, the architect adjudications (option B: the gate
  wins; RC3–RC5 promoted flags), the expected file set, and the fences.
- Your iteration-1 report: `qa_qc/reports/CA-SCHEMA-1_iter1_qa.md` (FAILURES 1/2,
  flags 1–8, mutation sandbox M1–M10).
- Coder iteration-2 report: `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md`
  (reproduced verbatim in §3 below).

**Acceptance for iteration 2:** FAILURE 1 and FAILURE 2 closed per their
acceptance tests (quoted in the iter-2 handoff §2); RC3, RC4, RC5 closed per
§3; all iteration-1 acceptance (S1–S10) still holds; fenced files byte-identical
(both schemas, pyproject.toml, ci.yml, both iteration-1 fixtures, README,
LICENSE, .gitattributes, iteration-1 evidence); no existing test weakened.

---

## 3. Coder's iteration-2 report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md`:

# Evidence Report — CA-SCHEMA-1 (iteration 2, CODER)

| Field | Value |
|---|---|
| Task | CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iter-2 defect fixes) |
| Role | CODER |
| Iteration | 2 |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `966398a` (recorded handoff base) |
| Dispatch HEAD | `dd572b5` (iter2 handoff-issue commit) — unchanged; no commit made |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0 |
| Verdict | **DONE** |

Binding contract: `handoffs/CA-SCHEMA-1_coder_handoff_iter2.md`. Prior FAIL items
quoted verbatim in its §2; architect adjudications (option B; promoted flags
RC3–RC5) in its §3.

---

## 1. What was done (iteration 2 only)

1. **FAILURE 1** — reconciled `docs/HARVEST_HANDOFF.md` §4.1 to adjudicated
   option (B) (gate wins): the "regardless of confidence" sentence is gone; the
   gate routing arrow block and the following prose now state ONE rule — the
   ≥ 0.75 route to `pass-to-architect` is unconditional, and `exhausted`/`blocked`
   are terminal routes **below the gate** only. Rule (d)'s parenthetical corrected
   to the same reading. `test_gate_routes_records` **stays as shipped** (body
   byte-identical to iteration 1, now at `tests/test_schemas.py:270-276`; the only
   change relevant to it is that `_all_valid_records()` grew one record).
2. **FAILURE 2** — added `tests/fixtures/valid_attempt_record_below_gate.json`
   (confidence 0.5 = 2/4, outcome `refine`) wired through
   `_all_valid_records()` (`tests/test_schemas.py:99`) so every semantic test
   exercises the below-gate branch; added explicit below-gate pins; re-ran the
   M6-class mutation on a copy — it now FAILS the suite (quoted §4).
3. **RC3** — two new tests pin `return-for-archival`: direct schema-enum
   assertion + a `return-for-archival` variant validated through the record
   schema. M8-class mutation on a copy now FAILS (two tests) — quoted §4.
4. **RC4** — three truthfulness wording fixes (§5).
5. **RC5** — new `.gitignore` (`__pycache__/`, `*.pyc`, `.pytest_cache/`,
   `*.egg-info/`).

No iteration-1 accepted work redone. No commits. Harvester repo untouched.

## 2. FAILURE 1 — reconciliation evidence (option B)

`docs/HARVEST_HANDOFF.md:198-209` (final state, verbatim):

```
confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
                                                          submit | return-for-archival
confidence <  0.75  ->  refine or request-more, with exhausted/blocked
                        as terminal routes when neither is viable
```

At confidence ≥ 0.75 the route to `pass-to-architect` is **unconditional** (owner
rule, `CONTRACT.md` §9b/§9d). `exhausted` and `blocked` are terminal routes
**below the gate** — when confidence < 0.75 and neither refine nor request-more
is viable. This is the one rule (d), stated here and pinned by
`test_gate_routes_records` in `tests/test_schemas.py`.

`docs/HARVEST_HANDOFF.md:226-228` (rule (d) bullet, final state):

- **(d)** confidence ≥ 0.75 routes the outcome to `pass-to-architect`
  unconditionally; below the gate, refine or request-more — with
  exhausted/blocked terminal only there, when neither is viable;

Unchanged pin (`tests/test_schemas.py:270-276`, body as shipped in iteration 1):

```python
def test_gate_routes_records() -> None:
    for record in _all_valid_records():
        confidence = record["verdict"]["confidence"]
        if confidence >= CONFIDENCE_GATE:
            assert record["outcome"] == "pass-to-architect"  # rule (d)
        else:
            assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}
```

Acceptance test (option B branch): `grep "regardless of confidence" docs/HARVEST_HANDOFF.md`
→ **0 hits**; the doc no longer asserts the contradicted claim, and the
`>=`-branch has no terminal-route exception, matching the pin. The QAQC probe case
(0.75 + `exhausted`) is now doc-consistent: neither the doc nor the pin permits it.
The below-gate half of the same rule is pinned on data by
`test_below_gate_terminal_routes_are_legal` (`tests/test_schemas.py:294-303`).

## 3. FAILURE 2 — new below-gate coverage

`tests/fixtures/valid_attempt_record_below_gate.json` — fully valid record on the
`< 0.75` side, embedded handoff is its own valid request (`REQ-2026-12-11-002`,
criteria C-01..C-04):

| Rule | Fixture content |
|---|---|
| (a) coverage | `criteria_results` = {C-01..C-04}, each exactly once, matching the embedded handoff |
| (b) arithmetic | satisfied = C-02, C-03 → 2/4 = 0.5 = `verdict.confidence` (< 0.75) |
| (c) never-silent | C-04 `min_test_pass_rate` → `satisfied:false`, evidence names "EXEC-1" and "Test-execution verifier" |
| (d) gate | 0.5 < 0.75 → `outcome: "refine"` (else-branch of the pin fires on real data) |
| (e) spelling | `approved_datasets: ["kaggle:some-org/py-drills"]` — qualified-key pattern; from the request's own kaggle pin |
| (f) | no `architect_decision` (correct: rule (f) applies to pass-to-architect rulings only) |
| counters | 112+31 = 143 new rows < 250 (C-01 fails); 42/(42+143) = 0.227 ≤ 0.5 (C-02 passes); providers huggingface+kaggle both present (C-03 passes) |

New tests (`tests/test_schemas.py`): `test_below_gate_record_fixture_validates`
(:118), `test_below_gate_record_embeds_a_valid_request` (:122),
`test_below_gate_record_sits_below_the_gate` (:285, pins confidence < gate,
2/4 arithmetic and `refine`), `test_below_gate_terminal_routes_are_legal` (:294).

## 4. Mutation proofs (copies under `qa_qc/reports/CA-SCHEMA-1_iter2_evidence/`, never the task tree)

Driver: `probe_mutations.py`; raw capture: `probe_mutations.out.txt`. Each variant
copies `docs/`, `schemas/`, `tests/` into its own sandbox dir and runs the task's
own suite there. Verbatim results:

**Control (unmutated copy):** `exit=0` — `47 passed in 0.43s`.

**M6-class** (`honest_control` + below-gate assertion of `test_gate_routes_records`
replaced with `assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)`):

```text
VARIANT M6_invert_below_gate_branch: exit=1
.....................................F.........                          [100%]
================================== FAILURES ===================================
__________________________ test_gate_routes_records ___________________________
...
            else:
>               assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)
E               AssertionError: assert 'refine' == 'pass-to-architect'
E
E                 - pass-to-architect
E                 + refine
tests\test_schemas.py:276: AssertionError
=========================== short test summary info ===========================
FAILED tests\test_schemas.py::test_gate_routes_records - AssertionError: asse...
1 failed, 46 passed in 0.49s
```

Iteration 1 the same mutation reported `41 passed` (FAILURE 2). Now **CAUGHT**.

**M8-class** (`architect_decision.decision` enum narrowed to `["submit"]` in the
copied record schema):

```text
VARIANT M8_narrow_architect_decision_enum: exit=1
............................................FF.                          [100%]
================================== FAILURES ===================================
______________ test_architect_decision_enum_is_owner_vocabulary _______________
>       assert set(enum) == {"submit", "return-for-archival"}
E       AssertionError: assert {'submit'} == {'return-for-...al', 'submit'}
tests\test_schemas.py:330: AssertionError
_________________ test_return_for_archival_variant_validates __________________
...
>           raise error
E           jsonschema.exceptions.ValidationError: 'return-for-archival' is not one of ['submit']
E           Failed validating 'enum' in schema['properties']['architect_decision']['properties']['decision']:
E               {'type': 'string', 'enum': ['submit']}
tests\test_schemas.py:343: ValidationError
FAILED tests\test_schemas.py::test_architect_decision_enum_is_owner_vocabulary
FAILED tests\test_schemas.py::test_return_for_archival_variant_validates - js...
2 failed, 45 passed in 0.52s
```

Iteration 1 M8 reported `41 passed` (FLAG 1). Now **CAUGHT** by two tests.
The honest suite stays green (§6). Sandbox `__pycache__`/`.pytest_cache` build
artifacts were deleted after the runs; `probe_mutations.out.txt` was re-saved
UTF-8/LF (Tee-Object had written UTF-16 CRLF).

## 5. RC3/RC4/RC5 — observed evidence

**RC3** — `test_architect_decision_enum_is_owner_vocabulary`
(`tests/test_schemas.py:326-330`) asserts the schema `enum` value directly
(`set(enum) == {"submit", "return-for-archival"}`);
`test_return_for_archival_variant_validates` (:333-346) validates a
`return-for-archival` `architect_decision` on a pass-to-architect copy of the
fixture through `RECORD_VALIDATOR`. M8-class mutation fails both (quoted above).

**RC4(a)** — `docs/HARVEST_HANDOFF.md:251-257` now reads: "Machine-readable
companion fixtures live in `tests/fixtures/valid_attempt_record.json` — a sibling
variant of this example (different request, package and timestamps, not a
byte-for-byte mirror) — and `tests/fixtures/valid_attempt_record_below_gate.json`
(the below-gate case: confidence 0.5, outcome `refine`, §4.1d)." The "machine-readable
mirror" claim: **0 hits** in the doc.

**RC4(b)** — `docs/CONTRACT.md:223-227`: the dated marker now states "This marker
extends over the sentence that follows **and the table it introduces**: 'No
confidence figure exists anywhere in the chain today' was true as of 2026-12-10;
since CA-SCHEMA-1 the attempt record's verdict carries `confidence`." History
preserved: the sentence "No confidence figure exists anywhere in the chain today:"
still present at :228; "What \"75%\" measures is still open" untouched.

**RC4(c)** — `docs/HARVEST_HANDOFF.md:211-216`: enumeration now reads "JSON Schema
cannot express the cross-field rules (a), (b), (d), (e) — nor the (f) precondition
that `architect_decision` follows a pass-to-architect verdict; only (f)'s
`submit` | `return-for-archival` vocabulary is schema-expressed, via the
`architect_decision.decision` enum."

**RC5** — `.gitignore` (46 bytes, LF): `__pycache__/`, `*.pyc`, `.pytest_cache/`,
`*.egg-info/`. After this iteration's pytest runs, `git status --porcelain -uall`
lists **no** `__pycache__`/`.pyc` entries (verified §6).

## 6. Mandatory battery (observed, verbatim)

```text
$ python -m pytest tests -q
...............................................                          [100%]
47 passed in 0.41s          (re-run at report time: 47 passed in 0.34s)
PYTEST_EXIT=0

$ python -m pyflakes tests
PYFLAKES_EXIT=0             (no output)

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
COMPILE_EXIT=0

$ git -C "C:\Git\Dataset Harvester" status --porcelain   (read-only check)
0 lines (HEAD 4342841)
```

47 = 41 iteration-1 tests (all still green, none weakened/deleted/skipped)
+ 6 new: 8 positive (6+2 new below-gate fixture pins) + 2 doc-example + 24
keyword/path-anchored negatives + 13 semantic (9 + 4 new).

## 7. Scope / fences / EOL

`git status --porcelain` (final, this report included) — coder-work entries:

```text
 M docs/CONTRACT.md
 M docs/HARVEST_HANDOFF.md
 M schemas/attempt_record.schema.json      (iteration-1 state, fenced unchanged)
 M schemas/harvest_request.schema.json     (iteration-1 state, fenced unchanged)
?? .gitignore
?? tests/fixtures/valid_attempt_record_below_gate.json
?? qa_qc/reports/CA-SCHEMA-1_iter2_coder.md
?? qa_qc/reports/CA-SCHEMA-1_iter2_evidence/**        (mutation proofs on copies)
```

plus the pre-existing iteration-1 untracked set (unchanged).
`git diff --stat 966398a`: `docs/CONTRACT.md +55`, `docs/HARVEST_HANDOFF.md +214`,
`handoffs/CA-SCHEMA-1_coder_handoff_iter2.md +157` (architect commit `dd572b5`, not
coder work), both schemas unchanged from their iteration-1 diff; untracked files are
outside diff-stat.

**Fence check** — sha256 of the 9 fenced paths re-computed after all edits and
matched the pre-edit baseline exactly (9/9 MATCH): both schemas, `pyproject.toml`,
`.github/workflows/ci.yml`, `tests/fixtures/valid_request.json`,
`tests/fixtures/valid_attempt_record.json`, `README.md`, `LICENSE`,
`.gitattributes`. Iteration-1 evidence under `qa_qc/reports/CA-SCHEMA-1_iter1_evidence/`
and the two iteration-1 reports were not written to.

**CR byte-scan** (all files I created/modified this iteration, CR = 0, UTF-8):

```text
docs/HARVEST_HANDOFF.md      16634 bytes  CR=0
docs/CONTRACT.md             17283 bytes  CR=0
tests/test_schemas.py        14726 bytes  CR=0
tests/fixtures/valid_attempt_record_below_gate.json  4304 bytes  CR=0
.gitignore                      46 bytes  CR=0
qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.py   CR=0
qa_qc/reports/CA-SCHEMA-1_iter2_evidence/probe_mutations.out.txt  CR=0 (re-saved)
```

## 8. Deviations

None this iteration. All five work items implemented per the adjudications.

## 9. Risks for the auditor / QAQC

- `test_gate_routes_records` remains the sole schema-side pin for rule (d); its
  doc twin sentence at §4.1:205-209 is now the only normative statement. Future
  edits to either must keep both sides (M6-class now catches regressions on the
  below-gate direction, M7-class on the above-gate direction — control coverage
  re-proven by the honest sandbox copy).
- The below-gate fixture's embedded request is a sibling of
  `tests/fixtures/valid_request.json` (intentionally different thresholds so
  criteria coverage/arithmetic tests exercise real variation).
- `return-for-archival` coverage is a constructed in-test variant (deepcopy of the
  above-gate fixture), not a third on-disk record — the handoff's option "or
  assert the schema enum directly" path; both mechanisms are present.
- CI on a GitHub-hosted runner: still ASSERTED, not executed (unchanged from
  iteration 1; no push).

## 10. === HANDOFF RETURN ===

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 2 defect fixes)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 966398a
HEAD_AT_RETURN: dd572b5
TREE_AT_RETURN: 4 modified, iteration-1 untracked set + .gitignore + tests/fixtures/valid_attempt_record_below_gate.json + qa_qc/reports/CA-SCHEMA-1_iter2_coder.md + qa_qc/reports/CA-SCHEMA-1_iter2_evidence/**
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter2_coder.md
PRIOR_ITEMS:
  - FAILURE 1  CLOSED — docs/HARVEST_HANDOFF.md:205-209 states the gate as unconditional at >=0.75 with exhausted/blocked terminal only below the gate; rule (d) bullet :226-228 agrees; "regardless of confidence" = 0 hits; test_gate_routes_records body unchanged as shipped (tests/test_schemas.py:270-276)
  - FAILURE 2  CLOSED — tests/fixtures/valid_attempt_record_below_gate.json (confidence 0.5 = 2/4, outcome refine) flows through _all_valid_records (tests/test_schemas.py:99); M6-class mutation on copy: "FAILED tests\test_schemas.py::test_gate_routes_records - AssertionError: assert 'refine' == 'pass-to-architect'; 1 failed, 46 passed" (honest control copy: 47 passed; task suite: 47 passed exit 0)
  - RC3      CLOSED — test_architect_decision_enum_is_owner_vocabulary (:326) pins the schema enum directly; test_return_for_archival_variant_validates (:333) validates the second ruling; M8-class mutation on copy: "2 failed, 45 passed" — enum test (assert {'submit'} == {'return-for-...al', 'submit'}) + ValidationError "'return-for-archival' is not one of ['submit']"
  - RC4      CLOSED — (a) §6 wording :251-257 "companion fixtures ... sibling variant ... not a byte-for-byte mirror", "machine-readable mirror" 0 hits; (b) CONTRACT.md :223-227 marker extended over the surviving sentence (:228, preserved) and its table; (c) §4.1 :211-216 enumeration now includes (d) and the (f) precondition, (f) vocabulary noted as schema-expressed via the enum
  - RC5      CLOSED — .gitignore (46 bytes, LF): __pycache__/, *.pyc, .pytest_cache/, *.egg-info/; post-run git status lists no .pyc entries
BATTERY:
  pytest:           PASS 47 passed in 0.41s (41 iteration-1 green + 6 new; exit 0)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS "schemas compile" exit 0
  scope:            CLEAN — modified docs/HARVEST_HANDOFF.md, docs/CONTRACT.md, tests/test_schemas.py; new .gitignore, below-gate fixture, this report + evidence dir; no commits
  byte-identity:    CLEAN — sha256 9/9 fenced files MATCH pre-edit baseline (both schemas, pyproject, ci.yml, both iteration-1 fixtures, README, LICENSE, .gitattributes); iteration-1 evidence untouched
  eol:              CLEAN — CR=0, UTF-8 in all 7 new/modified text files
FILES_CHANGED:
  - docs/HARVEST_HANDOFF.md — §4.1 rule (d) reconciled to option (B) (one canonical statement); (a)(b)(d)(e)+(f)-precondition protocol enumeration corrected; §6 mirror->companion wording + below-gate fixture pointer
  - docs/CONTRACT.md — §9b superseded marker extended over "No confidence figure exists anywhere in the chain today:" and its table (history preserved)
  - tests/test_schemas.py — VALID_RECORD_BELOW_GATE loaded; _all_valid_records() extended; +6 tests (2 fixture pins, 2 below-gate semantic pins, 2 return-for-archival pins); no existing test weakened or altered except the required set-extension
  - tests/fixtures/valid_attempt_record_below_gate.json — new (FAILURE 2 coverage)
  - .gitignore — new (RC5)
  - qa_qc/reports/CA-SCHEMA-1_iter2_coder.md — this evidence file
  - qa_qc/reports/CA-SCHEMA-1_iter2_evidence/ — probe_mutations.py + probe_mutations.out.txt + mutation_sandbox/ (copies only; task tree never mutated)
TESTS_ADDED: 6  # test_below_gate_record_fixture_validates, test_below_gate_record_embeds_a_valid_request, test_below_gate_record_sits_below_the_gate, test_below_gate_terminal_routes_are_legal, test_architect_decision_enum_is_owner_vocabulary, test_return_for_archival_variant_validates
RISKS_FOR_AUDITOR:
  - rule (d) doc sentence and pin are now one rule in two places; future edits must move both (M6/M7-class coverage proven)
  - return-for-archival exercised as constructed variant + enum pin (handoff-permitted), not a third on-disk record
  - CI on ubuntu-latest — still ASSERTED (no push)
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (iteration-1 local venv replay stands; file fenced unchanged this iteration)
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

Expected: **47 passed** (41 iteration-1 + 6 new); pyflakes 0; schemas compile;
scope = iteration-1 set + `.gitignore`,
`tests/fixtures/valid_attempt_record_below_gate.json`, iteration-2 report +
evidence. CR = 0 in every new/modified text file.

**Architect-observed at dispatch (compare, do not trust):** 47 passed (0.38 s);
pyflakes 0; schemas compile; `.gitignore` = the four required patterns;
README/LICENSE/.gitattributes diff-empty vs b8f8474; CR = 0 in the six iter-2
files; the architect reproduced BOTH mutation proofs on temp copies — control
47 green, M6 (below-gate branch inverted) FAILS, M8 (enum narrowed to
["submit"]) FAILS; the below-gate fixture is coherent (confidence 0.5 = 2/4,
outcome refine, C-04 unsatisfied with EXEC-1 evidence, kaggle-qualified
approved id); rule (d) now reads as one rule (gate unconditional ≥0.75;
terminal routes below the gate) in both the doc and the pin;
`test_gate_routes_records` body unchanged.

---

## 5. Firsthand requirements

1. **FAILURE 1 closure:** read §4.1 gate-routing prose + rule (d) bullet;
   confirm "regardless of confidence" is gone (grep), the doc and
   `test_gate_routes_records` state ONE rule (option B), and a 0.75+exhausted
   record is rejected by the semantic pin while the doc no longer permits it.
2. **FAILURE 2 closure:** the below-gate record flows through
   `_all_valid_records()`; it satisfies ALL schema + semantic rules (coverage,
   arithmetic 2/4, rule (c), qualified keys); re-run the M6-class mutation on a
   COPY under `qa_qc/reports/` and quote the failure; honest suite green.
3. **RC3:** the enum pin reads the SCHEMA enum (not a hard-coded set); the
   return-for-archival variant validates; re-run the M8-class mutation on a
   copy and quote the failure.
4. **RC4:** (a) §6 wording no longer claims a byte-for-byte mirror; (b) the
   CONTRACT §9b superseded marker covers the "No confidence figure exists…"
   sentence and its table, history preserved; (c) the protocol enumeration
   includes (d) and the (f) precondition, and notes (f)'s vocabulary is
   schema-expressed.
5. **RC5:** `.gitignore` exists with the four patterns; a pytest run leaves no
   untracked .pyc noise in `git status`.
6. **No regression:** all 24 iteration-1 negatives still keyword/path-anchored
   and non-vacuous (spot-check ≥5); falsification both ways still holds (new
   fixtures vs base b8f8474 schemas); doc examples still extracted-and-validated;
   the exact-0.75 boundary pin intact; no existing test weakened or deleted
   (diff `tests/test_schemas.py` against the iteration-1 state your report
   recorded — the only allowed change is the set extension + 6 new tests).
7. **Fences:** sha256 of the 9 fenced files matches the iteration-1 state
   (your iter-1 report/evidence recorded them; the schemas must be unchanged
   since your iter-1 audit). Iteration-1 evidence untouched.
8. **Truthfulness sweep:** read the entire iteration-2 diff (docs + tests +
   fixture + .gitignore). Every new sentence true; no new unsourced claim;
   the issuer-defect note (handoff S5(d) ambiguity) is accurately reflected.

---

## 6. Verdict rules

FAIL if any prior item is not closed per its acceptance test, any regression,
any fence violation, any false sentence, or any overclaim. PASS only when all
clean. Non-blocking judgments → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter2_qa.md`; end it and your chat reply with
the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 2)
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 966398a
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter2_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - FAILURE 1    CLOSED | OPEN | PARTIAL — <evidence>
  - FAILURE 2    CLOSED | OPEN | PARTIAL — <evidence incl. M6 re-run>
  - RC3          CLOSED | OPEN | PARTIAL — <evidence incl. M8 re-run>
  - RC4          CLOSED | OPEN | PARTIAL — <evidence>
  - RC5          CLOSED | OPEN | PARTIAL — <evidence>
FIRSTHAND:
  - <item 1..8>    PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason; FAIL requires numbered FAILURES
with evidence and an acceptance-testable required change.
