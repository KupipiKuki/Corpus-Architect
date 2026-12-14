# Auditor Handoff — `CA-V2-REFINE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `86e00d2`, version 0.6.0)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC iteration 1 is **PASS** (`qa_qc/reports/CA-V2-REFINE_iter1_qa.md`).
> **Dispatch:** `qa_qc/vibe_audit.ps1 -Model mistral-large-4-0` (read-only; read_file +
> grep + bash for a read-only battery).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna — distinct
families). Read-only final gate for the deterministic tightening-only refine route.
Do not repair; return APPROVE or REJECT with numbered findings.

**Write fallback:** read-only dispatch. Return the full report body in chat; the
architect persists it as `qa_qc/reports/CA-V2-REFINE_iter1_audit.md`. You may run
`python -m pytest tests -q`, `python -m pyflakes ...`, `--version`, and the
schema-compile one-liner read-only; the adapter proves the tracked tree unchanged.

---

## 2. Inputs + decisions

- Contract: `handoffs/CA-V2-REFINE_coder_handoff.md` (R1–R5).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §3 (refine planning), §8 (fences).
- QAQC: `qa_qc/reports/CA-V2-REFINE_iter1_qa.md` (PASS) + the probe
  `qa_qc/reports/CA-V2-REFINE_iter1_qa_evidence/probe_refine.py`.
- Coder evidence (logs only, no coder report — the coder hit its 60-turn cap after
  landing code/tests/kills; disclosed): `qa_qc/reports/CA-V2-REFINE_iter1_coder_evidence/`.
- Owner decisions (2026-12-14): **deterministic rule table**; **tightening-only**
  (refine only where a schema-expressible tightening exists; `min_new_rows` and
  `require_providers` → request-more, source change R1-deferred); **CA-side cap 3**;
  **D4** (propose, owner approves, caller re-invokes, never auto-loop); R1/R2.

**Changed files (vs `86e00d2`):** `corpus_architect/refine.py` (new),
`corpus_architect/loop.py`, `corpus_architect/__init__.py` (0.6.0), `pyproject.toml`
(0.6.0), `tests/test_refine.py` (new), `tests/test_cli_wrapper.py` (2 adapted prior
tests + 5 new tests). `schemas/`, `docs/`, fixtures, README, LICENSE, `evaluate.py`,
`runner.py`, `configgen.py`, `request.py`, `judge.py` byte-identical.

---

## 3. Review dimensions

1. **Rule-table correctness + honesty.** `refine.propose_refinement` returns:
   dup failure + `seq_len >= 2` → `{"seq_len": max(1, seq_len // 2)}`; else failed
   pass-rate + swappable verifier (`python_io_exec` ↔ `python_ast_exec`) →
   `{"verifier": <swap>}`; else `None`. `based_on_criteria` = the rule's failed ids;
   `rationale` non-empty and evidence-bearing; never `proposed_search`. Is the table
   deterministic, pure, and faithful to "tightening-only"? Is halving seq_len /
   swapping the verifier a defensible tightening, or misleading? Rule.
2. **Routing precedence + cap.** Order: ≥ gate → source-exhaustion → cap
   (`attempt > 3`) → proposal → request-more. `refine`/`request-more` are
   NON-terminal (tombstone open); the cap `exhausted` is terminal (cleared) and its
   reason names the attempt cap, never source exhaustion. Source-exhaustion keeps
   precedence. Confirm the attempt-3-refines / attempt-4-terminal boundary.
3. **Protocol rule.** `refine_proposal` is attached to the record ONLY when
   `outcome == "refine"`; the schema's protocol rule (proposal ⇒ refine) must hold on
   every persisted record. Confirm the proposal validates under the schema.
4. **Lessons (R3).** A `refine` block `{proposed, rationale, reason}` is added only
   for refine/request-more/exhausted; `reason` is null when a proposal exists and
   names why when not; existing keys are preserved; `blocked`/`pass-to-architect`
   get no block.
5. **Judge independence.** `propose_refinement` never reads the judge; a judge score
   (0.0/1.0) never changes refine/request-more/cap. Confirm the integration test.
6. **Test integrity.** 302 passed (281 + 21); the two adapted prior tests are
   NON-weakening (`test_below_gate_routes_request_more` keeps its assertions on a
   no-tightening criterion; the judge-invariance test switches the expected outcome
   to refine and ADDS proposal equality); no other prior test changed; the three
   mutants are valid programs and killed by the intended tests.
7. **Fences/scope/version.** Only the changed set; schema/docs/fixtures/README/
   LICENSE/judge/evaluate/runner/configgen/request byte-identical; harvester clean;
   CR=0; version 0.6.0 both literals + drift pin; pyflakes 0.
8. **Design coherence + residual risks.** Faithful to §3 and D4? Rule on: the cap
   reuses `exhausted` (no `capped` enum) — clear enough? The missing coder report
   (process) — does it undermine the evidence? The mapping's plausibility (seq_len
   for duplicates, verifier swap for pass rate). Any auto-loop risk?

---

## 4. Verdict rules

**APPROVE** only if the rule table is faithful and deterministic, the routing
precedence/cap/protocol rule hold, the lessons block is correct, the judge never
influences routing, no prior test is weakened, the fences are clean, and no material
defect survives. **REJECT** for: an over-broad/wrong proposal, a cap off-by-one that
lets the loop run unbounded, a proposal on a non-refine outcome, a judge-influenced
decision, a weakened test, a fenced change, or a schema-invalid persisted record.
Numbered REQUIRED-CHANGES for a REJECT; taste/carries → SUGGESTIONS.

---

## 5. Return contract

Return the full report body in chat (the architect persists it). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-REFINE — deterministic tightening-only refine route
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: 86e00d2
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.6.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  R1 R2 R3 R4 R5    MET | UNMET — <one-line evidence each>
INVARIANTS:
  proposal-only-on-refine HOLDS | FAILS — <evidence>
  cap-terminal-nonterminal HOLDS | FAILS — <evidence>
  judge-independent        HOLDS | FAILS — <evidence>
MUTATIONS:
  (a) always propose — KILLED | SURVIVED
  (b) no cap — KILLED | SURVIVED
  (c) proposal on request-more — KILLED | SURVIVED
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
