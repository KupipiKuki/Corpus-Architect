# Coder Handoff — `CA-SCHEMA-1` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`
> **Base commit (HEAD):** `966398a`
> **Working tree at issue:** DIRTY — iteration-1 delivery (4 modified + new files)
> plus QAQC evidence under `qa_qc/reports/`

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 returned DONE but QAQC returned
**FAIL** with two defects, both confined to rule (d). Fix exactly the required
changes below — do not redo accepted work. All other iteration-1 work was
verified clean firsthand by QAQC (schemas purely additive and S1/S2-exact, 24
non-vacuous negatives, falsification both ways, packaging, decision records,
deviations ACCEPTED).

Rules: scope discipline; no commits; do not weaken/delete existing tests;
UTF-8/LF (CR = 0); do not touch the harvester repo; schemas are **fenced
byte-identical** this iteration (the defects are doc + test coverage, not schema).

---

## 2. Prior-iteration FAIL items (verbatim from `qa_qc/reports/CA-SCHEMA-1_iter1_qa.md` §7)

> ### FAILURE 1 — Rule (d) is stated twice, incompatibly, in `docs/HARVEST_HANDOFF.md` §4.1, and the shipped pin enforces only one of the two readings (one of the two canonical sentences is false)
>
> **Required change (acceptance-testable).** Reconcile §4.1 and the pin so exactly one
> rule is stated and enforced. Either
>
> * **(A) terminal routes win** — keep "regardless of confidence" in §4.1 and change
>   `test_gate_routes_records` so that, when `confidence >= CONFIDENCE_GATE`,
>   `outcome` may be `{"pass-to-architect", "exhausted", "blocked"}`; or
> * **(B) the gate wins** — delete/qualify "regardless of confidence" in §4.1 so the
>   terminal-route exception is explicitly scoped to the below-gate branch, matching the
>   current assertion.
>
> *Acceptance test:* a record with `verdict.confidence = 0.75` and
> `verdict.outcome = "exhausted"` must be accepted by `test_gate_routes_records`, **or**
> `docs/HARVEST_HANDOFF.md` §4.1 must no longer assert that terminal routes apply
> "regardless of confidence". Whichever branch is chosen, the doc sentence and the
> assertion must state the same rule.

> ### FAILURE 2 — Rule (d)'s below-gate direction ("confidence < 0.75 -> refine / request-more") has no data coverage: a deliberately wrong implementation of it passes the entire suite
>
> **Required change (acceptance-testable).** Add at least one record that sits **below**
> the gate — a fixture and/or a doc example with `verdict.confidence < 0.75` and
> `verdict.outcome` in `{"refine", "request-more"}` — and assert the below-gate routing on
> it (the existing `else` branch will then fire on real data).
> *Acceptance test:* re-running mutation M6 (below-gate branch inverted to assert
> `"pass-to-architect"`) must then make the suite **fail**, and the suite must stay green
> with the honest assertion.

---

## 3. Architect adjudications (binding)

1. **FAILURE 1 → option (B), the gate wins.** The owner rule is unconditional:
   at confidence ≥ 0.75 the Corpus Architect passes the dataset(s) to the primary
   architect. Request-level exhaustion is a fact about the request loop, recorded
   in request state / lessons-learned — not an attempt outcome that overrides the
   gate. `exhausted`/`blocked` are terminal routes **below the gate**, when
   refine/request-more is not viable. Correct the §4.1 sentence (currently
   "`exhausted` and `blocked` remain terminal routes regardless of confidence.")
   to the below-gate reading, and make rule (d)'s parenthetical agree.
   `test_gate_routes_records` stays as shipped. **Issuer-defect record:** the
   ambiguity originated in the iteration-1 handoff S5(d) wording
   ("exhausted/blocked remain terminal routes" without scoping) — an issuer
   defect of the HANDOFF-1 fence class, not a coder invention.
2. **FAILURE 2 → add below-gate coverage.** A new record variant (new fixture
   `tests/fixtures/valid_attempt_record_below_gate.json` or an in-test constructed
   record — your choice) with confidence < 0.75 (e.g. 2/4 = 0.5) and outcome
   `refine` or `request-more`, satisfying ALL schema + semantic rules (a)–(f)
   (criteria_results coverage, arithmetic, rule (c) for min_test_pass_rate,
   qualified-key spelling). It must flow through `_all_valid_records()` (or an
   equivalent extended set) so every semantic test exercises it. Prove the M6
   mutation now fails: run it on a COPY under `qa_qc/reports/` and quote the
   failure; the honest suite stays green.
3. **Promoted flags (cheap truthfulness/coverage fixes, now required):**
   - **RC3 (QAQC flag 1 / M8):** exercise `return-for-archival` — a second
     architect_decision variant in the semantic tests (or assert the schema enum
     directly, so narrowing the enum to `["submit"]` fails the suite). Prove the
     M8-class mutation fails on a copy.
   - **RC4 (QAQC flags 2, 3, 7):** (a) §6's "A machine-readable mirror lives in
     `tests/fixtures/valid_attempt_record.json`" is inaccurate — the fixture is a
     sibling variant (8 fields differ); correct the wording. (b) CONTRACT.md
     §9b's superseded marker does not cover the surviving sentence "No confidence
     figure exists anywhere in the chain today:" which is now false — extend the
     dated marker to cover it (preserve the history, do not delete). (c) §4.1's
     "JSON Schema cannot express the cross-field rules (a), (b), (e)" enumeration
     omits that (d)'s routing is also protocol (the schema does not enforce
     confidence→outcome); state the enumeration accurately ((f)'s vocabulary IS
     schema-expressed via the enum).
   - **RC5 (QAQC flag 5):** add a minimal `.gitignore` (`__pycache__/`, `*.pyc`,
     `.pytest_cache/`, `*.egg-info/`) — `.gitattributes` cannot ignore, and any
     pytest run leaves untracked `.pyc` noise.

---

## 4. Expected file set (iteration 2)

- Modified: `docs/HARVEST_HANDOFF.md`, `docs/CONTRACT.md`, `tests/test_schemas.py`.
- New (optional per RC2 choice): `tests/fixtures/valid_attempt_record_below_gate.json`;
  new (required): `.gitignore`; your report `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md`.
- **Fenced byte-identical:** both schemas, `pyproject.toml`,
  `.github/workflows/ci.yml`, `tests/fixtures/valid_request.json`,
  `tests/fixtures/valid_attempt_record.json`, `README.md`, `LICENSE`,
  `.gitattributes`, and all iteration-1 evidence under `qa_qc/reports/`.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff --stat 966398a
```

Expected: all iteration-1 tests still green plus the new coverage (report the
exact count); pyflakes 0; schemas compile; scope = §4's set; CR = 0 in every
new/modified file. Plus the two mutation proofs (M6-class and M8-class) on
copies under `qa_qc/reports/`, quoted verbatim.

---

## 6. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter2_coder.md`; end it and your chat reply with
the identical block (same shape as iteration 1, ROLE: CODER, ITERATION: 2,
BASE_COMMIT: 966398a), including:

```
PRIOR_ITEMS:
  - FAILURE 1    CLOSED | OPEN | PARTIAL — <evidence: the corrected sentence + the unchanged pin>
  - FAILURE 2    CLOSED | OPEN | PARTIAL — <evidence: below-gate record + M6 mutation failure quoted>
  - RC3          CLOSED | OPEN | PARTIAL — <evidence: return-for-archival coverage + M8 mutation failure quoted>
  - RC4          CLOSED | OPEN | PARTIAL — <evidence: three wording fixes>
  - RC5          CLOSED | OPEN | PARTIAL — <evidence: .gitignore>
```

VERDICT: DONE | BLOCKED | NEEDS-DECISION. Observed values only.

---

## 7. Definition of done

- Exactly one rule (d) is stated and enforced: gate unconditional at ≥ 0.75;
  terminal routes below the gate; doc and pin agree.
- The below-gate branch fires on real data; M6-class and M8-class mutations fail.
- The three truthfulness wording fixes and the .gitignore land.
- Schemas and all other fenced files byte-identical; battery green; CR = 0.
