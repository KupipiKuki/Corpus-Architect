# Coder Handoff — `CA-SCHEMA-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`  ← NOTE: the Corpus Architect repo, NOT the harvester
> **Base commit (HEAD):** `b8f8474`
> **Working tree at issue:** CLEAN

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: evolve the two draft
schemas to carry the owner-decided confidence gate, record the decisions in the
contract docs, and add validation tests + minimal packaging/CI. You do not verify
your own work — an independent QAQC pass follows.

Rules:

- Read this handoff in full before editing. It is binding over any general agent
  instructions (this repo is design-stage; there is no harvester module here).
- Scope discipline: change only what the task requires. No drive-by edits.
- Do not commit. Leave the tree dirty for verification.
- Do not edit the harvester repo (`C:\Git\Dataset Harvester`) at all.
- Every new/modified text file: UTF-8, LF only (CR = 0; `.gitattributes` pins it).
- Dev dependencies approved by this handoff: `pytest`, `jsonschema` (both already
  installed in the environment: pytest 9.2.0, jsonschema 4.26.0, Python 3.14.6).
  **No runtime dependencies.** No other additions.

---

## 2. Objective

**Owner decisions (2026-12-11, recorded in the harvester's `qa_qc/cycle_log.md`,
entry "OWNER DECISION — the two §8.1 blockers resolved"):**

1. **Confidence measure:** confidence = **fraction of the project architect's
   declared criteria satisfied**; deterministic (manifest-derived) criteria
   first. The owner's **≥ 0.75 gate** stands: at confidence ≥ 0.75 the Corpus
   Architect passes the dataset(s) to the primary architect, who decides
   **submit** or **return-for-archival**; below, refine or request more.
2. **Test-execution placement:** executing `unit_tests` is a **harvester
   verifier** (deterministic), with **sandboxing as a design requirement**;
   criteria selection and pass-rate interpretation stay with the Corpus
   Architect. (Queued as harvester task EXEC-1 — not built here.)
3. **Verdict granularity:** the verdict records **per-dataset approvals**
   (`approved_datasets`, provider-qualified ids exactly as the harvester's
   `qualified_dataset_key` produces them: HF ids raw `org/name`, other providers
   `<provider>:org/name`). This closes the Dataset Historian's "one cheap step".

**Acceptance criteria (verbatim — every one needs named evidence in your report):**

> **S1.** `schemas/harvest_request.schema.json` gains a new **required** top-level
> `criteria` array (`minItems: 1`). Each item is an object with
> `additionalProperties: false`, required `["id", "description", "check"]`:
> `id` matches `^C-[0-9]{2,}$`; `description` is a non-empty string (the project
> architect's criterion, verbatim); `check` is a `oneOf` of exactly these four
> closed shapes:
> `{"type": "min_new_rows", "value": <integer >= 0>}`,
> `{"type": "max_dup_ratio", "value": <number 0..1>}`,
> `{"type": "require_providers", "providers": <array of strings, minItems 1>}`,
> `{"type": "min_test_pass_rate", "value": <number 0..1>}`.
> Every existing field stays unchanged (including `acceptance`, which remains);
> the schema stays draft 2020-12 with `additionalProperties: false` at the top.
>
> **S2.** `schemas/attempt_record.schema.json`: `verdict` gains three new
> **required** fields — `confidence` (number 0..1), `criteria_results` (array,
> `minItems: 1`, items closed objects with required
> `["criterion_id", "satisfied", "evidence"]`: string / boolean / non-empty
> string), and `approved_datasets` (array of strings, each matching
> `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`, empty array allowed). The `outcome`
> enum gains `"pass-to-architect"` (existing values unchanged). A new **optional**
> top-level `architect_decision` object is added: closed, required
> `["decision", "decided_at"]`, `decision` enum `["submit", "return-for-archival"]`,
> `decided_at` string, optional `reason` string. All existing fields unchanged.
>
> **S3.** `docs/CONTRACT.md` records the owner decisions with dates: §9 item 3
> marked RESOLVED (2026-12-11) — confidence = fraction of declared criteria
> satisfied, deterministic first; §9b appends the decision (the ≥75% gate now
> has its measure); §9c records that option 2 is adopted — test execution is a
> harvester verifier with a sandboxing requirement (queued as EXEC-1), criteria
> selection stays here; the per-dataset approval decision and the Historian
> cheap-step closure are recorded. Do not rewrite history: the existing
> "still open" prose is superseded by dated decision notes, not deleted.
>
> **S4.** `docs/HARVEST_HANDOFF.md` is updated to match: the §2 request example
> includes `criteria`; §4 documents criteria evaluation, the confidence
> computation (satisfied / declared), the ≥0.75 → pass-to-architect flow, and
> per-dataset approvals; the §6 attempt-record example validates against the new
> schema; the relationship between `acceptance` (attempt-level counter
> assertions) and `criteria` (the requirement-level acceptance definition that
> drives confidence) is stated plainly.
>
> **S5.** Semantic rules are documented (in HARVEST_HANDOFF.md §4 or a new
> subsection): (a) `criteria_results` covers every `criteria.id` of the handoff
> exactly once; (b) `confidence` equals satisfied-count / declared-count;
> (c) until EXEC-1 lands, a `min_test_pass_rate` criterion is reported
> `satisfied: false` with evidence naming the unavailable verifier — it must
> never silently pass; (d) confidence ≥ 0.75 routes to `pass-to-architect`,
> below to refine/request-more (exhausted/blocked remain terminal routes);
> (e) `approved_datasets` may only name datasets from the returned package that
> the verdict approves, using the harvester's qualified-key spelling;
> (f) `architect_decision` is recorded when the primary architect rules.
> JSON Schema cannot express cross-field rules (a)/(b)/(e) — they are protocol,
> pinned by the semantic tests in S6 where testable.
>
> **S6.** New `tests/test_schemas.py` + JSON fixtures under `tests/fixtures/`:
> at least one fully valid request and one fully valid attempt record (the
> record's `handoff` embeds the valid request); **≥ 10 negative cases** rejected
> by the schemas, including: missing `criteria`; empty `criteria`; unknown check
> `type`; extra key in a check; confidence out of range (both ends); missing
> `verdict.confidence` / `criteria_results` / `approved_datasets`; unknown
> `outcome`; malformed `approved_datasets` id; two-query `search` (existing
> guard); unknown verifier (existing guard). **Semantic tests:** on the valid
> fixtures, `criteria_results` covers the handoff's criteria ids exactly once,
> and `confidence` equals the satisfied fraction computed from the fixture.
> Tests use `jsonschema` (Draft 2020-12 validator) and pytest; no network.
>
> **S7.** New minimal `pyproject.toml`: project name `corpus-architect`,
> `requires-python = ">=3.11"`, **no runtime dependencies**, optional-dependencies
> `dev = ["pytest>=8", "jsonschema>=4,<5"]`, setuptools backend with explicit
> packages/find so `pip install -e ".[dev]"` works (schemas/tests are data, not
> an importable package — configure accordingly, e.g. an empty/py-modules-less
> setup or `[tool.setuptools] packages = []`).
>
> **S8.** New minimal `.github/workflows/ci.yml`: on push/PR, one job,
> Python 3.14, `pip install -e ".[dev]"`, `python -m pyflakes tests` (add
> `pyflakes` to the dev extra), `python -m pytest tests -q`. No network beyond
> pip/checkout. Keep it simple; no matrix required.
>
> **S9.** Scope: modified = the two schemas, `docs/CONTRACT.md`,
> `docs/HARVEST_HANDOFF.md`; new = `pyproject.toml`, `tests/test_schemas.py`,
> `tests/fixtures/*.json`, `.github/workflows/ci.yml`, your report under
> `qa_qc/reports/`. `README.md` and `LICENSE` and `.gitattributes` unchanged.
> CR = 0 in every new/modified text file.
>
> **S10.** Battery green: `python -m pytest tests -q` (report the exact count),
> `python -m pyflakes tests` exit 0, and both schemas compile under
> `jsonschema.Draft202012Validator.check_schema`. Report verbatim outputs.

---

## 3. Binding context

- The current schemas are drafted and validated (`094a93d`); the contract docs
  carry the measured harvester constraints and the §9a state-ownership decision.
  Read `docs/CONTRACT.md` and `docs/HARVEST_HANDOFF.md` in full before editing.
- The harvester's qualified-key scheme (`qualified_dataset_key`): HF ids pass
  through raw (`org/name`); other providers are namespaced `<provider>:org/name`
  (lowercase provider slug). The `approved_datasets` pattern in S2 encodes this.
- The confidence gate is an **owner rule** (≥75%), not a tunable: do not add a
  per-request threshold field.
- `acceptance` stays for compatibility with the drafted handoff; `criteria` is
  authoritative for confidence. Document, don't duplicate logic.
- Repo convention: dated/attributed decision notes; existing prose is superseded
  in place with dates, not silently rewritten.
- Environment: Windows/PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema
  4.26.0 installed. The repo has `.gitattributes` pinning LF.

---

## 4. Current state

- Expected modified files: `schemas/harvest_request.schema.json`,
  `schemas/attempt_record.schema.json`, `docs/CONTRACT.md`,
  `docs/HARVEST_HANDOFF.md`.
- Expected new files: `pyproject.toml`, `tests/test_schemas.py`,
  `tests/fixtures/*.json`, `.github/workflows/ci.yml`,
  `qa_qc/reports/CA-SCHEMA-1_iter1_coder.md`.
- Files that must remain byte-identical: `README.md`, `LICENSE`,
  `.gitattributes`.
- Falsification (for QAQC, but design for it): the new valid fixtures must FAIL
  against the base schemas at `b8f8474` (top-level `additionalProperties: false`
  rejects `criteria`; the verdict rejects the new required fields' absence in
  the other direction) — the tests must pin the evolution, not pass vacuously.

---

## 5. Mandatory battery (run before reporting)

```powershell
python -m pytest tests -q
python -m pyflakes tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff --stat b8f8474
```

Expected: pytest green (exact count reported); pyflakes exit 0; schemas compile;
scope = the declared set. Also verify CR = 0 by byte scan on every new/modified
text file.

---

## 6. Return contract

Leave the tree dirty (no commit). Write `qa_qc/reports/CA-SCHEMA-1_iter1_coder.md`
and end both it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S10         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>  # <file>:<test ids>
APPROACH:
  <3-6 sentences: decision -> schema/doc/test mapping>
DEVIATIONS: NONE | <one line each: what / why mandatory / blast radius>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Rules: report observed values, not expected ones; `NOT RUN` needs a one-line
reason; `BLOCKED`/`NEEDS-DECISION` must say what decision is required.

---

## 7. Definition of done

- Every acceptance criterion S1–S10 is met with named evidence.
- The valid fixtures validate; the negative cases are rejected; the semantic
  tests pin coverage and the confidence arithmetic.
- The decision records are dated, attributed to the owner, and supersede the
  open-question prose without deleting history.
- No out-of-scope file is touched; CR = 0 everywhere; the harvester repo is
  untouched.
