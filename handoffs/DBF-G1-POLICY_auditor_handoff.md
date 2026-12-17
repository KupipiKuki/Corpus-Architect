# Auditor Handoff — `DBF-G1-POLICY` (iteration 1, SIGNED OFF — owner 2026-12-17; issued at dispatch)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** at dispatch, after QAQC PASS (architect, session model)
> **Repo:** `C:\Git\Corpus Architect` (base `ced76ba`; Harvester `e6daa72`
> READ-ONLY)
> **Precondition:** QAQC verdict is **PASS**; owner signed the agreement and the
> G1 design choices (`docs/DESIGN_DATABASE_FINALIZATION.md` §2).
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, targeted short commands only).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna).
Final architectural gate for G1. Do not repair; APPROVE or REJECT with numbered
findings. Read-only: no tracked file modified; the adapter proves tree unchanged.

---

## 2. Inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G1).
- Design: `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §3.
- Contract: `handoffs/DBF-G1-POLICY_coder_handoff.md` (P1–P8).
- Coder report + QAQC report: `qa_qc/reports/DBF-G1-POLICY_iter1_{coder,qa}.md`.

---

## 3. Review dimensions

1. **Boundary fidelity to the agreement.** Does CA apply only owner-authorized,
   exact-revision decisions, only to the attempt's own generated state DB (the
   `state_db` in the generated config), only via the supported Harvester
   `--decide-license` CLI (no SQLite writes/reads, no Harvester import)? Is the
   snapshot explicit-only (no default/env), frozen and hashed in the attempt dir?
   Is `scope` restricted to `private-internal` with the scope carried in the
   decision note/receipt? Is the F6 policy treated as private/internal only (no
   public promotion implied)?
2. **Exact matching / no over-apply.** Unmatched snapshot entries never invoke
   the CLI; unlisted or unknown-revision contributors are never auto-allowed;
   `block` decisions win (`BLOCKED/DECISION_BLOCK`); decision-derived conflicts
   are detected rather than overwritten.
3. **Sequence.** Discovery `export-check` → apply → final `export-check` →
   evaluation on the final report; the discovery report is preserved; absent
   snapshot is byte-identical behavior (single export-check, no receipt/lessons
   block); pre-export order means the report CA evaluates reflects the applied
   decisions.
4. **Evidence.** Receipt pins snapshot id/path/sha256, frozen snapshot, generated
   config path, exact `state_db`, discovery/final report hashes, per-entry
   outcomes, contributor inventory, counts, timestamps, version; lessons block is
   accurate and additive; rail has one `decide-license` entry per applied call
   with the exact argv.
5. **Block-finalization.** On conflict / apply failure / verification failure:
   receipt + frozen snapshot + rail written; bounded `LicensePolicyError`; **no
   attempt record built, validated, persisted, routed, or sealed**; exit 1 with
   one bounded error line; recovery by retry after reconciliation works
   (idempotent already_applied).
6. **Fences / version / tests.** `schemas/` byte-identical; docs/fixtures/README
   untouched; Harvester repo clean; version 0.8.0 both literals + drift pin;
   no test weakened; byte-identity/EOL clean; the six mutants validly killed;
   the reference-gated contract test honest (skips when reference absent).
7. **Residual risk / edge cases.** Snapshot note length/escaping; multiple
   entries ordering; a snapshot entry for a category not in the request; partial
   decision notes; what happens if the Harvester CLI is locked (exit 2) or
   re-apply of a corrected decision is needed; the fact that the decision table
   stores the latest decision per key (conflict path relies on the discovery
   verdict).

---

## 4. Verdict rules

**APPROVE** only if the boundary matches the agreement, exact-revision transfer
uses the supported path only, the pre-export sequence and verification hold, the
receipt/frozen snapshot are complete and accurate, conflicts/partials block
finalization without a record, absence is unchanged, fences/version/tests are
clean, and no material defect survives. **REJECT** for: an over-apply/auto-allow,
a direct DB access, a policy applied after evaluation, a missing receipt pin, a
record persisted on the block path, a schema/Harvester change, a weakened test,
or a wrong version. Numbered REQUIRED-CHANGES for a REJECT; SUGGESTIONS with
owner for taste/carries. Return the full report body in chat; end with the
HANDOFF RETURN block (TASK, ROLE AUDITOR, ITERATION 1, MODE A, BASE_COMMIT,
HEAD_AT_RETURN, TREE_AT_RETURN, BATTERY, CRITERIA P1..P8 MET/UNMET, INVARIANTS
[exact-revision-only, supported-cli-only, pre-export-order, block-no-record,
absence-unchanged], MUTATIONS a–f, FINDINGS, REQUIRED-CHANGES, SUGGESTIONS,
UNVERIFIED, VERDICT APPROVE|REJECT).
