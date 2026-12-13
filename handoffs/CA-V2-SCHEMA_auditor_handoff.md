# Auditor Handoff — `CA-V2-SCHEMA` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `a6fd3cb`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC verdict is **PASS** (`qa_qc/reports/CA-V2-SCHEMA_iter1_qa.md`;
> evidence in `..._iter1_qa_evidence/`).
> **Task:** the additive judgement-layer schema (`suitability_review` +
> `refine_proposal`) — schema only, no behavior change.

---

## 1. Your role

You are the **AUDITOR** — GLM via `opencode-go/glm-5.4` (the `mistral` key scope
rejects its GLM model; same GLM family, four-family roster intact). Final judgment
gate, read-only.

**Write-denial contingency (learned last gate):** your `write` tool may be denied
by the harness. If it is, do NOT force shell writes — instead return the COMPLETE
report body in your chat reply (header, battery, criteria, findings, suggestions,
unverified, return block) and the architect will persist it verbatim. Either path
is acceptable; the content is what matters.

- Harvester READ-ONLY; tests offline; no commits.

---

## 2. Inputs

Contracts: `handoffs/CA-V2-SCHEMA_coder_handoff.md` (the exact field table + S1–S7);
`docs/DESIGN_CLI_WRAPPER_V2.md` §4. Reports: coder
`qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md`; QAQC `..._iter1_qa.md` (PASS, 5 flags,
3 unverified).

**Changed files:** `git diff a6fd3cb` — `schemas/attempt_record.schema.json`
(+86/-0 pure insertion), `tests/test_schemas.py` (+230), `pyproject.toml` +
`corpus_architect/__init__.py` (version 0.3.0), 2 new fixtures. Fences diff-empty.

**No architect adjudications pending** — the handoff is the contract. The QAQC
flags are yours to rule:

1. **Five schema constraints implemented but not mutation-pinned** —
   `proposed_shape.minProperties: 1`, `judge_model.minLength: 1`,
   `reviewed_at.minLength: 1`, `rationale.minLength: 1`,
   `proposed_shape.seq_len.minimum: 1` (mutations M13–M17 leave the suite green).
   **Architect position:** acceptable as a carry into CA-V2-JUDGE (the first code
   that will write these fields; add the five negatives there), because the
   constraints are PRESENT and QAQC verified them (S1/S2 shape checks) — the gap
   is mutation-sensitivity, not correctness. Rule on materiality.
2. `based_on_criteria` cross-validation (a proposal's criteria vs the verdict's
   actual failures) deferred — out of S1–S7.
3. Protocol predicates should be mirrored in `loop.py` when v2 starts writing the
   fields (no code change was permitted here).
4. `tests/test_schemas.py` docstring keeps the pre-existing "26 mutations" wording
   alongside "22 further" — accurate but could be misread.
5. Coder report says "All 70 pre-existing tests"; 70 = 68 pre-existing + the 2
   additive guards (all 68 pass at base) — report wording.

---

## 3. Review dimensions

1. **Schema correctness.** `suitability_review` and `refine_proposal` match the
   design §4 intent and the handoff table; both closed; `anyOf` forces a real
   proposal; the qualified-key pattern and the criterion-id pattern match their
   sources; the verifier enum mirrors the request schema (pinned). Is the
   placement (top-level, outside `verdict`) the right call for the verdict-triple
   discipline?
2. **Additivity.** `verdict` and `measured` unchanged; existing fixtures
   byte-identical and valid; v1 records valid. Any consumer that would break?
   (The wrapper writes records with `additionalProperties: false` at the top
   level — new optional fields are safe; confirm.)
3. **Test adequacy.** 22 anchored negatives + 4 semantic pins (each with a
   schema-legal counter-witness) + 2 positives; falsification 31/33 with the 2
   base-passers proven load-bearing; the M-series mutation checks. Rule on the
   five unpinned constraints (flag 1) — carry or require now.
4. **Truthfulness.** The new `description` sentences — every falsifiable claim
   backed by a pin; no overclaim.
5. **Coherence for the v2 tasks.** CA-V2-JUDGE writes `suitability_review`;
   CA-V2-REFINE writes `refine_proposal` + the `refine` outcome. Does the schema
   give them enough without cornering them (e.g. one aspect per review — enough?
   sampled ids — right granularity?)? Any pre-judged decision?

---

## 4. Verdict rules

REJECT only for material problems: a wrong shape vs the contract, a broken
additive guarantee, a missing load-bearing pin (rule on flag 1), a false canonical
sentence, scope drift. Numbered REQUIRED-CHANGES. Taste/wording/carries →
SUGGESTIONS with an owner. APPROVE means done to audit standard.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-SCHEMA_iter1_audit.md` **or**, if write is denied,
return the full report body in chat. End with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: a6fd3cb
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA_iter1_audit.md | NONE (write denied; body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.3.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S7          MET | UNMET — <one-line evidence each>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | v2 | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
