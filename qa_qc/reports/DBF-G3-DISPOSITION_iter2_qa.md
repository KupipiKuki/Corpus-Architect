# DBF-G3-DISPOSITION — QAQC iteration 2

## Header
- Task: DBF-G3-DISPOSITION; QAQC iteration 2; MODE A.
- Base: `2b7243e` plus the reviewed working tree; HEAD: `2a661a9`.
- Report: `C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter2_qa.md`.
- No implementation/test/config edits made. The one-off adversarial evidence script is under `qa_qc/reports/`.

## Iteration-1 findings rechecked
Both prior evidence-only failures are resolved. The corrected probe now scopes against working-tree status, not all changes since base; the pre-fix falsification script creates/removes a disposable worktree and proves expected bug assertions. Detailed real outputs follow.

## Probe and pre-fix falsification
Executed from CA repository root:

````text
python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py
PASS  scope: working-tree modified set == expected; only task files + G3 evidence untracked  -- modified=['corpus_architect/__init__.py', 'corpus_architect/cli.py', 'corpus_architect/errors.py', 'docs/HARVEST_HANDOFF.md', 'pyproject.toml'] untracked=['corpus_architect/disposition.py', 'qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md', 'qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa.md', 'qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md', 'tests/test_disposition.py']
PASS  test integrity: no existing test file modified (test_disposition.py is new)  -- []
PASS  mutants: pristine control passes all five kill tests  -- exit codes=[0, 0, 0, 0, 0]
PASS  mutant (a) mutate sealed record on decide killed  -- rc=1 selector=test_decide_never_touches_sealed_record_bytes
PASS  mutant (b) submit with empty approvals accepted killed  -- rc=1 selector=test_submit_with_empty_approvals_refused_rule_f
PASS  mutant (c) rewrite envelope on identical replay killed  -- rc=1 selector=test_replay_is_zero_write
PASS  mutant (d) accept conflicting disposition killed  -- rc=1 selector=test_conflicting_disposition_decision_refused
PASS  mutant (e) skip seal record_sha256 check killed  -- rc=1 selector=test_decide_refuses_tampered_record_sha
SUMMARY: 99 passed, 0 failed
```

Also independently re-executed the probe's specific trace checks. The probe's submit predicate requires CLI return code 0, JSON shape `{replayed,disposition,ack}`, `replayed == false`, ack disposition/envelope SHA equal recomputed file hashes, and manifest pin SHA equal the manifest file hash. Output:

````text
PASS  trace: CLI submit returns deterministic JSON {replayed,disposition,ack} tied to package hashes
PASS  trace: real live REQ-2026-12-15-001 record copy ruled return-for-archival, ack tied to real package
PASS  D5: identical replay via CLI exits 0, replayed=true, replay JSON identical content
PASS  D5: replay is zero-write (bytes and mtimes unchanged; no duplicate envelope)
```

For archival, probe assertions additionally require `ack.decision == return-for-archival`, destination `archive`, approvals match the live attempt, record hash matches original bytes, contributors have the exact projection, and ack disposition hash matches the sidecar. This is the real live-record copy trace; no live source files were changed.

````text
python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/pre_fix_check.py
PASS  disposable git worktree created at base commit  -- Preparing worktree (detached HEAD 2b7243e)
PASS  worktree base is 2b7243e + final working-tree overlay
PASS  CONTROL: final implementation passes all six iter2 regression selectors  -- exit codes=[0, 0, 0, 0, 0, 0]
PASS  pre-fix copy compiles (reconstructed iter-1 replay)
PASS  PRE-FIX red by expected assertion: test_replay_with_different_outbox_refused_no_write  -- rc=1 :: E       AssertionError: Regex pattern did not match.
PASS  PRE-FIX red by expected assertion: test_replay_custom_delivery_with_default_outbox_refused  -- rc=1 :: E       AssertionError: Regex pattern did not match.
PASS  PRE-FIX red by expected assertion: test_divergent_ack_missing_envelope_refused_no_write  -- rc=1 :: E       AssertionError: assert not True
PASS  PRE-FIX red by expected assertion: test_corrupt_ack_missing_envelope_refused_no_write  -- rc=1 :: E       AssertionError: Regex pattern did not match.
PASS  PRE-FIX red by expected assertion: test_missing_ack_other_outbox_delivery_refused  -- rc=1 :: E       Failed: DID NOT RAISE DispositionError
PASS  PRE-FIX green (not a bug selector): test_same_custom_outbox_replay_zero_write_and_self_heal  -- rc=0
SUMMARY: 10 passed, 0 failed
```

Post-script `git worktree list --porcelain` output contained only `worktree C:/Git/Corpus Architect` with HEAD `2a661a9e88872cf7e1332e4867cac285464155b1`, branch `refs/heads/main`; no disposable worktree remains. The script's `finally` removes the temporary tree. Repository working-tree status after the script is unchanged from the expected task/evidence files (listed below).

## Battery, fences, and state

````text
python -m pytest tests -q
532 passed in 142.25s (0:02:22)

python -m pyflakes corpus_architect tests
[no output; exit 0]

python -m corpus_architect --version
corpus-architect 0.10.0

python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile

git diff 2b7243e -- schemas tests/fixtures README.md LICENSE
[empty]
git diff 2b7243e --name-only -- docs
docs/HARVEST_HANDOFF.md
```

Final status before this report was written:

````text
git status --porcelain -uall
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/errors.py
 M docs/HARVEST_HANDOFF.md
 M pyproject.toml
?? corpus_architect/disposition.py
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa.md
?? qa_qc/reports/DBF-G3-DISPOSITION_iter2_adversarial.py
?? qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md
?? tests/test_disposition.py

git -C "C:\Git\Dataset Harvester" status --porcelain
[empty; informational untracked-cache warning only]
```

The final tree adds this QA report as another untracked report artifact. Five modified task files and the expected new implementation/test are unchanged from iter1; the additional untracked items are coder/QA evidence. No existing tests changed; the probe's test-integrity check output is `[]`. Schema/fenced files are byte-identical; only the allowed harvest handoff doc changed. Probe EOL audit reported `CR=0` for changed/new files. Harvester remains clean.

## Independent adversarial checks and completion evidence
Created and executed `qa_qc/reports/DBF-G3-DISPOSITION_iter2_adversarial.py` (pytest-on-copies harness, no repository fixture mutation):

````text
TAMPERED CORRELATION: bounded_refusal="conflicting disposition for (REQ-2026-12-11-001, 1): the sealed attempt already carries an immutable disposition (decision='submit', actor='architect-agent'); the existing artifact"; unchanged=True
.MISSING REQUIRED MANIFEST: bounded_refusal="package correlation fault: required package artifact manifest ('attempts/REQ-2026-12-11-001/attempt-1/harvested_datasets/harvest_manifest.json') is missing or unreadable under atte"; sidecar_absent=True
.
2 passed in 1.31s
```

The correlation mutation was valid JSON with a changed record hash; replay refused it as conflicting and preserved the mutated bytes (never overwrote). Deleting the required manifest before a fresh decide yielded a bounded refusal and no sidecar; the script restored the artifact in `finally`. For both disposition types and replay/hash correlation, the independently rerun probe assertions above confirm CLI submit package pins and ack hashes are recomputed; the live archival trace ties to its record/package. D5 replay PASS output confirms identical CLI replay and zero-write bytes/mtimes. The probe's end-to-end checks are supplemented by qa_qc/reports/DBF-G3-DISPOSITION_iter2_archival_trace.py, which independently repeated the copied live archival CLI call and verified replay bytes:


```text
ARCHIVAL CLI TRACE: rc1=0 rc2=0 decision=return-for-archival destination=archive approved=[] package_hashes_recomputed=True ack_hashes_match=True
ARCHIVAL REPLAY: replayed=True ack_identical=True all_artifact_bytes_unchanged=True
`` 
## Criteria and verdict
- D1 MET — integrity matrix, lock and sealed byte immutability; probe PASS.
- D2 MET — outcome and rule (f), composed-schema validation and decision/input checks; probe PASS.
- D3 MET — exact sidecar fields and correlated package pins; probe PASS plus required-manifest adversarial refusal.
- D4 MET — byte-identical envelope and exact ack/hash checks; probe PASS.
- D5 MET — zero-write replay, self-heal, conflict refusal and iter2 outbox regressions; probe + pre-fix falsification PASS.
- D6 MET — CLI bounded errors/JSON/MD, lock/concurrency; probe PASS.
- D7 MET — docs/version; schemas unchanged.
- D8 MET — suite 532 pass, fences clean, mutants a-e killed, pristine control green, and pre-fix defect selectors fail by expected behavior.

Prior finding 1 (probe scope false positive) resolved: scope check now PASS. Prior finding 2 (pre-fix falsification missing) resolved: six-selector control green, five targeted pre-fix regressions red by expected assertions, one unrelated replay selector green; disposable worktree removed. No remaining findings. CR=0.

## HANDOFF RETURN
=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION — Project Architect disposition persistence + acknowledged transport
ROLE: QAQC
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 2b7243e + working tree
HEAD_AT_RETURN: 2a661a9
TREE_AT_RETURN: 5 modified, 8 untracked
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter2_qa.md
BATTERY:
  pytest:             PASS 532 passed
  pyflakes:           PASS exit 0
  version:            PASS corpus-architect 0.10.0
  schemas compile:    PASS
  schema-fenced:      PASS byte-identical
  harvester-untouched: PASS clean
  scope:              PASS expected working-tree files; dispatch commit files excluded
  eol:                PASS CR=0
PROBE: probe_g3.py PASS 99/0; pre_fix_check.py PASS 10/0; mutants a-e killed; pristine control green
HAND_CHECKS:
  1. Iter1 finding 1 resolved: fixed scope check PASS; probe summary 99/0.
  2. Iter1 finding 2 resolved: pre-fix worktree proof, 5 expected red, control 6/6, one green, summary 10/0; tree removed.
  3. Battery/fences/status/Harvester/worktree list re-confirmed; 532 passed.
  4. Own adversarial checks: tampered correlation refused unchanged; missing manifest refused/no sidecar; probe verifies CLI package/hash and replay traces.
  5. Probe submit trace/hash predicates PASS; own live archival CLI trace + replay verified package pins and unchanged bytes.
CRITERIA:
  D1: MET — integrity and immutable record/seal checks.
  D2: MET — rule (f) and composed schema checks.
  D3: MET — exact sidecar, contributors, package hashes and missing-artifact refusal.
  D4: MET — envelope identity and ack checks.
  D5: MET — replay/self-heal/conflict/outbox behavior; pre-fix falsification.
  D6: MET — CLI, locking and concurrency checks.
  D7: MET — docs/version/schema fences.
  D8: MET — battery, scope, EOL, mutants and control all clean.
MUTANTS:
  a: KILLED; pristine control PASS.
  b: KILLED; pristine control PASS.
  c: KILLED; pristine control PASS.
  d: KILLED; pristine control PASS.
  e: KILLED; pristine control PASS.
FINDINGS: NONE; prior iter1 evidence findings resolved. CR=0.
VERDICT: PASS
=== HANDOFF RETURN ===



