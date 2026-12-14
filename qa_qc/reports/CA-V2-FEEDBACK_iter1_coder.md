# CA-V2-FEEDBACK — CODER report (iteration 1)

- **Task:** reference-first, read-only lessons summary CLI (`corpus-architect lessons`)
- **Role:** CODER | **Mode:** A (repo access) | **Date:** 2026-12-14
- **Base commit:** `51474ee` | **HEAD at return:** `17836c1` (no commits made; tree left dirty)
- **Baseline:** 302 passed at issue; **at return: 323 passed** (302 prior + 21 new), version **0.7.0**

## What was implemented

- **F1 — `corpus_architect/feedback.py` (new, pure read-only).**
  - `LESSONS_FILENAME = "lessons_learned.jsonl"`, pinned equal to `loop.LESSONS_FILENAME` by
    `test_lessons_filename_pin`.
  - `load_lessons(request_dir) -> (entries, malformed)`: reads only
    `<request_dir>/lessons_learned.jsonl`; blank lines skipped; a non-JSON or non-object
    line increments `malformed` and is skipped (never crashes — `json.JSONDecodeError` and
    non-dict payloads both counted); missing lessons file -> `([], 0)`; missing or
    non-directory `request_dir` -> bounded `FeedbackError`. Handles the live file's CRLF
    line ending via `splitlines()`.
  - `summarize_lessons(entries, malformed=0) -> dict`: deterministic, defensive over
    partial entries (no key assumed — `ask`/`verdict` may be missing or non-dict). Keys:
    `request_id` (first non-empty, else None), `attempts` (entry count), `outcomes`
    (sorted outcome->count), `categories` (category -> {attempts, outcomes} sorted),
    `criteria` (criterion_id -> {satisfied, failed} from `verdict.criteria`),
    `confidence` ({min, max, last} or **None** when no entry carries a numeric
    confidence — the contract's "or None where absent"), `approved_datasets` (sorted
    unique), `excluded` (sorted reason->count), `refine` ({proposed, skipped, reasons}
    aggregated over the entries' optional `refine` blocks; **None — never invented** —
    when no entry has one), `malformed`.
  - `render_markdown(summary) -> str`: deterministic sections (header, attempts/outcomes,
    categories, criteria, confidence, approved datasets, exclusions, refine,
    malformed-if-any) ending with the exact line
    `_Reference only — this summary does not change category selection (CA-V2-FEEDBACK)._`
  - `render_json(summary) -> str`: `json.dumps(summary, indent=2, sort_keys=True,
    allow_nan=False) + "\n"`.
- **F2 — CLI `lessons`.** `corpus-architect lessons --request-dir DIR [--format md|json]`
  (default `md`) added to `cli.build_parser`; `cli.main` dispatches it **before**
  `load_request` — no request validation, no `resolve_llm`, no harvester, no judge
  (pinned by `test_cli_lessons_dispatches_before_load_request`, which monkeypatch-fails
  all three). Prints to stdout, exits 0. Missing/non-directory DIR -> bounded
  `error: ...` single line on stderr, exit 1 (via the existing `CorpusArchitectError`
  handler). `run`/`validate` code paths untouched.
- **F3 — read-only, reference-first.** The command writes no files (pinned by
  `test_cli_lessons_writes_no_files`, a whole-tree byte snapshot before/after), opens no
  socket, never edits a request/record/category selection. The live smoke over
  `attempts/REQ-2026-12-12-001` left all 27 files byte-identical (sha256 snapshot
  before/after both md and json runs).
- **F4 — `tests/test_feedback.py` (new, 21 tests, offline).** Loading (blank skipped,
  malformed counted, missing file -> `([], 0)`, missing dir/file-as-dir ->
  `FeedbackError`, is-a-`CorpusArchitectError`); summarization over a synthetic
  pass/refine/request-more/exhausted corpus across two categories (outcome/category/
  criterion counts, unique approved, exclusion reasons, confidence min/max/last, refine
  proposed/skipped/reasons, malformed passthrough, no-refine -> None, no-confidence ->
  None, partial entries, first request_id wins); Markdown determinism + exact footer;
  JSON round-trip; CLI md + json + default-format + missing-dir exit-1 bounded line +
  no-files-written + dispatch-order pins.
- **F5 — battery + fences.** Version bumped to **0.7.0** in both literals
  (`corpus_architect/__init__.py:14`, `pyproject.toml:7`); the existing drift pin
  (no hard-coded literal) stays green. `errors.py` gained
  `FeedbackError(CorpusArchitectError)`. No new dependency. No schema change. No
  harvester touch. No commits.

## Battery evidence (all run 2026-12-14, live tree at `17836c1` + dirty work)

| Command | Result |
| --- | --- |
| `python -m pytest tests -q` | **323 passed** in ~47 s (302 prior + 21 new) |
| `python -m pyflakes corpus_architect tests` | exit 0, no output |
| `python -m corpus_architect --version` | `corpus-architect 0.7.0` |
| `python -m corpus_architect lessons --request-dir attempts/REQ-2026-12-12-001 --format md` | exit 0; first line `# Lessons summary — REQ-2026-12-12-001`; footer last; `- pass-to-architect: 1`, `## Exclusions` `- export verdict REVIEW (owner-resolved, D1): 4`, `- (no refine blocks recorded)` |
| `... --format json` (same dir) | exit 0; parses; `outcomes == {"pass-to-architect": 1}` |
| live-dir unchanged check | 27/27 files sha256-identical before/after both runs |
| `check_schema` on both schemas | `schemas compile` |
| `git status --porcelain -uall` | ` M corpus_architect/__init__.py`, ` M corpus_architect/cli.py`, ` M corpus_architect/errors.py`, ` M pyproject.toml`, `?? corpus_architect/feedback.py`, `?? tests/test_feedback.py`, `?? qa_qc/reports/CA-V2-FEEDBACK_iter1_coder_evidence/`, (this report) — no other paths |
| `git -C "C:\Git\Dataset Harvester" status --porcelain` | empty (clean) |
| `git diff 51474ee -- schemas docs tests/fixtures README.md LICENSE loop.py judge.py refine.py evaluate.py runner.py configgen.py request.py` | empty — byte-identical |
| CR scan (changed/new files) | `feedback.py`, `cli.py`, `errors.py`, `__init__.py`, `test_feedback.py`, `pyproject.toml` all CR=0 |

## F4 mutants (on COPIES)

Method: a lab copy of `corpus_architect/` + `tests/` + `schemas/` + `pyproject.toml` was
built under `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder_evidence/mutant_lab/`; each mutant
was applied to the **lab copy** of `feedback.py`, pytest ran **in the lab**, and the lab
copy was restored byte-identical (asserted) after each run. The live tree was never
modified. Full log: `CA-V2-FEEDBACK_iter1_coder_evidence/mutant_log.txt`.

- **(a)** per-outcome counting replaced with `attempts` for every key — **KILLED** by
  `test_summarize_counts_over_synthetic_corpus` (outcome counts `4` != pinned).
- **(b)** malformed lines not counted — **KILLED** by
  `test_load_counts_malformed_lines` (`assert 0 == 3`) and `test_cli_lessons_json`
  (`assert 0 == 1`).
- **(c)** reference-only footer removed — **KILLED** by
  `test_render_markdown_deterministic_with_exact_footer`,
  `test_render_markdown_footer_without_any_refine`, `test_cli_lessons_md`, and
  `test_cli_lessons_dispatches_before_load_request`.

## Interpretation notes (contract readings, no deviation)

- `confidence`: the contract's "({min, max, last} or None where absent)" is read at key
  level — the key is `None` when no entry carries a numeric confidence; when present all
  three values are real numbers. Pinned by `test_summarize_no_confidence_is_none`.
- `refine`: "never invent it when absent" is read as the key being `None` (not a
  zero-filled block) when no entry carries a `refine` block. Pinned by
  `test_summarize_no_refine_block_is_never_invented`.
- CLI stdout on Windows pipes is locale-encoded (cp1252 here) by Python's default; the
  mandated em-dash in the title/footer renders correctly on UTF-8 consoles and under
  `PYTHONIOENCODING=utf-8`. Repo files written by this task are UTF-8/LF (CR=0). This
  matches the pre-existing behavior of every other `print` in `cli.py`.

## New tests (tests/test_feedback.py)

1. `test_lessons_filename_pin` — `feedback.LESSONS_FILENAME == loop.LESSONS_FILENAME == "lessons_learned.jsonl"`
2. `test_load_skips_blank_lines` — blank lines skipped, not malformed
3. `test_load_counts_malformed_lines` — non-JSON + non-object lines counted (3), skipped
4. `test_load_missing_file_returns_empty` — missing lessons file -> `([], 0)`
5. `test_load_missing_dir_raises_feedback_error` — missing dir AND file-as-dir -> `FeedbackError`
6. `test_feedback_error_is_corpus_architect_error` — error taxonomy
7. `test_summarize_counts_over_synthetic_corpus` — the big counts pin (outcomes/categories/criteria/confidence/approved/excluded/refine)
8. `test_summarize_malformed_passthrough` — malformed count rides the summary
9. `test_summarize_no_refine_block_is_never_invented` — refine is None when absent
10. `test_summarize_no_confidence_is_none` — confidence is None when absent
11. `test_summarize_defensive_over_partial_entries` — empty/non-dict entries never crash; exact empty summary shape
12. `test_summarize_first_request_id_wins` — first non-empty request_id
13. `test_render_markdown_deterministic_with_exact_footer` — determinism + exact footer as last line + section pins
14. `test_render_markdown_footer_without_any_refine` — footer present with no refine blocks
15. `test_render_json_round_trip` — `json.loads(render_json(s)) == s`
16. `test_cli_lessons_md` — CLI md: exit 0, header start, footer end
17. `test_cli_lessons_json` — CLI json: parses, equals `render_json`
18. `test_cli_lessons_default_format_is_md` — default format is md
19. `test_cli_lessons_missing_dir_exit_one_bounded_line` — exit 1, single bounded `error:` line, no traceback, empty stdout
20. `test_cli_lessons_writes_no_files` — whole-tree byte snapshot before/after: nothing written
21. `test_cli_lessons_dispatches_before_load_request` — lessons never calls load_request/resolve_llm/run_attempt

## Files changed

- `corpus_architect/feedback.py` (new) — the read-only summarizer (F1)
- `corpus_architect/cli.py` — `lessons` subparser + pre-`load_request` dispatch + docstring
- `corpus_architect/errors.py` — `FeedbackError(CorpusArchitectError)`
- `corpus_architect/__init__.py` / `pyproject.toml` — version 0.7.0
- `tests/test_feedback.py` (new) — 21 offline tests (F4)
- `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md` (this report)
- `qa_qc/reports/CA-V2-FEEDBACK_iter1_coder_evidence/mutant_log.txt` (new) — mutant evidence

```
=== HANDOFF RETURN ===
TASK: CA-V2-FEEDBACK — reference-first lessons summary CLI
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 51474ee
HEAD_AT_RETURN: 17836c1
TREE_AT_RETURN: 4 modified, 4 untracked
REPORT_PATH: qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md
BATTERY:
  pytest:           PASS 323 passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.7.0 | FAIL
  schemas-compile:  PASS | FAIL
  live-lessons:     PASS # Lessons summary — REQ-2026-12-12-001 | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  F1                MET — feedback.py: LESSONS_FILENAME pinned to loop's; load/summarize/render_markdown/render_json per contract (confidence and refine are None when absent)
  F2                MET — `lessons` dispatched before load_request; no harvester/LLM/request validation; missing dir -> exit 1, one bounded error line; run/validate untouched
  F3                MET — zero files written (test snapshot + live 27-file sha256 check), no socket, never edits request/record/category selection
  F4                MET — 21 offline tests; all three mutants KILLED on lab copies (mutant_log.txt)
  F5                MET — 323 passed (302 prior + 21 new); pyflakes 0; both schemas compile; fenced paths byte-identical vs 51474ee; harvester clean; CR=0; 0.7.0 both literals, drift pin green
NEW_TESTS:
  - test_lessons_filename_pin — LESSONS_FILENAME == loop.LESSONS_FILENAME == "lessons_learned.jsonl"
  - test_load_skips_blank_lines — blank lines skipped, not malformed
  - test_load_counts_malformed_lines — non-JSON/non-object lines counted and skipped
  - test_load_missing_file_returns_empty — missing lessons file -> ([], 0)
  - test_load_missing_dir_raises_feedback_error — missing dir / file-as-dir -> FeedbackError
  - test_feedback_error_is_corpus_architect_error — error taxonomy
  - test_summarize_counts_over_synthetic_corpus — outcome/category/criterion/confidence/approved/excluded/refine counts pinned
  - test_summarize_malformed_passthrough — malformed count rides the summary
  - test_summarize_no_refine_block_is_never_invented — refine None when no refine blocks
  - test_summarize_no_confidence_is_none — confidence None when no confidence values
  - test_summarize_defensive_over_partial_entries — partial/empty entries never crash
  - test_summarize_first_request_id_wins — first non-empty request_id
  - test_render_markdown_deterministic_with_exact_footer — determinism + exact reference-only footer
  - test_render_markdown_footer_without_any_refine — footer present with no refine blocks
  - test_render_json_round_trip — json.loads(render_json(s)) == s
  - test_cli_lessons_md — CLI md: exit 0, header first, footer last
  - test_cli_lessons_json — CLI json parses and equals render_json
  - test_cli_lessons_default_format_is_md — default format md
  - test_cli_lessons_missing_dir_exit_one_bounded_line — exit 1, one bounded error line, no traceback
  - test_cli_lessons_writes_no_files — whole-tree byte snapshot: nothing written
  - test_cli_lessons_dispatches_before_load_request — lessons never calls load_request/resolve_llm/run_attempt
FILES_CHANGED:
  - corpus_architect/feedback.py (new) — read-only lessons summarizer (F1)
  - corpus_architect/cli.py — lessons subparser + pre-load_request dispatch (F2)
  - corpus_architect/errors.py — FeedbackError(CorpusArchitectError)
  - corpus_architect/__init__.py — version 0.7.0
  - pyproject.toml — version 0.7.0
  - tests/test_feedback.py (new) — 21 offline tests (F4)
  - qa_qc/reports/CA-V2-FEEDBACK_iter1_coder.md — this report
  - qa_qc/reports/CA-V2-FEEDBACK_iter1_coder_evidence/mutant_log.txt — mutant evidence
MUTANTS:
  - (a) flat outcome counts — KILLED by test_summarize_counts_over_synthetic_corpus | SURVIVED
  - (b) no malformed count — KILLED by test_load_counts_malformed_lines + test_cli_lessons_json | SURVIVED
  - (c) no reference-only footer — KILLED by test_render_markdown_deterministic_with_exact_footer (+3 more) | SURVIVED
DEVIATIONS: NONE
VERDICT: DONE
=== END RETURN ===
```
