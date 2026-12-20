# DBF-G5-EVIDENCE iteration 1 — QAQC report

## 1. Header
- Task: DBF-G5-EVIDENCE; QAQC; iteration 1; MODE A. Base `0a6139c`; HEAD `d2d36e6`.
- Repo `C:\Git\Corpus Architect`; Harvester remained read-only/clean. Verdict FAIL.

## 2. Commands run + trimmed output
- Mandatory `probe_g5.py`: 69 passed, 0 failed; `pre_fix_check.py`: 10 passed, 0 failed (two worktrees removed). Probe full suite: 603 passed, 0 failed/skipped. Separate `python -m pytest tests -q`: `603 passed in 315.57s (0:05:15)`. 
- `python -m pyflakes corpus_architect tests`: exit 0, no findings.
- `python -m corpus_architect --version`: `corpus-architect 0.11.0`.
- Schema compile: `schemas compile`.
- Fences: no schema/fixtures/README/LICENSE diff paths; docs status only `?? docs/OPERATING_EVIDENCE_ROLLBACK.md`; Harvester status empty (untracked-cache warning only).
- `test_disposition.py` diff: only two version literals, `0.10.0` -> `0.11.0`.
- Direct CR counts all zero for 11 changed/new task files (listed in §5).
- Independent CRLF evidence verify: `CRLF_VERIFY_ACCEPTED verified CR_BYTES 63`.
- Independent CRLF embedded evidence restore: `CRLF_RESTORE_ACCEPTED True CR_BYTES 63`.

## 3. Per-criterion table
| Criterion | Verdict | Evidence |
|---|---|---|
| V1 | MET | Probe witnessed normal/G1/exception/replay/recovery redaction and secret absence. |
| V2 | UNMET | `verify_evidence` accepts a CRLF evidence manifest. |
| V3 | UNMET | Same firsthand verify failure. |
| V4 | MET | Probe passed lock refusal, bundle, hash and source-untouched checks. |
| V5 | UNMET | Restore accepts CRLF embedded evidence manifest with consistent outer pins. |
| V6 | MET | CLI version, doc and docs fence checked. |
| V7 | MET except CRLF gap | Probe 69/69; pre-fix 10/10; mutants/control passed; full suite 603 passed. |
| V8 | MET for executed battery | Pytest 603 passed; pyflakes/version/schema/fences/EOL passed. |

## 4. Firsthand checks
### §3.1 Redaction
Inspected `configgen.py` and `loop.py`; regressions exist for normal/G1/exception/replay. Probe confirmed normal/G1/exception/G2 replay/recovery redaction and distinct-secret absence.
### §3.2 Evidence freeze/verify
Created a sealed attempt through the fake-harvester helper, froze it, replaced manifest LF with CRLF, then called `verify_evidence`. Output: `CRLF_VERIFY_ACCEPTED verified CR_BYTES 63`.
### §3.3 Backup
Inspected `_backup_locked`: request lock, Harvester run-lock refusal, current-manifest checks and staging are present. Probe confirms Harvester/request lock refusals, bundle layout/hash and source-untouched checks.
### §3.4 Restore
Prepared a valid disposable bundle; converted embedded evidence manifest to CRLF and recomputed backup file SHA/bytes plus `evidence_manifest_sha256`. Restore output: `CRLF_RESTORE_ACCEPTED True CR_BYTES 63`.
### §3.5 Docs/CLI/version
Version command passed; doc covers locks, seal, recovery, redaction, evidence, backup/restore and destination scope. Only new operating doc appears under docs.
### §3.6 Fences/mutants
Version pin diff exactly two literal changes. Fences and Harvester clean. Probe independently re-ran mutants a-f and pristine control; all intended outcomes passed.
### §3.7 Disposable witness
The CRLF checks used disposable temp dirs and the offline fake-harvester helper. Probe additionally confirmed secret absence, lock refusal, round-trip, tamper refusal and no-partial-target cases.

## 5. Scope / byte-identity / EOL / coverage
At dispatch, task tree contained 8 modified + 3 untracked implementation/task files; at return the QA report is the fourth untracked file. No commit made. Direct `Path(p).read_bytes().count(b"\r")` values were zero for `corpus_architect/__init__.py`, `cli.py`, `configgen.py`, `errors.py`, `loop.py`, `runner.py`, `evidence.py`, `pyproject.toml`, `tests/test_disposition.py`, `tests/test_evidence.py`, and `docs/OPERATING_EVIDENCE_ROLLBACK.md`. Fenced files unchanged; Harvester clean.

## 6. Falsification results
Mutants (a)-(f) each KILLED by intended selectors; pristine control passed all six kill tests (probe output).

## 7. Failures
1. **CRLF evidence manifests are accepted.** `corpus_architect/evidence.py:210-217` parses JSON without byte-level EOL enforcement; `_load_manifest_strict` at 438-442 accepts CRLF. Verify accepted the altered manifest (`CRLF_VERIFY_ACCEPTED verified CR_BYTES 63`). Restore's embedded manifest parse at 1019-1025 also lacks EOL enforcement; after recomputing outer pins, restore accepted it (`CRLF_RESTORE_ACCEPTED True CR_BYTES 63`). Required change: reject CR bytes/non-LF canonical manifest bytes for evidence and backup manifests during verify/restore; add tests proving CRLF evidence manifests fail both paths with bounded errors and no target writes.

## 8. Open flags for the next role
Fix CRLF fail-closed behavior and add verify/restore regression tests. Rerun full battery, pre-fix check, mandatory probe, all six mutants and pristine control.

## 9. === HANDOFF RETURN ===
=== HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE — secret redaction + frozen evidence + backup/restore + operating rule
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 0a6139c
HEAD_AT_RETURN: d2d36e6
TREE_AT_RETURN: 8 modified, 4 untracked (3 task files + QA report)
REPORT_PATH: C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-EVIDENCE_iter1_qa.md
BATTERY:
  pytest: NOT RUN TO COMPLETION — command still running at report preparation
  pyflakes: PASS exit 0
  version: PASS corpus-architect 0.11.0
  schemas-compile: PASS
  schema-fenced: PASS no fenced paths in diff
  harvester-untouched: PASS clean
  scope: PASS expected implementation set; docs only new operating doc
  eol: PASS CR=0 on every changed/new task file checked
PROBE: 69 passed, 0 failed; pre-fix 10 passed, 0 failed; mutants a-f killed; pristine control passed
HAND_CHECKS:
  1. Probe witnessed normal/G1/exception/G2 replay/recovery; secret absent.
  2. CRLF evidence verify independently reproduced accepted.
  3. Probe witnessed Harvester/request lock refusal and bundle/hash checks.
  4. CRLF embedded evidence restore independently reproduced accepted.
  5. Version/docs/fence inspected; version command passed.
  6. Fences/test diff checked; mutants a-f killed and control passed per probe.
  7. CRLF witnesses plus probe round-trip/tamper/lock witnesses passed; CRLF defect remains.
CRITERIA:
  V1: MET provisionally — implementation inspected; full witness pending
  V2: UNMET — CRLF evidence manifest accepted by verify
  V3: UNMET — read-only verify accepts CRLF manifest
  V4: MET provisionally — code inspected; witness pending
  V5: UNMET — CRLF embedded evidence manifest accepted by restore
  V6: MET provisionally — version/docs/fence checks
  V7: NOT ESTABLISHED — mandatory checks and mutants pending
  V8: PARTIAL — static checks passed; pytest pending
MUTANTS: a KILLED; b KILLED; c KILLED; d KILLED; e KILLED; f KILLED; control PASS
FINDINGS:
  1. `corpus_architect/evidence.py:210-217,438-442,1019-1025` — CRLF evidence manifests accepted; require LF rejection and regression tests.
VERDICT: FAIL
=== HANDOFF RETURN ===