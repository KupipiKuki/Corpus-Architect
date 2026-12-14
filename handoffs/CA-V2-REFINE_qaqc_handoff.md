# QAQC Handoff — `CA-V2-REFINE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `86e00d2`, baseline 281 passed, version 0.5.0)
> **Working tree at issue:** DIRTY — 4 modified, 2 new source/test files, the coder
> evidence dir, and this instrument.
> **Task:** deterministic tightening-only refine route (owner decisions confirmed
> 2026-12-14; D4; R1/R2).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify R1–R5 independently. Skepticism,
not repair. Write only under `qa_qc/reports/`; no commits; no task-file edits;
harvester READ-ONLY; tests offline; mutations on COPIES.

**Dispatch fact (disclosed):** the coder hit its 60-turn cap (outcome `turn_limit`,
exit 3) after landing the code, the tests, and the three mutant kills, but **before
writing its coder report**. There is no `CA-V2-REFINE_iter1_coder.md`. The architect
inspected the diff, removed the coder's 1.2 MB `mutant_tree` copy (the logs and
`mutants.py` are retained as evidence), and ran the instrument. Verify from the code,
tests, and logs — do not expect a coder report.

---

## 2. Binding inputs

- Contract: `handoffs/CA-V2-REFINE_coder_handoff.md` (R1–R5).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §3 (refine planning) and §8 (fences).
- Owner decisions: deterministic rule table; tightening-only (dup → seq_len/2,
  pass-rate → verifier swap; too-few-rows and missing-provider → request-more);
  CA-side cap 3; D4 (propose, owner approves, caller re-invokes); R1/R2.
- Coder evidence (logs only): `qa_qc/reports/CA-V2-REFINE_iter1_coder_evidence/`
  (`a_always_propose.log`, `b_no_cap.log`, `c_proposal_on_request_more.log`,
  `mutants.py`, the two mutated sources).

---

## 3. Changed set at issue (verify EXACTLY this)

Modified: `corpus_architect/__init__.py` (0.6.0), `corpus_architect/loop.py`,
`pyproject.toml` (0.6.0), `tests/test_cli_wrapper.py`. New:
`corpus_architect/refine.py`, `tests/test_refine.py`, the coder evidence dir, and
`qa_qc/reports/CA-V2-REFINE_iter1_qa_evidence/probe_refine.py` (architect-provided,
committed at issue). Nothing else. `schemas/`, `docs/`, fixtures, README, LICENSE,
`evaluate.py`, `runner.py`, `configgen.py`, `request.py`, `judge.py` byte-identical.

---

## 4. The instrument (run it, then audit it)

```powershell
cd "C:\Git\Corpus Architect"
python qa_qc/reports/CA-V2-REFINE_iter1_qa_evidence/probe_refine.py
```

26 checks: full pytest (**302 passed** = 281 + 21), pyflakes, version 0.6.0, schema
compile, EOL CR=0, fenced byte-identity vs `86e00d2`, test integrity (no removed or
**unexpected** changed prior test), `REFINE_MAX_ATTEMPTS == 3`, the full rule table
re-derived independently (dup halving incl. floor and seq_len-1 → None; both verifier
swaps; non-swappable → None; min_new_rows → None; require_providers → None; all
satisfied → None; multi-failure priority — dup wins), schema validity of every
proposal, the five routing/protocol tests, and the three R4 mutants on copies with a
pristine control.

Architect's run at issue: **26 passed, 0 failed**. Trigger the five routing tests
with `pytest tests -q -k "..."` if you prefer to see them run.

---

## 5. Hand-checks (required)

1. **The two adapted prior tests** (architect-inspected — verify independently):
   - `test_below_gate_routes_request_more`: the old `_criteria_request()` shape now
     routes refine (dup rule). The coder changed it to a `min_new_rows` 100000
     criterion (no expressible tightening) and KEPT the `confidence < gate`,
     `outcome == request-more`, `accepted is False` assertions. Non-weakening?
   - `test_advisory_invariance_judge_score_one_keeps_below_gate_routing`: now expects
     `refine` and ADDS `judged["refine_proposal"] == twin["refine_proposal"]`.
     Does the advisory invariant still hold (judged == twin)?
   - No other prior test function changed (the probe's AST check pins this).
2. **Rule table, one case by hand:** call `refine.propose_refinement` yourself for
   (a) a failed dup at seq_len 8 and (b) a failed pass-rate at `python_io_exec`;
   confirm the shape and `based_on_criteria`.
3. **Routing:** read the loop diff and confirm the order is gate → source-exhaustion
   → cap (`attempt > 3`) → proposal → request-more; `refine`/`request-more` are
   non-terminal, the cap `exhausted` is terminal; `refine_proposal` is attached ONLY
   when `outcome == "refine"` (protocol rule).
4. **Judge independence:** confirm `propose_refinement` never reads the judge and the
   `test_judge_scores_never_change_...` test compares the three decisions with 0.0/1.0
   scores.
5. **Re-run the battery** and report observed values.

---

## 6. Adversarial probes

1. **Cap boundary.** Attempt 3 (`== REFINE_MAX_ATTEMPTS`) still refines; attempt 4 is
   terminal. Is the off-by-one the owner's "past the cap" reading? Confirm the test
   pins both sides.
2. **`request-more` vs `exhausted` semantics.** The cap uses `exhausted` with a
   reason naming the cap (no `capped` enum). Is the reason unambiguous and does it
   never claim source exhaustion? Does the source-exhaustion branch keep precedence?
3. **Lessons block.** The `refine` key is added only for refine/request-more/
   exhausted; existing keys are preserved. Does a `blocked` harvest or a
   `pass-to-architect` get no block? Is `reason` null only when a proposal exists?
4. **Proposal schema.** `proposed_shape` emits only the changed field; `based_on_criteria`
   ids match `^C-[0-9]{2,}$`; `rationale` non-empty; no `proposed_search`.
5. **Rule-table honesty.** Does halving `seq_len` plausibly address duplicates, and
   does the verifier swap plausibly address a low pass rate? Is the mapping
   defensible as "tightening-only", or misleading? Rule.
6. **Judge + refine interaction.** A judge failure (J1) and a refine proposal must
   coexist on one record without interfering. Confirm.

---

## 7. Verdict rules

PASS if the battery + probe reproduce, §5 hand-checks hold, R1–R5 are met with
observed evidence, and no material defect survives. FAIL for a wrong/over-broad
proposal, a cap off-by-one that lets the loop run unbounded, a proposal attached to a
non-refine outcome, a weakened prior test, a judge-influenced refine decision, a
fenced change, or a schema-invalid record — with a reproduction.

---

## 8. Return contract

Write `qa_qc/reports/CA-V2-REFINE_iter1_qa.md` (shell-write UTF-8/no BOM/LF if the
write tool is denied, or return the body in chat). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-REFINE — deterministic tightening-only refine route
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 86e00d2
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-REFINE_iter1_qa.md | NONE (body in chat)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.6.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PROBE:
  probe_refine.py:  PASS 26/26 | FAIL <n>
HAND_CHECKS:
  - adapted request-more test — non-weakening? <yes/no + evidence>
  - judge-invariance test — judged==twin? <yes/no>
  - rule table by hand — <observed shape/ids>
  - routing order + proposal-only-on-refine — <confirmed?>
  - battery reproduced — <values>
CRITERIA:
  R1 .. R5          MET | UNMET — <one-line evidence each>
MUTANTS:
  (a) always propose — KILLED | SURVIVED
  (b) no cap — KILLED | SURVIVED
  (c) proposal on request-more — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
VERDICT: PASS | FAIL
=== END RETURN ===
```
