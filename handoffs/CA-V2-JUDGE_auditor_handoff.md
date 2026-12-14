# Auditor Handoff — `CA-V2-JUDGE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS (READ-ONLY)
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `7a568e3`, version 0.5.0)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC iteration 3 is **PASS** (`qa_qc/reports/CA-V2-JUDGE_iter3_qa.md`).
> **Task:** the ADVISORY suitability judge (design option C) — final architectural gate.
> **Dispatch:** `qa_qc/vibe_audit.ps1 -Model mistral-large-4-0` (read-only; enables
> read_file + grep; bash is enabled only for a read-only battery re-run).

---

## 1. Your role

You are the **AUDITOR** (Mistral Large 4; coder GLM 5.3, QAQC GPT-6 Luna — four
distinct families). Read-only final judgment gate. Verify the advisory invariant,
the egress discipline, the J1 failure contract, the schema fidelity, and the test
integrity. Do not repair; return APPROVE or REJECT with numbered findings.

**Write fallback:** this dispatch is read-only. Return your complete report body in
chat; the architect persists it as `qa_qc/reports/CA-V2-JUDGE_iter1_audit.md`.
Stay within `read_file`/`grep`; you may run `python -m pytest tests -q` and
`python -m pyflakes ...` read-only (the adapter proves the tracked tree unchanged).

---

## 2. Inputs

- Contract: `handoffs/CA-V2-JUDGE_coder_handoff.md` (J1–J10, D1/D3, §2 decisions).
- Iteration-2 contract: `handoffs/CA-V2-JUDGE_coder_handoff_iter2.md` (K1–K3).
- Design: `docs/DESIGN_CLI_WRAPPER_V2.md` §2 (option C; asymmetric verification),
  §8 (fences).
- Coder reports: `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md`,
  `qa_qc/reports/CA-V2-JUDGE_iter2_coder.md`.
- QAQC: `qa_qc/reports/CA-V2-JUDGE_iter1_qa.md` (FAIL, procedural),
  `..._iter2_qa.md` (FAIL, probe defect), `..._iter3_qa.md` (**PASS**).
- Probe instrument: `qa_qc/reports/CA-V2-JUDGE_iter2_qa_evidence/probe_judge.py`.
- Decisions of record: **D1** (5 samples, 3 train / 2 eval, fixed seed), **D3**
  (explicit endpoint only; unconfigured ⇒ no egress, record `assessed:false` + one
  `judge_error` aspect), **J1** (failure ⇒ null pair + one `judge_error` aspect,
  record persists), **J2** (model id only), **J3** (`sampled` = qualified ids).

**Changed files (vs `7a568e3`):** `corpus_architect/judge.py` (new),
`corpus_architect/loop.py`, `corpus_architect/cli.py`, `corpus_architect/errors.py`,
`corpus_architect/__init__.py` (0.5.0), `pyproject.toml` (0.5.0),
`tests/test_judge.py` (new), `tests/test_cli_wrapper.py` (+ tests). Schema, docs,
fixtures, README, LICENSE, evaluate/runner/configgen/request are byte-identical.

---

## 3. Review dimensions (rule on each)

1. **Advisory invariant — the core.** Prove the judge cannot influence
   `accepted`/`confidence`/`outcome`/`reason`/`criteria_results`/`approved_datasets`.
   - Structural: `suitability_review` is a top-level field outside `verdict`;
   - Behavioral: `review_attempt` runs after `dataset_approvals` and before routing
     but only its return value is stored; no verdict computation reads it;
   - Test: the twin-run tests compare all six fields byte-for-byte; the QAQC
     probe's mutant (a) flips `accepted` on a low score and is killed.
   Falsify independently if you wish (mutate on a copy; never the worktree).
2. **D3 egress discipline.** With no judge config: `resolve_judge` → `None`,
   `review_attempt` returns before any file read or caller construction, no socket
   is opened; the record still carries the J1 shape. Confirm nothing derives a judge
   from the harvest `--llm-config`. Confirm `http_judge_caller` is built only after a
   non-empty sample and only when `judge is not None`.
3. **J1 failure contract + persistence.** Every judge-side failure (unconfigured,
   zero rows, read/sample fault, caller error, unparseable payload) yields
   `assessed:false`, null pair, `sampled:[]`, **exactly one** `judge_error` aspect,
   and the attempt record still persists and validates (the iter2 read/sample guard
   is the key carry from CA-V2-SCHEMA-OVERLAY finding 5). Confirm the record is not
   lost and the CLI does not surface a traceback.
4. **Asymmetric verification.** `assert_distinct_endpoint` rejects an identical
   `(base_url.rstrip('/'), model)` pair at the CLI; different model on the same
   base_url is allowed. Rule on the CLI-only enforcement (a direct `run_attempt`
   caller bypasses it): acceptable, or material?
5. **D1 determinism + stratification.** 3 train / 2 eval, seeded, no cross-split
   padding, sha256 rank with the index tiebreak; same seed identical, different
   seed differs. Confirm the `sampled` list is sorted-unique qualified ids.
6. **Schema fidelity.** `schemas/` byte-identical; the writer emits only
   schema-legal shapes; `json.dumps(record, indent=2, allow_nan=False)` with a
   bounded `RecordError`; `parse_judgement` rejects NaN/±inf before the writer.
7. **Protocol truthfulness.** The emitted `qaqc_protocol.md` no longer says
   "deterministic evaluation only"; it names the ADVISORY judge + D1/D3 and keeps
   the criteria list and the 0.75 gate. Every sentence true.
8. **Test integrity.** 281 tests; no prior test removed or changed (AST diff,
   docstrings stripped); the four mutants validly killed (rc=1, intended test); the
   tests are offline (injected callers, no socket); the probe is sound.
9. **Scope/fences.** Only the changed set above; schema/docs/fixtures/README/LICENSE
   untouched; harvester clean; CR=0; version 0.5.0 both literals + drift pin.
10. **Design coherence + residual risks.** Does this faithfully implement option C
    and the approved decisions? Rule on: the judge samples the WHOLE finalized
    package (not only `approved_datasets`) — is that consistent with the intent and
    does it ever misrepresent approval? The `{}` explicit-config partial error; the
    `temperature: 0` wire field; the broad `except Exception`; the untested live
    HTTP path (offline fence).

---

## 4. Verdict rules

**APPROVE** only if the advisory invariant holds structurally and behaviorally, D3
is airtight (no egress when unconfigured), the J1 shape persists and validates, the
schema is byte-identical, no prior test is weakened, and no material defect
survives. **REJECT** for: any verdict influence, real egress when unconfigured, a
non-persisting J1, a schema/scope change, a weakened test, or a false description.
Numbered REQUIRED-CHANGES for a REJECT; taste/carries → SUGGESTIONS with an owner.

---

## 5. Return contract

Return the full report body in chat (the architect persists it). End with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 D3 J1 J2 J3    MET | UNMET — <one-line evidence each>
INVARIANT:
  advisory-only     HOLDS | FAILS — <evidence>
  no-egress-unconfigured HOLDS | FAILS — <evidence>
  j1-persists       HOLDS | FAILS — <evidence>
MUTATIONS:
  - accepted flip — KILLED | SURVIVED
  - J1 rename — KILLED | SURVIVED
  - inverted rank — KILLED | SURVIVED
  - allow_nan=True — KILLED | SURVIVED
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires at least one REQUIRED-CHANGES.
