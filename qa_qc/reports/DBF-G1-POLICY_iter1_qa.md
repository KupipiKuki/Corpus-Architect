# DBF-G1-POLICY iteration 1 QAQC

## Inputs and state

Read the QAQC handoff, design record, coder handoff, and Dataset Harvester agreement. Coder report is **absent**; the coder hit its cap and produced no report, as dispatched. The source/test diff is the artifact; no coder claims were treated as evidence.

Base used for scope comparison: `d7028e1` (the sign-off commit after the older `ced76ba` text). HEAD at return remains `d7028e1`. No source, tests, config, or Harvester files were edited by QAQC.

## Battery

- `python -m pytest tests -q`: **369 passed in 32.29s**.
- `python -m pyflakes corpus_architect tests`: exit 0, no findings (no output).
- `python -m corpus_architect --version`: `corpus-architect 0.8.0`.
- Schema validation command: `schemas compile`.
- Fenced diff `git diff d7028e1 -- schemas docs tests/fixtures README.md LICENSE`: empty.
- Harvester `git status --porcelain`: empty.
- `git diff --stat d7028e1`: 7 tracked files, 186 insertions/12 deletions; expected new files `corpus_architect/license_policy.py` and `tests/test_license_policy.py` are untracked and thus absent from diff-stat. No unexpected source/test paths.
- `git status --porcelain -uall`: coder's expected seven modified tracked paths plus those two new files and the architect evidence probe. This report is the only additional QAQC file.
- EOL: architect probe reports `CR=0 -- {}` across changed files; fenced byte-identity is clean.

## Architect probe

Executed `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py`: **SUMMARY: 57 passed, 0 failed**. It covered validation, fake-harvester flow, receipt/lessons, real reference test, test integrity, and six mutants. Its real-Harvester test reported `1 passed, 45 deselected in 4.71s` (not skipped); test skip guard checks `HARVESTER_REFERENCE.is_file()` and provides a reason when absent.

Mutant output: pristine control exit codes `[0,0,0,0,0,0]`; a-f each reported killed with test/failure evidence. This is consistent with tests being effective rather than SyntaxError-killed: reported failures name intended assertions/tests, and mutant (f) fails because no `LicensePolicyError` was raised. The probe itself is architect-authored; its result is not a substitute for the independent finding below.

## Independent hand checks

1. **P1 validation:** Inspected `license_policy.py:134-247`; required key/length/revision checks and readable-file errors are present. Independently generated malformed snapshots with `decision: []` and `decision: {}`. Both escaped validation as raw `TypeError` (`cannot use 'list' as a set element`; corresponding dict error), not bounded `LicensePolicyError`. See failure 1.
2. **P2 sequence/absence:** Inspected `cli.py:121-137` and `loop.py:301-312`; snapshot is loaded before `run_attempt`; no-policy branch has one export check and policy path calls `_apply_license_policy`. Probe reproduced success and absence flows.
3. **P3 matching/apply:** Inspected `license_policy.py:295-354` and `runner.py:143-175`; matching uses tuple equality and runner emits the one-action argv and rail entry. Probe reproduced applied/unmatched/already-applied/conflict and note/argv behavior.
4. **P4 final verification:** Inspected `license_policy.py:357-379`; applied/already-applied keys are checked against exact expected verdict/reason, including absent keys. Probe reproduced allow/block.
5. **P5 receipt/block:** Inspected `loop.py:209-226` and `:439-468`; receipt is written before the blocked raise, before record construction/validation/persistence. Probe reproduced blocked conflict with no record and success receipt/lessons. Receipt serialization uses `allow_nan=False`; snapshot freezing preserves raw bytes.
6. **P6 fail-closed/absence:** Invalid snapshot validation is pre-run-attempt; exact tuple match has no wildcard/casefolding. Probe exercised invalid-before-invocation and no-policy flow.
7. **P7 Harvester untouched:** Harvester tree is clean. The reference-gated test ran on this host (`1 passed, 45 deselected`); skip condition and reason were inspected at `tests/test_license_policy.py:661-664`.
8. **P8/falsification/adversarial cases:** Suite, pyflakes, schema compile, version, fence, EOL, and mutants reproduced as above. The architect probe exercises normal conflict, unmatched, block, no-policy, but does **not** report independent standalone probes for every requested vector (partial apply, overwritten final verdict, duplicate input keys, case-differing ids, and valid absent 40-hex revision). Matching source inspection supports exact-key behavior, but these vectors were not independently run by QAQC. The validator type error independently fails the negative-type requirement.

## Findings

1. **FAILURE 1 — malformed decision types crash instead of bounded validation.** `corpus_architect/license_policy.py:203` performs `entry["decision"] not in DECISIONS` before checking that the value is a string. An unhashable YAML list/dict raises `TypeError`; independent output was `decision-list TypeError cannot use 'list' as a set element` and `decision-mapping TypeError cannot use 'dict' as a set element`. This violates P1's all wrong types => bounded `LicensePolicyError` and no-traceback fail-closed contract. Required change: type-check decision as a non-empty string before membership, and add regression cases for list and mapping decisions asserting bounded `LicensePolicyError` (and CLI exit 1, no workspace/invocation).

Other reviewed code is consistent with the stated flow; no probe-fixture special-casing or swallowed exceptions identified in sampled implementation. Because P1 is unmet, verdict is FAIL regardless of green suite.

## Criteria

- **P1 UNMET** — raw `TypeError` for unhashable `decision` values; evidence above.
- **P2 MET** — pre-run validation and split/unsplit sequencing in code; probe flow passes.
- **P3 MET** — exact tuple matching, one-action runner call, outcomes/rail; probe passes.
- **P4 MET** — final report verdict/reason verification; probe passes.
- **P5 MET** — receipt/frozen snapshot/lessons and block-before-record sequence; probe passes.
- **P6 MET** — explicit optional policy path and no-policy one-check behavior; probe passes.
- **P7 MET** — Harvester clean and reference-gated test actually passed.
- **P8 UNMET** — P1 validator defect; routine battery and mutants pass, but the full requested set of independent adversarial vectors was not separately executed.

## Return

=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY — license policy snapshot + pre-export --decide-license application
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: d7028e1 (handoff baseline ced76ba predates sign-off commit)
HEAD_AT_RETURN: d7028e1
TREE_AT_RETURN: coder's 7 modified tracked paths + 2 new source/test files; architect probe + this QA report under qa_qc/reports/; no QAQC source/test/config edits
REPORT_PATH: qa_qc/reports/DBF-G1-POLICY_iter1_qa.md
BATTERY:
  pytest:           PASS 369 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.8.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            expected source/test paths; no unexpected changes
  eol:              PASS CR=0; fenced bytes identical
PROBE: architect probe executed; 57 passed, 0 failed. Reference test 1 passed, 45 deselected. Independent malformed-decision probes found raw TypeError.
HAND_CHECKS:
  §3 item 1: P1 validation inspected; malformed list/dict decision independently crashes with TypeError (FAIL).
  §3 item 2: sequence/no-policy inspected and reproduced by probe.
  §3 item 3: exact matching/apply inspected and probe exercised.
  §3 item 4: final verification inspected and probe exercised.
  §3 item 5: receipt/lessons and block path inspected and probe exercised.
  §3 item 6: fail-closed/absence inspected and probe exercised.
  §3 item 7: Harvester clean; reference contract test ran and passed.
  §3 item 8: battery/fences/mutants pass; five listed adversarial vectors not independently run; P1 malformed-type defect established.
CRITERIA:
  P1 UNMET — unhashable decision values throw TypeError at license_policy.py:203.
  P2 MET — validation before run_attempt; probe confirms flow.
  P3 MET — exact tuple matching and action argv; probe confirms.
  P4 MET — final verdict/reason verification; probe confirms.
  P5 MET — receipt/lessons and block before record; probe confirms.
  P6 MET — no-policy single check; probe confirms.
  P7 MET — Harvester clean; real reference test passed.
  P8 UNMET — P1 defect; test battery/fences/mutants otherwise pass.
MUTANTS:
  (a) KILLED — exact-key fallback mutant fails validation/verification test.
  (b) KILLED — `test_conflicting_decision_blocks_finalization`.
  (c) KILLED — final verification assertion (`verify_failed=1`).
  (d) KILLED — `test_unlisted_contributor_is_never_auto_allowed`.
  (e) KILLED — `test_no_policy_path_is_unchanged_single_export_check`.
  (f) KILLED — wildcard revision validation test; no LicensePolicyError.
  control: PASS — six exit codes `[0, 0, 0, 0, 0, 0]`.
FINDINGS:
  FAILURE 1: `corpus_architect/license_policy.py:203` unhashable non-string decision triggers uncaught TypeError; required bounded LicensePolicyError plus list/mapping regression tests and no-invocation CLI proof.
  Observation: coder report absent; `qa_qc/reports/DBF-G1-POLICY_iter1_coder.md` was not found at dispatch.
VERDICT: FAIL
=== END HANDOFF RETURN ===
