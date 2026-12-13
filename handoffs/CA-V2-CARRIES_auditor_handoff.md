# Auditor Handoff — `CA-V2-CARRIES` (iterations 1–2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `de93c15`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Precondition:** QAQC verdict is **PASS**
> (`qa_qc/reports/CA-V2-CARRIES_iter1_qa.md`; evidence in `..._iter1_evidence/`).
> **Task:** the seven v2 carries (C1–C8) + the version-truthfulness fix (V1/V2).

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only.

**Roster note (2026-12-13):** the Alibaba plan is exhausted; the auditor agent is
now **GLM** (`mistral/zai-glm-5-4`), giving four distinct families — architect
DeepSeek / coder Qwen / QAQC MiniMax / you GLM. You gate independently of the
architect; the architect did not perform the audit.

QAQC verified C1–C8 + V1/V2 firsthand (its own probes against the live harvester
source, its own mutation copies, an AST baseline-unweakened proof, falsification
11F/123P). Your job: the judgment layer — correctness of the carry semantics,
truthfulness, test adequacy, and the six flags.

- No edits to any task file. Write only
  `qa_qc/reports/CA-V2-CARRIES_iter1_audit.md` + evidence scripts under
  `qa_qc/reports/`. Harvester READ-ONLY; tests offline.

---

## 2. Inputs

Contracts: `handoffs/CA-V2-CARRIES_coder_handoff.md` (C1–C8),
`..._iter2.md` (V1/V2 + adjudications). Design: `docs/DESIGN_CLI_WRAPPER_V2.md`
§5. Reports: coder `qa_qc/reports/CA-V2-CARRIES_iter{1,2}_coder.md`; QAQC
`..._iter1_qa.md` (PASS, six flags F1–F6, two unverified).

**Changed files:** `git diff de93c15` — `corpus_architect/evaluate.py` (providers
widening, mechanical_pass single source), `corpus_architect/loop.py`
(staging_dir, retry reason), `corpus_architect/__init__.py` (version),
`pyproject.toml` (0.2.0), `tests/test_cli_wrapper.py` (env reference + new
tests + drift pin), `tests/test_schemas.py` (gate pin + band). Schemas FENCED
(diff-empty). Handoff diffs = issue commits.

**Architect adjudications on record (do not re-litigate; flag with evidence if
you disagree):** V1 was an ISSUER recon error (`__init__.py` pinned 0.1.0); the
fence was lifted for that one file and a literal-free drift pin added. C2
total-wins-on-inconsistent-reports ACCEPTED (HV composes `view_failures_total`
from the per-category lists — HV :10981-10983). C1 providers scope ACCEPTED as
shipped (dataset-id ∪ nonzero `duplicate_sources`; `measure` stays pure). Stale
`staging_dir` strings in the fenced fixtures ACCEPTED. `test_schemas` importing
the package ACCEPTED (offline; CI installs `-e .`). Mirror-pin skip off-box
ACCEPTED.

---

## 3. Review dimensions

1. **Carry correctness.** Providers: does the dataset-id mirror faithfully match
   the harvester's `provider_of_dataset_id` (HV :7623-7642) — including the
   "text before the first ':' is a known provider else huggingface" rule — and
   is the union with nonzero `duplicate_sources` the right semantic (a provider
   with no skipped duplicates still counts)? `mechanical_pass`: is one source
   correct, and is trusting an int total while falling back to the lists on
   non-numeric/negative the right precision (F1)? `staging_dir`: is the true
   per-category path right, and does anything still read the old convention?
   Retry reason: is the threaded count honest for any caller?
2. **Version truth (V1/V2).** `--version` == pyproject == `__version__`; the pin
   is literal-free and fails on a revert. Is a single source-of-truth mechanism
   (drift pin) sufficient, or should `__version__` derive from package metadata
   directly? Judge the trade-off (the recon error that caused V1 is exactly the
   class the pin now guards).
3. **Truthfulness.** F1 docstring precision ("trusted when present" vs int-only)
   — rule acceptable or require a reword. F2 providers evidence-label change —
   acceptable, or does it confuse a consumer? Read the actual strings.
4. **Test adequacy.** The 18 new tests + QAQC's probes + mutations; baseline
   unweakened (AST: 0 removed, 1 C4 skip-reason string); the [0.7,0.75) band
   witness; the gate-constant pin (test vs evaluate — no drift). Any
   load-bearing surface unpinned?
5. **The six flags F1–F6** — rule each. F4 is notable: `CA_HARVESTER_REFERENCE`
   overrides only the TEST-side constant, not production CLI behaviour (matches
   C4's wording) — confirm that is the intent and no production path silently
   depends on it.
6. **Scope and coherence.** Schemas/fixtures/docs/runner/cli diff-empty; the
   wrapper still never imports the harvester; the carries firm the base for
   CA-V2-SCHEMA (additive suitability_review + refine_proposal) — anything here
   that would corner the schema extension or the judge layer?

---

## 4. Verdict rules

REJECT only for material problems: a wrong provider semantic (a provider missed
or falsely added), a broken version truth, a weakened baseline test, a schema
touched, a false canonical sentence, scope drift. Numbered REQUIRED-CHANGES.
Taste/wording/observations → SUGGESTIONS with an owner. APPROVE means done to
audit standard.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-CARRIES_iter1_audit.md`; end it and your chat reply
with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups + version reconciliation (iterations 1-2)
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_audit.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.2.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 .. C8          MET | UNMET — <one-line evidence each>
  V1, V2            CLOSED | OPEN — <one-line evidence each>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | v2 | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
