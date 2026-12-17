# QAQC Handoff — `DBF-G1-POLICY` (iteration 1, SIGNED OFF — owner 2026-12-17; issued at dispatch)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** at dispatch, after owner sign-off (architect, session model)
> **Repo:** `C:\Git\Corpus Architect` (base `ced76ba`; Harvester `e6daa72` READ-ONLY)
> **Precondition:** the coder's report exists; the owner signed the agreement and
> the G1 design choices (`docs/DESIGN_DATABASE_FINALIZATION.md` §2).
> **Task:** verify G1 — the license-policy snapshot application phase (P1–P8).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3 — different families). Verify P1–P8
independently. Skepticism, not repair. Write only under `qa_qc/reports/`; no
commits; no task-file edits; the Harvester repo READ-ONLY; tests offline;
mutations on COPIES.

---

## 2. Binding inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`
  (G1 row + completion evidence).
- Design: `docs/DESIGN_DATABASE_FINALIZATION.md` §1, §2, §3.
- Contract: `handoffs/DBF-G1-POLICY_coder_handoff.md` (P1–P8).
- Coder report: `qa_qc/reports/DBF-G1-POLICY_iter1_coder.md`.
- Scratch references (read-only): live attempt
  `attempts/REQ-2026-12-15-001/attempt-1/` (discovery report with four
  REVIEW/LICENSE_MISSING contributors, revisions, manifest) and the Harvester's
  `--decide-license`/`--export-check` implementation (`gemma_dataset_harvester.py`,
  read-only).

---

## 3. What to verify (independent evidence required)

1. **P1 snapshot validation.** Exercise the validator yourself on positive and
   negative snapshots: unknown keys at each level; wrong types; empty strings;
   `scope` other than `private-internal`; revisions that are uppercase, short,
   wildcarded, prefixed, or the `unknown` sentinel; duplicate
   `(dataset_id, category, revision)`; `decision` outside allow/block; oversized
   fields; missing/unreadable file. Every negative → bounded
   `LicensePolicyError`; no crash/traceback.
2. **P2 sequence/absence.** With a snapshot: harvest → discovery `export-check`
   (report preserved at `export_gate_report.discovery.json`) → decide-license
   call(s) → final `export-check` → evaluation on the final report. Without a
   snapshot: **one** `export-check`, no discovery copy, no receipt, no lessons
   block — byte-behavior-identical to base (run the existing CLI-wrapper tests).
   Invalid snapshot: bounded error **before** any Harvester invocation (no
   workspace created).
3. **P3 matching/apply.** Exact `(dataset_id, category, revision)` only: no
   wildcard/prefix/case folding. Unmatched snapshot entry → no CLI call, outcome
   `unmatched`, not a failure. Unlisted contributor → untouched (never
   auto-allowed). Decision-derived discovery verdict with the same decision →
   `already_applied` (no CLI call); different → `conflict`. Apply argv is the
   exact one-action shape (`--config`, `--category`, `--decide-license`,
   `--decision`, `--decision-sha`, `--decided-by`, `--decision-note`); `note`
   carries scope+policy+evidence+rationale and is bounded; rail has one
   `decide-license` entry per call. exit 0 → applied; non-zero → `apply_failed`.
4. **P4 final verification.** Every applied/already-applied key must show the
   expected final contributor verdict/reason (`ALLOWED/DECISION_ALLOW` for allow;
   `BLOCKED/DECISION_BLOCK` for block). A mismatch or missing contributor →
   `verify_failed` and block. A `block` decision must yield a BLOCKED contributor
   → accepted false via the existing mechanical-pass logic.
5. **P5 receipt/lessons/block.** Receipt keys complete and accurate: snapshot
   path/sha256, frozen snapshot bytes identical, `generated_config_path`,
   `state_db` equal to the generated config's value, discovery/final report
   paths+sha256, per-entry outcomes/exit codes/final verdicts, contributor
   inventory, counts, timestamps, ca_version; deterministic atomic write
   (`allow_nan=False`, LF). Success: lessons entry has the additive
   `license_policy` block with accurate counts. Any conflict/apply_failed/
   verify_failed: receipt + frozen snapshot + rail written, bounded
   `LicensePolicyError`, **no attempt_record.json** built/persisted, exit 1, one
   bounded error line. Confirm the block path does not route/build a record.
6. **P6 fail-closed.** Invalid/missing snapshot → bounded error before any
   invocation. No policy → no split behavior. Exact matching only.
7. **P7 Harvester untouched.** `C:\Git\Dataset Harvester` clean; the
   reference-gated real-harvester contract test runs when the reference is
   present (and skips cleanly when absent); no Harvester file modified.
8. **P8 battery/falsification/fences.** Full suite + new tests green; pyflakes 0;
   both schemas compile; version 0.8.0 both literals + drift pin; CR=0;
   `schemas/` byte-identical; docs/fixtures/README/LICENSE untouched. Re-run the
   six P8 mutants on copies (each killed by the intended test; pristine control
   green). Independently probe your own adversarial cases: pre-existing
   conflicting decision; a snapshot entry for another category or revision of the
   same dataset; a partial apply (first key ok, second CLI rc 1); a final report
   whose verdict was overwritten; duplicate snapshot keys; case-differing ids; a
   snapshot with a valid 40-hex revision that no contributor has.

---

## 4. Verdict rules

PASS only if P1–P8 are independently evidenced, the full battery reproduces, the
receipt/frozen snapshot/lessons are accurate, the block path prevents record
persistence, absence of the snapshot is unchanged, and no material defect
survives. FAIL for: applying a non-exact/unlisted key; auto-allowing an unknown
revision; a partial/conflicting snapshot finalizing a record; a wrong receipt/
missing `state_db`; a record written on the block path; a schema/fence change; a
weakened test; a wrong version — with a reproduction.

---

## 5. Return contract

Write `qa_qc/reports/DBF-G1-POLICY_iter1_qa.md`; end with the exact HANDOFF
RETURN block naming: TASK/ROLE/ITERATION/MODE/BASE_COMMIT/HEAD_AT_RETURN/
TREE_AT_RETURN/REPORT_PATH, BATTERY (pytest count, pyflakes, version, schemas
compile, schema-fenced, harvester-untouched, scope, eol), PROBE (checks
executed + result), HAND_CHECKS (one line per §3 item), CRITERIA P1..P8 MET/UNMET
with evidence, MUTANTS (a–f + control), FINDINGS (material/observation with
`file:line`), VERDICT PASS|FAIL.
