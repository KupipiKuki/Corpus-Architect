# QAQC Handoff — `DBF-G3-DISPOSITION` (iteration 2; re-verification after evidence fixes)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect`; Harvester `C:\Git\Dataset Harvester` READ-ONLY
> **Trigger:** QAQC iteration 1 FAIL (`qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa.md`)
> — FAILURE 1: probe scope assertion counted dispatch-committed evidence files as
> working-tree drift; FAILURE 2: pre-fix regression falsification NOT RUN. No
> source defect was found; all D1–D7 were MET.
> **Binding contract:** `handoffs/DBF-G3-DISPOSITION_qaqc_handoff.md` (§3 items
> 1–8, §4 verdict rules, §5 return contract) and the dispatch note
> `handoffs/DBF-G3-DISPOSITION_qaqc_handoff_dispatch.md` apply; this note only
> records the iteration-2 evidence fixes.

---

## 1. What changed (evidence only; no task source/test edits by the architect)

1. **`probe_g3.py` scope check fixed.** It now reads `git status --porcelain -uall`
   and asserts: working-tree modified tracked files == the expected task set (the
   5 modified files); untracked core files == `corpus_architect/disposition.py`
   + `tests/test_disposition.py`; any other untracked files are only
   `qa_qc/reports/DBF-G3-DISPOSITION_*` evidence. Files committed by the dispatch
   commit no longer appear in `git status` and cannot false-positive.
   Expected probe result: **SUMMARY: 99 passed, 0 failed**.
2. **`pre_fix_check.py` added** (same evidence dir): creates a **disposable git
   worktree at base `2b7243e`**, overlays the final working-tree solution
   (corpus_architect, tests, schemas, docs, pyproject), and:
   - CONTROL: runs the six iteration-2 regression selectors in the worktree →
     all six green;
   - PRE-FIX: a throwaway copy with `_replay_existing` restored to the
     iteration-1 validate-after-write implementation (and its call site) → the
     five bug-fix selectors fail by the expected assertion / `pytest.raises`
     behaviour (not ImportError/SyntaxError), and the same-custom-outbox
     zero-write selector stays green (it never exercised the bug).
   Removes the worktree in a `finally` (verifies no leftover registration).
   Expected result: **SUMMARY: 10 passed, 0 failed**.

Architect-observed runs (reproduce yourself and quote the output):
- `python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/pre_fix_check.py`
  → `SUMMARY: 10 passed, 0 failed` (control exit codes `[0, 0, 0, 0, 0, 0]`;
  PRE-FIX red: 5 selectors by expected assertion; 1 green).
- `python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`
  → `SUMMARY: 99 passed, 0 failed`.

## 2. State at dispatch

- HEAD = commit adding this note + updated `probe_g3.py` + `pre_fix_check.py`.
  Working tree unchanged from QAQC iter1 (5 modified task files + untracked
  disposition.py, tests/test_disposition.py, and the coder/QA reports).
  Harvester clean.
- No implementation/test changes since QAQC iter1's verified battery:
  532 passed; pyflakes 0; version 0.10.0; fences byte-identical; CR=0.

## 3. Your iteration-2 checks

1. Run `probe_g3.py` → require `SUMMARY: 99 passed, 0 failed`; quote the scope
   check PASS line and the summary.
2. Run `pre_fix_check.py` → require `SUMMARY: 10 passed, 0 failed`; quote the
   CONTROL line, the five PRE-FIX red lines (expected assertion/`pytest.raises`,
   not import/syntax), the PRE-FIX green line, and the worktree-clean evidence.
3. Re-confirm the battery/fences/Harvester-clean status and that no source/test
   files changed since your iteration-1 review (e.g. diff/git status).
4. Spot-run at least two independent adversarial checks of your own (or quote
   the probe lines you verified by re-execution) and complete the prior
   hand-check items 4–5: e.g. tamper a correlation hash in
   `architect_decision.json` → bounded integrity fault, never overwritten;
   delete a required package artifact → refused; show a `submit` and a
   `return-for-archival` CLI JSON ack tie to package hashes and replay with
   `replayed: true` and no byte changes. Quote real output.

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter2_qa.md`;
end it and your chat reply with the exact `=== HANDOFF RETURN ===` block
(ITERATION 2): TASK/ROLE QAQC/MODE A/BASE_COMMIT `2b7243e` + working tree/
HEAD_AT_RETURN/TREE_AT_RETURN/REPORT_PATH/BATTERY/PROBE/HAND_CHECKS (incl. the
two prior FAILURES resolved)/CRITERIA D1..D8 MET/UNMET/MUTANTS a–e + control/
FINDINGS/VERDICT PASS|FAIL (if PASS state CR=0). Before returning verify
`git -C C:\Git\Dataset Harvester status --porcelain` is empty and the report
exists at the CA absolute path.
