# QAQC — CA-V2-REFINE iteration 1

## Verdict
PASS. No material defect found in the required acceptance criteria. The coder report is absent as disclosed; independent checks and retained mutant evidence substitute.

## Battery and scope
Executed from `C:\Git\Corpus Architect`:
- `python -m pytest tests -q`: `302 passed in 47.53s`.
- `python -m pyflakes corpus_architect tests`: exit 0, no output.
- `python -m corpus_architect --version`: `corpus-architect 0.6.0`.
- Handoff schemas-compile one-liner: `schemas compile`.
- `git -C "C:\Git\Dataset Harvester" status --porcelain`: empty.
- Probe EOL scan: `CR=0 {}` for changed set; probe fenced-byte comparison against `86e00d2`: pass.
- `git status --porcelain -uall`: task sources/tests plus 6 retained coder-evidence files only (4 modified, 8 untracked). No drift beyond handoff's expected evidence allowance. `git diff --stat 86e00d2` additionally includes handoff/probe instrumentation committed since base; it is not task-source drift.

## Probe reproduction and audit
Ran exactly `python qa_qc/reports/CA-V2-REFINE_iter1_qa_evidence/probe_refine.py`. Full output:
```text
PASS  pytest suite  -- 302 passed in 46.72s
PASS  pyflakes  -- exit=0
PASS  version 0.6.0  -- corpus-architect 0.6.0
PASS  schemas compile
PASS  EOL CR=0  -- {}
PASS  fenced files byte-identical
PASS  no unexpected prior-test change  -- removed=[] changed=['test_advisory_invariance_judge_score_one_keeps_below_gate_routing', 'test_below_gate_routes_request_more'] unexpected=[]
PASS  test_refine.py is new
PASS  REFINE_MAX_ATTEMPTS == 3
PASS  dup -> seq_len halved  -- {'seq_len': 4}
PASS  dup -> floor halving (5->2)  -- {'seq_len': 2}
PASS  dup at seq_len 1 -> None
PASS  io_exec -> ast_exec  -- {'verifier': 'python_ast_exec'}
PASS  ast_exec -> io_exec  -- {'verifier': 'python_io_exec'}
PASS  non-swappable verifier -> None
PASS  min_new_rows -> None
PASS  require_providers -> None
PASS  all satisfied -> None
PASS  multi-failure priority: dup wins  -- {'rationale': "max_dup_ratio criteria ['C-01'] failed (C-01: C-01 evidence); tightening-only: halve shape.seq_len 8 -> 4 for the next attempt (the owner approves; the caller re-invokes, D4)", 'based_on_criteria': ['C-01'], 'proposed_shape': {'seq_len': 4}}
PASS  dup wins over an earlier non-tightening failure  -- {'rationale': "max_dup_ratio criteria ['C-02'] failed (C-02: C-02 evidence); tightening-only: halve shape.seq_len 8 -> 4 for the next attempt (the owner approves; the caller re-invokes, D4)", 'based_on_criteria': ['C-02'], 'proposed_shape': {'seq_len': 4}}
PASS  every proposal is schema-valid
PASS  five routing/protocol tests pass  -- 5 passed, 297 deselected in 6.73s
PASS  pristine control passes all three kill tests  -- exit codes=[0, 0, 0]
PASS  mutant (a) always propose killed  -- rc=1 FAILED tests/test_refine.py::test_dup_failure_at_seq_len_one_returns_none - A...
PASS  mutant (b) no cap killed  -- rc=1 FAILED tests/test_cli_wrapper.py::test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap
PASS  mutant (c) proposal on request-more killed  -- rc=1 >       raise RecordError(_bound("attempt_record failed schema validation: " + "; ".join(parts)))

SUMMARY: 26 passed, 0 failed
```
Probe audit: it imports the real `corpus_architect.refine`, constructs independent requests/results, re-derives each rule outcome and priority, validates returned proposals in a real attempt-record fixture with the real schema, and executes mutants on temporary copies. It checks mutant compilation before execution and requires rc 1 with failed test output; pristine controls pass. The third mutant fails at the real schema validation (`refine_proposal` prohibited on request-more), which is the intended protocol violation, rather than a syntax/import failure.

## Required hand-checks and adversarial review
- Adapted request-more test: `min_new_rows=100000` supplies no rule-table tightening. Existing confidence-below-gate, request-more, and `accepted is False` assertions remain. Non-weakening.
- Advisory invariance test: updated expected route is refine and adds proposal equality; judged and twin records remain equal. Probe AST check shows these are the only changed existing test functions; none removed.
- Independent calls: dup failure at seq_len 8 returned `proposed_shape={'seq_len': 4}`, `based_on_criteria=['C-08']`, evidence-bearing rationale. Pass-rate failure at `python_io_exec` returned `proposed_shape={'verifier':'python_ast_exec'}`, `based_on_criteria=['C-09']`, evidence-bearing rationale.
- Routing source order confirmed: pass-to-architect gate → source exhaustion → attempt `>3` cap → proposal/refine or request-more. Attempts 3 and 4 are both pinned by tests (attempt 3 refines; attempt 4 terminal exhausted). `refine_proposal` assigned to record only inside `if outcome == "refine"`. Source-exhaustion precedes cap and has a distinct explicit reason; cap wording identifies attempt cap and explicitly disclaims source exhaustion.
- `propose_refinement` accepts request and criteria results only, with no judge import/read. Judge-independence integration test compares routing decisions for score 0.0/1.0.
- Lessons block: only refine/request-more/exhausted outcomes receive it; blocked/pass-to-architect do not. `reason` is null with a proposal and populated for no proposal (cap, no expressible tightening, or source exhaustion). Existing lessons keys preserved by append helper.
- Shape proposals emit only modified field; criteria IDs originate from request IDs; rationale includes failure evidence; no proposed_search. Dup halving and verifier switch are plausible tightening routes relative to owner decision; no fixture-specific code or swallowed failures identified.

## Acceptance criteria
- R1 MET — fixed-priority deterministic rules, no proposal for unsupported cases; schema-valid proposals.
- R2 MET — correct precedence, cap, nonterminal refine/request-more, terminal exhausted; proposal only on refine; judge-independent.
- R3 MET — lessons summary contains the required proposed/rationale/reason fields and reason semantics.
- R4 MET — pure and integration tests pass; all three copy-based mutants killed for expected assertions/protocol validation.
- R5 MET — version 0.6.0, protocol text present, fences clean, harvester untouched, schemas compile, pyflakes clean, prior tests retained.

## Findings
None material. No changes made by QAQC.

=== HANDOFF RETURN ===
TASK: CA-V2-REFINE — deterministic tightening-only refine route
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 86e00d2
HEAD_AT_RETURN: 5509e43
TREE_AT_RETURN: 4 modified, 8 untracked
REPORT_PATH: qa_qc/reports/CA-V2-REFINE_iter1_qa.md
BATTERY:
  pytest:           PASS 302 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.6.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
PROBE:
  probe_refine.py:  PASS 26/26
HAND_CHECKS:
  - adapted request-more test — non-weakening? yes; min_new_rows=100000 and original below-gate/request-more/accepted-false assertions retained
  - judge-invariance test — judged==twin? yes; expected refine and proposal equality added
  - rule table by hand — seq_len 8 -> 4, C-08; python_io_exec -> python_ast_exec, C-09
  - routing order + proposal-only-on-refine — confirmed; attempt 3 refines, attempt 4 terminal; source exhaustion precedes cap
  - battery reproduced — pytest 302 passed; pyflakes 0; version 0.6.0; schemas compile
CRITERIA:
  R1 .. R5          MET — evidence above for each criterion
MUTANTS:
  (a) always propose — KILLED
  (b) no cap — KILLED
  (c) proposal on request-more — KILLED
FINDINGS:
  1. [observation] none — no material defect found
VERDICT: PASS
=== END RETURN ===