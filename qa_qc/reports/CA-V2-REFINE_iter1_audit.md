> Persisted 2026-12-14 by the Architect from the read-only `vibe_audit.ps1` dispatch
> (Mistral Large 4, `mistral-large-4-0`; evidence `%TEMP%\opencode\vibe\CA-V2-REFINE-audit-1\evidence`;
> `tree_unchanged: true`, `outcome: finished`, exit 0).

All checks are in. Everything verified: battery green, probe 26/26, fences clean, mutants killed on copies, rule table independently re-derived, adapted tests confirmed non-weakening. Writing the report now.

---

# AUDIT ΓÇö CA-V2-REFINE iteration 1 (READ-ONLY)

**Scope executed:** read the auditor + coder handoffs, design ┬º3/┬º8, the QAQC report and probe, `corpus_architect/refine.py`, `loop.py` (routing/record/lessons), `tests/test_refine.py`, `tests/test_cli_wrapper.py` (incl. base-vs-current diff of the two adapted tests), the schema's `refine_proposal` block and its protocol-rule pin. Ran the read-only battery and re-ran the QAQC probe (which mutates only temp copies outside the worktree). No tracked file was modified; the tree at return is unchanged by me.

## Dimension rulings

**1. Rule-table correctness + honesty ΓÇö HOLDS.** `propose_refinement` (refine.py:60-109) is pure (no I/O, clock, judge, or egress; only `request` + `criteria_results`, check type read from the request's declared criteria, never from evidence strings). Fixed priority: failed `max_dup_ratio` + `seq_len >= 2` ΓåÆ `{"seq_len": max(1, seq_len // 2)}` (verified 8ΓåÆ4, 5ΓåÆ2 floor, 2ΓåÆ1, seq_len 1 ΓåÆ None); else failed `min_test_pass_rate` + swappable verifier (`python_io_exec`Γåö`python_ast_exec` only; `java_static`/`sympy_symbolic`/`factual_qa` ΓåÆ None) ΓåÆ `{"verifier": swap}`; else None (covers `min_new_rows`, `require_providers`, all-satisfied). `based_on_criteria` carries exactly the failed rule ids in results order; `rationale` is non-empty, names the evidence and the oldΓåÆnew value; `set(proposal) == {rationale, based_on_criteria, proposed_shape}` ΓÇö never `proposed_search`. Every proposal validates against the real `refine_proposal` subschema (probe + `test_refine.py`). Halving seq_len for duplicates and swapping the python verifier for pass-rate are defensible tightenings of the *current* request, not misleading: they narrow the shape without touching the source. Faithful to "tightening-only".

**2. Routing precedence + cap ΓÇö HOLDS.** loop.py:283-323 order is exactly: ΓëÑ gate (`pass-to-architect`) ΓåÆ `source_exhaustion` ΓåÆ `dirs.attempt > refine.REFINE_MAX_ATTEMPTS` (cap) ΓåÆ `propose_refinement` (refine) ΓåÆ else request-more. Source exhaustion keeps precedence over the cap and has its own distinct reason. Cap reason names the attempt cap and explicitly disclaims source exhaustion ("the attempt cap, not source exhaustion"). `TERMINAL_OUTCOMES = {pass-to-architect, exhausted, blocked}` ΓÇö refine/request-more leave the tombstone open; the cap `exhausted` clears it. Boundary pinned by test: attempt 3 (`== REFINE_MAX_ATTEMPTS`) refines non-terminal, attempt 4 (`> 3`) is terminal exhausted. The loop cannot run unbounded: each invocation performs exactly one attempt (D4) and the cap terminates at attempt 4.

**3. Protocol rule ΓÇö HOLDS.** `record["refine_proposal"]` is assigned only inside `if outcome == "refine":` (loop.py:364-368), before `record["outcome"]`; `validate_attempt_record(record)` runs on every record. Mutant (c) (proposal on request-more) dies at real schema validation (`RecordError: attempt_record failed schema validation`). The schema's protocol rule (proposal ΓçÆ refine) is pinned by `test_schemas.py::test_refine_proposal_implies_refine_outcome` and by the persisted-record assertions in the refine integration test.

**4. R3 lessons refine block ΓÇö HOLDS.** `_append_lessons` adds `entry["refine"] = {proposed, rationale, reason}` only for outcome Γêê {refine, request-more, exhausted}; `reason` is null exactly when a proposal exists (cap / no-tightening / source-exhaustion reasons otherwise); blocked/pass-to-architect get no block; all prior entry keys are preserved (asserted in the request-more test). Verified in code and by tests.

**5. Judge independence ΓÇö HOLDS.** `refine.py` contains zero judge references outside the docstring; `propose_refinement(request, criteria_results)` takes no judge input; loop.py:309 calls it with only request + criteria_results. `test_judge_scores_never_change_the_refine_request_more_or_cap_decisions` runs scores 0.0/1.0 against no-judge twins: refine outcome and proposal byte-equal, request-more unchanged at score 1.0, cap-exhausted unchanged at score 1.0.

**6. Test integrity ΓÇö HOLDS.** 302 passed = 281 baseline + 21 new (16 in new `tests/test_refine.py` + 5 new in `test_cli_wrapper.py`; judge/schemas files unchanged at 55/61). AST diff vs `86e00d2` (reproduced independently via the probe): removed = [], changed = exactly the two disclosed adapted tests, unexpected = []. `test_below_gate_routes_request_more` keeps its below-gate / request-more / `accepted is False` assertions on a no-tightening (`min_new_rows=100000`) criterion ΓÇö non-weakening. The judge-invariance test keeps verdict-triple equality, `accepted is False`, confidence < gate, score == 1.0, switches the expected outcome to refine and *adds* proposal equality ΓÇö strengthened. All three mutants are valid programs (probe compiles them first) and are killed by the intended tests: (a) always-propose ΓåÆ `test_dup_failure_at_seq_len_one_returns_none` red; (b) no cap ΓåÆ `test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap` red; (c) proposal on request-more ΓåÆ schema-validation RecordError. Pristine control passes all three kill selectors (rc 0,0,0).

**7. Fences/scope/version ΓÇö CLEAN.** `git diff 86e00d2 -- schemas docs tests/fixtures README.md LICENSE .gitattributes .gitignore .github qa_qc/cycle_log.md corpus_architect/{evaluate,runner,configgen,request,judge}.py` is empty (byte-identical). Harvester `git status --porcelain` empty. CR bytes = 0 in all six changed files (byte-counted; LF only). Version 0.6.0 in both literals (`__init__.py:__version__`, `pyproject.toml`) + live `--version` = `corpus-architect 0.6.0`, drift pin green in the suite. pyflakes exit 0. Both schemas compile. Changed set = `refine.py` (new), `loop.py`, `__init__.py`, `pyproject.toml`, `test_refine.py` (new), `test_cli_wrapper.py` + 6 disclosed coder-evidence files; the handoff/QAQC markdown in `git diff --name-only 86e00d2` was committed by the architect (3af4588/5509e43/c063c49), not task-source drift.

**8. Design coherence + residual risks ΓÇö COHERENT.** Faithful to ┬º3/┬º8 and D4: proposal generation + recording + refine route only; approval and re-invocation stay caller-driven; no auto-loop anywhere in `run_attempt` (one attempt per call). Cap reusing the `exhausted` enum (no `capped` value) is clear because the reason names the cap and disclaims source exhaustion ΓÇö acceptable as-is; a distinct enum would require a schema change, which is fenced. The missing coder report is a disclosed process fact (60-turn cap), and the evidence substitutes are strong: retained mutant logs, the QAQC probe, and my independent re-execution of the probe and battery. Mapping plausibility (seq_len for duplicates, verifier swap for pass rate) is defensible per dimension 1. No material defect survives.

=== HANDOFF RETURN ===
TASK: CA-V2-REFINE ΓÇö deterministic tightening-only refine route
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: 86e00d2
HEAD_AT_RETURN: c063c49
TREE_AT_RETURN: 4 modified, 8 untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS 302 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.6.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  R1 MET ΓÇö pure fixed-priority rule table re-derived independently (8->4, 5->2, seq_len1->None, io<->ast swap, non-swappable/min_new_rows/require_providers->None, dup priority), no proposed_search, proposals schema-valid
  R2 MET ΓÇö precedence gate -> source-exhaustion -> attempt>3 cap -> proposal -> request-more; attempt 3 refines, attempt 4 terminal exhausted; refine/request-more non-terminal, cap reason names the cap not source exhaustion
  R3 MET ΓÇö refine block {proposed, rationale, reason} only on refine/request-more/exhausted, reason null iff proposed, prior lessons keys preserved
  R4 MET ΓÇö 302 = 281 + 21 (16 test_refine + 5 cli_wrapper); only the two disclosed tests adapted, both non-weakening (AST diff: removed=[], unexpected=[]); all three mutants killed on copies with pristine control green
  R5 MET ΓÇö protocol line truthful (tightening-only, cap, D4); fences byte-identical; harvester clean; CR=0; version 0.6.0 both literals + drift pin; pyflakes 0; schemas compile
INVARIANTS:
  proposal-only-on-refine HOLDS ΓÇö record["refine_proposal"] assigned only under outcome=="refine" (loop.py:364); mutant (c) dies at schema validation; test_schemas protocol pin green
  cap-terminal-nonterminal HOLDS ΓÇö TERMINAL_OUTCOMES includes exhausted, excludes refine/request-more; attempt 3 refine + non-terminal, attempt 4 terminal cleared, pinned by test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap
  judge-independent        HOLDS ΓÇö refine.py has no judge input; scores 0.0/1.0 leave refine/request-more/cap and the proposal byte-identical to no-judge twins (integration test)
MUTATIONS:
  (a) always propose ΓÇö KILLED
  (b) no cap ΓÇö KILLED
  (c) proposal on request-more ΓÇö KILLED
FINDINGS:
  1. [observation] qa_qc/reports/CA-V2-REFINE_iter1_coder_evidence/ ΓÇö coder report absent (disclosed 60-turn cap); retained mutant logs + probe + independent auditor re-run substitute; no code impact
  2. [observation] corpus_architect/loop.py:296-306 ΓÇö cap reuses the "exhausted" enum (no "capped" value); mitigated because the reason names the attempt cap and explicitly disclaims source exhaustion; acceptable while schemas/ is fenced
  3. [observation] tests/test_cli_wrapper.py:805,1225 ΓÇö the two adapted prior tests are non-weakening (assertions retained on a no-tightening criterion; invariance test adds proposal equality)
REQUIRED-CHANGES:
  NONE
SUGGESTIONS:
  - if schemas/ is ever unfrozen for a future task, a distinct "capped" outcome enum would remove the reason-string disambiguation ΓÇö owner/architect, future task only
  - architect to attach a coder report or an explicit waiver note for the 60-turn-cap iteration ΓÇö architect (process)
UNVERIFIED:
  - coder 60-turn-cap / missing-report disclosure ΓÇö ASSERTED (architect handoff ┬º2; not independently verifiable from the tree)
VERDICT: APPROVE
=== END RETURN ===