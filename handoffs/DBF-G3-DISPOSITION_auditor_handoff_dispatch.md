# Auditor Handoff — `DBF-G3-DISPOSITION` (gate after QAQC iteration 2 PASS)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect`; Harvester `C:\Git\Dataset Harvester` READ-ONLY
> **Dispatch:** read-only adapter (`qa_qc/vibe_audit.ps1 -Model mistral-large-4-0`;
> read-first, no polling).
> **Precondition:** QAQC iteration 2 verdict is **PASS — CR=0** (D1–D8 MET; no
> findings); owner approved the G3 design on 2026-12-19
> (`docs/DESIGN_G3_G5_FINALIZATION.md` §1).
> **Binding contract:** `handoffs/DBF-G3-DISPOSITION_auditor_handoff.md` (§1–§4)
> applies in full; this addendum records the accurate state and inputs.

---

## 1. State at dispatch

- Baseline before G3: `e1897c5` (owner skill-packet work; CA v0.9.0, 455
  tests). Design + G3 handoffs commit `2b7243e` (SIGNED OFF 2026-12-19).
- **Coder iteration 1** — declared non-GLM coder fallback **Qwen3.8 Flash**
  (`coder` subagent). The primary GLM-5.3-via-Mistral-CLI route was blocked by
  the Vibe smart-approve file-write hook on the new `disposition.py` module
  (denied twice; recorded in the coder report). Implemented
  `corpus_architect/disposition.py` (921 lines), `DispositionError`, `decide`
  subcommand, docs `§4.1f/§6` disposition notes, version 0.10.0,
  `tests/test_disposition.py` (55 test functions / 77 cases incl. five
  copy-based mutants + control). Report:
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`.
- **Architect pre-QAQC probe** `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`
  found ONE contract-defect class in the iter-1 replay/self-heal path (96/99):
  `_replay_existing` wrote a missing envelope/ack before validating the other
  existing artifact or the requested outbox → (1) divergent ack + missing
  envelope left a written envelope on the error path; (2) replay with a
  different `--outbox` wrote an envelope into the new outbox then errored;
  (3) ack deleted + different `--outbox` re-delivered/duplicated.
- **Coder iteration 2** (same Qwen fallback session): `_replay_existing`
  rewritten validate-before-write (strict ack parse/consistency; recorded
  outbox switch refused by name; ack-missing default-outbox delivery evidence
  refuses a different outbox; writes only in the validated tail); +6 regression
  tests; mutant (c) anchor refreshed. Report:
  `qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md`.
- **QAQC iteration 1** (`qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa.md`): **FAIL**
  on two evidence-only items (no source defect; D1–D7 MET): probe scope check
  counted dispatch-committed files; pre-fix regression falsification NOT RUN.
  Architect fixed the probe scope check to use working-tree `git status`
  (ignoring committed dispatch evidence), added
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/pre_fix_check.py`
  (disposable git worktree at `2b7243e` + final overlay; control six
  selectors green; pre-fix copy with the iter-1 replay restored: five
  bug-fix selectors red by expected assertion/`pytest.raises`, one green;
  worktree removed), and updated the probe.
- **QAQC iteration 2** (`qa_qc/reports/DBF-G3-DISPOSITION_iter2_qa.md`): **PASS —
  CR=0**, D1–D8 MET, no findings. Probe `probe_g3.py` **99/0**; `pre_fix_check.py`
  **10/0**; battery **532 passed** (455 baseline + 71 iter1 + 6 iter2); mutants
  a–e killed + pristine control; independent QA adversarial checks
  (`iter2_adversarial.py`, `iter2_archival_trace.py`) and real live-record
  trace.
- HEAD at dispatch = commit adding this addendum + coder/QA reports + QA
  scripts. **Working tree artifact**: modified `corpus_architect/__init__.py`,
  `cli.py`, `errors.py`, `docs/HARVEST_HANDOFF.md`, `pyproject.toml`; untracked
  `corpus_architect/disposition.py`, `tests/test_disposition.py`. Harvester
  clean.
- Battery/fences (QAQC-reproduced): pytest 532 passed; pyflakes 0; `--version`
  `corpus-architect 0.10.0` (both literals + drift pin); both schemas compile;
  `schemas/`, `tests/fixtures/`, `README.md`, `LICENSE` byte-identical vs
  `2b7243e`; only `docs/HARVEST_HANDOFF.md` changed under docs; CR=0;
  Harvester clean; no existing test file modified.

---

## 2. Declared deviations / points to adjudicate

1. **Non-GLM coder fallback.** GLM-5.3 via Mistral CLI was blocked by the Vibe
   write hook on the new module; the roster's declared fallback (Qwen3.8 Flash
   `coder` subagent) implemented the same binding handoff. Family independence
   maintained: architect DeepSeek / coder Qwen / QAQC GPT-6 Luna / auditor
   Mistral Large 4. Handoff header said base `e1897c5`; actual base commit is
   `2b7243e` (design+handoffs; includes `e1897c5` as parent).
2. **`--decision` is library-validated, not argparse `choices`** so a bad value
   produces one bounded `error:` line + exit 1 (D6) rather than argparse exit 2;
   the vocabulary is enforced by `disposition._check_inputs`.
3. **Contributors are projected to the exact 6 fields** `{dataset_id, category,
   revision, verdict, reason, rows}` from the (richer) export-report contributor
   entries; the sidecar is re-validated with the exact key set on replay.
4. **Replay identity** is `(decision, reason normalized absent==None, actor,
   record_sha256, payload_sha256, seal_sha256, destination)`; `decided_at` is
   CA-set UTC, `acknowledged_at == recorded_at` deterministic; iteration-2
   validate-before-write ensures zero writes on any faulty/outbox-switch replay.
5. **`decide` rules any sealed pass-to-architect attempt** regardless of
   request-level status (G2 status untouched; sealed record/seal never mutated).

---

## 3. Files to read

1. This addendum; `handoffs/DBF-G3-DISPOSITION_auditor_handoff.md` (binding §1–§4).
2. `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` G3 row.
3. `docs/DESIGN_G3_G5_FINALIZATION.md` §1 (G3 design); §2/§3 are later tasks.
4. `handoffs/DBF-G3-DISPOSITION_coder_handoff.md` (D1–D8);
   `handoffs/DBF-G3-DISPOSITION_qaqc_handoff_dispatch_iter2.md` (evidence fixes).
5. `docs/HARVEST_HANDOFF.md` §4.1 rule (f) + §6 disposition note;
   `schemas/attempt_record.schema.json` `architect_decision` property.
6. Reports: `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`,
   `iter2_coder.md`, `iter1_qa.md`, `iter2_qa.md`.
7. Implementation: `corpus_architect/disposition.py` (full, 921 lines),
   `corpus_architect/cli.py` (decide parser + pre-load_request dispatch),
   `corpus_architect/errors.py`, `pyproject.toml` + `__init__.py` (0.10.0).
8. Tests: `tests/test_disposition.py` (skim structure/assertions incl. the six
   line-level iter2 regression tests and the five copy-based mutants).
9. Evidence instruments: `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/`
   (`probe_g3.py`, `pre_fix_check.py`), `qa_qc/reports/DBF-G3-DISPOSITION_iter2_{adversarial,archival_trace}.py`
   — read selectively to judge independence/soundness.

---

## 4. Review dimensions & verdict rules

Follow `handoffs/DBF-G3-DISPOSITION_auditor_handoff.md` §3 (caller/owner/
transport fidelity; sealed record/seal immutability; rule (f) + composed schema;
package correlation; replay zero-write/self-heal/conflict/outbox no partial or
duplicate writes; fail-closed validation; two-disposition trace; fences/version/
tests; residual risks) and §4 (APPROVE/REJECT; numbered acceptance-testable
REQUIRED-CHANGES; SUGGESTIONS with owner). Adjudicate the deviations above.
End with the full report body and the HANDOFF RETURN block (TASK, ROLE AUDITOR,
ITERATION 1, MODE A, BASE_COMMIT `2b7243e` + working tree, HEAD_AT_RETURN,
TREE_AT_RETURN, BATTERY, CRITERIA D1..D8 MET/UNMET, INVARIANTS
[caller-pa-owner-ca, sealed-record-immutable, rule-f-enforced,
package-correlated, replay-zero-write, conflict-refused, no-duplicate-delivery],
MUTATIONS a–e, FINDINGS, REQUIRED-CHANGES, SUGGESTIONS, UNVERIFIED,
VERDICT APPROVE|REJECT).
