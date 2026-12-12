# QAQC Handoff — `CA-SCHEMA-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-11 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect`  ← the Corpus Architect repo, NOT the harvester
> **Base commit (HEAD):** `ed53855`
> **Working tree at issue:** DIRTY — expected change set:
> modified `schemas/harvest_request.schema.json`, `schemas/attempt_record.schema.json`,
> `docs/CONTRACT.md`, `docs/HARVEST_HANDOFF.md`; new `pyproject.toml`,
> `tests/test_schemas.py`, `tests/fixtures/valid_request.json`,
> `tests/fixtures/valid_attempt_record.json`, `.github/workflows/ci.yml`,
> `qa_qc/reports/CA-SCHEMA-1_iter1_coder.md`

---

## 1. Your role

You are **QAQC**: an independent verifier, deliberately a **different model family
from the coder** (coder: Qwen3.8 Flash; you: MiniMax M3.1 Flash). Skepticism, not
repair.

- Do not modify schemas, docs, tests, or config. Write evidence scripts/reports
  only under `qa_qc/reports/`.
- Do not touch the harvester repo (`C:\Git\Dataset Harvester`) except read-only
  checks proving it is untouched.
- When in doubt, FAIL with specifics.

---

## 2. Objective

**Task:** evolve the two draft schemas to carry the owner-decided confidence gate
(criteria → confidence → ≥0.75 pass-to-architect → per-dataset approvals), record
the decisions in the contract docs, add validation tests + minimal packaging/CI.

**Binding contract:** `handoffs/CA-SCHEMA-1_coder_handoff.md` — read in full;
acceptance criteria S1–S10 are reproduced verbatim below.

**Acceptance criteria (verbatim from the coder handoff §2):**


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
> **required** fields â€” `confidence` (number 0..1), `criteria_results` (array,
> `minItems: 1`, items closed objects with required
> `["criterion_id", "satisfied", "evidence"]`: string / boolean / non-empty
> string), and `approved_datasets` (array of strings, each matching
> `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`, empty array allowed). The `outcome`
> enum gains `"pass-to-architect"` (existing values unchanged). A new **optional**
> top-level `architect_decision` object is added: closed, required
> `["decision", "decided_at"]`, `decision` enum `["submit", "return-for-archival"]`,
> `decided_at` string, optional `reason` string. All existing fields unchanged.
>
> **S3.** `docs/CONTRACT.md` records the owner decisions with dates: Â§9 item 3
> marked RESOLVED (2026-12-11) â€” confidence = fraction of declared criteria
> satisfied, deterministic first; Â§9b appends the decision (the â‰¥75% gate now
> has its measure); Â§9c records that option 2 is adopted â€” test execution is a
> harvester verifier with a sandboxing requirement (queued as EXEC-1), criteria
> selection stays here; the per-dataset approval decision and the Historian
> cheap-step closure are recorded. Do not rewrite history: the existing
> "still open" prose is superseded by dated decision notes, not deleted.
>
> **S4.** `docs/HARVEST_HANDOFF.md` is updated to match: the Â§2 request example
> includes `criteria`; Â§4 documents criteria evaluation, the confidence
> computation (satisfied / declared), the â‰¥0.75 â†’ pass-to-architect flow, and
> per-dataset approvals; the Â§6 attempt-record example validates against the new
> schema; the relationship between `acceptance` (attempt-level counter
> assertions) and `criteria` (the requirement-level acceptance definition that
> drives confidence) is stated plainly.
>
> **S5.** Semantic rules are documented (in HARVEST_HANDOFF.md Â§4 or a new
> subsection): (a) `criteria_results` covers every `criteria.id` of the handoff
> exactly once; (b) `confidence` equals satisfied-count / declared-count;
> (c) until EXEC-1 lands, a `min_test_pass_rate` criterion is reported
> `satisfied: false` with evidence naming the unavailable verifier â€” it must
> never silently pass; (d) confidence â‰¥ 0.75 routes to `pass-to-architect`,
> below to refine/request-more (exhausted/blocked remain terminal routes);
> (e) `approved_datasets` may only name datasets from the returned package that
> the verdict approves, using the harvester's qualified-key spelling;
> (f) `architect_decision` is recorded when the primary architect rules.
> JSON Schema cannot express cross-field rules (a)/(b)/(e) â€” they are protocol,
> pinned by the semantic tests in S6 where testable.
>
> **S6.** New `tests/test_schemas.py` + JSON fixtures under `tests/fixtures/`:
> at least one fully valid request and one fully valid attempt record (the
> record's `handoff` embeds the valid request); **â‰¥ 10 negative cases** rejected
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
> an importable package â€” configure accordingly, e.g. an empty/py-modules-less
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

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-SCHEMA-1_iter1_coder.md`:

# Evidence Report — CA-SCHEMA-1 (iteration 1, CODER)

- **Task:** criteria/confidence/per-dataset-approval schemas + decision records
- **Role:** CODER
- **Repo:** `C:\Git\Corpus Architect` (NOT the harvester)
- **Dispatch base:** `ed53855` / recorded handoff base: `b8f8474` — HEAD unchanged at
  return (`git rev-parse --short HEAD` → `ed53855`), no commit made
- **Executed:** 2026-12-11, Windows/PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0

## 1. What was done

Evolved both draft schemas to carry the owner decisions of 2026-12-11 (confidence =
fraction of declared criteria satisfied, ≥0.75 gate → `pass-to-architect`; test
execution queued as harvester verifier EXEC-1, not built; verdict records
per-dataset approvals), recorded the decisions with dates in the contract docs, and
added validation tests + minimal packaging/CI exactly as scoped by the handoff.

## 2. Acceptance criteria — observed evidence

### S1 — harvest_request `criteria` (required, four closed check shapes) — MET
- `schemas/harvest_request.schema.json:8` — `"criteria"` in top-level `required`.
- `schemas/harvest_request.schema.json:125-191` — array, `minItems: 1` (:127); item
  object `additionalProperties: false`, required `["id","description","check"]` (:131);
  `id` pattern `^C-[0-9]{2,}$` (:136); `description` minLength 1 (:141); `check`
  `oneOf` of exactly four branches (:146+): `min_new_rows` (integer ≥0),
  `max_dup_ratio` (number 0..1), `require_providers` (strings, minItems 1),
  `min_test_pass_rate` (number 0..1), each closed + required.
- Top-level `additionalProperties: false` and draft 2020-12 `$schema` unchanged;
  `acceptance` and all other fields byte-unchanged (first pass appended a note to the
  `acceptance` description; reverted to keep "every existing field stays unchanged").
- Pinned by `test_request_negative_cases[missing_criteria|empty_criteria|unknown_check_type|check_extra_key|check_missing_value|min_new_rows_negative|require_providers_empty|malformed_criterion_id]` — all rejected.

### S2 — attempt_record verdict/outcome/architect_decision — MET
- `schemas/attempt_record.schema.json:62` — verdict `required` now
  `["accepted","decided_at","confidence","criteria_results","approved_datasets"]`.
- `:68-73` `confidence` number 0..1; `:74-88` `criteria_results` array minItems 1,
  items closed with required `["criterion_id","satisfied","evidence"]` =
  string/boolean/non-empty string; `:89-99` `approved_datasets` array of strings
  matching the verbatim pattern `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`, no
  minItems (empty allowed — `test_approved_datasets_allow_empty`).
- `:101` outcome enum `["accept","refine","request-more","exhausted","blocked","pass-to-architect"]`.
- `:103-113` optional top-level `architect_decision`: closed, required
  `["decision","decided_at"]`, decision enum `["submit","return-for-archival"]`, optional `reason`.
- All other fields unchanged; pinned by `test_record_negative_cases[missing_verdict_confidence|missing_verdict_criteria_results|missing_verdict_approved_datasets|confidence_below_zero|confidence_above_one|unknown_outcome|malformed_approved_dataset_id|unknown_architect_decision|...]` — all rejected.

### S3 — CONTRACT.md dated decision records — MET
- `docs/CONTRACT.md:7` last-revised 2026-12-11; `:161-167` §9 item 3 keeps the
  2026-12-10 PARTLY-RESOLVED prose and appends **RESOLVED 2026-12-11 (owner)**.
- `:223` "(Superseded 2026-12-11 …)" note inside the §9b "still open" paragraph
  (prose kept, not deleted); `:237-240` §9b appended decision — the ≥75% gate now
  has its measure.
- `:289-295` §9c appended decision — option 2 adopted: test execution is a harvester
  verifier with sandboxing requirement, queued EXEC-1, not built here; criteria
  selection stays here; `min_test_pass_rate` reports `satisfied: false` until EXEC-1.
- `:297-327` new §9d records all three owner decisions with the per-dataset approval
  (`qualified_dataset_key` spelling) and the Dataset Historian "one cheap step" closure.

### S4 — HARVEST_HANDOFF.md updated — MET
- `:7` last-revised 2026-12-11; `:60-85` §2 example includes `criteria` (four shapes).
- `:172-177` plain statement of `acceptance` (attempt-level counter assertions, kept
  for compatibility) vs `criteria` (requirement-level definition driving confidence).
- `:179-226` §4.1 documents criteria evaluation, confidence arithmetic, the
  ≥0.75 → pass-to-architect flow, and per-dataset approvals.
- §6 example (`:256-355`) is now fully concrete and validates:
  `test_doc_record_example_validates` parses the fenced block, asserts its
  `handoff == ` the §2 example, and `RECORD_VALIDATOR.validate()` passes; the §2
  block validates via `test_doc_request_example_validates`.

### S5 — Semantic rules documented (a)–(f) — MET
- `docs/HARVEST_HANDOFF.md:212-226` — rules (a) coverage-exactly-once, (b)
  confidence = satisfied/declared, (c) `min_test_pass_rate` reported
  `satisfied: false` with evidence naming the unavailable verifier (EXEC-1), never
  silently passing, (d) ≥0.75 → pass-to-architect / below → refine or request-more
  with exhausted/blocked terminal, (e) `approved_datasets` restricted to the returned
  package in qualified-key spelling, (f) `architect_decision` on the architect's ruling;
  plus the explicit note that (a)/(b)/(e) are protocol, not schema-expressible.

### S6 — tests + fixtures, ≥10 negatives + semantic tests — MET
- New `tests/test_schemas.py` (41 tests, Draft202012Validator + pytest, no network);
  fixtures `tests/fixtures/valid_request.json` and `valid_attempt_record.json`
  (record's `handoff` embeds the request — `test_record_embeds_the_valid_request`).
- **24 negative cases** (11 request + 13 record), each pinned to the expected
  validator keyword AND instance path, covering every handoff-enumerated case:
  missing/empty `criteria`, unknown check `type`, extra key in `check`, confidence
  out of range (both ends), missing `verdict.confidence`/`criteria_results`/
  `approved_datasets`, unknown `outcome`, malformed `approved_datasets` id,
  two-query `search`, unknown `verifier`, plus extras (check missing value, negative
  min_new_rows, empty require_providers, malformed criterion id, empty/extra-key/
  non-bool `criteria_results` items, bad `architect_decision`, per-request
  confidence-threshold field rejected by closed top object).
- Semantic tests on the valid fixtures *and* both doc examples:
  `test_criteria_results_cover_handoff_ids_exactly_once`,
  `test_confidence_equals_satisfied_fraction`,
  `test_min_test_pass_rate_never_silently_passes`, `test_gate_routes_records`,
  `test_record_fixture_sits_exactly_on_the_gate` (confidence = 3/4 = 0.75 boundary →
  `pass-to-architect`), `test_approved_datasets_use_qualified_key_spelling`,
  `test_architect_decision_uses_owner_vocabulary`.

### S7 — minimal pyproject.toml — MET
- `pyproject.toml` — name `corpus-architect`, `requires-python = ">=3.11"`,
  `dependencies = []`, dev extra `pytest>=8`, `jsonschema>=4,<5`, `pyflakes>=3.2`
  (pyflakes added per S8), setuptools backend, `[tool.setuptools] packages = []`
  (schemas/tests are data). Proved: in a throwaway venv
  (`pip install -e "C:\Git\Corpus Architect[dev]"`) → exit 0, `pip show
  corpus-architect` present; CI steps replayed there: pyflakes exit 0,
  `41 passed in 0.40s`. The generated `corpus_architect.egg-info/` was deleted after
  verification (build artifact, not in scope).

### S8 — minimal CI workflow — MET
- `.github/workflows/ci.yml` — push/PR, single `validate` job, `actions/checkout@v4`,
  `setup-python@v5` with `"3.14"`, `pip install -e ".[dev]"`,
  `python -m pyflakes tests`, `python -m pytest tests -q`. No matrix, no network
  beyond pip/checkout. (GitHub-hosted execution NOT run — no push; steps replayed
  locally on 3.14.6/venv, see S7.)

### S9 — scope + EOL — MET
- `git status --porcelain -uall` shows exactly the declared set: modified
  `docs/CONTRACT.md`, `docs/HARVEST_HANDOFF.md`, `schemas/attempt_record.schema.json`,
  `schemas/harvest_request.schema.json`; new `.github/workflows/ci.yml`,
  `pyproject.toml`, `tests/test_schemas.py`, `tests/fixtures/*.json` (2), plus this
  report. `git diff --stat b8f8474 -- README.md LICENSE .gitattributes` → empty;
  those paths also absent from `git status`. Harvester repo
  (`git -C 'C:\Git\Dataset Harvester' status --porcelain`) → 0 lines: untouched.
- CR byte scan (read_bytes().count(b"\r")): CR=0 in all 9 new/modified text files
  (schemas 0/0, docs 0/0, pyproject 0, ci.yml 0, test 0, fixtures 0/0). All UTF-8.

### S10 — battery green — MET
Verbatim, run in `C:\Git\Corpus Architect` (§3 outputs below): `41 passed in 0.35s`
(exit 0); `python -m pyflakes tests` silent (exit 0); the handoff one-liner printed
`schemas compile` (exit 0).

## 3. Battery outputs (observed)

```text
$ python -m pytest tests -q
.........................................                                [100%]
41 passed in 0.35s
PYTEST_EXIT=0

$ python -m pyflakes tests
PYFLAKES_EXIT=0

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(...) ...]; print('schemas compile')"
schemas compile
COMPILE_EXIT=0

$ git status --porcelain -uall          (after cache/egg-info cleanup)
 M docs/CONTRACT.md
 M docs/HARVEST_HANDOFF.md
 M schemas/attempt_record.schema.json
 M schemas/harvest_request.schema.json
?? .github/workflows/ci.yml
?? pyproject.toml
?? tests/fixtures/valid_attempt_record.json
?? tests/fixtures/valid_request.json
?? tests/test_schemas.py

$ git diff --stat b8f8474
 docs/CONTRACT.md                      |  51 ++++++-
 docs/HARVEST_HANDOFF.md               | 202 +++++++++++++++++++++++++---
 handoffs/CA-SCHEMA-1_coder_handoff.md | 246 ++++++++++++++++++++++++++++++++++
 schemas/attempt_record.schema.json    |  46 ++++++-
 schemas/harvest_request.schema.json   |  69 +++++++++-
 5 files changed, 593 insertions(+), 21 deletions(-)
(the handoff file row is the ed53855 dispatch-base delta, not my work)
```

## 4. Falsification proof (tests pin the evolution, not vacuous)

Valid fixtures against the **b8f8474 base schemas**, and an old-style record against
the **evolved** schema (script in temp dir, run against `git show b8f8474:...`):

```text
valid_request vs BASE request schema: REJECTED (expected)
valid_record  vs BASE record schema: REJECTED (expected)
  req-error: [] additionalProperties ('criteria' was unexpected)
  rec-error: [] additionalProperties ('architect_decision' was unexpected)
  rec-error: ['verdict'] additionalProperties ('approved_datasets','confidence','criteria_results' ...) unexpected)
old-style record vs EVOLVED record schema: REJECTED (expected)
```

## 5. Deviations and decisions taken

1. **HARVEST_HANDOFF §2 example `search` reduced to one query** — the base example
   carried two queries, violating the *pre-existing* `maxItems: 1` schema guard that
   §3.1 itself resolves ("one request = one query"). S4 requires the doc to match the
   schemas, and the §2 block is now machine-validated, so the example was corrected;
   the §3.1 pointer sentence that referenced the removed "hmm -> see §3.2" comment was
   updated to stay truthful. Blast radius: documentation only.
2. **HARVEST_HANDOFF §6 example made fully concrete** — the base sketch used
   placeholders (`[...]`, `"…"`, `/* §2 as issued */`) that cannot parse as JSON;
   S4 requires that example to validate against the schema, so it now embeds the
   verbatim §2 request and real values. Blast radius: documentation only.
3. **Doc examples are test-pinned** (extraction + comment-strip + validation) rather
   than fixture-duplicated: the heading anchors `## 2. The request` /
   `## 6. What this layer records per attempt` are now part of the test contract.

## 6. Risks for the auditor

- The `approved_datasets` pattern is S2 verbatim; it intentionally cannot enforce
  lowercase HF org/name (HF ids are case-cased) or reject a namespaced id like
  `HF:org/name` — tightening is a future schema-version call, not this task's.
- Rules (a)/(b)/(e)/(c-until-EXEC-1) live in docs + semantic tests, not schemas
  (per handoff); EXEC-1 will need to uphold rule (c) at the verifier boundary.
- CI workflow not executed on a GitHub-hosted runner (no push); steps replayed
  locally in a clean 3.14 venv end to end.
- Doc-pinning tests make the two HARVEST_HANDOFF.md headings load-bearing; renaming
  them fails `tests/test_schemas.py` loudly (intended).

## 7. Unverified (asserted, not executed)

- The owner-decision quotes from the harvester's `qa_qc/cycle_log.md` — taken from
  handoff §2 verbatim; the harvester repo was not opened to re-verify provenance.
- `pip install -e ".[dev]"` and the test battery on **ubuntu-latest** (GitHub runner)
  — verified on win32/Python 3.14.6 venv only.

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: ed53855
TREE_AT_RETURN: 4 modified, 6 untracked (incl. this report)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_coder.md
BATTERY:
  pytest:           PASS 41 passed
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  S1  MET — criteria required (schema:8,125-191); negatives[missing/empty/unknown-type/extra-key…] rejected
  S2  MET — verdict required trio (schema:62-99), enum +pass-to-architect (:101), architect_decision (:103-113)
  S3  MET — CONTRACT.md :161-167,:223,:237,:289-295,:297-327 dated notes; history preserved
  S4  MET — HARVEST_HANDOFF.md §2 criteria (:60-85), §4.1 (:179+), §6 validates via test_doc_record_example_validates
  S5  MET — rules (a)-(f) documented at HARVEST_HANDOFF.md :212-226; testable ones pinned by tests
  S6  MET — 41 tests: 24 keyword/path-pinned negatives + semantic tests; fixtures valid; Draft202012Validator, no network
  S7  MET — pyproject.toml (no deps, dev extras, packages=[]); pip install -e ".[dev]" exit 0 in clean venv
  S8  MET — .github/workflows/ci.yml single job, Python 3.14, install + pyflakes + pytest
  S9  MET — status = declared set only; README/LICENSE/.gitattributes diff-empty; CR=0 in 9/9 files; harvester repo 0 lines dirty
  S10 MET — 41 passed (exit 0); pyflakes exit 0; "schemas compile" exit 0; falsification: new fixtures REJECTED by b8f8474 base schemas
FILES_CHANGED:
  - schemas/harvest_request.schema.json — added required `criteria` (4 closed check shapes); all other fields untouched
  - schemas/attempt_record.schema.json — verdict confidence/criteria_results/approved_datasets required; outcome +pass-to-architect; optional architect_decision
  - docs/CONTRACT.md — dated owner-decision records (§9 item 3, §9b, §9c) + new §9d
  - docs/HARVEST_HANDOFF.md — §2 criteria example, §3.1 pointer, acceptance-vs-criteria, new §4.1 protocol rules, §6 machine-validatable example, §7.3 note
  - pyproject.toml — new (S7)
  - .github/workflows/ci.yml — new (S8)
  - tests/test_schemas.py — new: 41 tests (6 positive, 2 doc-pinned, 24 negative, 9 semantic; doc tests reuse negatives count)
  - tests/fixtures/valid_request.json — new fully valid evolved request
  - tests/fixtures/valid_attempt_record.json — new fully valid record (embeds the request)
  - qa_qc/reports/CA-SCHEMA-1_iter1_coder.md — this evidence file
TESTS_ADDED: 41  # tests/test_schemas.py: test_schemas_compile, test_valid_request_fixture_validates, test_valid_record_fixture_validates, test_record_embeds_the_valid_request, test_record_valid_without_optional_architect_decision, test_fixture_uses_all_four_check_shapes, test_doc_request_example_validates, test_doc_record_example_validates, test_request_negative_cases[11 ids], test_record_negative_cases[13 ids], test_criteria_results_cover_handoff_ids_exactly_once, test_confidence_equals_satisfied_fraction, test_min_test_pass_rate_never_silently_passes, test_gate_routes_records, test_record_fixture_sits_exactly_on_the_gate, test_approved_datasets_use_qualified_key_spelling, test_approved_datasets_allow_empty, test_architect_decision_uses_owner_vocabulary, test_criteria_ids_unique
APPROACH:
  The three owner decisions map one-to-one onto schema surface: `criteria` (required,
  four closed oneOf shapes) on the request; confidence/criteria_results/approved_datasets
  required in the verdict plus the pass-to-architect outcome and optional
  architect_decision on the record; nothing else was touched. Because JSON Schema
  cannot express coverage/arithmetic/package-membership rules, §4.1 of the handoff doc
  states them as protocol and the semantic tests pin them on both the fixtures and the
  doc's own fenced examples (extracted and comment-stripped at test time), so docs and
  schemas cannot drift. Evolution (not vacuity) is pinned by the 24 keyword+path-anchored
  negatives — each required-field negative is valid under the base schema and invalid now —
  backed by a falsification run showing the new valid fixtures rejected by the b8f8474
  schemas. Packaging installs clean with zero runtime deps; CI replays the same commands.
DEVIATIONS: 2 doc-only consistency fixes (see report §5): §2 example reduced to the
  one query its own §3.1 resolution mandates (base example violated the pre-existing
  maxItems:1 guard and would fail machine validation); §6 example made fully concrete
  (base placeholders are unparseable) — mandatory for "the §6 example validates".
RISKS_FOR_AUDITOR:
  - approved_datasets pattern is S2-verbatim; case-sensitive HF ids and HF:org/name
    spellings pass by design — tightening belongs to a future schema version
  - doc-pinning tests make the two HARVEST_HANDOFF.md headings load-bearing
  - CI was never run on a GitHub-hosted runner (local venv replay only)
  - rule (c) (min_test_pass_rate never silently passes) is fixture/doc-pinned until EXEC-1
UNVERIFIED:
  - owner-decision provenance in the harvester's qa_qc/cycle_log.md — ASSERTED (not re-read; harvester repo untouched per fence)
  - ubuntu-latest CI behaviour — ASSERTED (steps replayed on win32 venv, not executed on GHA)
VERDICT: DONE
=== END RETURN ===


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff --stat b8f8474
```

Expected: **41 passed**; pyflakes exit 0; schemas compile; scope = the declared
set (the `handoffs/CA-SCHEMA-1_coder_handoff.md` diff vs `b8f8474` is the
architect's issue commit, not coder work).

Additional checks: byte-identity of `README.md`, `LICENSE`, `.gitattributes`;
CR = 0 byte scan on every new/modified text file; harvester repo
`git -C "C:\Git\Dataset Harvester" status --porcelain` empty.

**Architect-observed at dispatch (compare, do not trust):** battery re-run by the
architect: 41 passed (0.33 s), pyflakes exit 0, schemas compile; scope matches;
CR = 0 in all 10 files; falsification reproduced — the new valid fixtures are
REJECTED by the base (`b8f8474`) schemas ("Additional properties are not allowed
('criteria' was unexpected)" / "('architect_decision' was unexpected)"); harvester
repo clean.

---

## 5. Firsthand requirements (do not trust the coder)

1. **S1/S2 shape audit:** read both schema diffs against the handoff's exact
   shapes — required lists, `^C-[0-9]{2,}$`, the four closed `oneOf` check
   shapes, confidence 0..1, criteria_results closed items, approved_datasets
   pattern `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$`, outcome enum extension,
   optional architect_decision with the owner vocabulary. All pre-existing
   fields unchanged.
2. **Non-vacuity of the negatives:** for each required-field negative (missing
   criteria, missing verdict trio, unknown outcome, per-request threshold, …),
   confirm the mutated document is VALID under the base schema and INVALID under
   the evolved one — use `git show b8f8474:schemas/…` into memory or a worktree
   (never `git stash`). The keyword/path anchoring in `_assert_rejected` must be
   real: spot-check at least 5 negatives by hand.
3. **Falsification both ways:** new fixtures rejected by base schemas (architect
   reproduced; re-run yourself); a base-style record (no verdict trio) rejected
   by the evolved schema.
4. **Mutation proof (at least one):** temporarily mutate a COPY of a schema or
   fixture under `qa_qc/reports/` (never the task files) — e.g. drop `criteria`
   from the required list, or set fixture confidence to 0.74 — and show the
   suite (or the targeted semantic test run against the copy) fails for the
   right reason. Restore nothing in the task tree; your copies live under
   `qa_qc/reports/`.
5. **Semantic rules:** verify tests pin rules (a) coverage-exactly-once,
   (b) confidence arithmetic, (c) min_test_pass_rate never silently passes
   (satisfied:false + EXEC-1/verifier evidence), (d) gate routing incl. the
   exact-0.75 boundary, (e) qualified-key spelling, (f) architect_decision
   vocabulary — on BOTH the fixtures and the doc-extracted examples.
6. **S3 decision records:** CONTRACT.md §9 item 3 / §9b / §9c / §9d carry dated
   owner attributions; the superseded "still open" prose is preserved, not
   deleted; the ≥0.75 gate is stated as an owner rule with no per-request
   threshold field anywhere in the schemas.
7. **S4/S5 docs:** HARVEST_HANDOFF.md §2 example has criteria + one query; §4.1
   documents rules (a)–(f) and the acceptance-vs-criteria relationship; §6
   example is concrete and validates (the doc-pinning tests do this — confirm
   they extract the real fenced blocks, not copies).
8. **Deviations ruling:** the architect ACCEPTED both doc-only deviations as
   mandatory (base §2 example violated the pre-existing maxItems:1; base §6
   placeholders unparseable; S4 requires machine-validatable examples). Confirm
   they are minimal and intent-preserving; flag if you disagree with evidence.
9. **S7/S8 packaging:** `pip install -e ".[dev]"` in a fresh temporary venv
   (under the system temp, not the repo) exits 0; zero runtime dependencies;
   ci.yml steps replay the battery (install → pyflakes tests → pytest tests -q,
   Python 3.14). GHA execution itself is out of scope (no push yet) — mark
   ASSERTED, not a failure.
10. **Truthfulness sweep:** read the ENTIRE diff of all four modified files and
    the new files. Every new sentence must be true; decision notes dated and
    attributed; no invented owner decision; fixture arithmetic consistent
    (312 = 241+71; 68/380 ≈ 0.179 ≤ 0.5; 3/4 = 0.75).

---

## 6. Verdict rules

**FAIL** if any of: a battery item fails; an S criterion is unmet; a negative
case is vacuous (passes under both schemas); a semantic rule is untested or
wrongly tested; scope drift; a false doc sentence or an assessment presented as
an owner decision; EOL broken; the coder report overclaims.

**PASS** only when all clean. Non-blocking judgments go to FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-SCHEMA-1_iter1_qa.md` (skeleton: `handoffs/README.md`
§7.6 in the harvester repo — read-only reference), then append this block to it
**and** paste the same block in your chat reply:

```
=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL <n> findings
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  S1 .. S10         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..10>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - deviations 1/2  ACCEPT | REQUIRE-CHANGE — <ruling + why>
FLAGS_FOR_AUDITOR:
  - <judgment call, explicitly not a failure>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Rules: observed values only; `NOT RUN` needs a reason; `FAIL` requires numbered
FAILURES with evidence and an acceptance-testable required change.
