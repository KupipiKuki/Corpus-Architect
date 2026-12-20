# DBF-G5-EVIDENCE — QAQC iteration 2

## Verdict

**PASS.** The mandatory battery, pre-fix check, updated probe, focused EOL tests, independent LF-fence falsification, and scope/EOL checks completed successfully. No implementation/test/config files were edited; QAQC wrote only this report. All task files and this report have CR=0.

## Mandatory battery — actual output

- Updated `probe_g5.py`: `SUMMARY: 72 passed, 0 failed`. This invocation ran its embedded full suite: `612 passed, 0 failed/skipped` (307.19s). It reported all V1–V5 cases PASS; CRLF evidence verify/freeze, CRLF backup manifest restore, and consistently re-pinned CRLF embedded evidence restore each refused; backup/restore round-trip and all tamper/lock/path tests passed. Mutants a–f each KILLED; pristine control passed all six selectors.
- `pre_fix_check.py`: `SUMMARY: 10 passed, 0 failed`; disposable worktrees at base `0a6139c` created and removed (2/2). Pre-fix behavioural parity failure and absent G5 CLI/module/helper/docs witnessed; final control passed.
- Separate `python -m pytest tests -q`: `612 passed in 321.47s (0:05:21)`.
- `python -m pyflakes corpus_architect tests`: exit 0, no findings (combined command proceeded to subsequent checks).
- `python -m corpus_architect --version`: `corpus-architect 0.11.0`.
- Schema command: `schemas compile`.
- `git diff 0a6139c -- schemas tests/fixtures README.md LICENSE`: empty. Docs status: only `?? docs/OPERATING_EVIDENCE_ROLLBACK.md`. Harvester `git status --porcelain`: empty (Git untracked-cache warning only).
- Probe's integrity report: only existing test modified is `tests/test_disposition.py`, exactly the two version literals; 55 test functions remain. No test weakening/deletion/skip observed. Dependency metadata remains `jsonschema>=4,<5`, `PyYAML>=6`.
- `evidence.py` AST check: no sqlite3 import.

## Independent EOL / CRLF evidence

Direct focused command: `python -m pytest tests/test_evidence.py -q -k 'crlf or non_lf'` → `9 passed, 71 deselected in 9.15s`. Cases assert bounded refusal/unchanged bytes/read-only/no staging leftovers as applicable for CRLF verify and freeze, mixed/lone CR and missing final LF, CRLF backup manifest, and CRLF embedded evidence with consistently recomputed outer pins.

Separately, I copied `corpus_architect`, `tests`, `schemas`, and `pyproject.toml` to disposable temp directory `C:\Users\jmc53\AppData\Local\Temp\g5_lf_mutant_ee28bee5a3774f6390d5c8484cd8f63d`, changed only the unique guard `if b"\\r" in raw:` to `if False`, and ran the selected EOL tests from the copy's cwd (the initial attempt from repo cwd imported the original package and was discarded). Correct copy-based run: **8 failed, 1 passed, 71 deselected**; eight failures were behavioral `DID NOT RAISE EvidenceError` / expected EOL error mismatch, while the independent missing-final-LF case remained passing. This demonstrates the CR-byte guard is load-bearing and the regression tests fail for the intended behavior.

## V1–V8 and hand-check disposition

- **V1 MET:** probe witnessed normal, G1 policy-block, exception, G2 replay and recovery redaction; distinct secret absent; config/rail pins preserved.
- **V2 MET:** exact manifest shape/inventory/pins, zero-write replay, stale/tampered/corrupt/seal/missing-required refusals, crash-left key redaction; probe output includes CRLF refusal. Focused EOL tests passed.
- **V3 MET:** CLI freeze/verify/read-only/output/error surfaces exercised by probe; focused EOL tests passed.
- **V4 MET:** bundle layout/pins/byte-copy/source-untouched, request and Harvester locks, and output/DB refusal witnesses passed in probe.
- **V5 MET:** fresh bundle restore round-trip byte identity; tampered/missing/extra/wrong-kind/pin/path-traversal/target refusals and no partial target; CRLF backup and repinned embedded-manifest refusals passed in probe.
- **V6 MET:** docs coverage/fence and version/schema checks passed; code inspection confirms LF loader at `evidence.py:222`, called at lines 458, 972, 1039.
- **V7 MET:** pre-fix 10/10; probe's six mutants killed and pristine control passed; both full-suite runs pass 612.
- **V8 MET:** battery, test integrity, schema/fences, Harvester cleanliness, dependency and EOL checks passed.

The probe's disposable workspace is the firsthand end-to-end run/freeze/verify/backup/restore and redaction/lock/tamper witness. The separately executed focused EOL tests and copy-based LF-fence mutant supplement it. No claim is made that I separately rewrote every probe case by hand.

## Scope and final status

HEAD remains `54aec30`. Final status: 8 expected modified task paths; 3 expected untracked task files plus this report. No other paths. Harvester remains clean. `tests/test_disposition.py` diff is exactly the two-line version pin change. Direct `Path(...).read_bytes().count(b"\\r")` scan: 0 for each of the 11 changed/new task files. The report is also written LF-only (CR=0).

## === HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE
ROLE: QAQC
ITERATION: 2
MODE: A
BASE_COMMIT: 0a6139c
HEAD_AT_RETURN: 54aec30
TREE_AT_RETURN: 8 modified, 4 untracked including this report
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-EVIDENCE_iter2_qa.md
BATTERY: pytest 612 passed (standalone 321.47s; probe embedded 612 passed); pyflakes exit 0; version 0.11.0; schemas compile; fences pass; Harvester clean; CR=0
PROBE: 72 passed, 0 failed; pre_fix_check 10 passed, 0 failed; separate focused EOL tests 9 passed, 71 deselected
HAND_CHECKS: CRLF verify/freeze/restore cases refused; mixed/lone-CR/no-final-LF tests passed; probe witnessed LF round-trip byte identity, redaction, locks and refusals; copy-based LF fence mutant failed 8 intended tests (1 missing-final-LF case passed)
CRITERIA: V1 MET; V2 MET; V3 MET; V4 MET; V5 MET; V6 MET; V7 MET; V8 MET
MUTANTS a-f + control: a KILLED; b KILLED; c KILLED; d KILLED; e KILLED; f KILLED; pristine control PASS
FINDINGS: none
VERDICT: PASS — CR=0
=== END HANDOFF RETURN ===