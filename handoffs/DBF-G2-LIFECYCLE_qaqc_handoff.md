# QAQC Handoff — `DBF-G2-LIFECYCLE` (iteration 1, SIGNED OFF — owner 2026-12-17; issued at dispatch)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** at dispatch, after owner sign-off and the coder return (architect,
> session model)
> **Repo:** `C:\Git\Corpus Architect` (Harvester `e6daa72` / handoff `0294cff`,
> READ-ONLY)
> **Precondition:** the coder's report exists; owner signed the agreement and the
> G2 design choices (`docs/DESIGN_DATABASE_FINALIZATION.md` §2).
> **Task:** verify G2 — request status, attempt seals, replay/recovery/conflict,
> authorization, abandon/status/reconcile, docs language (L1–L9).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify L1–L9 independently.
Skepticism, not repair. Write only under `qa_qc/reports/`; no commits; no task
file edits; Harvester READ-ONLY; tests offline; mutations on COPIES.

---

## 2. Binding inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G2
  row + completion evidence).
- Design: `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §4 (G2 design).
- Contract: `handoffs/DBF-G2-LIFECYCLE_coder_handoff.md` (L1–L9).
- Coder report: `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md`.
- Read-only live references: `attempts/REQ-2026-12-15-002/attempt-{1,3,4}`
  (attempts 1 & 3 local tombstones open in their own DBs; attempt-4 DB empty;
  outcomes refine/refine/exhausted), `attempts/REQ-2026-12-15-003/attempt-1`
  (request-more, non-terminal, its local tombstone open but no `clear-request` in
  its rail), `attempts/REQ-2026-12-15-001/attempt-{1,2}`.

---

## 3. What to verify (independent evidence required)

1. **L1/L2/L3 formats.** Status store strict validation; atomic writes
   (temp+replace; LF; `allow_nan=False`); `request_id` mismatch refused; payload
   fingerprint canonical (key-order/whitespace independent; nested value change
   alters it); seal exact shape and exclusive creation (never overwrites).
2. **L4 replay/conflict/recovery.** Seal present + identical payload → replay:
   no new invocations/lessons/writes; record hash verified; status reconciled;
   exit 0 with replay note. Seal present + different payload → bounded
   `LifecycleError`, exit 1, no mutation. Sealed record missing/corrupt/hash
   mismatch → bounded error, never re-run. No seal + differing existing
   `request.json`/record → conflict refusal. Valid unsealed record matching the
   payload → recovery without re-harvest (lessons not duplicated; seal written;
   status updated). Fresh/incomplete attempt → re-run.
3. **Authorization.** New attempt beyond the first without `--actor`/
   `--authorize-attempt` → bounded error, exit 1, no mutation; with them →
   authorization recorded; closed request + authorization reopens (history
   event); first attempt of a new request needs none.
4. **L5 idempotent tail.** Record validated and written atomically only with no
   seal; lessons entry appended once (recovery/duplicate does not duplicate);
   rail incremental and final; terminal attempt clears via `runner.clear_request`
   only when the rail lacks a `clear-request` entry; seal written; status
   updated; crash-window self-heal (simulate a seal present with stale/missing
   status → next replay fixes status).
5. **Locking.** Two concurrent invocations on the same attempt/request serialize
   (second waits then replays; no double publication/duplicate lessons/seal
   overwrite); lock timeout → bounded error; OS-released after a crashed process.
6. **L6 CLI.** `status` read-only and accurate (missing status → derived view +
   reconcile note; bad dir/status → bounded error); `abandon` only on an open
   existing request (closed/missing/absent status → bounded error); md/json
   deterministic.
7. **L7 reconciliation.** Uses only the Harvester supported CLI paths
   (`--list-requests` probe, `--clear-request` close) — confirm the reconcile
   code never imports sqlite3/opens a `.db`; open/absent/unknown probes;
   `--adopt-legacy` creates status and seals valid legacy attempts (lessons
   skipped when present; terminal closes; invalid records unsealed); without it,
   receipt only; `--close-local-markers` requires actor+reason and a closed
   request (open → bounded error), invokes `--clear-request` per open attempt,
   records argv/rc/actor/reason, non-zero rc → exit 1 bounded; the receipt
   `tombstone_reconciliation.json` shape and values. Run `reconcile --adopt-legacy`
   on a COPY of a live request (e.g., copy `REQ-2026-12-15-002` attempt dirs) and
   confirm the derived status is closed by attempt 4, attempts 1/3/4 sealed,
   local tombstones reported (1/3 open, 4 absent), and with
   `--close-local-markers --actor … --reason …` both open markers closed via the
   supported path (or against the fake harness stub record the argv).
8. **L8 docs.** The three docs state tombstones are attempt-local markers and CA
   owns request status; the false "stays open across attempts" sentence is gone;
   no other doc changed.
9. **L9 battery/falsification/fences.** Full suite + new tests green; pyflakes 0;
   schemas compile; version 0.9.0 both literals + drift pin; CR=0; `schemas/`
   byte-identical; fixtures/README/LICENSE untouched; Harvester clean; the seven
   mutants on copies each killed by the intended test (pristine control green).
   Own adversarial cases: duplicate invocation after a crash between record and
   lessons; crash between lessons and seal; seal written but status not updated;
   an attempt dir with a corrupt seal; a status file with a different request_id;
   a legacy request where the latest attempt is non-terminal; reconcile with a
   missing attempt config (unknown); close-local-markers on an open request;
   payload fingerprint changing only key order (must be equal) vs one nested
   value (must differ).

---

## 4. Verdict rules

PASS only if L1–L9 are independently evidenced, the full battery reproduces, the
replay/conflict/recovery paths behave exactly, authorization is enforced, the
reconcile path uses only supported CLI calls, docs are updated truthfully, and no
material defect survives. FAIL for: a sealed attempt rewritten/re-published; a
conflicting payload accepted; duplicate lessons; a new attempt on a closed
request without authorization; direct SQLite access; close-local-markers on an
open request or without actor/reason; missing/wrong seal/status; a fenced change;
a wrong version — with a reproduction.

---

## 5. Return contract

Write `qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa.md`; end with the exact HANDOFF
RETURN block naming TASK, ROLE QAQC, ITERATION 1, MODE A, BASE_COMMIT,
HEAD_AT_RETURN, TREE_AT_RETURN, REPORT_PATH, BATTERY (pytest count, pyflakes,
version, schemas compile, schema-fenced, harvester-untouched, scope, eol), PROBE
(checks + result), HAND_CHECKS (one line per §3 item), CRITERIA L1..L9 MET/UNMET
with evidence, MUTANTS a–g + control, FINDINGS (material/observation +
`file:line`), VERDICT PASS|FAIL.
