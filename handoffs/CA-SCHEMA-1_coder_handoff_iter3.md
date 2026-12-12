# Coder Handoff — `CA-SCHEMA-1` (iteration 3 — FINAL under the cap)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`
> **Base commit (HEAD):** `6205227`
> **Working tree at issue:** DIRTY — iterations 1–2 delivery + evidence
> **Iteration budget:** this is iteration 3 of 3. A further QAQC FAIL or auditor
> REJECT exhausts the cap → BLOCKED + owner escalation.

---

## 1. Your role

You are the **CODER**, iteration 3. Iteration 2 passed QAQC but the auditor
returned **REJECT** with two material findings (verified firsthand by the
architect). Fix exactly the required changes below. Do not redo accepted work.

Rules: scope discipline; no commits; no weakening/deleting existing tests;
UTF-8/LF (CR = 0); never touch the harvester repo.

---

## 2. Auditor REQUIRED-CHANGES (verbatim from `qa_qc/reports/CA-SCHEMA-1_iter1_audit.md`)

> 1. Govern outcome "accept" under the gate: at confidence >= 0.75 the only legal
>    outcome must be pass-to-architect (retire/alias accept, or document+pin
>    accept as post-submit only with non-empty approved_datasets) — acceptance:
>    a >=0.75 + outcome "accept" record is rejected by a test OR accept's exact
>    legal conditions are documented and enforced; mutating the permission back
>    must fail the suite
> 2. Pin rule (d)'s normative prose in docs/HARVEST_HANDOFF.md §4.1 — acceptance:
>    restoring "regardless of confidence" (or any contradicting route) makes the
>    suite fail; honest suite stays green

**Architect verification of the findings (firsthand):** the outcome enum is
`['accept', 'refine', 'request-more', 'exhausted', 'blocked', 'pass-to-architect']`;
a fixture mutated to `confidence: 1.0, outcome: "accept"` validates against the
schema; zero tests reference `"accept"`. The bypass is real. Rule (d)'s prose is
unpinned (the doc-pinning tests validate only the JSON examples).

---

## 3. Architect adjudications (binding)

1. **RC1 → RETIRE `accept` from the outcome enum** (the auditor's first option).
   Rationale: design stage, no consumers of the drafted enum; the owner flow has
   no CA-level final acceptance — final acceptance is
   `architect_decision.decision: "submit"`. Removing the value eliminates the
   bypass class by construction. New enum:
   `["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]`.
   **Issuer-design carry, recorded:** the hole survived iteration 1 because the
   architect's S2 constraint said "existing values unchanged", preserving the
   legacy value; the auditor's finding is upheld and this iteration supersedes
   that constraint for the outcome enum only.
   - Add a regression negative: `outcome: "accept"` is rejected by the schema
     (keyword `enum`, path `outcome`), at any confidence — include the auditor's
     exact probe shape (confidence 1.0 + accept) as a named negative case.
   - Sweep both docs for the retired value: any prose/example using outcome
     `accept` must be updated to the new vocabulary (the §4.5-style generic
     English "accept" in responsibility prose is fine; the ENUM value is not).
     Record the retirement as a dated note where the outcome vocabulary is
     documented.
2. **RC2 → pin rule (d)'s normative prose.** Add a test that reads
   `docs/HARVEST_HANDOFF.md` §4.1 and fails if the contradicted sentence returns
   or the routes drift: at minimum (a) assert the phrase "regardless of
   confidence" is ABSENT from the doc, and (b) assert the gate-routing fenced
   block still routes `>= 0.75` to `pass-to-architect` and `< 0.75` to
   refine/request-more with terminal routes below the gate (extract the block;
   pin its route lines, tolerant of whitespace). Prove it: on a COPY under
   `qa_qc/reports/`, restore "regardless of confidence" and quote the suite
   failure; honest suite green.
3. **Promoted auditor observations (required, cheap):**
   - **RC3:** `submit` implies ≥ 1 approved dataset. Document in §4.1 (rule (e)
     or (f)): `approved_datasets: []` is coherent only with
     `return-for-archival`; pin semantically — on every valid record with
     `architect_decision.decision == "submit"`, `approved_datasets` is
     non-empty; a constructed submit+[] variant fails the semantic check.
   - **RC4:** define the `accepted` / `confidence` / `outcome` triple in §4.1:
     `confidence` = satisfied fraction (rule b); `accepted` = the CA's
     suitability judgement, true iff confidence ≥ 0.75 and the mechanical gates
     pass; `outcome` = the routing (rule d). Pin on the valid record set:
     `accepted == (confidence >= 0.75)`. Check the below-gate fixture's
     `accepted` value is false (fix it if not — it is a fixture you own).
   - **RC5:** reword the test comment at `tests/test_schemas.py` ~:295
     "option B, owner ruling 2026-12-11" → "option B, architect adjudication of
     the owner rule, 2026-12-11" (exact provenance).
   - **RC6:** vary the `acceptance` thresholds from the `criteria` thresholds in
     `tests/fixtures/valid_attempt_record_below_gate.json` (e.g. acceptance
     min_new_rows 150 vs criteria 200) so the duality is exercised; keep the
     fixture valid and its semantics coherent.

---

## 4. Expected file set (iteration 3)

- Modified: `schemas/attempt_record.schema.json` (outcome enum ONLY — every
  other byte unchanged), `docs/HARVEST_HANDOFF.md`, `tests/test_schemas.py`,
  `tests/fixtures/valid_attempt_record_below_gate.json`; `docs/CONTRACT.md`
  only if the outcome vocabulary is named there (check; dated note if touched).
- New: your report `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md` + evidence under
  `qa_qc/reports/`.
- **Fenced byte-identical:** `schemas/harvest_request.schema.json`,
  `pyproject.toml`, `.github/workflows/ci.yml`, `.gitignore`,
  `tests/fixtures/valid_request.json`, `tests/fixtures/valid_attempt_record.json`
  (unless RC4's pin forces a change — it should not: accepted is already true at
  0.75), `README.md`, `LICENSE`, `.gitattributes`, all prior evidence.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
```

Expected: all 47 prior tests green (none weakened) plus the new pins/negatives
(report the exact count); pyflakes 0; schemas compile; CR = 0 in every
new/modified file. Plus TWO mutation proofs on copies under `qa_qc/reports/`,
quoted verbatim: (M-accept) re-adding "accept" to the enum fails the new
negative; (M-prose) restoring "regardless of confidence" fails the new prose pin.

---

## 6. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md`; end it and your chat reply
with the identical block (ROLE: CODER; ITERATION: 3; BASE_COMMIT: 6205227),
including:

```
PRIOR_ITEMS:
  - RC1 (auditor)  CLOSED | OPEN | PARTIAL — <evidence: enum, negative, M-accept proof>
  - RC2 (auditor)  CLOSED | OPEN | PARTIAL — <evidence: prose pin, M-prose proof>
  - RC3..RC6       CLOSED | OPEN | PARTIAL — <one line each>
```

VERDICT: DONE | BLOCKED | NEEDS-DECISION. Observed values only.

---

## 7. Definition of done

- `accept` is gone from the enum; the auditor's bypass probe is a named rejected
  negative; re-adding it fails the suite.
- Rule (d)'s prose is pinned; restoring the contradicted sentence fails the suite.
- submit⇒non-empty approvals, the triple definition + pin, the provenance
  wording, and the threshold variation land.
- All prior tests green and unweakened; fenced files byte-identical; CR = 0.
