# CA-V2-JUDGE iteration 2 — CODER report

1. Header: task CA-V2-JUDGE (judge-side read/sample faults degrade to J1, small fix);
   role CODER; iteration 2; mode A (repo access); base commit 1ca668c; HEAD at
   return 551a6a5 (the pre-existing Architect handoff-doc commit `handoffs/
   CA-V2-JUDGE_coder_handoff_iter2.md`, committed before this work started; I made
   NO commits — the tree is left dirty per the return contract). Date 2026-12-14.
   Repo C:\Git\Corpus Architect. Harvester repo C:\Git\Dataset Harvester (READ-ONLY).

2. Binding context confirmed before editing: `review_attempt` in
   `corpus_architect/judge.py` had `load_split_rows` + `sample_records` at the old
   lines 416-417, OUTSIDE the `try/except Exception` guard around the caller +
   `parse_judgement` (old lines 425-429), exactly the QAQC iter1 flag. The
   `judge is None` D3 return was at old lines 414-415, before the read. The
   `_Harness` fake harvester and `_forbidden_caller`/`_verdict_triple` helpers in
   `tests/test_cli_wrapper.py` were reused for the e2e test.

3. Implementation (K1) — `corpus_architect/judge.py` only:
   - The `load_split_rows(...)` + `sample_records(...)` step now runs inside an
     equivalent `try/except Exception` guard (placed at the read site, before the
     empty-pool branch so that branch keeps its distinct evidence); a fault
     returns `_unassessed(_bound(f"judge failure: {type(exc).__name__}: {exc}"))`
     — the J1 shape with bounded evidence naming the exception type and message.
   - The `judge is None` D3 return keeps its position BEFORE any file read
     (structurally unchanged; independently probed, see section 5).
   - Success, empty-pool, and caller/parse-failure behavior untouched: the two
     `try`-wrapped lines and one `except` are the only code change; two
     docstrings (module header + `review_attempt` bullet list) updated to name
     the corrupt-split degradation so the documented failure matrix stays
     truthful. Full diff: 18 lines changed in judge.py
   (`git diff --stat` → `corpus_architect/judge.py | 18 ++++++++++++------`).

4. New tests (K2) — exactly two, both offline, no socket:
   - `tests/test_judge.py::test_review_attempt_corrupt_train_split_degrades_to_j1_caller_never_invoked`
     (unit): a configured judge + a corrupt `train.jsonl` (valid row then a
     non-JSON line) → `_assert_j1_shape` passes with evidence marker
     "judge failure"; the evidence names `CorpusArchitectError`,
     `train.jsonl`, `line 2`; the recording caller's `calls == []` (never
     invoked, no egress on bad data).
   - `tests/test_cli_wrapper.py::test_corrupt_split_judge_degrades_to_j1_attempt_persists_verdict_unchanged`
     (end-to-end): a successful fake harvest (`_success_spec`) with a corrupt
     `<output_dir>/<category>/train.jsonl` pre-staged, judge configured with the
     `_forbidden_caller` sentinel → the attempt is NOT aborted:
     `outcome == "pass-to-architect"`, the review is J1 (assessed:false, null
     judge_model/score, `sampled == []`, exactly one `judge_error` aspect naming
     `train.jsonl`), the persisted `attempt_record.json` is schema-valid
     (`RECORD_VALIDATOR.validate`) with `persisted["suitability_review"] ==
     review`, and `_verdict_triple` (accepted/confidence/outcome/reason/
     criteria_results/approved_datasets) is identical to a twin run without a
     judge.

5. Battery (K3) — commands run and trimmed output:
   - `python -m pytest tests -q` → `281 passed in 19.95s` (baseline at start:
     `279 passed in 19.26s`; +2 new, 0 failed, 0 skipped-changed).
   - `python -m pyflakes corpus_architect tests` → exit 0, no output.
   - `python -m corpus_architect --version` → `corpus-architect 0.5.0`.
   - Schema Draft202012 check on both `schemas/*.json` → `compiles:
     attempt_record.schema.json`, `compiles: harvest_request.schema.json`.
   - `git diff 1ca668c -- schemas docs tests/fixtures README.md LICENSE
     pyproject.toml | wc -c` → `0` (fenced paths byte-identical to base; the
     full `git diff 1ca668c --stat` shows only the Architect's handoff file plus
     my three working-tree files).
   - `git -C "C:\Git\Dataset Harvester" status --porcelain | wc -l` → `0`
     (harvester repo untouched).
   - CR scan: `Path(p).read_bytes().count(b"\r")` → 0 for
     `corpus_architect/judge.py`, `tests/test_judge.py`,
     `tests/test_cli_wrapper.py` (and this report is written LF).
   - `git status --porcelain` → 3 modified (`corpus_architect/judge.py`,
     `tests/test_cli_wrapper.py`, `tests/test_judge.py`) + this new untracked
     report; nothing else. No commits made (fence).
   - Independent D3 probe (one-off, not a test): `review_attempt` with
     `judge=None` against a directory containing a corrupt `train.jsonl`
     returns the exact D3 evidence `judge not configured (D3): no endpoint
     called; nothing sent` — proving the None path returns before any file
     read even with bad data on disk.

6. Fences: no schema change (byte-identical, diff = 0 bytes); no docs/fixtures/
   README/LICENSE/pyproject change (diff = 0 bytes); no version bump (0.5.0);
   no new dependency (pyproject untouched); no commits; tests offline (fake
   callers/sentinels only); harvester repo clean; UTF-8/LF with CR=0 on every
   changed file.

=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — judge-side read/sample faults degrade to J1 (iteration 2)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 1ca668c
HEAD_AT_RETURN: 551a6a5
TREE_AT_RETURN: 3 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter2_coder.md
BATTERY:
  pytest:           PASS 281 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.5.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  K1 MET — judge.py:417-423: load_split_rows+sample_records inside an except-Exception guard returning _unassessed with bounded "judge failure: <type>: <msg>" evidence; judge is None D3 return kept at :414-415, before any read (independently probed).
  K2 MET — exactly two regression tests added: test_judge.py corrupt-train.jsonl unit test (J1 shape, caller never invoked) and test_cli_wrapper.py e2e (successful harvest + corrupt split persists a schema-valid record; _verdict_triple identical to the no-judge twin).
  K3 MET — 279 prior + 2 new = 281 passed; pyflakes 0; version 0.5.0; schemas compile; schemas/ + all fenced paths byte-identical to 1ca668c (diff 0 bytes); harvester clean; CR=0; no new dependency; no commits.
NEW_TESTS:
  - tests/test_judge.py::test_review_attempt_corrupt_train_split_degrades_to_j1_caller_never_invoked — corrupt train.jsonl degrades to J1 (assessed:false, null pair, sampled:[], one judge_error naming CorpusArchitectError/train.jsonl/line 2) and the caller is never invoked.
  - tests/test_cli_wrapper.py::test_corrupt_split_judge_degrades_to_j1_attempt_persists_verdict_unchanged — a successful harvest with a corrupt split still persists a schema-valid attempt_record.json whose verdict fields are identical to the same run without a judge.
FILES_CHANGED:
  - corpus_architect/judge.py — read/sample step wrapped in a degrading except-Exception guard (J1 on fault); module + review_attempt docstrings updated to name the corrupt-split failure mode; no other behavior touched.
  - tests/test_judge.py — one new unit regression test (J6 section).
  - tests/test_cli_wrapper.py — one new end-to-end regression test (CA-V2-JUDGE section).
  - qa_qc/reports/CA-V2-JUDGE_iter2_coder.md — this report (new, untracked).
DEVIATIONS: NONE
VERDICT: DONE
=== END RETURN ===
