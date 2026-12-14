# CA-V2-FEEDBACK — QAQC report (iteration 1)

## Verdict

PASS. The mandatory battery reproduced, the independent probe reported 27/27, hand-checks matched, and no material defect was found. PowerShell displayed em dashes as replacement glyphs; renderer bytes are UTF-8 with the mandated em dash, so this is a display decoding artifact.

## Battery

- `python -m pytest tests -q`: 323 passed in 38.84s.
- `python -m pyflakes corpus_architect tests`: exit 0, no findings.
- `python -m corpus_architect --version`: `corpus-architect 0.7.0`.
- Schema compile one-liner: `schemas compile`.
- Live lessons command returned 0; one attempt, pass-to-architect 1, REVIEW exclusion count 4, no refine blocks.
- `git status --porcelain -uall`: 4 modified, 4 untracked, all expected. `git diff --stat 51474ee` showed only expected task changes and architect-provided handoffs/probe. No scope drift.
- Probe EOL check: `PASS EOL CR=0 -- {}`; fenced byte comparison passed. Harvester repository status: NOT RUN.

## Probe audit and output

Inspected the probe source. It imports real `corpus_architect.feedback`, uses independent synthetic entries, tests CLI read-only behavior, and mutates temporary copies. Each mutant has a py_compile guard; a pristine control must pass; mutant pytest requires rc=1 with a failure summary. No live code mutation.

Exact probe output (terminal's `�` substitutions noted below):

```text
PASS  pytest suite  --  323 passed in 37.12s
PASS  pyflakes  -- exit=0
PASS  version 0.7.0  -- corpus-architect 0.7.0
PASS  schemas compile
PASS  EOL CR=0  -- {}
PASS  fenced files byte-identical
PASS  test_cli_wrapper.py unchanged
PASS  test_feedback.py is new
PASS  LESSONS_FILENAME pin
PASS  missing lessons file -> ([],0)
PASS  missing dir -> FeedbackError
PASS  blank skipped, malformed counted  -- entries=[{'request_id': 'R'}] malformed=2
PASS  summarize counts (outcomes/categories/criteria/confidence/approved/excluded/refine)  -- {"approved_datasets": ["a/x", "c/z"], "attempts": 3, "categories": {"python": {"attempts": 2, "outcomes": {"pass-to-architect": 1, "refine": 1}}, "science": {"attempts": 1, "outcomes": {"request-more": 1}}}, "confidence": {"last": 0.25, "max": 0.75, "min": 0.25}, "criteria": {"C-01": {"failed": 0, "
PASS  refine is None when absent
PASS  confidence is None when absent
PASS  partial entries never crash
PASS  markdown deterministic + exact footer  -- _Reference only � this summary does not change category selection (CA-V2-FEEDBACK)._ 
PASS  json round-trip
PASS  CLI md exit 0 + header/footer  -- # Lessons summary � REQ-A
PASS  CLI md writes nothing
PASS  CLI json exit 0 + parses
PASS  CLI missing dir exit 1, one bounded line  -- error: request dir not found: C:\Users\jmc53\AppData\Local\Temp\tmp4i7oi6dt\req\missing
PASS  live summary read-only  -- attempts=1
PASS  pristine control passes all three kill tests  -- exit codes=[0, 0, 0]
PASS  mutant (a) flat outcome counts killed  -- rc=1 FAILED tests/test_feedback.py::test_summarize_counts_over_synthetic_corpus - ...
PASS  mutant (b) no malformed count killed  -- rc=1 FAILED tests/test_feedback.py::test_load_counts_malformed_lines - assert 0 == 3
PASS  mutant (c) no reference-only footer killed  -- rc=1 E        +    where <built-in method endswith of str object at 0x000001AC09313910> = '# Lessons summary � REQ-2026-12-14-001\n\nDeterministi

SUMMARY: 27 passed, 0 failed
```

## Hand-checks and adversarial checks

1. Independent two-entry calculation matched: attempts 2; outcomes no=1/ok=1; category c two attempts; criterion x satisfied=1/failed=1; confidence min=.4/max=.8/last=.8; approved d; excluded why=2; refine proposed=1/skipped=1/reason cap=2; malformed=2; request R. Equality check printed `True`.
2. Source check printed `lessons branch before load_request= True`; dispatch precedes request loading.
3. Live request directory SHA-256 before/after: equal, 27 files, command rc=0. No socket/network-call references in feedback.py.
4. Exact footer source literal verified. JSON renderer uses `allow_nan=False`, `sort_keys=True`.
5. Battery reproduced above.
6. Malformed non-JSON and non-object lines count separately (2); fresh directory/no file -> 0 attempts; absent directory -> FeedbackError; partial ask and null verdict -> confidence/refine None. Empty sections display `(none)`.
7. Console showed `�`; footer raw UTF-8 bytes contain `\xe2\x80\x94`. Display-only, not output defect.

## Acceptance criteria

- F1 MET — loader, summarizer, Markdown and JSON verified.
- F2 MET — early dispatch, md/json and bounded missing-dir behavior verified.
- F3 MET — live bytes unchanged; no write/network code; advisory footer verified.
- F4 MET — all 323 tests pass; all three copied mutants killed.
- F5 MET — schema/fence/EOL/version/lint checks pass.

## Mutants

- (a) flat outcome counts — KILLED by intended counts test.
- (b) no malformed count — KILLED by malformed-count test (`assert 0 == 3`).
- (c) remove footer — KILLED by exact-footer test.

## Findings

No material findings. Terminal replacement glyph is a display artifact; renderer bytes are correct UTF-8.

=== HANDOFF RETURN ===
TASK: CA-V2-FEEDBACK — reference-first lessons summary CLI
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 51474ee
HEAD_AT_RETURN: c473d73
TREE_AT_RETURN: 4 modified, 4 untracked
REPORT_PATH: qa_qc/reports/CA-V2-FEEDBACK_iter1_qa.md
BATTERY:
  pytest:           PASS 323 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.7.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: NOT RUN (separate repository status not captured)
  scope:            CLEAN
  eol:              CLEAN
PROBE:
  probe_feedback.py: PASS 27/27
HAND_CHECKS:
  - independent summary re-derived — counts match
  - lessons dispatched before load_request — confirmed
  - read-only live snapshot — byte-identical, 27 files
  - footer + JSON renderer — exact footer; finite-only and sorted-key JSON
  - battery reproduced — 323 passed, pyflakes 0, version 0.7.0, schemas compile
CRITERIA:
  F1 .. F5          MET — evidence above for each criterion
MUTANTS:
  (a) flat outcome counts — KILLED
  (b) no malformed count — KILLED
  (c) no reference-only footer — KILLED
FINDINGS:
  1. [observation] PowerShell terminal displayed em-dash as �; UTF-8 renderer bytes contain the correct em dash.
VERDICT: PASS
=== END RETURN ===
