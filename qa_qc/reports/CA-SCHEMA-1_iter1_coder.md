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
