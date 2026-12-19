# QAQC Handoff — `DBF-G3-DISPOSITION` (iteration 1; dispatched after coder iteration 2 fix)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-19 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect`; Harvester `C:\Git\Dataset Harvester` READ-ONLY
> **Binding contract:** `handoffs/DBF-G3-DISPOSITION_qaqc_handoff.md` (§1 role,
> §2 inputs, §3 items 1–8, §4 verdict rules, §5 return contract) applies in
> full. This dispatch note records the accurate state, the executable probe and
> explicit hand-checks.

---

## 1. State at dispatch

- Base `2b7243e` (design + G3 handoffs committed; owner work `e1897c5` already
  included; CA v0.9.0 → 0.10.0 under test; 455 pre-G3 tests).
- **Coder iteration 1** (declared non-GLM fallback **Qwen3.8 Flash** via `coder`
  subagent — the primary GLM-via-Mistral-CLI route was blocked by the Vibe
  smart-approve file-write hook on the new `disposition.py` module; this is
  recorded in the coder report): implemented `corpus_architect/disposition.py`,
  `DispositionError`, `decide` CLI, docs `§4.1f/§6`, version 0.10.0, 71 new
  cases incl. five copy-based mutants. Report:
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`.
- **Pre-QAQC probe (architect, `probe_g3.py`) found one replay/self-heal defect
  class** (96/99): (1) divergent ack + missing envelope wrote the envelope
  before failing; (2) replay with a different `--outbox` wrote an envelope into
  the new outbox before erroring; (3) ack deleted + different `--outbox`
  re-delivered/duplicated. **Coder iteration 2** fixed `_replay_existing`
  (validate-before-write + strict ack/outbox checks, no partial/duplicate
  delivery) and added 6 regression tests; report:
  `qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md`.
- HEAD at dispatch = handoff commit adding this note + the updated
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`. **Working
  tree** (the reviewed artifact): modified `corpus_architect/__init__.py`,
  `cli.py`, `errors.py`, `docs/HARVEST_HANDOFF.md`, `pyproject.toml`; untracked
  `corpus_architect/disposition.py`, `tests/test_disposition.py`,
  `qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md`,
  `qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md`. Harvester clean.
- Architect-observed battery: `python -m pytest tests -q` → **532 passed**
  (455 baseline + 71 iter1 + 6 iter2); `python -m pyflakes corpus_architect tests`
  → exit 0; `python -m corpus_architect --version` → `corpus-architect 0.10.0`;
  both schemas compile; `schemas/`, fixtures, README, LICENSE byte-identical;
  only `docs/HARVEST_HANDOFF.md` changed under docs; CR=0; Harvester clean.

---

## 2. Executable instrument (architect-written; run it, don't trust it blindly)

`C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter1_qa_evidence\probe_g3.py`
— run from the CA repo root:
`python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`
(~4–5 min; expected **SUMMARY: 99 passed, 0 failed**). Covers battery/fences/
test-integrity/docs; D1 integrity matrix (missing dirs, unsealed, corrupt/key-
mismatched seal, tampered record sha, schema-invalid sealed record, payload
mismatch, missing record); D2 semantics/rule (f)/composed-schema + input-bound
matrix; D3 exact 15-key sidecar, package pins (required + optional policy),
contributors projection, missing-artifact refusals, cross-cwd resolution; D4
default/custom outbox envelope byte-equality + 16-key ack; D5 zero-write
replay (bytes+mtimes), self-heal (missing envelope/ack/both), divergent
envelope/ack, **no-partial-write on divergent ack + missing envelope**,
**different-outbox replay refusal (with and without ack)**, corrupt sidecar,
conflict refusal (decision/reason/actor) with zero mutation; D6 CLI md/json,
bounded errors, lock spy, concurrent identical CLI serialize, two-disposition
trace incl. a copy of the real live `REQ-2026-12-15-001` record sealed and
ruled return-for-archival; five independent copy-based mutants (a–e) + pristine
control. It is ARCHITECT-written: run it, inspect its assertions, and do the
independent hand-checks below.

---

## 3. Mandatory independent hand-checks (quote real output)

1. Run the probe; quote its `SUMMARY` and key section PASS lines (D1, D2, D3,
   D4, D5 replay/self-heal/conflicts/outbox, D6 concurrency/CLI, trace, mutants
   a–e + control).
2. Reproduce battery/fences yourself: `python -m pytest tests -q` (expect
   **532 passed**); `python -m pyflakes corpus_architect tests` (0);
   `python -m corpus_architect --version` (0.10.0); both schemas compile;
   `git diff 2b7243e -- schemas tests/fixtures README.md LICENSE` empty;
   `git diff 2b7243e --name-only -- docs` == `docs/HARVEST_HANDOFF.md`; CR=0
   on changed/new files; `git status --porcelain -uall`;
   `git -C C:\Git\Dataset Harvester status --porcelain` empty; test integrity
   (no existing test file modified; `tests/test_disposition.py` new).
3. Read `corpus_architect/disposition.py` (full), `cli.py` decide wiring,
   `errors.py`, docs diff, and both coder reports. Verify D1–D7 boundary
   fidelity, rule (f), exact sidecar/ack/envelope shapes, package pin hashes,
   no mutation of sealed record/seal, and the iter2 validate-before-write
   replay/outbox logic. Check the five copy-based mutants in
   `tests/test_disposition.py` are valid kills with a green control.
4. Independently exercise (your own script or targeted calls under
   `C:\Git\Corpus Architect\qa_qc\reports\`; quote output) at least these
   adversarial cases: decide on an unsealed/corrupt attempt; decide on a sealed
   non-pass-to-architect attempt (e.g. modify outcome to refine and reseal
   honestly) → refused; `submit` with `approved_datasets: []` → refused;
   `return-for-archival` with `[]` → accepted; existing disposition with
   tampered correlation hash / corrupt JSON → bounded fault, never overwritten;
   delete only ack / only envelope / both then replay → byte-identical
   self-heal; replay with a different `--outbox` (ack present and ack absent)
   → bounded refusal, no file created in the new outbox; delete required
   `export_gate_report.json` → refused; compose the resulting `decision`
   object into the sealed record and validate against
   `schemas/attempt_record.schema.json`; confirm `attempt_record.json` and
   `attempt_seal.json` bytes are identical before/after.
5. Trace/completion evidence: quote the CLI JSON ack for BOTH a `submit`
   (approved non-empty) and a `return-for-archival` (the real live-record copy
   trace or your own sealed copy), with package hashes recomputed from the
   files, and show an identical re-invocation returns the same ack
   (`replayed: true`) with no duplicate envelope / byte changes.

---

## 4. Verdict rules & return contract

Follow `handoffs/DBF-G3-DISPOSITION_qaqc_handoff.md` §4–§5. PASS only if D1–D8
are independently evidenced, sealed record/seal are immutable, rule (f) and
composed-schema validation hold, the sidecar/envelope/ack are exact and
package-correlated, replay is zero-write with byte-exact self-heal and
conflict/outbox faults never mutate or duplicate, both disposition traces are
acknowledged, and fences/version/tests/mutants are clean. FAIL for any
material defect with a reproduction and an acceptance-testable required change.

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G3-DISPOSITION_iter1_qa.md`;
end the file and your chat reply with the exact `=== HANDOFF RETURN ===` block
(TASK / ROLE QAQC / ITERATION 1 / MODE A / BASE_COMMIT `2b7243e` + working tree
/ HEAD_AT_RETURN / TREE_AT_RETURN / REPORT_PATH / BATTERY (pytest count,
pyflakes, version, schemas compile, schema-fenced, harvester-untouched, scope,
eol) / PROBE (checks + result; mutants a–e + control) / HAND_CHECKS (one line
per §3 item 1–5) / CRITERIA D1..D8 MET/UNMET with evidence / MUTANTS a–e +
control / FINDINGS (file:line) / VERDICT PASS|FAIL). If PASS state CR=0.
