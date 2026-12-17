# Auditor Handoff — `DBF-G2-LIFECYCLE` (iteration 1, SIGNED OFF — owner 2026-12-17; issued at dispatch)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** at dispatch, after QAQC PASS (architect, session model)
> **Repo:** `C:\Git\Corpus Architect` (Harvester `e6daa72` / handoff `0294cff`,
> READ-ONLY)
> **Precondition:** QAQC verdict is **PASS**; owner signed the agreement and the
> G2 design choices (`docs/DESIGN_DATABASE_FINALIZATION.md` §2).
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, targeted short commands only).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna).
Final architectural gate for G2. Do not repair; APPROVE or REJECT with numbered
findings. Read-only: no tracked file modified; the adapter proves tree unchanged.

---

## 2. Inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G2).
- Design: `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §4.
- Contract: `handoffs/DBF-G2-LIFECYCLE_coder_handoff.md` (L1–L9).
- Coder report + QAQC report: `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_{coder,qa}.md`.

---

## 3. Review dimensions

1. **Boundary fidelity to the agreement.** CA owns the request-level status
   (`request_status.json`) and attempt seals; Harvester tombstones are documented
   and treated as attempt-local markers; historical local markers are recorded
   in the reconciliation receipt and closed only via the supported `--clear-request`
   CLI path (never direct SQLite writes/reads — confirm the code never opens a
   `.db` or imports sqlite3 in the lifecycle/reconcile path).
2. **Durable completion / single publication.** The seal is the completion point
   (record sha256 + payload sha256); identical retry replays with no rewrite or
   duplicate publication/lessons; conflicting payload refused; a sealed record
   corruption is never silently re-run; the per-request lock serializes duplicate
   invocations; crash windows (record↔lessons, lessons↔seal, seal↔status,
   clear↔seal) recover or self-heal deterministically.
3. **Recovery vs re-run.** A valid unsealed record matching the payload is
   recovered without re-harvest; a record failing validation is not treated as
   authoritative; an incomplete attempt with the same payload is re-run; the
   payload fingerprint is canonical and pinned.
4. **Authorization and request lifecycle.** A new attempt beyond the first and
   any run on a closed request require `--actor` + `--authorize-attempt` (recorded
   in `authorizations`; closed → reopened with history); the first attempt needs
   none; a terminal outcome closes the request (`closed_by_attempt`), a
   non-terminal outcome leaves it open; `abandon` only on an open request.
5. **Reconciliation.** Supported CLI only (`--list-requests` read probe,
   `--clear-request` close); open/absent/unknown probes; `--adopt-legacy`
   derivation/sealing is deterministic and truthful; `--close-local-markers` is
   guarded (closed request only; actor+reason; per-attempt rc recorded; failure
   surfaces); the receipt is complete and matches the live SQLite facts (compare
   against the read-only live `request_tombstones` on a copy).
6. **Docs language.** The three named docs truthfully describe both lifecycles;
   the false "tombstone stays open across attempts" claim is removed; no other
   doc change.
7. **Fences / version / tests.** `schemas/` byte-identical; fixtures/README
   untouched; Harvester clean; version 0.9.0 both literals + drift pin; no test
   weakened; mutancy (a–g) validly killed; EOL/byte-identity clean.
8. **Residual risk / edge cases.** Lock implementation portability
   (Windows/POSIX) and stale locks; relative generated config paths under
   reconcile's cwd; a legacy attempt with a missing config/rail; the seal's
   interaction with G1's blocked-policy path (G1 never seals on a policy block);
   tampering with the status file (bounded error, not guessed); the interaction
   with the existing tests (one-lessons-entry-per-attempt, terminal clear).

---

## 4. Verdict rules

**APPROVE** only if the CA request-level status and seals match the agreement,
replay/conflict/recovery are deterministic and single-publication, authorization
is enforced, reconciliation uses only supported Harvester CLI paths (no direct
SQLite), docs are truthful, fences/version/tests are clean, and no material
defect survives. **REJECT** for: a double publication/seal overwrite, a
conflicting payload accepted, missing authorization on a new/closed attempt,
direct SQLite access, closing local markers on an open request or without
actor/reason, a schema/Harvester change, a weakened test, or a wrong version.
Numbered REQUIRED-CHANGES for a REJECT; SUGGESTIONS with owner for taste/carries.
Return the full report body in chat; end with the HANDOFF RETURN block (TASK,
ROLE AUDITOR, ITERATION 1, MODE A, BASE_COMMIT, HEAD_AT_RETURN, TREE_AT_RETURN,
BATTERY, CRITERIA L1..L9 MET/UNMET, INVARIANTS [ca-owns-request-status,
tombstones-local-supported-only, single-publication-seal, replay-conflict-recovery,
authorization-enforced, reconcile-supported-cli-only], MUTATIONS a–g, FINDINGS,
REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED, VERDICT APPROVE|REJECT).
