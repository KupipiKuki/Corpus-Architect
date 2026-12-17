# QAQC Handoff — `DBF-G1-POLICY` (iteration 2, re-verification after small fix)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (checkpoint base `7ac8d6f`; Harvester `C:\Git\Dataset Harvester` READ-ONLY)
> **Trigger:** QAQC iteration 1 (`qa_qc/reports/DBF-G1-POLICY_iter1_qa.md`) **FAIL** —
> FAILURE 1: unhashable `decision` values (YAML list/mapping) raised raw `TypeError`
> at `corpus_architect/license_policy.py:203` instead of bounded
> `LicensePolicyError`. All other criteria P2–P7 were MET; battery/mutants green.
> **Task:** verify the iteration-2 small fix (F1/F2) and re-confirm P1–P8,
> including the adversarial vectors not independently run in iteration 1.

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3 — different families). Verify
independently; skepticism, not repair. **Write only under
`C:\Git\Corpus Architect\qa_qc\reports\`** (use absolute paths; the Harvester
repo is READ-ONLY and must stay clean — do not write anything into
`C:\Git\Dataset Harvester`). No commits; no task-file edits; tests offline;
mutations on COPIES.

---

## 2. Binding inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` (G1 row).
- Design: `docs/DESIGN_DATABASE_FINALIZATION.md` §1–§3.
- Contract: `handoffs/DBF-G1-POLICY_coder_handoff.md` (P1–P8) and
  `handoffs/DBF-G1-POLICY_coder_handoff_iter2.md` (F1/F2, K1–K3).
- QAQC iter1 report: `qa_qc/reports/DBF-G1-POLICY_iter1_qa.md` (FAILURE 1).
- Coder iter1 report: ABSENT (coder hit its 70-turn cap; disclosed).
- Coder iter2 report: `qa_qc/reports/DBF-G1-POLICY_iter2_coder.md`.

---

## 3. State at dispatch (observed by the architect; reproduce yourself)

- Base: checkpoint commit `7ac8d6f` (iter1 implementation + tests + probe +
  QAQC iter1 FAIL report + iter2 coder handoff). HEAD: `7ac8d6f` (+ this
  handoff/probe update commit; no source commits).
- Working tree: coder iter2 modified exactly `corpus_architect/license_policy.py`
  and `tests/test_license_policy.py`, and left untracked
  `qa_qc/reports/DBF-G1-POLICY_iter2_coder.md`.
- Architect observed battery: `python -m pytest tests -q` -> **378 passed**
  (369 prior + 9 new cases); `python -m pyflakes corpus_architect tests` -> exit 0;
  `python -m corpus_architect --version` -> `corpus-architect 0.8.0`; both schemas
  compile; CR=0 on changed files; fenced files untouched vs `7ac8d6f`; Harvester
  repo clean.
- Executable probe (architect-written, updated for iter2):
  `C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter1_qa_evidence\probe_g1.py`
  (run from repo root: `python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py`).
  It checks battery, fences, test integrity, an independent snapshot-validation
  matrix (including non-string decisions and mixed-type unknown keys), a CLI-level
  malformed-decision proof, a self-contained fake-harvester end-to-end flow
  (success / conflict / already_applied / unmatched / block decision / no-policy),
  the reference-gated real-Harvester contract test, and the six P8 mutants on
  copies with a pristine control. Expected: all checks pass. The probe is
  ARCHITECT-written: run it, but do NOT trust it blindly.

---

## 4. What to verify (independent evidence required)

1. **F1 — bounded malformed `decision`.** Independently (your own script under
   `qa_qc/reports/`) call `license_policy.load_policy_snapshot` on snapshots with
   `decision` = YAML list, YAML mapping, int, bool, null; each must raise
   `LicensePolicyError` (bounded single line, ≤400 chars, no `\n`, no
   `TypeError`/traceback). Also exercise the CLI path (`python -m corpus_architect
   run --request ... --harvester <stub> --license-policy <bad>`, env per
   `tests/test_cli_wrapper.py::_Harness`): exit 1, ONE bounded `error:` line, no
   `Traceback`/`TypeError`, no workspace/attempt dir created, no Harvester
   invocation.
2. **F2 — mixed-type unknown mapping keys.** Top-level keys `1:` + `"zzz":` and
   entry-level keys `1:` + `"zzz":` each yield bounded `LicensePolicyError` naming
   the unknown keys (no raw `TypeError` from sorting).
3. **No validation weakening.** Valid `allow`/`block` snapshots unchanged;
   strings outside `{"allow","block"}` still rejected; the iter1 46-case
   validation/matrix behavior intact; diff of `tests/test_license_policy.py` vs
   `7ac8d6f` is purely additive (no existing test removed/changed/skipped/
   weakened). `tests/test_cli_wrapper.py` unchanged vs `7ac8d6f`.
4. **Battery + fences (P8).** Full suite passes (expect 378 passed); pyflakes 0;
   version 0.8.0 (both literals + live `--version` + drift pin); both schemas
   compile; `schemas/`, `docs/`, `tests/fixtures/`, `README.md`, `LICENSE`
   byte-identical vs `7ac8d6f`; CR=0 on changed files; no new dependency; no
   schema change; scope = expected files only; Harvester repo clean.
5. **Probe + mutants.** Run the updated probe; require all checks pass and the
   pristine control + six mutants killed by the intended tests (not SyntaxError
   or probe defect).
6. **P1–P8 re-confirmation + the five previously unrun adversarial vectors.**
   Independently run (your own one-off scripts or targeted executions) and quote
   output:
   - partial apply: two matched entries, first CLI ok, second CLI returns rc 1 ->
     second outcome `apply_failed`, finalization blocked, bounded
     `LicensePolicyError`, receipt + frozen snapshot + rail written, **no
     attempt_record.json**, no clear-request, no lessons;
   - final report verdict overwritten/missing for an applied key -> `verify_failed`
     blocks finalization, no record;
   - duplicate snapshot `(dataset_id, category, revision)` keys -> bounded error
     before any invocation;
   - case-differing dataset id (snapshot id differs only in case from contributor
     id) -> never matches (unmatched, no CLI call) or unlisted untouched; no
     case-folding;
   - valid 40-hex revision no contributor has -> `unmatched`, no CLI call, not a
     failure.
   Also confirm the reference-gated real-Harvester contract test runs (not
   silently skipping) on this host: report its pass/deselect counts.

---

## 5. Verdict rules

PASS only if F1/F2 are independently evidenced, validation is not weakened, the
full battery reproduces, the probe + six mutants/control are green, the block
path prevents record persistence, absence of the snapshot is unchanged, the five
adversarial vectors behave as specified, and no material defect survives. FAIL for
any raw exception escaping malformed-snapshot validation, any weakened test, any
fence/schema change, any record written on the block path, or unmet P1–P8 — with a
reproduction and an acceptance-testable required change.

---

## 6. Return contract

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G1-POLICY_iter2_qa.md`; end the
file and your chat reply with the exact `=== HANDOFF RETURN ===` block naming:
TASK/ROLE/ITERATION/MODE/BASE_COMMIT/HEAD_AT_RETURN/TREE_AT_RETURN/REPORT_PATH,
BATTERY (pytest count, pyflakes, version, schemas compile, schema-fenced,
harvester-untouched, scope, eol), PROBE (checks executed + result),
HAND_CHECKS (one line per §4 item 1–6), CRITERIA P1..P8 MET/UNMET with evidence,
MUTANTS (a–f + control), FINDINGS (material/observation with `file:line`),
VERDICT PASS|FAIL. If PASS, state CR=0. FAIL requires at least one numbered
FAILURES entry with evidence and an acceptance-testable required change.
