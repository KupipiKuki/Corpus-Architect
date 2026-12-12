# Auditor Handoff — `CA-SCHEMA-1` (iterations 1–2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`  ← the Corpus Architect repo, NOT the harvester
> **Base commit (HEAD):** `4cf61b5`
> **Precondition:** QAQC iteration 2 verdict is **PASS**
> (`qa_qc/reports/CA-SCHEMA-1_iter2_qa.md`; iteration 1 was FAIL, both defects
> closed and re-verified).

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only. QAQC verified the
battery and criteria mechanically across two iterations; your job is the layer
above: semantic correctness of the contract evolution, coherence, risk surface,
test adequacy, craft.

- No edits to any task file. You may write only
  `qa_qc/reports/CA-SCHEMA-1_iter1_audit.md` (one report covering both
  iterations) plus evidence scripts under `qa_qc/reports/`.
- The harvester repo (`C:\Git\Dataset Harvester`) is read-only context.

**Roster disclosure:** coder = Qwen3.8 Flash (opencode-go), QAQC = MiniMax M3.1
Flash (opencode-go), auditor = you, DeepSeek V4.1 Flash (mistral) — three
distinct families. The architect (Qwen4 Max) shares the Qwen family with the
coder; that is why this gate is not absorbed by the architect.

---

## 2. Inputs

**Task:** evolve the two draft schemas to carry the owner-decided confidence
gate; record the decisions; add validation tests + minimal packaging/CI.

**Owner decisions (2026-12-11;** recorded in the harvester's `qa_qc/cycle_log.md`,
entry "OWNER DECISION — the two §8.1 blockers resolved"**):**
1. confidence = fraction of the project architect's declared criteria satisfied,
   deterministic criteria first; the ≥0.75 gate is an owner rule, not a tunable;
   at/above it → pass-to-architect → primary architect rules submit |
   return-for-archival; below → refine/request-more.
2. test execution = harvester verifier with sandboxing as a design requirement
   (queued as EXEC-1, not built here); criteria selection stays with the CA.
3. verdicts record per-dataset approvals (`approved_datasets`, harvester
   qualified-key spelling) — closes the Historian's cheap step.

**Contracts:** `handoffs/CA-SCHEMA-1_coder_handoff.md` (S1–S10) and
`handoffs/CA-SCHEMA-1_coder_handoff_iter2.md` (FAIL items verbatim, architect
adjudications, RC3–RC5, fences).

**Reports:** coder `qa_qc/reports/CA-SCHEMA-1_iter1_coder.md` (DONE, 2 disclosed
doc-only deviations) and `..._iter2_coder.md` (DONE, all prior items CLOSED);
QAQC `..._iter1_qa.md` (**FAIL**: rule-(d) doc/pin conflict + dead below-gate
branch; 10-mutation sandbox) and `..._iter2_qa.md` (**PASS**: all closed, no
regression, 8 non-blocking flags).

**Changed files (cumulative vs `b8f8474`):**
`git diff b8f8474 -- schemas/ docs/` plus new `pyproject.toml`,
`.github/workflows/ci.yml`, `.gitignore`, `tests/test_schemas.py`,
`tests/fixtures/valid_request.json`, `tests/fixtures/valid_attempt_record.json`,
`tests/fixtures/valid_attempt_record_below_gate.json`, and the evidence under
`qa_qc/reports/`. README/LICENSE/.gitattributes unchanged.

**Architect adjudications on record (do not re-litigate; flag with evidence if
you disagree):**
- Iteration-1 deviations 1/2 ACCEPTED as mandatory (base §2 example violated the
  pre-existing maxItems:1; base §6 placeholders unparseable; S4 requires
  machine-validatable examples).
- FAILURE 1 resolved via **option (B): the gate wins** — the owner rule is
  unconditional at ≥0.75; exhausted/blocked are terminal routes below the gate.
  The ambiguity originated in the architect's iteration-1 handoff S5(d) wording
  (issuer defect, HANDOFF-1 class, recorded in the iter-2 handoff §3.1).
- Doc-pinning tests (headings load-bearing) accepted as intentional drift
  prevention.
- Architect re-ran the battery (47 passed) and reproduced both mutation proofs
  (M6/M8 fail on copies; control green) before issuing QAQC iteration 2.

---

## 3. Review dimensions (weigh in this order)

1. **Semantic correctness of the gate.** Does the option-B reading faithfully
   implement the owner rule? Edge cases: confidence exactly 0.75 (pinned);
   ≥0.75 with `approved_datasets: []` (schema-legal — is passing an empty
   approval set to the primary architect coherent protocol, or a gap to flag?);
   `accepted: true/false` vs confidence vs outcome — three signals, one
   decision: are their relationships documented well enough for an implementer?
2. **Contract coherence.** Schemas ↔ docs ↔ tests agree (the doc-pinning tests
   extract the real fenced examples); decision records dated/attributed with
   history preserved; no invented owner decision; the reserved
   `min_test_pass_rate` check can never silently pass before EXEC-1 (rule (c)) —
   is the boundary obligation on EXEC-1 stated clearly enough?
3. **Evolution safety.** Additive-only schema change; old-style documents now
   rejected (falsification both ways proven); no per-request threshold field;
   qualified-key pattern matches the harvester's `qualified_dataset_key`
   scheme (HF raw, `<provider>:org/name`); known pattern limits (case, `HF:`
   prefix) disclosed as future-version calls.
4. **Test adequacy.** 24 keyword/path-anchored negatives (non-vacuous vs base);
   both gate branches exercised; enum pinned from the schema itself;
   return-for-archival exercised; exact-0.75 boundary; semantic rules on
   fixtures AND doc examples. Remaining unpinned surfaces: rule (e)
   package-membership (not machine-checkable — the record carries no package
   dataset list), rule (d) doc text itself (triple-stated, could drift on a
   doc-only edit). Judge whether these are acceptable carries or material gaps.
5. **New risk surface.** Packaging with `packages = []` (install works, nothing
   importable — intended at design stage); CI single-job replay; `.gitignore`
   hygiene; the `acceptance`/`criteria` duality (criteria authoritative — is
   the duplication a drift risk worth flagging?).
6. **Craft.** Naming, minimal diffs, comments matching behavior, the QAQC
   flags below.

**QAQC iteration-2 flags to rule on (non-blocking unless you find otherwise):**
(1) test comment "option B, owner ruling 2026-12-11" — it is the architect's
adjudication OF the owner rule; provenance wording could be exacter. (2) rule
(d) triple-stated in §4.1, doc text unpinned. (3) rule (e) membership gap
(carried). (4) acceptance/criteria threshold duplication (carried). (5)
approved_datasets pattern limits (carried). (6) GHA execution ASSERTED (no push
yet). (7) iteration-1 probe literals now stale but evidence correctly frozen —
superseded by the iter-2 probe. (8) coder diff-stat chronology (handoff commit
post-dates the report) — not an overclaim.

---

## 4. Verdict rules

**REJECT** only for material problems: a semantically wrong gate rule; a false
canonical sentence; an assessment presented as an owner decision; an invariant
weakened; a test gap that lets a wrong implementation pass silently on a
load-bearing rule; scope/fence violations. Numbered, acceptance-testable
REQUIRED-CHANGES. Do not reject for taste; SUGGESTIONS with an owner.

---

## 5. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter1_audit.md` (covering both iterations;
skeleton: harvester `handoffs/README.md` §7.6, read-only reference), append this
block to it, and paste the same block in your chat reply:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_audit.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S10         MET | UNMET — <one-line evidence each>
  FAILURE 1/2, RC3-RC5  CLOSED | OPEN — <one-line evidence each>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | future task | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES; taste-only items
under SUGGESTIONS with an owner.
