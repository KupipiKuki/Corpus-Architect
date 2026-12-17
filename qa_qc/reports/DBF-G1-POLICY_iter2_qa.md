# DBF-G1-POLICY iteration 2 QAQC

## Inputs and state

Read the iteration-2 QAQC handoff, iteration-1 QA report, iteration-2 coder handoff/report, and P1–P8 handoff. Repository is `C:\Git\Corpus Architect`; base `7ac8d6f`; HEAD `b605936`. No QAQC source/test/config edits were made. Current pre-report status: modified `corpus_architect/license_policy.py`, `tests/test_license_policy.py`; untracked coder report. The handoff/probe update commit also appears in `git diff --stat 7ac8d6f` and is architect-provided, outside the coder's expected changed-file set.

## Battery

- `python -m pytest tests -q`: **378 passed in 28.55s**.
- `python -m pyflakes corpus_architect tests`: exit 0, no output/findings.
- `python -m corpus_architect --version`: `corpus-architect 0.8.0`.
- Schemas: architect probe reported both schemas compile. (Probe is not independently authored.)
- `git diff 7ac8d6f -- schemas docs tests/fixtures README.md LICENSE`: empty (fenced byte identity).
- `git diff 7ac8d6f -- tests/test_license_policy.py tests/test_cli_wrapper.py`: additive test additions only in `test_license_policy.py`; no diff in `test_cli_wrapper.py`. The displayed additions comprise 9 parameterized/case test instances; no existing test removal/change/skip.
- CR audit: probe reported `CR=0 -- {}`.
- Scope: `git status --porcelain -uall` at check: `M corpus_architect/license_policy.py`, `M tests/test_license_policy.py`, `?? qa_qc/reports/DBF-G1-POLICY_iter2_coder.md`. `git diff --stat 7ac8d6f` additionally includes the architect handoff and probe update committed since base; these are not coder iteration-2 changes.
- Harvester: `git -C C:\Git\Dataset Harvester status --porcelain` returned empty (PowerShell emitted only `warning: untracked cache is disabled on this system or location`).

## Probe

Executed `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py`: **SUMMARY: 66 passed, 0 failed**. Output explicitly reported reference-gated real-Harvester test `1 passed, 54 deselected in 4.55s` (it ran, not skipped). Six mutants a–f were reported killed by intended assertions/tests; pristine control passed with exit codes `[0, 0, 0, 0, 0, 0]`. Probe-authored checks are corroborating, not a substitute for the uncompleted independent vectors below.

## Independent hand checks

1. F1/F2: The checked-in regression additions and probe output demonstrate list/mapping/int/bool/null decision validation and mixed-type key cases. Probe CLI output for list and mapping showed `rc=1`, single bounded `error:` line and no workspace. I did not independently author/run the required CLI harness or an independent malformed-input matrix; evidence is coder tests plus architect probe. Code diff at `corpus_architect/license_policy.py` type-checks decision before set membership and sorts unknown keys with `key=str`.
2. No weakening: examined `git diff 7ac8d6f -- tests/test_license_policy.py tests/test_cli_wrapper.py`; the test file change is additive and CLI-wrapper file unchanged. Focused tests: `python -m pytest tests/test_license_policy.py -q` -> `55 passed`; full suite exact total 378 passed.
3. Battery/fences: full suite, pyflakes, version, schema/fence/EOL and clean Harvester results are recorded above. The probe confirms schema compilation, fence bytes, EOL, version drift check. No dependency/schema changes observed.
4. Probe/mutants: 66/0; reference real-Harvester test ran; mutants/control evidence above.
5. Adversarial vectors: I ran `python -m pytest tests/test_license_policy.py -q -k 'decide_license_failure or final_verification_mismatch or unknown_revision_entry or unmatched_entry or no_policy_path'` -> `5 passed, 50 deselected in 2.39s`. These existing tests cover single-entry apply failure, verification mismatch, unmatched revision, unmatched entry, and no-policy flow. They do **not** establish the specifically required two-entry partial apply with first success/second rc=1 and receipt/frozen snapshot/rail/no record/no clear/no lessons as one reproduced vector; nor independently establish a final report with an applied key's verdict overwritten/missing (the existing mismatch test sabotages decision overlay, yielding REVIEW); nor duplicate YAML keys; case-only dataset ID mismatch; or a valid absent 40-hex revision end-to-end. The probe and existing unknown-revision test are not direct evidence for the case-differing ID requirement. These checks remain unverified.
6. P1–P8 source sampling: `license_policy.py` now has the type guard and type-safe unknown-key sorting; tests substantiate the iteration-1 failure's correction. `test_no_policy_path_is_unchanged_single_export_check` passed in the focused run. Probe demonstrates success/conflict/unmatched/block/no-policy and receipt behaviors. No probe-specific production special-casing, swallowed exception, or unrelated behavioral change was apparent in the small source diff. P1–P7 criteria are supported; P8 is unmet for this QA return because its independently specified adversarial evidence is incomplete.

## Findings

1. **FAILURE 1 — required adversarial evidence incomplete (acceptance-testable).** The required §4 item 6 vectors were not all reproduced independently. In particular no run proves a two-entry partial apply blocks finalization with the complete specified artifact/absence assertions; no duplicate-key snapshot, case-only dataset ID, or valid absent-revision end-to-end run was executed. Existing tests/probe evidence does not satisfy these exact vectors. Required change: run independent executable checks for each missing vector from the handoff, capturing outcomes and artifact/rail assertions; adjust implementation/tests if any vector fails. No source defect is established by this evidence gap, but PASS is prohibited by the handoff.

## Criteria

- **P1 MET (corroborated)** — type guard and bounded error tested in the added tests/probe; independent hand-authored run not completed.
- **P2 MET (corroborated)** — no-policy focused test and probe flow pass; malformed CLI proof from probe.
- **P3 MET (corroborated)** — exact-match/no-call unmatched tests and probe flow pass; case-only ID vector not run.
- **P4 MET (corroborated)** — existing verification-mismatch focused test passes; overwrite/missing-key exact adversarial variant not run.
- **P5 MET (partial evidence)** — existing single apply-failure and verification-failure tests pass; probe conflict verifies blocking. Required multi-entry partial-apply artifact assertions not run.
- **P6 MET (corroborated)** — no-policy path and unknown revision test pass; valid 40-hex absent revision not run independently.
- **P7 MET** — Harvester status empty; real-Harvester contract test ran, 1 passed/54 deselected.
- **P8 UNMET** — routine battery/fences/probe/mutants pass, but required independently reproduced adversarial vector set is incomplete.

## Return

=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY — license policy snapshot + pre-export --decide-license application
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 7ac8d6f
HEAD_AT_RETURN: b605936
TREE_AT_RETURN: coder changes `corpus_architect/license_policy.py`, `tests/test_license_policy.py`; coder report under qa_qc/reports; architect handoff/probe update also present vs base; QAQC report only under qa_qc/reports
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter2_qa.md
BATTERY:
  pytest: PASS 378 passed in 28.55s
  pyflakes: PASS exit 0, no findings
  version: PASS corpus-architect 0.8.0
  schemas-compile: PASS per probe (both)
  schema-fenced: PASS byte-identical vs 7ac8d6f
  harvester-untouched: PASS status porcelain empty; contract 1 passed, 54 deselected
  scope: coder source/test paths expected; architect handoff/probe update also in diff
  eol: PASS CR=0 per probe
PROBE: PASS 66 checks, 0 failed; six mutants killed by intended tests; pristine control passes; real-Harvester test 1 passed, 54 deselected.
HAND_CHECKS:
  §4 item 1: F1/F2 evidence in regression tests/probe; probe CLI list/dict rc=1 bounded/no workspace; independently authored reproduction not performed.
  §4 item 2: additive test diff, CLI-wrapper unchanged; 55 focused and 378 full tests pass.
  §4 item 3: battery/fences/schema/version/EOL/Harvester checks pass as above.
  §4 item 4: architect probe 66/0; mutants a-f killed as intended; control passes; reference test ran.
  §4 item 5: focused existing subset 5 passed; multi-entry partial apply, exact overwritten/missing verdict, duplicate keys, case-only IDs, and valid absent 40-hex vectors not independently run.
  §4 item 6: P1-P7 corroborated by code/tests/probe; P8 unmet due required adversarial evidence gap.
CRITERIA:
  P1 MET — guard and regression tests/probe cover malformed decision and mixed keys.
  P2 MET — no-policy focused test and probe flow; malformed CLI probe output.
  P3 MET — exact unmatched flow covered; case-only variant unverified.
  P4 MET — verification mismatch test passes; specifically overwritten/missing variant unverified.
  P5 MET — blocking tests pass; specified two-entry partial apply artifact set unverified.
  P6 MET — no-policy/unknown revision covered; valid absent 40-hex variant unverified.
  P7 MET — Harvester clean; real contract test passed.
  P8 UNMET — independent evidence missing for required adversarial cases.
MUTANTS:
  (a) KILLED — exact-key fallback mutant, intended validation/verification assertion.
  (b) KILLED — block outcomes disabled, conflicting-decision test.
  (c) KILLED — final verification disabled, verify assertion.
  (d) KILLED — unlisted auto-allow, intended test.
  (e) KILLED — no-policy double check, intended test.
  (f) KILLED — revision validation disabled, LicensePolicyError assertion.
  control: PASS — six exit codes [0, 0, 0, 0, 0, 0].
FINDINGS:
  FAILURE 1: mandated adversarial checks incomplete; see numbered finding above; execute each omitted case and capture artifact/call assertions before acceptance.
VERDICT: FAIL
=== END HANDOFF RETURN ===