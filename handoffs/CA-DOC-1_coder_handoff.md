# Coder Handoff — `CA-DOC-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `2d956a5`, baseline 115 passed)
> **Working tree at issue:** CLEAN
> **Authority:** CA-LOOP-1 auditor ruling (flag a): the verdict-triple split is
> the CORRECT semantics (accepted carries the mechanical veto, outcome the rule-d
> routing); the §4.1 doc sentence + its canonical pin are the defect. Owner
> direction 2026-12-13: doc reconciliation. Do NOT force outcome=blocked.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** small task: reconcile the §4.1
verdict-triple sentence and its canonical pin with the correct semantics (which
the CODE already implements — `evaluate.py`/`loop.py` are correct and FENCED).
You do not verify your own work — an independent QAQC pass follows.

Rules: scope discipline; no drive-by refactors; no new dependencies; no commits;
UTF-8/LF (CR=0); the wrapper code (corpus_architect/) is FENCED byte-identical
(it is already correct); the schemas are FENCED (no new fields).

---

## 2. Objective

**The defect (verified):** `docs/HARVEST_HANDOFF.md` §4.1 "The verdict triple"
defines `accepted` correctly (lines ~245-247: "true if and only if confidence >=
0.75 AND the harvester's mechanical checks passed"), but line ~249-251 then says
"Hence `accepted == (confidence >= 0.75)` on every well-formed record" — dropping
the mechanical conjunct, literally false for a mechanically-failed record at
≥0.75 (accepted=false, outcome=pass-to-architect). The canonical pin
`tests/test_schemas.py::test_accepted_equals_the_gate_judgement` asserts
`accepted is (confidence >= CONFIDENCE_GATE)` over `_all_valid_records()` (all
clean/mechanical-pass fixtures) — pinning the wrong general rule.

**Acceptance criteria (verbatim):**

> **D1.** Reword the §4.1 "Hence …" sentence (~249-251) to the correct semantics:
> `accepted == (confidence >= 0.75 AND mechanical-pass)`; a mechanically-failed
> record at ≥0.75 has `accepted=false` while `outcome` stays `pass-to-architect`
> (rule (d) routes on confidence alone). Keep the preceding definition
> (~242-248) intact; reference the pin. No other §4.1 change.
>
> **D2.** Update `test_accepted_equals_the_gate_judgement` to pin the CORRECT
> general rule: `accepted == (confidence >= 0.75 AND mechanical_pass)`, modeling
> `mechanical_pass` per record (the clean fixtures are mechanical-pass=True; add
> a mechanical-FAIL case with confidence >= 0.75, accepted=false,
> outcome=pass-to-architect). The pin must FAIL if the mechanical conjunct is
> dropped (i.e. a mechanical-fail record at ≥0.75 with accepted=false is
> exercised, so asserting `accepted is (confidence>=0.75)` alone would fail).
> This is a STRENGTHENING (the general rule + the mechanical-fail case), not a
> weakening — document it.
>
> **D3.** Add a schema-VALID mechanical-fail record (a new fixture
> `tests/fixtures/valid_attempt_record_mechanical_fail.json` or a constructed
> record in the test): confidence >= 0.75 (e.g. 1.0, all criteria satisfied),
> `accepted=false` (the mechanical veto), `outcome=pass-to-architect`,
> `approved_datasets=[]` (a BLOCKED export approves nothing). It MUST validate
> against `attempt_record.schema.json` (additionalProperties:false — NO new
> fields; mechanical_pass is modeled in the TEST, not a schema field).
>
> **D4.** Battery: CA pytest green (115 prior + new; the canonical pin UPDATED
> not weakened; exact count); `python -m pyflakes corpus_architect tests` exit 0;
> both schemas compile; CR=0; the wrapper code + schemas + all other files
> byte-identical. Falsification: the updated pin / mechanical-fail fixture fail
> at the base `2d956a5` for the right reason (the old pin asserted the wrong
> rule; the fixture is new).

---

## 3. Binding context

- The CODE is correct: `evaluate.mechanical_pass` (no BLOCKED + no view failures,
  REVIEW owner-resolved) and `loop.py` (`accepted = confidence >= 0.75 AND
  mechanical`; outcome ≥0.75 → pass-to-architect unconditional). DO NOT change
  them — this is a DOC + TEST reconciliation only.
- The CA-LOOP-1 auditor ruling (qa_qc/reports/CA-LOOP-1_iter1_audit.md, flag a):
  the verdict-triple split is correct; forcing outcome=blocked would contradict
  rule (d). The doc sentence + canonical pin are the defect.
- The attempt_record schema: verdict.accepted (bool), confidence (0..1), outcome
  enum (pass-to-architect etc.), approved_datasets (array). A mechanical-fail
  record (confidence 1.0, accepted false, outcome pass-to-architect, approvals [])
  is schema-valid — the schema does not couple accepted to confidence (that is
  the protocol rule, now correctly pinned).
- Test pattern: `_all_valid_records()` = fixtures + doc example; the pin iterates
  records. Model mechanical_pass as a per-record attribute in the test (e.g. a
  list of (record, mechanical_pass) pairs, or a helper), NOT a schema field.

---

## 4. Expected file set

- Modified: `docs/HARVEST_HANDOFF.md` (§4.1 verdict-triple "Hence" sentence ONLY),
  `tests/test_schemas.py` (the canonical pin update + the mechanical-fail case).
- New (optional per D3): `tests/fixtures/valid_attempt_record_mechanical_fail.json`;
  `qa_qc/reports/CA-DOC-1_iter1_coder.md`.
- Fenced byte-identical: `corpus_architect/` (all), both schemas, `docs/CONTRACT.md`,
  `docs/DESIGN_CLI_WRAPPER_V1.md`, README, LICENSE, .gitattributes, .gitignore,
  pyproject, ci.yml, the existing fixtures, the cycle log, the harvester repo.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
```

Plus: the mechanical-fail fixture validates; falsification at `2d956a5` (worktree,
never stash, removed); CR byte scan.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-DOC-1_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2d956a5
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-DOC-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 .. D4          MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.

---

## 7. Definition of done

- D1–D4 met; the §4.1 sentence states the correct semantics; the canonical pin
  exercises the mechanical-fail case (strengthened); the fixture schema-valid;
  code/schemas untouched; battery green; CR=0; falsification proven.
