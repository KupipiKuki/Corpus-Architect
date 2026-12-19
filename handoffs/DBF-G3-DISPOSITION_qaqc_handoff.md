# QAQC Handoff — `DBF-G3-DISPOSITION` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** at dispatch, after owner sign-off and the coder return (architect,
> session model)
> **Repo:** `C:\Git\Corpus Architect` (base `e1897c5`; Harvester
> `C:\Git\Dataset Harvester` READ-ONLY)
> **Precondition:** the coder's report exists; owner approved the G3 design
> (`docs/DESIGN_G3_G5_FINALIZATION.md` §1).
> **Task:** verify G3 — Project Architect disposition persistence + acknowledged
> transport (D1–D8).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify D1–D8 independently;
skepticism, not repair. **Write only under `C:\Git\Corpus Architect\qa_qc\reports\`**
using absolute paths; NEVER write into `C:\Git\Dataset Harvester` (your session
cwd — it is READ-ONLY and must stay clean). No commits; no task-file edits;
mutations on COPIES; tests offline.

---

## 2. Binding inputs

- Design: `docs/DESIGN_G3_G5_FINALIZATION.md` §1 (approved 2026-12-19).
- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` G3 row.
- Contract: `handoffs/DBF-G3-DISPOSITION_coder_handoff.md` (D1–D8).
- Decision semantics: `docs/HARVEST_HANDOFF.md` §4.1 (rule (f)), §6;
  `schemas/attempt_record.schema.json` `architect_decision` property.
- Coder report: `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`.
- Read-only live scratch: `attempts/REQ-2026-12-15-001/attempt-1` (real
  pass-to-architect record with `approved_datasets: []`; unsealed pre-G2 — a
  copy may be adopted/sealed via `reconcile --adopt-legacy` for a
  return-for-archival trace) and `tests/test_lifecycle.py` helpers.

---

## 3. What to verify (independent evidence required)

1. **D1 integrity/validation.** Exercise `decide`/CLI on copies: missing request
   dir, missing attempt dir, unsealed attempt, corrupt/missing seal, key-mismatched
   seal, tampered `attempt_record.json` (sha mismatch), schema-invalid record,
   payload/handoff mismatch → bounded single-line `DispositionError`/`error:`
   exit 1, no artifact written/mutated. Confirm `attempt_record.json` and
   `attempt_seal.json` bytes are unchanged after every decide/replay/conflict.
2. **D2 decision semantics.** `outcome != pass-to-architect` (refine,
   request-more, exhausted, blocked) refused; `submit` with empty
   `approved_datasets` refused (rule f); `submit` with non-empty approvals
   accepted; `return-for-archival` accepted with empty and non-empty approvals;
   invalid decision/actor/reason types/empty/oversized refused; composed record
   validates against the existing schema; `decided_at` UTC Z; no schema change.
3. **D3 disposition document.** Exact fields/values: `schema_version`,
   `disposition_id` spelling, request/attempt/actor, exact `decision` object
   (reason omitted when None; included when provided), `outcome`, `destination`
   (`corpus/approved`/`archive`), record/payload/seal sha256 (recompute from
   bytes), `approved_datasets` copy, `contributors` from the final export
   report, `package` pins (manifest/export_report/protocol sha256 recomputed;
   optional license receipt/snapshot pins when present else null; missing
   required artifact refuses), `recorded_at`; LF/CR=0, `allow_nan=False`,
   exclusive creation (second decide never overwrites).
4. **D4 transport + ack.** Default outbox `<request_dir>/dispositions/` and
   `--outbox DIR`; envelope bytes identical to `architect_decision.json`;
   ack receipt exact fields incl. disposition/envelope sha256 and deterministic
   `acknowledged_at`; `status: "acknowledged"`; no duplicate envelopes.
5. **D5 replay / self-heal / conflict.** Identical replays: exit 0, replay note,
   zero writes (bytes and mtimes unchanged for disposition/envelope/ack/record/
   seal), no duplicate delivery; missing envelope/ack self-heals identically;
   corrupt existing disposition/envelope/ack → bounded integrity error, never
   overwritten; conflicting decision/reason/actor → bounded "conflicting
   disposition", exit 1, no mutation.
6. **D6 CLI/API + locking.** `decide` dispatched before `load_request` (works
   without a `--request`/`--license-policy`); `--format json` deterministic
   ack/disposition with `replayed` bool; md summary; one bounded error line
   ≤400 chars on failure; concurrent/decision lock acquired (`.request.lock`
   via `lifecycle.request_lock`; spy or concurrency proof).
7. **Trace (completion evidence).** Show one end-to-end caller trace: a real
   `corpus-architect` invocation (CLI/subprocess) by an actor producing a
   sealed pass-to-architect attempt (fake-harvester harness with an approved
   dataset or a copied/sealed live attempt), then `corpus-architect decide
   --format json` producing the acknowledged disposition tied to the package
   hashes; demonstrate BOTH a recorded `submit` (non-empty approvals) and a
   recorded `return-for-archival` (may use the live `REQ-2026-12-15-001`
   attempt-1 copy adopted/sealed with `reconcile --adopt-legacy`), and that
   re-invoking each returns the same ack with no duplicate delivery.
8. **D7/D8 docs/battery/falsification/fences.** `docs/HARVEST_HANDOFF.md` only
   doc changed and truthful; version 0.10.0 both literals + drift pin; full
   suite green (count reported; 455 prior + new, no weakened/removed/skipped
   existing tests — AST-compare existing test files vs `e1897c5`); pyflakes 0;
   schemas compile and byte-identical; fixtures/README/LICENSE untouched; CR=0;
   Harvester clean; the five copy-based mutants (a–e) each killed by the
   intended test with a pristine control — re-run them independently on copies.

Own adversarial cases: decide on an abandoned/closed request's sealed
non-pass-to-architect attempt; decide where the package manifest/report was
deleted (must refuse, not pin null); decide with a pre-existing
`architect_decision.json` containing valid JSON but wrong correlation hashes
(must be integrity/conflict, never overwritten); replay after deleting only the
ack; replay with a different `--outbox` (must not silently duplicate); a
reason containing newlines/long text (bounded/JSON-safe); decision on a
license-policy-blocked attempt dir (no record/seal → refused).

---

## 4. Verdict rules

PASS only if D1–D8 are independently evidenced, the record/seal are never
mutated, replay is zero-write and conflict refused, the ack/outbox are exact,
the caller trace shows both dispositions tied to the frozen package without
duplicate delivery, and no material defect survives. FAIL for: sealed record/
seal mutation; submit with empty approvals accepted; a ruled non-pass-to-
architect record; duplicate delivery/write on replay; conflicting disposition
accepted/overwritten; missing ack/outbox pin; wrong version; schema/fence
change; weakened test — with a reproduction and an acceptance-testable required
change.

---

## 5. Return contract

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter1_qa.md`;
end the file and your chat reply with the exact `=== HANDOFF RETURN ===` block:
TASK / ROLE QAQC / ITERATION 1 / MODE A / BASE_COMMIT / HEAD_AT_RETURN /
TREE_AT_RETURN / REPORT_PATH / BATTERY (pytest count, pyflakes, version,
schemas compile, schema-fenced, harvester-untouched, scope, eol) / PROBE (checks
executed + result; mutants a–e + control) / HAND_CHECKS (one line per §3 item
1–8) / CRITERIA D1..D8 MET/UNMET with evidence / MUTANTS a–e + control /
FINDINGS (file:line) / VERDICT PASS|FAIL. If PASS state CR=0. FAIL requires
numbered FAILURES entries with evidence and acceptance-testable required
changes.
