# Auditor Handoff — `CA-V2-SCHEMA-HARDEN` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `b65f399`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC verdict is **PASS** (`qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_qa.md`).
> **Task:** close the 30 live unpinned constraints you identified, plus the
> assessed/finite predicates, the fixture arithmetic and two docstrings.

---

## 1. Your role

You are the **AUDITOR** — GLM via `opencode-go/glm-5.4`. Final judgment gate,
read-only. **The acceptance test for this task is your own sweep:** re-run the
74-mutation systematic walk; only the two harmless survivors may remain.

**Write-denial contingency:** if your `write` tool is denied (it has been on the
last two gates), return the COMPLETE report body in chat; the architect persists
it verbatim. Do not force shell writes.

- Harvester READ-ONLY; tests offline; no commits.

---

## 2. Inputs

Contract: `handoffs/CA-V2-SCHEMA-HARDEN_coder_handoff.md` (H1–H6). Your own prior
sweep: `qa_qc/reports/CA-V2-SCHEMA_iter1_audit.md` §6 (74 mutations, 30 live
constraints). Reports: coder `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_coder.md`;
QAQC `..._iter1_qa.md` (PASS, 4 flags).

**Changed files:** `tests/test_schemas.py` (+152/−5), one fixture string
(`1/1`), `corpus_architect/loop.py` docstrings (`13/3`). Schemas byte-identical.
Handoff diffs = issue commits.

**Architect rulings on QAQC flags (apply):**
1. **Fixture `measured.dup_ratio` (0.211) vs the corrected C-02 evidence
   (0.209):** CARRIED — a one-line fixture correction (`measured.dup_ratio`
   0.211 → 0.2087, true to 43/206) is queued for the next fixture touch
   (CA-V2-JUDGE). Not a blocker.
2. Test docstring "26 mutations" (now 78): pre-existing, outside H5 — CARRIED.
3. `_assert_rejected` prefix matching (pre-existing): the 30 new negatives are
   exactly anchored anyway — CARRIED.
4. The emitted "deterministic evaluation only" protocol line stays
   byte-identical (H5 adjudication) — CARRIED to CA-V2-JUDGE.

---

## 3. Review dimensions

1. **The sweep (primary).** Re-run your 74-mutation systematic keyword walk over
   the two new objects; the only survivors may be `aspects.minItems: 0` and
   `verifier` (enum-guarded). Report killed/survived counts and name every
   survivor.
2. **Negative quality.** 30 new negatives: each exactly anchored (keyword + FULL
   path, not the suite's prefix match), non-vacuous, mapped to a distinct live
   constraint. Spot-check several.
3. **Predicates.** `_assessed_review_is_conclusive` and `_score_is_finite`: correct
   semantics, counter-witnesses schema-legal and predicate-rejected, no
   false-positive on coherent records. Judge whether the "no if/then overlay"
   decision (schema fenced) is right or whether the rule should be structural.
4. **Fixture truth.** The corrected evidence string is true (43/206 = 0.208738 →
   0.209) and the numbers are unchanged; note the remaining `measured.dup_ratio`
   inconsistency as a carry (ruling 1) — confirm the ruling is sound.
5. **H5.** The two docstrings are true against the artifacts they cite; the
   emitted protocol file is byte-identical (QAQC proved sha256 equal at base and
   current) — confirm no behavioral drift.
6. **No regression / scope.** 199 green; schemas byte-identical; the 167 prior
   tests unweakened (AST identical); version 0.3.0; falsification at base
   right-reason; CR=0; harvester untouched.

---

## 4. Verdict rules

REJECT only for material problems: a surviving live constraint (beyond the two
harmless), a vacuous or mis-anchored negative, a wrong predicate, a false fixture
string, a schema change, a weakened prior test, scope drift. Numbered
REQUIRED-CHANGES. Taste/carries → SUGGESTIONS with an owner. APPROVE means done.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_audit.md` **or** return the full
body in chat if write is denied. End with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN — 30-constraint pin closure + assessed/finite predicates
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b65f399
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA-HARDEN_iter1_audit.md | NONE (write denied; body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.3.0 | FAIL
  schemas-compile:  PASS | FAIL
  schemas-unchanged: PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  H1 .. H6          MET | UNMET — <one-line evidence each>
SWEEP:
  killed: <n> / <n>   survivors: <list>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
