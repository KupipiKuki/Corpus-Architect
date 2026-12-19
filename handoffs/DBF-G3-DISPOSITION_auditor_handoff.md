# Auditor Handoff — `DBF-G3-DISPOSITION` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** at dispatch, after QAQC PASS (architect, session model)
> **Repo:** `C:\Git\Corpus Architect` (base `e1897c5`; Harvester
> `C:\Git\Dataset Harvester` READ-ONLY)
> **Precondition:** QAQC verdict is **PASS**; owner approved the G3 design
> (`docs/DESIGN_G3_G5_FINALIZATION.md` §1).
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna).
Final architectural gate for G3. Do not repair; APPROVE or REJECT with numbered
findings. Read-only: no tracked file modified; the adapter proves tree unchanged.

---

## 2. Inputs

- Agreement G3 row: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`.
- Design: `docs/DESIGN_G3_G5_FINALIZATION.md` §1.
- Contract: `handoffs/DBF-G3-DISPOSITION_coder_handoff.md` (D1–D8).
- Decision semantics: `docs/HARVEST_HANDOFF.md` §4.1 rule (f), §6;
  `schemas/attempt_record.schema.json` `architect_decision`.
- Coder report + QAQC report: `qa_qc/reports/DBF-G3-DISPOSITION_iter1_{coder,qa}.md`.
- Implementation: `corpus_architect/disposition.py`, `cli.py`, `errors.py`,
  `lifecycle.py` (seal/lock), `docs/HARVEST_HANDOFF.md` diff, `tests/test_disposition.py`.

---

## 3. Review dimensions

1. **Caller/owner/transport fidelity.** Project Architect caller via CLI
   (`decide --actor`); CA owns persistence; immutable sidecar
   (`architect_decision.json`) + byte-identical outbox envelope + ack receipt;
   sealed `attempt_record.json`/`attempt_seal.json` never mutated; the
   composed record validates against the existing schema (no schema change);
   rule (f) enforced (pass-to-architect only; submit → non-empty approvals;
   return-for-archival allows empty).
2. **Correlation to the frozen package.** Disposition pins record/payload/seal
   sha256, package manifest/export report/protocol sha256, optional policy
   receipt/snapshot pins, contributors, approved_datasets, destination, actor,
   timestamps; missing required package artifact refuses.
3. **Idempotency/single delivery.** Identical replay returns the existing ack
   with zero writes/no duplicate envelope; crash self-heal writes only missing
   artifacts identically; conflicting decision/reason/actor refused with no
   mutation; existing disposition/envelope/ack corrupt → bounded integrity
   error never overwritten; lock serializes decisions.
4. **Fail-closed validation.** Unsealed attempt, corrupt/key-mismatched seal,
   tampered/invalid record, payload mismatch, non-pass-to-architect outcome,
   invalid decision/actor/reason → bounded single-line `DispositionError`/CLI
   error exit 1, no writes.
5. **Trace/completion evidence.** Both `submit` and `return-for-archival`
   acknowledged dispositions tied to the frozen package without duplicate
   delivery; CLI JSON/md output and exit codes; `decide` before `load_request`.
6. **Fences/version/tests.** `schemas/` byte-identical; only
   `docs/HARVEST_HANDOFF.md` changed; fixtures/README/LICENSE untouched;
   Harvester clean; version 0.10.0 both literals + drift pin; no test weakened;
   five copy-based mutants validly killed with pristine control; CR=0.
7. **Residual risks.** `decided_at`/`acknowledged_at` determinism on replay;
   outbox path changes on replay; JSON safety/bounded lengths; request/attempt
   correlation vs request_status; interaction with G1 blocked-policy attempts
   (no record/seal); replay after legacy adoption; concurrent decisions.

---

## 4. Verdict rules

**APPROVE** only if the caller/owner/transport matches the approved design, the
sealed attempt is immutable, the disposition is fully correlated to the frozen
package, replay is zero-write and conflict refused, both dispositions are
acknowledged without duplicate delivery, semantics/rule (f) are validated,
fences/version/tests are clean, and no material defect survives. **REJECT** for:
sealed record/seal mutation; submit with empty approvals; ruling a
non-pass-to-architect outcome; duplicate delivery/write on replay; conflicting
disposition accepted/overwritten; missing package/ack pin; schema/Harvester
change; weakened test; wrong version — with numbered acceptance-testable
REQUIRED-CHANGES and a reproduction/citation. Suggestions (taste/carries) list
the owner. Return the full report body in chat and end with the HANDOFF RETURN
block: TASK, ROLE AUDITOR, ITERATION 1, MODE A, BASE_COMMIT, HEAD_AT_RETURN,
TREE_AT_RETURN, BATTERY, CRITERIA D1..D8 MET/UNMET, INVARIANTS
[caller-pa-owner-ca, sealed-record-immutable, rule-f-enforced,
package-correlated, replay-zero-write, conflict-refused, no-duplicate-delivery],
MUTATIONS a–e, FINDINGS, REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED,
VERDICT APPROVE|REJECT. Cite file:line for findings; mark read-verified vs
UNVERIFIED honestly.
