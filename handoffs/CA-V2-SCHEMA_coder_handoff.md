# Coder Handoff — `CA-V2-SCHEMA` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `a6fd3cb`, baseline 134 passed)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Working tree at issue:** CLEAN
> **Authority:** `docs/DESIGN_CLI_WRAPPER_V2.md` §4 (additive schema extension,
> owner-approved 2026-12-13: top-level optional fields, verdict triple untouched).

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the additive judgement-layer
schema fields on `attempt_record` (nothing else). You do not verify your own work —
an independent QAQC pass follows.

Rules: scope discipline; ADDITIVE ONLY (no existing required field changes, no
existing fixture edits, no code change); no new dependencies; no commits; UTF-8/LF
(CR=0); the wrapper never imports the harvester; tests offline.

---

## 2. Objective

Add two **optional top-level** objects to `schemas/attempt_record.schema.json` so a
v2 suitability review and a refine proposal can be recorded without touching the
verdict triple (`verdict` stays `additionalProperties: false` and unchanged).

### `suitability_review` (optional, top-level)

Closed object (`additionalProperties: false`), required
`["assessed", "judge_model", "score", "aspects", "sampled", "reviewed_at"]`:

| field | type |
|---|---|
| `assessed` | boolean |
| `judge_model` | `["string", "null"]` (minLength 1 when string) |
| `score` | `["number", "null"]`, `minimum: 0`, `maximum: 1` |
| `aspects` | array (minItems 0) of closed objects required `["name", "assessment", "evidence"]`: `name` string minLength 1; `assessment` string minLength 1; `evidence` string minLength 1 |
| `sampled` | array of strings, each `pattern: "^([a-z0-9][a-z0-9-]*:)?[^/\\s]+/[^/\\s]+$"` (the qualified_dataset_key spelling, same as `approved_datasets`) |
| `reviewed_at` | string minLength 1 (ISO-8601 UTC by convention) |

### `refine_proposal` (optional, top-level)

Closed object, required `["rationale", "based_on_criteria"]`, plus
**`anyOf`**: `[{"required": ["proposed_search"]}, {"required": ["proposed_shape"]}]`
(a proposal must propose at least one change):

| field | type |
|---|---|
| `rationale` | string minLength 1 |
| `based_on_criteria` | array minItems 1 of strings `pattern: "^C-[0-9]{2,}$"` |
| `proposed_search` | string minLength 1 (optional; the narrower query) |
| `proposed_shape` | optional closed object, `additionalProperties: false`, `minProperties: 1`, properties: `modality` string minLength 1; `seq_len` integer minimum 1; `verifier` enum **the same five spellings as `harvest_request.shape.verifier`** (`python_ast_exec`, `python_io_exec`, `java_static`, `sympy_symbolic`, `factual_qa`) |

**Acceptance criteria (verbatim — every one needs named evidence):**

> **S1.** `suitability_review` added exactly as specified above.
> **S2.** `refine_proposal` added exactly as specified above (the `anyOf`, the
> closed `proposed_shape`, the five-value verifier enum).
> **S3.** ADDITIVE: no existing required list changes; the three existing fixtures
> (`valid_attempt_record.json`, `valid_attempt_record_below_gate.json`,
> `valid_attempt_record_mechanical_fail.json`) stay byte-identical and still
> validate; a v1 record with neither new field validates unchanged.
> **S4.** Tests in `tests/test_schemas.py`: at least one positive record with
> `suitability_review` (assessed true, non-null judge_model + score, ≥1 aspect,
> ≥1 sampled id, reviewed_at) and one with `refine_proposal` (outcome `refine`);
> **≥12 negative mutations**, each pinned to the validator keyword AND instance
> path (missing each required key, extra key in the review / an aspect /
> `proposed_shape` / the proposal, score >1 and <0, score wrong type, aspect
> missing a key, sampled malformed id, `proposed_search` empty,
> `based_on_criteria` bad pattern and empty, a proposal with NEITHER
> `proposed_search` nor `proposed_shape` (the `anyOf`), unknown verifier in
> `proposed_shape`). **Semantic pins** (protocol, JSON Schema cannot express):
> (a) `score is None` iff `judge_model is None`; (b) an `assessed: false` review
> with null judge_model/score and empty aspects/sampled validates (the
> inconclusive path); (c) `refine_proposal` present ⇒ `outcome == "refine"`;
> (d) **drift pin** — the `proposed_shape.verifier` enum set EQUALS the
> `harvest_request.shape.verifier` enum set (read both schemas; they must not
> drift).
> **S5.** Version truth: bump BOTH `pyproject.toml` `[project] version` and
> `corpus_architect/__init__.py` `__version__` from `0.2.0` to **`0.3.0`** (the
> drift pin added in CA-V2-CARRIES must stay green; `python -m corpus_architect
> --version` prints 0.3.0).
> **S6.** Battery: CA pytest green (134 prior unweakened + new; exact count);
> `python -m pyflakes corpus_architect tests` exit 0; both schemas compile;
> CR = 0; harvester UNTOUCHED; no orphans/temp dirs; falsification at the base
> `a6fd3cb` (the new tests fail right-reason: the schema rejects the unknown new
> fields under `additionalProperties: false`; existing fixtures unchanged).
> **S7.** Fences: `docs/` (CONTRACT, HARVEST_HANDOFF, both design records),
> README, LICENSE, .gitattributes, .gitignore, ci.yml, `corpus_architect/`
> (except the one `__version__` literal), the three existing fixtures, the cycle
> log — all byte-identical. `measured` stays counters-only; `verdict` unchanged.

---

## 3. Binding context

- `schemas/attempt_record.schema.json`: top-level `additionalProperties: false`
  (so the new optional properties must be declared); `verdict` is closed and
  REQUIRED-unchanged; `outcome` enum already contains `"refine"`.
- `schemas/harvest_request.schema.json` `shape.verifier` enum (five values after
  CA-V2-CARRIES P11/CA-SCHEMA-1) is the source for the `proposed_shape.verifier`
  enum; S4(d) pins them equal so a future verifier addition cannot drift.
- The qualified-key pattern is already used by `approved_datasets`
  (`^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`) — reuse it verbatim for `sampled`.
- Test pattern: `_all_valid_records()` sweeps fixtures + the doc example; the
  doc example (§6) has neither new field (optional) and must keep validating —
  do NOT edit the doc (fenced).
- New fixtures may be added (declare them); the three existing ones are fenced.
- The version drift pin lives in `tests/test_cli_wrapper.py` (CA-V2-CARRIES V2)
  and compares pyproject to `__version__`; S5 keeps it green.

---

## 4. Expected file set

- Modified: `schemas/attempt_record.schema.json`, `tests/test_schemas.py`,
  `pyproject.toml` (version), `corpus_architect/__init__.py` (`__version__`).
- New: `tests/fixtures/valid_attempt_record_suitability.json` (+ optionally a
  refine-proposal fixture; declare), `qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md`.
- Fenced byte-identical: everything else (see S7).

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Plus: the new fixtures validate; the three existing fixtures byte-identical and
valid; falsification worktree at `a6fd3cb`; CR byte scan; orphan/temp check.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: a6fd3cb
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-SCHEMA_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.3.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S7          MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
NEGATIVES: <n>  # each name -> keyword @ path
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.

---

## 7. Definition of done

- S1–S7 met with named evidence; the new fields are additive and closed; the
  verdict triple and `measured` untouched; existing fixtures unchanged and valid;
  ≥12 anchored negatives + the four semantic pins; version 0.3.0 in both
  literals; battery green; falsification proven; CR=0; harvester untouched.
