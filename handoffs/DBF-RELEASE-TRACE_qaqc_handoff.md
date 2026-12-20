# QAQC Handoff — `DBF-RELEASE-TRACE` (iteration 1, Sol G3/G4 closure 2026-12-20)

> **Repo:** `C:\Git\Corpus Architect` (trace commit `f94b066`; Harvester docs
> commit `813674a`), plus Harvester `C:\Git\Dataset Harvester` READ-ONLY.
> **Task:** independently verify the correlated live release-delivery trace
> closing Sol's G3/G4 finding: one private/internal Python candidate from a
> Project Architect request through F6 policy application, G3 submit
> disposition, G4 frozen release gate exit 0, and downstream consumer
> acceptance, with disposition ID + frozen package manifest hash + consumer
> receipt retained together; plus the restored operational-config export-check
> proof for G5 finding 2.

## What to verify (firsthand)

1. **Trace artifacts** in `C:\Git\Corpus Architect\release_trace\REQ-2026-12-20-002/`
   (and `release_trace/README.md`): run
   `python release_trace\verify_release_trace.py --trace-dir release_trace\REQ-2026-12-20-002 --package-dir release_trace\REQ-2026-12-20-002\package`
   → all checks PASS. Inspect `release_delivery_trace.json`,
   `consumer_receipt.json`, `architect_decision.json`,
   `architect_decision.ack.json`, `disposition_envelope.json`,
   `evidence_manifest.json`, `release_spec.json`, `release_gate_report.json`,
   `release_gate_recheck_report.json`, `release_package_manifest.json`,
   `package/` and `restored_export_check_proof.json`.
2. **Correlation honesty:** independently recompute (not only via the verifier):
   - disposition_id `DISP-REQ-2026-12-20-002-attempt-1`, decision submit,
     destination `corpus/approved`, actor/decision contents;
   - envelope bytes == decision bytes; ack envelope_sha256/disposition_sha256
     match; ack status acknowledged;
   - evidence manifest pins match copied decision/ack/evidence artifacts;
   - G4 package gate reports (`release_gate_report.json`, and read-only recheck
     `release_gate_recheck_report.json`) both `status: passed`, `exit_code: 0`,
     `issues: []`, `destination_scope: private-internal`, `manifest.sha256`
     == sha256 of `release_package_manifest.json`, split integrity ok, views
     train 14 / eval 2, one ALLOWED contributor
     `MatrixStudio/Codeforces-Python-Submissions@5e8f3f770e93aecd82fd7149dfe98fbb64e5395f`
     rows 16;
   - every package file hash/bytes matches the manifest and no extra/missing
     files; consumer receipt accepted true with fields/pins and checks.
3. **F6 policy + CA run honesty:** inspect `live/release_trace_request.json`,
   `live/f6_private_policy.yaml`, `live/release_trace_llm_config.yaml`, and the
   live attempt under `attempts/REQ-2026-12-20-002/attempt-1/` (gitignored
   scratch, present on disk): sealed record pass-to-architect accepted true
   confidence 1.0; policy receipt status applied with MatrixStudio
   `ALLOWED/DECISION_ALLOW`; final export report; evidence manifest verifies
   (`python -m corpus_architect evidence --request-dir attempts/REQ-2026-12-20-002 --attempt 1 --verify`);
   frozen worktree commit `f94b066` contains trace/live files only (not
   unrelated owner edits `corpus_architect/skill_packet.py` /
   `docs/HARVEST_HANDOFF.md`, which must stay uncommitted/untouched).
4. **Restored proof:** inspect `restored_export_check_proof.json`; confirm the
   restored operational config points only inside the restored target, frozen
   categories evidence preserves original paths, preflight passed with original
   removed, Harvester export-check exit 0 wrote only inside restored output;
   optionally re-run a fresh backup→restore→preflight→export-check proof in a
   disposable temp dir (do not modify repo).
5. **Docs/no-secret/scope:** Harvester commit `813674a` updates only
   `handoffs/DBF-G4-RELEASE-GATE_operator_handoff.md` §8 (leave unrelated
   uncommitted `README.md` untouched); CA trace files/README contain no real
   secrets (only local-no-key placeholder/redacted configs); `verify_release_trace.py`
   and `write_release_trace.py` are offline; no schema/code changes in trace
   commit; no unrelated files in `f94b066`.

Write ONLY `C:\Git\Corpus Architect\qa_qc\reports\DBF-RELEASE-TRACE_iter1_qa.md`
(absolute path; UTF-8/LF; never write into Harvester; no commits; no edits).
End with a `=== HANDOFF RETURN ===` block: TASK `DBF-RELEASE-TRACE`, ROLE QAQC,
ITERATION 1, MODE A, BASE_COMMIT `813674a` / CA `f94b066` (trace), HEAD_AT_RETURN,
REPORT_PATH, VERIFIER (command + result), HAND_CHECKS 1–5 PASS/FAIL, CRITERIA
MET/UNMET, FINDINGS (file:line), VERDICT PASS|FAIL.
