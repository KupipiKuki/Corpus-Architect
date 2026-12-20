# Auditor Handoff — `DBF-G5-EVIDENCE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** at dispatch, after QAQC PASS (architect, session model)
> **Repo:** `C:\Git\Corpus Architect` (base: the G5 design+handoffs commit;
> Harvester `C:\Git\Dataset Harvester` READ-ONLY)
> **Precondition:** QAQC verdict is **PASS**; owner approved the G5 scope
> "Full: redact + evidence + backup/restore + doc"
> (`docs/DESIGN_G3_G5_FINALIZATION.md` §3).
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna).
Final architectural gate for G5. Do not repair; APPROVE or REJECT with numbered
findings. Read-only: no tracked file modified; the adapter proves tree unchanged.

---

## 2. Inputs

- Agreement G5 row: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`.
- Design: `docs/DESIGN_G3_G5_FINALIZATION.md` §3 (G5; in-place redaction
  mechanism).
- Contract: `handoffs/DBF-G5-EVIDENCE_coder_handoff.md` (V1–V8).
- Coder report + QAQC report:
  `qa_qc/reports/DBF-G5-EVIDENCE_iter1_{coder,qa}.md`.
- Implementation: `corpus_architect/evidence.py`, `configgen.py` (redaction
  helper), `loop.py` (finally redaction), `cli.py` (evidence/backup/restore),
  `errors.py`, `docs/OPERATING_EVIDENCE_ROLLBACK.md`, `tests/test_evidence.py`.

---

## 3. Review dimensions

1. **Redaction.** Live key present only during Harvester runs; durable
   `categories.yaml` redacted (`local_llm.api_key == ""`, model/base_url/
   state_db/output_dir preserved, LF) on every path (normal, G1 policy-block,
   exception, G2 replay/recovery); evidence freeze redacts crash-left secrets
   before hashing; no secret in attempt dir/manifest/bundle/restored target;
   rail/record/receipt config paths unchanged.
2. **Frozen evidence.** Manifest exact shape/artifacts (required record/seal/
   config + optional policy/decision/disposition/request-level files), sorted
   request-relative paths with sha256/bytes recomputed; freeze requires sealed
   attempt integrity; idempotent zero-write replay; tampered/corrupt never
   overwritten; `--verify` read-only fail-closed; multi-attempt/no-attempt
   behavior; JSON/md output; CLI before load_request and bounded errors.
3. **Backup.** Requires sealed attempt + current valid evidence manifest;
   request lock + Harvester `<state_db>.lock` quiescence check (lock present →
   refuse, nothing built); validates out absent/empty; temp staging rename;
   bundle layout includes `attempt-<n>/harvester_state.db`,
   `attempt-<n>/harvested_datasets/**`, `evidence_manifest.json` and every
   evidence artifact byte-exact; `backup_manifest.json` exact fields/files
   sorted with recomputed state_db/output_tree/evidence/record/seal/payload
   pins; source untouched; no sqlite3 access in evidence.py.
4. **Restore.** Verify-before-write: manifest shape/kind, exact file set,
   every hash/bytes, state_db/output_tree/evidence/record/seal pins, embedded
   evidence manifest; refusals leave target untouched/absent (atomic staging,
   temp cleanup); restores DB + output generation together byte-identical;
   non-empty/file target refused; JSON/md; bounded errors.
5. **Operating rule doc.** `docs/OPERATING_EVIDENCE_ROLLBACK.md` covers
   serialization (G2 `.request.lock`, Harvester `<state_db>.lock`, never
   snapshot mid-run), durable completion point (seal), recovery checkpoints
   (record → lessons → rail/clear → seal → status), redaction, frozen evidence,
   backup/restore, rollback reference, destination scope; only that new doc
   changed under docs.
6. **Fences/version/tests.** schemas byte-identical; fixtures/README/LICENSE
   untouched; Harvester clean; version 0.11.0 both literals + drift pin; no
   existing test modified/weakened; six copy-based mutants validly killed +
   pristine control; CR=0; CA tests 532 baseline + new.
7. **Residual risks.** Config redaction exceptions never mask original error;
   crash between config write and finally leaves secret only until evidence
   freeze redacts; backup quiescence is lock-file based (documented operator
   rule); restore of byte-copied SQLite DB unchanged; symlink/path traversal in
   bundle paths (manifest paths must be relative/safe — restore must refuse
   absolute/`..` paths); large output tree hashing memory/time; disposition
   outbox path when custom outbox used; evidence manifest after G1/G2 extras.

---

## 4. Verdict rules

**APPROVE** only if the secret is redacted on every run path and never appears
in frozen evidence/bundle/restored target; evidence freeze/verify is
deterministic, fail-closed and idempotent; backup is quiescent and complete
(DB+output+evidence); restore verifies everything before writing and restores
DB+output generation together (no partial target on failure); docs/version/
tests/mutants/fences are clean; and no material defect survives. **REJECT**
for: secret persisting; unfrozen/unverified backup; restore writing before
verifying, omitting output tree/DB, or leaving a partial target; verify
trusting tampered files; backup ignoring Harvester lock; path traversal in
restore; wrong version; weakened test; fence drift — with numbered
acceptance-testable REQUIRED-CHANGES and reproduction/citation. Suggestions
(taste/carries) list the owner. Return the full report body in chat and end
with the HANDOFF RETURN block: TASK, ROLE AUDITOR, ITERATION 1, MODE A,
BASE_COMMIT, HEAD_AT_RETURN, TREE_AT_RETURN, BATTERY, CRITERIA V1..V8
MET/UNMET, INVARIANTS [secret-redacted-durable, evidence-frozen-verified,
backup-quiescent-complete, restore-verify-before-write,
restore-db-output-together, no-sqlite-access], MUTATIONS a–f, FINDINGS,
REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED, VERDICT APPROVE|REJECT. Cite
file:line for findings; mark read-verified vs UNVERIFIED honestly.
