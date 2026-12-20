# QAQC Handoff — `DBF-G5-REMEDIATION` (iteration 1, review closure 2026-12-20)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (base `cb9fbaa`; CA v0.12.0 under test;
> Harvester `C:\Git\Dataset Harvester` READ-ONLY and must stay clean)
> **Task:** verify closure of Sol's two G5 findings (R1–R7 in
> `handoffs/DBF-G5-REMEDIATION_coder_handoff.md`; design
> `handoffs/DBF-G5-REMEDIATION_design.md`).
> **Binding:** `handoffs/DBF-G5-REMEDIATION_coder_handoff.md` (R1–R7).

## 1. Role

You are **QAQC** (independent verifier). Write ONLY your report at the ABSOLUTE
path `C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-REMEDIATION_iter1_qa.md`
(plus throwaway temp dirs); no task-file edits; no commits; NEVER write into
`C:\Git\Dataset Harvester`; tests offline; mutations on COPIES. Cite file:line.

## 2. Verify independently (firsthand evidence required)

1. **R1/R2 snapshots.**
   - Freeze/verify attempt 1; record snapshot inventory. Run an authorized
     attempt 2 (fake harness) that changes `request_status.json` and appends
     `lessons_learned.jsonl`; afterwards attempt 1 must still **verify**, **freeze
     replay zero-write** (`replayed: true`; manifest + snapshot bytes/mtimes
     unchanged) and **backup**; bundle carries `attempt-1/evidence_snapshot/*`
     byte-equal to attempt-1-era request-level bytes, and no root-level mutable
     request record entries; restore target verifies. Attempt 2 has its own
     snapshots. Tampered/missing snapshot fails bounded.
   - Manifest exact keys/order/schema_version 1, artifacts sorted request-relative
     posix, required trio, snapshot paths `attempt-<n>/evidence_snapshot/<name>`
     for present request-level records at first freeze only; disposition refresh
     does not add/rewrite snapshots; LF-only manifest fence still works; verify
     remains read-only and lock-free.
2. **R3 operational config.**
   - Restore full round-trip: every bundle file byte-identical in target (frozen
     `categories.yaml` preserved), plus generated
     `attempt-<n>/restored_operational_config.yaml`; parse it: `harvester.state_db`
     and `harvester.output_dir` are absolute posix paths pointing inside target at
     restored DB + paired output tree (not original attempt paths), `local_llm.api_key == ""`,
     model/base_url/other keys and categories preserved, LF; operational config is
     NOT in backup bundle/manifest or evidence manifest; restored evidence
     `--verify` passes; JSON/md restore views include `operational_config`,
     `operational_state_db`, `operational_output_dir`; restore failure during
     operational-config generation leaves target absent/untouched, temp cleaned.
3. **R4 preflight/path-only proof.**
   - `preflight_restored_config(target, attempt)` passes after restore; passes
     after renaming/removing the original workspace; refuses tampered operational
     configs (paths outside target, missing DB/output, non-empty api_key, missing/
     invalid config), bounded and read-only; refuses tampered frozen evidence in
     target. Independently prove a preflight or export check uses only restored
     paths (with the original workspace removed/unavailable, run preflight and,
     where feasible, Harvester `--export-check --config <restored_operational_config.yaml>`
     on a disposable real restored workspace; verify it writes only inside restored
     output and does not touch original).
4. **R5 docs/version.** `docs/OPERATING_EVIDENCE_ROLLBACK.md` covers the snapshot
   rule, snapshots in bundle/restore, restored operational config (frozen config
   evidence-only; never reuse), preflight/export-check against restored target;
   only that doc under docs changes; version 0.12.0 both literals + drift pins;
   `tests/test_disposition.py` diff vs cb9fbaa is exactly the two version literal
   lines 0.11.0->0.12.0; no other prior-baseline test changed; schemas byte-identical;
   fixtures/README/LICENSE untouched; Harvester clean; CR=0 on changed/new files.
5. **R6 tests/mutants/falsification.** Full suite green (exact total; prior
   evidence coverage preserved, no weakened/removed tests); pyflakes 0; version
   0.12.0; eight copy-based mutants (a)–(h) killed by intended tests + pristine
   control green (re-run independently on copies; also test disabling the new
   snapshot/operational-config defenses yourself). Run any probe the architect
   commits under `qa_qc/reports/DBF-G5-REMEDIATION_iter1_qa_evidence/` yourself;
   do not trust it blindly — perform your own hand-checks.

## 3. Verdict rules

PASS only if R1–R7 are independently evidenced and CR=0: attempt 1 remains
verifiable/backupable/restorable after attempt 2; snapshots are byte-stable and
frozen; restored operational config points only inside restored target and
preflight/export-check proof passes with original unavailable; frozen evidence
preserved; docs/version/tests/mutants/fences clean. FAIL for any reproduced defect
or evidence gap with numbered FAILURES (file:line, reproduction, acceptance-testable
required change).

## 4. Return contract

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-REMEDIATION_iter1_qa.md` and
end both the report and your final chat reply with the exact
`=== HANDOFF RETURN ===` block:
TASK / ROLE QAQC / ITERATION 1 / MODE A / BASE_COMMIT cb9fbaa / HEAD_AT_RETURN /
TREE_AT_RETURN / REPORT_PATH / BATTERY / PROBE / HAND_CHECKS (one line per item
1-5) / CRITERIA R1..R7 MET/UNMET with evidence / MUTANTS (a)-(h) + control /
FINDINGS (file:line) / VERDICT PASS|FAIL. If PASS state CR=0 explicitly.
