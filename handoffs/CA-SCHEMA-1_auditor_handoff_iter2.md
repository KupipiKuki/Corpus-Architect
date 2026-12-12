# Auditor Handoff — `CA-SCHEMA-1` (iteration 3 re-gate; auditor issuance 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`
> **Base commit (HEAD):** `38c2695`
> **Precondition:** QAQC iteration 3 verdict is **PASS**
> (`qa_qc/reports/CA-SCHEMA-1_iter3_qa.md`).
> **Budget:** iteration 3 of 3. A REJECT here exhausts the cap → BLOCKED + owner
> escalation. Judge to audit standard; the budget is not a reason to soften.

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only. You REJECTED
iteration 2 with two material REQUIRED-CHANGES; iteration 3 claims both closed
plus four promoted observations. Your job: verify the closures against your own
acceptance tests, judge whether the defect CLASSES are eliminated (not just the
probes), rule on the QAQC flags, and check for new risk surface.

- No edits to any task file. Write only
  `qa_qc/reports/CA-SCHEMA-1_iter3_audit.md` + evidence scripts under
  `qa_qc/reports/`.
- Harvester repo read-only context.

**Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor you,
DeepSeek V4.1 Flash — three families; the architect (Qwen4 Max) shares the
coder's family, which is why this gate is not absorbed.

---

## 2. Inputs

- Your prior report: `qa_qc/reports/CA-SCHEMA-1_iter1_audit.md` (REJECT;
  REQUIRED-CHANGES 1–2; findings 3–7 observations; 14-mutation sweep).
- Iteration-3 contract: `handoffs/CA-SCHEMA-1_coder_handoff_iter3.md`
  (your RCs verbatim + architect adjudications: RC1 retire `accept`; RC2 prose
  pin; RC3 submit⇒≥1 approval; RC4 verdict triple; RC5 provenance wording;
  RC6 threshold duality; fences).
- Coder iteration-3 report: `qa_qc/reports/CA-SCHEMA-1_iter3_coder.md` (DONE).
- QAQC iteration-3 report: `qa_qc/reports/CA-SCHEMA-1_iter3_qa.md` (PASS;
  10 non-blocking flags incl. a self-correction of its iter-1 LICENSE-CR claim
  and a disclosed transient harvester write, deleted in-session — the architect
  re-verified the harvester clean at `4342841`).
- Earlier evidence: iter-1/2 coder + QAQC reports under `qa_qc/reports/`.

**Your REQUIRED-CHANGES (verbatim, for the closure test):**

> 1. Govern outcome "accept" under the gate: at confidence >= 0.75 the only legal
>    outcome must be pass-to-architect (retire/alias accept, or document+pin
>    accept as post-submit only with non-empty approved_datasets) — acceptance:
>    a >=0.75 + outcome "accept" record is rejected by a test OR accept's exact
>    legal conditions are documented and enforced; mutating the permission back
>    must fail the suite
> 2. Pin rule (d)'s normative prose in docs/HARVEST_HANDOFF.md §4.1 — acceptance:
>    restoring "regardless of confidence" (or any contradicting route) makes the
>    suite fail; honest suite stays green

**Architect adjudications on record:** RC1 resolved by RETIRING `accept`
(enum now 5 values; issuer design carry recorded — the iter-1 S2 constraint
preserved the legacy value). CONTRACT.md byte-identical RATIFIED (generic
prose "accept" ≠ the enum value; the §4.1 retirement note labels the
distinction). Architect reproduced both mutation proofs (M-accept 4 failed,
M-prose 2 failed, control 59 green) before issuing QAQC iteration 3.

---

## 3. Review dimensions

1. **Defect-class elimination.** RC1: is the bypass class gone by construction
   (flat 5-value enum, no ungoverned value), and do the pins fail on re-widening
   (M-accept)? RC2: do the prose pins catch the inverse phrase AND route drift
   (M-prose/M-route), while tolerating harmless re-wrapping (M-ws)? Re-run your
   own iteration-2 escape probes against the current tree.
2. **Closure of your observations 3–7** (promoted to RC3–RC6 or carried):
   submit+[] coupling; the verdict triple; provenance wording; threshold
   duality; GHA ASSERTED. Judge the carries.
3. **No regression / no new risk.** 47 prior tests unweakened (QAQC AST diff:
   32→50 functions, removed NONE, changed NONE); 26 negatives anchored;
   falsification both ways; the schema changed ONLY in the enum (rollback
   sha256 `ce6c513940f0c52c`, delta −10 B); 10/10 fences byte-identical.
4. **Rule on the QAQC flags**, especially: (a) the triple's two clauses are not
   strictly equivalent ("accepted = confidence ≥ 0.75 AND mechanical checks
   passed" vs the pinned equality) — both clauses are the architect's RC4
   wording; is the documentation adequate for an implementer, or a material
   ambiguity? (b) the iter-1 docstring imprecision about outcome negatives'
   base-validity (count + appended clause changed only); (c) sandbox .pyc
   artefacts not byte-clean (generated, not task files); (d) the CONTRACT.md
   residual prose exposure (follow-up candidate).
5. **Coherence for the next tasks.** EXEC-1 inherits rule (c) (never silently
   pass) and the qualified-key spelling; TOMB-1 inherits §9a state ownership.
   Does the contract now give them a firm surface?

---

## 4. Verdict rules

REJECT only for material problems (a required change not closed per its
acceptance test; a new false sentence; a weakened test; a fence violation; a
new ungoverned escape). Numbered REQUIRED-CHANGES. Taste → SUGGESTIONS with an
owner. APPROVE means the task is done to audit standard and may be marked DONE.

---

## 5. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter3_audit.md`; end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas (iteration 3 re-gate)
ROLE: AUDITOR
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 6205227
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter3_audit.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - RC1 (auditor)  CLOSED | OPEN — <evidence incl. your own probe re-run>
  - RC2 (auditor)  CLOSED | OPEN — <evidence incl. your own mutation re-run>
  - RC3..RC6       CLOSED | OPEN | CARRIED — <one line each>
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

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
