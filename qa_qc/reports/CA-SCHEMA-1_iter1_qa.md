# CA-SCHEMA-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records |
| Role | QAQC (independent verifier; different model family from the coder) |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` (Corpus Architect, **not** the harvester) |
| BASE_COMMIT | `b8f8474` (task base) — HEAD carries two architect issue commits on top |
| HEAD at return | `966398a` (`git rev-parse --short HEAD`) |
| Tree at return | 4 modified, 8 untracked (excludes this QAQC evidence dir, see §5) |
| Date | 2026-12-11 |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, pyflakes 4.1.0 |
| Verdict | **FAIL** — 2 numbered failures (both in `tests/test_schemas.py` + `docs/HARVEST_HANDOFF.md` §4.1) |
| Evidence dir | `qa_qc/reports/CA-SCHEMA-1_iter1_evidence/` (probes + raw outputs + mutation sandbox) |

**Scope of my own writes:** only `qa_qc/reports/CA-SCHEMA-1_iter1_evidence/**` and this
report. No schema, doc, test, config or fixture was modified; no commit was made; the
harvester repo was read-only.

---

## 2. Commands run + trimmed output

### 2.1 Mandatory battery

```text
$ python -m pytest tests -q
.........................................                                [100%]
41 passed in 0.37s
PYTEST_EXIT=0

$ python -m pyflakes tests
PYFLAKES_EXIT=0                       (no output)

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile
COMPILE_EXIT=0

$ git status --porcelain -uall      (QAQC evidence dir excluded)
 M docs/CONTRACT.md
 M docs/HARVEST_HANDOFF.md
 M schemas/attempt_record.schema.json
 M schemas/harvest_request.schema.json
?? .github/workflows/ci.yml
?? pyproject.toml
?? qa_qc/reports/CA-SCHEMA-1_iter1_coder.md
?? tests/__pycache__/test_schemas.cpython-314-pytest-9.2.0.pyc
?? tests/__pycache__/test_schemas.cpython-314.pyc
?? tests/fixtures/valid_attempt_record.json
?? tests/fixtures/valid_request.json
?? tests/test_schemas.py

$ git diff --stat b8f8474
 docs/CONTRACT.md                      |  51 +++-
 docs/HARVEST_HANDOFF.md               | 202 +++++++++++++++++++++++++-
 handoffs/CA-SCHEMA-1_coder_handoff.md | 246 ++++++++++++++++++++++++++++++++++
 handoffs/CA-SCHEMA-1_qaqc_handoff.md  | 551 ++++++++++++++++++++++++++++++++++
 schemas/attempt_record.schema.json    |  46 +++++-
 schemas/harvest_request.schema.json   |  69 +++++-
 6 files changed, 1144 insertions(+), 21 deletions(-)
```

(The two `handoffs/` rows are the architect's issue commits `ed53855` + `966398a`, not
coder work. Coder-work diff = 4 modified files, +593/-21.)

### 2.2 Packaging (S7) — fresh temp venv, outside the repo

```text
$ python -m venv C:\Users\jmc53\AppData\Local\Temp\ca_schema1_venv_d48f4ba4
VENV_EXIT=0 ; venv python = 3.14.6

$ <venv>\Scripts\python.exe -m pip install -e "C:\Git\Corpus Architect[dev]"
...
Successfully built corpus-architect
Successfully installed ... corpus-architect-0.1.0 ... jsonschema-4.26.0 pyflakes-4.1.0 pytest-9.2.0
PIP_EXIT=0

$ <venv>\Scripts\pip.exe show corpus-architect
Name: corpus-architect / Version: 0.1.0 / Location: <venv>\Lib\site-packages
Requires:                       <- empty => ZERO runtime dependencies

$ <venv>\Scripts\python.exe -m pyflakes tests      # CI step replay
PYFLAKES_EXIT=0
$ <venv>\Scripts\python.exe -m pytest tests -q     # CI step replay
41 passed in 0.34s
PYTEST_EXIT=0
```

The editable install dropped `corpus_architect.egg-info/` into the repo root; I deleted it
after the check (build artifact, not a task file). The venv was deleted afterwards.

---

## 3. Per-criterion table

| Criterion | Verdict | Evidence (firsthand) |
|---|---|---|
| **S1** request `criteria` required, 4 closed check shapes | MET | `schemas/harvest_request.schema.json:8` (required list), `:125-191` (array `minItems:1`; item `additionalProperties:false`; `required ["id","description","check"]`; `id` pattern `^C-[0-9]{2,}$`; `description` `minLength:1`; `check.oneOf` = exactly 4 closed branches: `min_new_rows` integer >= 0, `max_dup_ratio` number 0..1, `require_providers` strings `minItems:1`, `min_test_pass_rate` number 0..1). Diff is **purely additive** — no pre-existing property touched, `acceptance` byte-unchanged, `$schema` draft 2020-12 and top-level `additionalProperties:false` unchanged. |
| **S2** verdict trio, outcome enum, `architect_decision` | MET | `schemas/attempt_record.schema.json:62` verdict required `["accepted","decided_at","confidence","criteria_results","approved_datasets"]`; `:68-73` confidence number 0..1; `:74-88` criteria_results `minItems:1`, closed items `required ["criterion_id","satisfied","evidence"]` = string/boolean/non-empty string; `:89-99` approved_datasets array of strings, pattern `^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$` (verbatim S2), **no** `minItems` (empty allowed); `:101` outcome enum = old 5 + `"pass-to-architect"`; `:103-113` optional top-level `architect_decision`, closed, `required ["decision","decided_at"]`, decision enum `["submit","return-for-archival"]`, optional `reason`. Diff purely additive. |
| **S3** CONTRACT.md dated decision records | MET | `:7` last-revised 2026-12-11; §9 item 3 keeps the 2026-12-10 PARTLY-RESOLVED prose and appends **RESOLVED 2026-12-11 (owner)**; §9b prose retained with a *(Superseded 2026-12-11 ...)* marker + a dated **Decision (owner, 2026-12-11)**; §9c **Decision (owner, 2026-12-11): option 2 adopted** (harvester verifier, sandboxing as design requirement, queued EXEC-1, criteria selection stays here); new **§9d** records all three decisions + the per-dataset approval in `qualified_dataset_key` spelling + the Dataset Historian "one cheap step" closure. Base prose `"What \"75%\" measures is still open"` **still present** (not deleted). Owner-attribution is real: `C:\Git\Dataset Harvester\qa_qc\cycle_log.md` contains the entry `## OWNER DECISION — the two §8.1 blockers resolved; next line queued — 2026-12-11` with Decisions 1/2/3 matching §9d verbatim in substance (read-only check). |
| **S4** HARVEST_HANDOFF.md updated | MET | `:7` last-revised 2026-12-11; §2 example has `criteria` (4 shapes) and now **one** query; §4 states the `acceptance` vs `criteria` relationship plainly; §4.1 documents evaluation, confidence arithmetic, the >=0.75 -> `pass-to-architect` flow and per-dataset approvals; §6 example is concrete and **validates** (proved by the shipped doc-pinning tests and independently by me — see §4.7). |
| **S5** semantic rules (a)–(f) documented | MET | `docs/HARVEST_HANDOFF.md` §4.1 "Protocol rules" — (a) coverage-exactly-once, (b) confidence = satisfied/declared, (c) `min_test_pass_rate` -> `satisfied:false` with unavailable-verifier evidence until EXEC-1, (d) gate routing, (e) `approved_datasets` from the returned package in qualified-key spelling, (f) `architect_decision` on the architect's ruling — plus the explicit note that (a)/(b)/(e) are protocol, not schema-expressible. **However**: the (d) wording is internally inconsistent and the shipped pin enforces only one of the two readings — see FAILURE 1. |
| **S6** tests + fixtures, >=10 negatives, semantic tests | MET (count/structure) — one semantic pin defective | `tests/test_schemas.py` + `tests/fixtures/valid_request.json` + `tests/fixtures/valid_attempt_record.json`; **41 tests collected**; **24 negative cases** (11 request + 13 record), each pinned to validator keyword **and** instance path — I re-verified the anchoring is real for **all 24** (§4.2); every handoff-enumerated negative is present; record's `handoff` embeds the valid request (`test_record_embeds_the_valid_request`); `Draft202012Validator` + pytest only, **no network** (`grep` for requests/urllib/http/socket -> none). Semantic test defect: rule (d) below-gate direction is unpinned -> FAILURE 2. |
| **S7** minimal `pyproject.toml` | MET | `pyproject.toml`: `name = "corpus-architect"`, `version 0.1.0`, `requires-python = ">=3.11"`, `dependencies = []`, `dev = ["pytest>=8","jsonschema>=4,<5","pyflakes>=3.2"]`, setuptools backend, `[tool.setuptools] packages = []` (schemas/tests are data). `pip install -e ".[dev]"` exit 0 in a fresh temp venv; `pip show` -> `Requires:` empty. |
| **S8** minimal `.github/workflows/ci.yml` | MET (ASSERTED on GHA) | `on: push / pull_request`; one job `validate`, `runs-on: ubuntu-latest`; `actions/checkout@v4`; `actions/setup-python@v5` with `python-version: "3.14"`; steps `pip install -e ".[dev]"` -> `python -m pyflakes tests` -> `python -m pytest tests -q`. No matrix, no extra network. Steps replayed locally in a clean 3.14 venv (install -> pyflakes exit 0 -> 41 passed). **GHA runner execution NOT RUN** (no push yet; out of scope per handoff §5.9). |
| **S9** scope, byte-identity, EOL | MET | Modified = the 2 schemas + `docs/CONTRACT.md` + `docs/HARVEST_HANDOFF.md`; new = `pyproject.toml`, `tests/test_schemas.py`, 2 fixtures, `.github/workflows/ci.yml`, the coder report. `README.md` / `LICENSE` / `.gitattributes` **sha256-identical** to `b8f8474` and absent from `git status`; `git diff --stat b8f8474 -- README.md LICENSE .gitattributes` -> `''`. **CR = 0** in all 10 new/modified text files, all UTF-8, no BOM, LF-terminated. No pre-existing test to weaken: `tests/` did not exist at `b8f8474` (`git ls-tree b8f8474` = 7 tracked files). Harvester repo `git -C "C:\Git\Dataset Harvester" status --porcelain` -> **0 lines** (HEAD `4342841`). |
| **S10** battery green | MET | `41 passed in 0.37s` (exit 0); `python -m pyflakes tests` silent (exit 0); `schemas compile` (exit 0). Verbatim above. |
---

## 4. Firsthand checks (handoff §5, items 1–10)

### 4.1 Item 1 — exact-shape audit of both schema diffs — PASS

I read both files in full and diffed them against `b8f8474`. **Both diffs are purely
additive** (`git diff b8f8474 -- schemas/`): no existing property was renamed, retyped,
re-described or removed; `acceptance`, `shape`, `search` (`maxItems:1` guard intact),
`sources`, `limits`, `license`, `workspace`, `measured`, `package`, `invocation`,
`generated`, `handoff` are byte-unchanged. Every S1/S2 shape element listed in §3 above
was verified field-by-field against the handoff text, including the verbatim
`approved_datasets` pattern and the exact `oneOf` branch set (4 branches, each
`additionalProperties:false` with its own `required`).

### 4.2 Item 2 — non-vacuity of the 24 negatives — PASS (with one nuance, see §4.5)

`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/probe_nonvacuity.out.txt` — for each of the 24
negatives: mutated doc vs EVOLVED schema (must reject) and vs BASE `b8f8474` schema.
Result: **24/24 rejected by the evolved schema, and for every one the expected validator
keyword + instance path was actually present** (`anchor-ok = True` for all 24).

Hand spot-check (>=5 required) — verbatim excerpts:

| negative | keyword @ path (evolved) | message |
|---|---|---|
| `missing_criteria` | `required @ []` | `'criteria' is a required property` |
| `missing_verdict_confidence` | `required @ ['verdict']` | `'confidence' is a required property` |
| `missing_verdict_criteria_results` | `required @ ['verdict']` | `'criteria_results' is a required property` |
| `missing_verdict_approved_datasets` | `required @ ['verdict']` | `'approved_datasets' is a required property` |
| `confidence_below_zero` | `minimum @ ['verdict','confidence']` | `-0.01 is less than the minimum of 0` |
| `confidence_above_one` | `maximum @ ['verdict','confidence']` | `1.01 is greater than the maximum of 1` |
| `unknown_check_type` | `oneOf @ ['criteria',0,'check']` | `{'type':'min_chat_rows','value':200} is not valid under any of the given schemas` |
| `malformed_criterion_id` | `pattern @ ['criteria',0,'id']` | `'C-1' does not match '^C-[0-9]{2,}$'` |
| `malformed_approved_dataset_id` | `pattern @ ['verdict','approved_datasets',0]` | `'nvidia python instruct' does not match '^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$'` |
| `unknown_architect_decision` | `enum @ ['architect_decision','decision']` | `'merge' is not one of ['submit','return-for-archival']` |
| `two_query_search` (pre-existing guard) | `maxItems @ ['search']` | `['python code','python exercises'] is too long` |
| `unknown_verifier` (pre-existing guard) | `enum @ ['shape','verifier']` | `'python_exec' is not one of [...]` |

**Nuance (not a defect, recorded for the auditor):** only `missing_criteria` is *accepted*
by the BASE request schema; the other 23 are also rejected by the base schema — but only
because the base schema rejects the whole evolved fixture (`'criteria' was unexpected` /
`'architect_decision' was unexpected`) as a *side effect*, not because of the mutation
under test. The correct base-vs-evolved comparison for a required-field negative is
therefore "pre-evolution shape + the mutation", which is exactly what §4.3 shows. The
`per_request_confidence_threshold` negative is rejected by both schemas (base and evolved)
— correct and desirable: it is a "must stay rejected" guard, not an evolution probe.

### 4.3 Item 3 — falsification both ways — PASS

```text
new valid REQUEST vs BASE request schema: additionalProperties @ [] :: Additional properties are not allowed ('criteria' was unexpected)
new valid RECORD  vs BASE record  schema: additionalProperties @ [] :: Additional properties are not allowed ('architect_decision' was unexpected)
new valid REQUEST vs EVOLVED request schema: ACCEPTED  (correct)
new valid RECORD  vs EVOLVED record  schema: ACCEPTED  (correct)
base-style RECORD (no verdict trio, no architect_decision, outcome "accept") vs EVOLVED: required @ ['verdict'] :: 'confidence' is a required property
base-style RECORD vs BASE record schema: ACCEPTED  (correct - the old shape was legal)
base-style REQUEST (no criteria)                          vs EVOLVED: required @ [] :: 'criteria' is a required property
base-style REQUEST                                         vs BASE  : ACCEPTED  (correct)
```

Base schemas were obtained with `git show b8f8474:schemas/...` into
`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/base_*.json` — **no `git stash`, no worktree
mutation of the task tree**.

### 4.4 Item 4 — mutation proof on COPIES — PASS (2 of 10 mutations uncaught -> FAILURE 2, FLAG 1)

Ten mutations, each applied to a **copy** under
`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/mutation_sandbox/<variant>/` (schemas/, tests/,
docs/ copied; the task tree was never written to). Each variant re-runs the task's own
suite. Raw: `probe_mutations.out.txt`.

| # | mutation | suite result |
|---|---|---|
| M1 | drop `criteria` from request `required` | **CAUGHT** — `test_request_negative_cases[missing_criteria]` failed (1 failed, 40 passed) |
| M2 | fixture `confidence` 0.75 -> 0.74 | **CAUGHT** — `test_confidence_equals_satisfied_fraction`, `test_gate_routes_records`, `test_record_fixture_sits_exactly_on_the_gate` failed (3 failed) |
| M3 | drop `confidence` from verdict `required` | **CAUGHT** — `test_request_negative_cases[missing_verdict_confidence]` failed |
| M4 | remove `pass-to-architect` from the outcome enum | **CAUGHT** — 4 tests failed (fixture + doc example + optional-variant + empty-approvals) |
| M5 | fixture C-04 `min_test_pass_rate` -> `satisfied:true` | **CAUGHT** — `test_min_test_pass_rate_never_silently_passes` + gate test failed |
| M6 | **invert the `<0.75` branch** of `test_gate_routes_records` to assert the wrong outcome | **NOT CAUGHT — 41 passed** -> **FAILURE 2** |
| M7 | invert the `>=0.75` branch (control) | **CAUGHT** — `test_gate_routes_records` failed |
| M8 | narrow `architect_decision.decision` enum to `["submit"]` | **NOT CAUGHT — 41 passed** -> FLAG 1 |
| M9 | widen `approved_datasets` pattern to `^.+$` | **CAUGHT** — `test_record_negative_cases[malformed_approved_dataset_id]` failed |
| M10 | relax `criteria.id` pattern to `^.+$` | **CAUGHT** — `test_request_negative_cases[malformed_criterion_id]` failed |

M1/M2/M3 are the "drop `criteria` from required" / "set confidence to 0.74" proofs the
handoff named; both are caught, for the right reason.

### 4.5 Item 5 — semantic rules (a)–(f) on fixtures AND doc-extracted examples — FAIL (rule (d))

`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/probe_semantics.out.txt`.

* **Doc extraction is real** — `_doc_example()` reads
  `docs/HARVEST_HANDOFF.md` at the heading anchors `## 2. The request`
  (char 829, jsonc block at 848) and `## 6. What this layer records per attempt`
  (char 10129, jsonc block at 10436), strips `//` and `/* */` comments, and parses JSON.
  It is **not** a copy of the fixture: doc record != fixture record (8 fields differ, see
  FLAG 2).
* **(a)** both records: declared `{C-01..C-04}` == reported `{C-01..C-04}` -> True.
* **(b)** both records: `confidence 0.75 == 3/4` -> True.
* **(c)** both records: C-04 `min_test_pass_rate` -> `satisfied=False`, evidence contains
  `EXEC-1` **and** the word *verifier*. Fixture evidence: *"Test-execution verifier
  unavailable (harvester task EXEC-1 not built); criterion cannot be proven, reported
  unsatisfied - it never silently passes."* Doc evidence: *"test-execution verifier
  unavailable (EXEC-1 not built); never silently passes (§4.1c)"*. **Never silently
  passes — confirmed on both.**
* **(d)** — **DEFECTIVE, see FAILURE 1 & 2.** The exact-0.75 boundary itself is pinned
  (`test_record_fixture_sits_exactly_on_the_gate`: confidence == 0.75 ->
  `pass-to-architect`; M2/M7 prove the branch is enforced). But: (i) both records sit at
  exactly 0.75, so the `<0.75` branch is exercised by **no** record and M6 proves a wrong
  implementation of it passes the whole suite; (ii) `docs/HARVEST_HANDOFF.md` §4.1
  contains two mutually inconsistent normative statements about terminal routes, and the
  shipped test enforces only one of them.
* **(e)** both records: every `approved_datasets` entry matches the qualified-key
  spelling (0 violations). *Membership* ("only datasets from the returned package") is
  **not** machine-checkable from the record — the schema has no field listing the
  returned package's datasets (FLAG 4).
* **(f)** both records carry `architect_decision` = `submit` with a non-empty
  `decided_at`, and the outcome is `pass-to-architect`. The vocabulary check uses a
  hard-coded set, not the schema enum -> FLAG 1.

### 4.6 Item 6 — S3 decision records; no per-request threshold field — PASS (one flag)

* Dated + attributed: `RESOLVED 2026-12-11 (owner)` (x1), `Decision (owner, 2026-12-11)`
  (x2), `### 9d.` (x1), `Superseded 2026-12-11` (x1), `option 2 adopted`,
  `qualified_dataset_key`, `one cheap step` — all present.
* **Superseded prose preserved, not deleted**: the base sentence
  `"What \"75%\" measures is still open"` is still in `docs/CONTRACT.md`; the base §9c
  prose is still there. Nothing was rewritten silently.
* **Owner attribution is real** (read-only check of
  `C:\Git\Dataset Harvester\qa_qc\cycle_log.md`): the entry
  `## OWNER DECISION — the two §8.1 blockers resolved; next line queued — 2026-12-11`
  exists and its Decisions 1/2/3 match §9d in substance (confidence = fraction of
  declared criteria satisfied, deterministic first, >=0.75 gate, submit |
  return-for-archival; harvester verifier with sandboxing as a design requirement,
  criteria selection stays with the Corpus Architect; per-dataset `approved_datasets` in
  `qualified_dataset_key` spelling closing the Historian's "one cheap step"). The coder's
  §7 "UNVERIFIED — owner-decision provenance" item is therefore **now verified**.
* **No per-request threshold field anywhere**: `grep -i threshold` over both schemas ->
  **no hits**; `confidence_threshold` absent from both schemas; the doc states "the gate
  is an owner rule, not a tunable" and the negative `per_request_confidence_threshold`
  proves a stray field is rejected.

### 4.7 Item 7 — S4/S5 docs; doc examples are machine-validated — PASS

* §2 example: has `criteria` (4 shapes) and **one** `search` query -> parses and validates
  against the evolved request schema (shipped test + my own independent validation).
* §4.1 documents (a)–(f) and the `acceptance`-vs-`criteria` relationship is stated plainly
  at §4 ("`acceptance` stays for compatibility ... `criteria` is the requirement-level
  acceptance definition ... Where the two overlap, `criteria` is authoritative").
* §6 example: fully concrete (no `[...]`, no `"..."`, no `/* §2 as issued */`), parses, and
  **validates**; its `handoff` is byte-equal to the §2 example (the shipped test asserts
  this, and I re-verified it independently: `doc record['handoff'] == doc request` -> True).
* Deviation 1 (§2 two queries -> one) and deviation 2 (§6 placeholders -> concrete) are
  **minimal and intent-preserving**; see §7.

### 4.8 Item 8 — deviation ruling — ACCEPT / ACCEPT

* **Deviation 1 (§2 `search` reduced to one query).** Verified against the base doc: the
  base §2 example carried `"search": ["python code", "python functions"]` while the
  **pre-existing** schema guard is `search.maxItems: 1` — the base example violated its own
  schema, and the base §3.1 already resolved the issue ("one request = one query"). The
  §3.1 pointer sentence was updated in the same breath to stay truthful ("why §2 carries a
  single-element `search` array — resolved here: **one request = one query**"). Minimal,
  intent-preserving, documentation-only. **ACCEPT.**
* **Deviation 2 (§6 example made concrete).** Verified against the base doc: the base §6
  block contained `"handoff": { /* §2 as issued, verbatim */ }`, `"config": "..."`,
  `"argv": [...]`, `"started": "..."` — unparseable as JSON, so it could not "validate
  against the new schema" as S4 requires. The replacement embeds the verbatim §2 request
  and real values. Documentation-only. **ACCEPT.**
* Deviation 3 (doc-pinning by heading anchor) is the mechanism that makes S4's
  "machine-validatable" requirement enforceable. Intentional drift prevention, as
  adjudicated by the architect. **ACCEPT**, with the note that it makes
  `## 2. The request` and `## 6. What this layer records per attempt` load-bearing
  (renaming them breaks the suite loudly — intended).

### 4.9 Item 9 — packaging + CI replay — PASS (GHA execution ASSERTED)

See §2.2. `pip install -e ".[dev]"` exit 0 in a fresh temp venv outside the repo; zero
runtime dependencies (`pip show` -> `Requires:` empty); the three CI steps replay in that
venv in order (install -> `python -m pyflakes tests` exit 0 -> `python -m pytest tests -q`
-> 41 passed). The workflow file itself matches the replayed sequence exactly, including
`python-version: "3.14"` and `pyflakes` being present in the dev extra (S8 requirement).

### 4.10 Item 10 — truthfulness sweep of the ENTIRE diff — FAIL (one doc sentence), flags for the rest

I read the complete diff of all four modified files and all new files line by line.

* **Fixture arithmetic — consistent.** `241 + 71 = 312` (matches `measured.new_rows`);
  `68 / (68 + 312) = 0.178947 -> 0.179` (the C-02 evidence string) and `0.179 <= 0.5`;
  `3 / 4 = 0.75` = `verdict.confidence` = the gate exactly; `312 >= 200` (C-01);
  `measured.providers = ["huggingface","kaggle"]` contains C-03 `require_providers`;
  satisfied count = 3 of 4.
* **Manifest vocabulary in the new §4.1 evaluation table is not invented** — `train_rows`,
  `eval_rows`, `duplicates_skipped`, `duplicate_sources`, provenance `provider` all
  already appear in the **base** `docs/HARVEST_HANDOFF.md` §4 mapping.
* **`min_test_pass_rate` row** — "executed-test pass rate — **no verifier produces this
  yet**" is consistent with §9c/§9d (EXEC-1 queued, not built).
* **Rule (c) claim** — the doc's §4.1 and the schemas' descriptions both say a
  `min_test_pass_rate` criterion is `satisfied:false` until EXEC-1 lands. The shipped test
  pins exactly that on both records.
* **One doc sentence is contradicted by the shipped code -> FAILURE 1** (see §7).
* **"A machine-readable mirror lives in `tests/fixtures/valid_attempt_record.json`"** —
  the fixture is **not** a mirror of the §6 doc example (they differ in `request_id`,
  `category`, `intent`, `search`, `sources`, `measured.providers`,
  `approved_datasets` (1 vs 2), `generated`, `invocation`, `package`, `verdict.reason`
  and all timestamps). -> FLAG 2.
* **CONTRACT.md §9b residue** — "No confidence figure exists anywhere in the chain today:"
  survives *below* the *(Superseded 2026-12-11 ...)* marker and is now false (the verdict
  carries `confidence`). The marker unambiguously covers the preceding sentence only.
  History-preservation is required by S3, so this is a placement/labeling defect, not a
  deletion defect. -> FLAG 3.
* **All other new sentences** (dated decisions, §9d decision list, §4.1 formula, §6
  closing paragraph, §7.3 note, both schema `description` strings, the CI/pyproject
  files) are true and consistent with the schemas and with the owner decision recorded in
  the harvester cycle log.
---

## 5. Scope / byte-identity / EOL / coverage

**Scope.** `git status --porcelain -uall` minus my own evidence dir =
4 modified (`docs/CONTRACT.md`, `docs/HARVEST_HANDOFF.md`,
`schemas/attempt_record.schema.json`, `schemas/harvest_request.schema.json`) and
8 untracked (`.github/workflows/ci.yml`, `pyproject.toml`,
`qa_qc/reports/CA-SCHEMA-1_iter1_coder.md`, `tests/test_schemas.py`,
`tests/fixtures/valid_request.json`, `tests/fixtures/valid_attempt_record.json`, and 2
`tests/__pycache__/*.pyc` build artifacts — see FLAG 5). Exactly the declared S9 set. No
scope drift. `git diff --stat b8f8474` also shows the two `handoffs/*.md` rows, which are
the architect's issue commits (`ed53855`, `966398a`), not coder work.

**Byte-identity.** `README.md`, `LICENSE`, `.gitattributes` — sha256 identical to
`b8f8474` and absent from `git status`; `git diff --stat b8f8474 -- README.md LICENSE
.gitattributes` -> `''`. (Pre-existing note: `LICENSE` carries 201 CR bytes — unchanged
from base and covered by `.gitattributes` `* -text`; not a violation, and not a file this
task touched.)

**EOL.** CR byte-scan (`read_bytes().count(b"\r")`) over all 10 new/modified text files:

```text
schemas/harvest_request.schema.json     7941 bytes  CR=0  utf8 ok  BOM no  LF-end yes
schemas/attempt_record.schema.json       4903 bytes  CR=0  utf8 ok  BOM no  LF-end yes
docs/CONTRACT.md                        16987 bytes  CR=0  utf8 ok  BOM no  LF-end yes
docs/HARVEST_HANDOFF.md                 15725 bytes  CR=0  utf8 ok  BOM no  LF-end yes
pyproject.toml                            504 bytes  CR=0  utf8 ok  BOM no  LF-end yes
tests/test_schemas.py                   12357 bytes  CR=0  utf8 ok  BOM no  LF-end yes
tests/fixtures/valid_request.json        1779 bytes  CR=0  utf8 ok  BOM no  LF-end yes
tests/fixtures/valid_attempt_record.json 4397 bytes  CR=0  utf8 ok  BOM no  LF-end yes
.github/workflows/ci.yml                  416 bytes  CR=0  utf8 ok  BOM no  LF-end yes
qa_qc/reports/CA-SCHEMA-1_iter1_coder.md 18345 bytes  CR=0  utf8 ok  BOM no  LF-end yes
```

**Coverage.** 41 tests collected — 8 positive/doc-pinned + 24 negative (11 request +
13 record) + 9 semantic; the coder's claimed breakdown (6 + 2 + 24 + 9) reconciles to 41.
No pre-existing test could be weakened: `tests/` did not exist at `b8f8474`. No `skip`,
`xfail`, or try/except-swallow in the new test module.

**No probe-specific special-casing.** The doc-pinning tests read the real markdown
(fence located by heading anchor, comments stripped, JSON parsed) — no fixture copy is
used as a stand-in for the doc; and the fixture is independently validated. The semantic
tests run over `_all_valid_records() = [VALID_RECORD, _doc_example(RECORD_HEADING)]`, so
both the fixture and the doc example are checked by the same assertions.

**Harvester repo untouched (read-only).** `git -C "C:\Git\Dataset Harvester" status
--porcelain` -> **0 lines**; HEAD `4342841`. No write, no `git add`, no checkout.

---

## 6. Falsification results (summary)

| Direction | Result |
|---|---|
| new valid request -> BASE `b8f8474` schema | **REJECTED** (`'criteria' was unexpected`) |
| new valid record -> BASE `b8f8474` schema | **REJECTED** (`'architect_decision' was unexpected`) |
| new valid request/record -> EVOLVED schemas | **ACCEPTED** |
| base-style request (no `criteria`) -> EVOLVED | **REJECTED** (`'criteria' is a required property`) |
| base-style record (no verdict trio) -> EVOLVED | **REJECTED** (`'confidence' is a required property`) |
| base-style request/record -> BASE | **ACCEPTED** (old shape was legal) |
| 24/24 negatives -> EVOLVED | **REJECTED** with the expected keyword **and** path |

---

## 7. Failures

### FAILURE 1 — Rule (d) is stated twice, incompatibly, in `docs/HARVEST_HANDOFF.md` §4.1, and the shipped pin enforces only one of the two readings (one of the two canonical sentences is false)

**Evidence.**

`docs/HARVEST_HANDOFF.md` §4.1, *Gate routing* (new prose in this task — the sentence
does **not** exist in the base `b8f8474` doc):

```text
confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
                                                          submit | return-for-archival
confidence <  0.75  ->  refine or request-more
```

```text
`exhausted` and `blocked` remain terminal routes regardless of confidence.
```

and, in the same subsection, rule (d):

```text
- **(d)** confidence >= 0.75 routes the outcome to `pass-to-architect`; below,
  refine/request-more (exhausted/blocked stay terminal);
```

`tests/test_schemas.py:261-267` (the only enforcement of rule (d)):

```python
def test_gate_routes_records() -> None:
    for record in _all_valid_records():
        confidence = record["verdict"]["confidence"]
        if confidence >= CONFIDENCE_GATE:
            assert record["outcome"] == "pass-to-architect"  # rule (d)
        else:
            assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}
```

The `>= 0.75` branch has **no terminal-route exception**, so the shipped suite rejects a
record that §4.1 explicitly permits. My probe (`probe_semantics.out.txt`, section S4)
demonstrates it on both records:

```text
FIXTURE valid_attempt_record.json: outcome='exhausted' at confidence 0.75 -> schema accepts: True; test_gate_routes_records would: FAIL
DOC  HARVEST_HANDOFF.md section 6: outcome='exhausted' at confidence 0.75 -> schema accepts: True; test_gate_routes_records would: FAIL
```

Both statements are current, normative, and carry no supersession marker, so they cannot
both be true: either "`exhausted` and `blocked` remain terminal routes **regardless of
confidence**" is false, or the gate arrow "`confidence >= 0.75 -> outcome
"pass-to-architect"`" is false. §4.1 additionally claims these rules are "pinned by the
semantic tests in `tests/test_schemas.py` where testable" — for this edge the pin
contradicts the prose it claims to pin.

**Why this is a failure, not a flag.** A canonical contract sentence is false with respect
to the code shipped by the same task; a record produced by following the doc is rejected
by the repo's own test suite. QAQC handoff §6 lists "a canonical doc/comment sentence is
false" and "a semantic rule is untested or wrongly tested" as FAIL conditions.

**Required change (acceptance-testable).** Reconcile §4.1 and the pin so exactly one
rule is stated and enforced. Either

* **(A) terminal routes win** — keep "regardless of confidence" in §4.1 and change
  `test_gate_routes_records` so that, when `confidence >= CONFIDENCE_GATE`,
  `outcome` may be `{"pass-to-architect", "exhausted", "blocked"}`; or
* **(B) the gate wins** — delete/qualify "regardless of confidence" in §4.1 so the
  terminal-route exception is explicitly scoped to the below-gate branch, matching the
  current assertion.

*Acceptance test:* a record with `verdict.confidence = 0.75` and
`verdict.outcome = "exhausted"` must be accepted by `test_gate_routes_records`, **or**
`docs/HARVEST_HANDOFF.md` §4.1 must no longer assert that terminal routes apply
"regardless of confidence". Whichever branch is chosen, the doc sentence and the
assertion must state the same rule.

### FAILURE 2 — Rule (d)'s below-gate direction ("confidence < 0.75 -> refine / request-more") has no data coverage: a deliberately wrong implementation of it passes the entire suite

**Evidence.** Both records in the suite — the fixture
(`tests/fixtures/valid_attempt_record.json`) and the doc-extracted §6 example — sit at
**exactly** `confidence = 0.75`, i.e. on the `>=` side of the gate:

```text
FIXTURE valid_attempt_record.json: confidence=0.75  >= gate? True  branch exercised = GE
DOC  HARVEST_HANDOFF.md section 6: confidence=0.75  >= gate? True  branch exercised = GE
=> the 'confidence < 0.75' branch of test_gate_routes_records is exercised by NO record.
```

Mutation **M6** (applied to a **copy** at
`qa_qc/reports/CA-SCHEMA-1_iter1_evidence/mutation_sandbox/M6_invert_below_gate_branch/`;
the task tree was never written to) replaced the below-gate assertion with a deliberately
wrong one:

```python
assert record["outcome"] == "pass-to-architect"  # MUTATED (wrong)
```

Result:

```text
VARIANT M6_invert_below_gate_branch: test copy: below-gate branch asserts the WRONG outcome
  exit=0  summary: 41 passed in 0.38s
  (no failures -> the mutation was NOT caught -> that behaviour is unpinned)
```

The control mutation **M7** (same operation on the `>=` branch) *is* caught
(`test_gate_routes_records` failed) — so the suite's gate coverage is one-sided: it proves
the above-gate direction and proves nothing about the below-gate direction. This is the
common case in practice (a failed attempt routes to refine / request-more), and S5/§4.1
state it as a rule.

**Required change (acceptance-testable).** Add at least one record that sits **below** the
gate — a fixture and/or a doc example with `verdict.confidence < 0.75` and
`verdict.outcome` in `{"refine", "request-more"}` — and assert the below-gate routing on
it (the existing `else` branch will then fire on real data).
*Acceptance test:* re-running mutation M6 (below-gate branch inverted to assert
`"pass-to-architect"`) must then make the suite **fail**, and the suite must stay green
with the honest assertion.

---

## 8. Open flags for the next role (non-blocking)

1. **`return-for-archival` is never exercised.** Mutation **M8** narrowed
   `architect_decision.decision`'s enum to `["submit"]` and the suite still reported
   `41 passed`. The schema does carry the full S2 vocabulary
   (`["submit","return-for-archival"]`), and `test_architect_decision_uses_owner_vocabulary`
   checks against a *hard-coded* set, not the schema enum. Suggested (not required): add a
   negative or a second record using `return-for-archival`, or assert the schema enum
   directly.
2. **"A machine-readable mirror lives in `tests/fixtures/valid_attempt_record.json`"**
   (`docs/HARVEST_HANDOFF.md` §6) — the fixture is a *sibling variant*, not a mirror:
   `request_id`, `category`, `intent`, `search`, `sources`, `measured.providers`,
   `approved_datasets` (1 vs 2), `generated`, `invocation`, `package`, `verdict.reason`
   and all timestamps differ. Suggested rewording: "A machine-readable companion example
   lives in ...".
3. **CONTRACT.md §9b residue.** The *(Superseded 2026-12-11 — resolved, see the decision
   below and §9d.)* marker sits between "**What "75%" measures is still open**..." and the
   following sentence "No confidence figure exists anywhere in the chain today:", which is
   now false (the verdict carries `confidence`). S3 forbids deleting the history, so the
   fix is to extend the marker over the whole paragraph (or date the sentence "as of
   2026-12-10").
4. **Rule (e) membership is not machine-checkable.** The attempt-record schema carries no
   list of the returned package's datasets, so "may only name datasets from the returned
   package" cannot be verified from a record; only the *spelling* half is pinned
   (`test_approved_datasets_use_qualified_key_spelling`). The §6 doc example's comment
   "from this package only (§4.1e)" therefore asserts something the example does not
   contain. A future schema revision could carry the package's dataset list to close this.
5. **`__pycache__` shows as untracked.** `.gitattributes` lists `__pycache__/` and
   `*.py[cod]`, but `.gitattributes` carries *attributes*, not ignore rules — there is no
   `.gitignore`, so `tests/__pycache__/*.pyc` appears as untracked after any pytest run.
   The files present at dispatch were produced by the architect's own battery run; the
   coder deleted their equivalents. Build artifact only, not scope drift — but a
   `.gitignore` would stop it polluting `git status`.
6. **`acceptance` and `criteria` carry the same thresholds** (200 / 0.5 / huggingface) in
   both the §6 doc example and the fixture, with nothing asserting they agree. The doc
   says "`criteria` is authoritative", so drift is by design, but the examples invite a
   reader to believe the two must match.
7. **§4.1's enumeration "JSON Schema cannot express the cross-field rules (a), (b),
   (e)"** omits (d) and (f), which are equally not schema-expressible (the schema does not
   enforce confidence->outcome routing, nor that `architect_decision` implies
   `pass-to-architect`). Inherited verbatim from the handoff's own wording (S5).
8. **`approved_datasets` pattern is S2-verbatim** and therefore cannot enforce a
   lowercase HF `org/name` nor reject a namespaced `HF:org/name`. Correct as specified
   (S2 gives the pattern literally); tightening is a future schema-version call, as the
   coder already disclosed.
9. **CI on a GitHub-hosted runner** — ASSERTED, not executed (no push). The three steps
   were replayed locally in a clean Python 3.14 venv (§2.2).
---

## 9. === HANDOFF RETURN ===

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: 966398a
TREE_AT_RETURN: 4 modified, 8 untracked (excludes qa_qc/reports/CA-SCHEMA-1_iter1_evidence/; the 8 = 5 declared new files + coder report + 2 tests/__pycache__/*.pyc artifacts)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_qa.md
BATTERY:
  pytest:           PASS 41 passed in 0.37s
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  scope:            CLEAN (declared set only; 2 pytest .pyc artifacts flagged)
  byte-identity:    CLEAN (README.md/LICENSE/.gitattributes sha256-identical to b8f8474)
  eol:              CLEAN (CR=0 in 10/10 new/modified text files)
CRITERIA:
  S1  MET — request schema:8,125-191; criteria required, 4 closed oneOf branches, id ^C-[0-9]{2,}$; diff purely additive
  S2  MET — attempt_record:62-113; verdict trio required, +pass-to-architect, optional architect_decision (submit|return-for-archival)
  S3  MET — CONTRACT.md §9 item 3 / §9b / §9c / §9d dated+attributed; superseded prose preserved; owner entry verified in the harvester cycle_log
  S4  MET — HARVEST_HANDOFF §2 criteria (one query), §4 acceptance-vs-criteria, §4.1 protocol, §6 example validates
  S5  MET as documentation — rules (a)-(f) present; the (d) wording is internally inconsistent and its pin enforces only one reading (FAILURE 1)
  S6  MET in count/structure — 41 tests, 24 keyword+path-pinned negatives (all verified non-vacuous), fixtures valid, no network; rule (d) below-gate direction unpinned (FAILURE 2)
  S7  MET — pyproject.toml (no runtime deps, dev extras, packages=[]); pip install -e ".[dev]" exit 0 in a fresh temp venv, Requires: empty
  S8  MET (GHA execution ASSERTED) — ci.yml single job, Python 3.14, install -> pyflakes -> pytest; steps replayed in a clean 3.14 venv
  S9  MET — scope = declared set; README/LICENSE/.gitattributes byte-identical; CR=0 in 10/10; harvester repo 0 lines dirty
  S10 MET — 41 passed (exit 0); pyflakes exit 0; "schemas compile" exit 0
FIRSTHAND:
  - 1 schema shape audit      PASS — both diffs purely additive; every S1/S2 element verified field-by-field
  - 2 non-vacuity of negatives PASS — 24/24 rejected with expected keyword AND path; missing_criteria valid under base; 12 hand spot-checks quoted
  - 3 falsification both ways PASS — new fixtures REJECTED by b8f8474 schemas; base-style docs REJECTED by evolved; base-style ACCEPTED by base
  - 4 mutation proof (copies)  FAIL — 10 mutations; M1/M2/M3/M4/M5/M7/M9/M10 caught, M6 NOT caught (FAILURE 2), M8 NOT caught (FLAG 1)
  - 5 semantic rules (a)-(f)   FAIL — (a)(b)(c)(e)(f) verified on fixture AND doc example incl. exact-0.75; (d) defective (FAILURES 1+2)
  - 6 S3 decision records      PASS — dated+attributed, history preserved, no per-request threshold field anywhere
  - 7 S4/S5 docs               PASS — doc fences extracted for real (char 829/10129), both validate; deviations minimal
  - 8 deviation ruling         PASS — deviations 1 and 2 minimal, intent-preserving, doc-only (ACCEPT/ACCEPT)
  - 9 packaging + CI replay    PASS — fresh temp venv install exit 0, 3 CI steps replay green; GHA runner NOT RUN (no push)
  - 10 truthfulness sweep      FAIL — fixture arithmetic and manifest vocabulary all true; one canonical §4.1 sentence contradicted by the shipped pin (FAILURE 1); "mirror" wording inaccurate (FLAG 2)
DISPOSITIONS:
  - deviations 1/2  ACCEPT — deviation 1: base §2 example violated the pre-existing search maxItems:1 guard and base §3.1 already mandated one query; deviation 2: base §6 placeholders were unparseable JSON, so "the §6 example validates" (S4) was impossible without them; both documentation-only, intent-preserving, and now machine-validated
FLAGS_FOR_AUDITOR:
  - "return-for-archival" never exercised (M8 uncaught) — schema carries the full vocabulary, no test pins it
  - "A machine-readable mirror lives in tests/fixtures/valid_attempt_record.json" — the fixture is a sibling variant (8 fields differ), not a mirror
  - CONTRACT.md §9b: the superseded marker does not cover the surviving sentence "No confidence figure exists anywhere in the chain today:" (now false); history must not be deleted, so extend the marker instead
  - rule (e) package-membership is not machine-checkable — the record schema carries no package dataset list
  - .gitattributes lists __pycache__/ but .gitattributes cannot ignore; no .gitignore, so tests/__pycache__/*.pyc shows as untracked after any pytest run
  - acceptance and criteria carry identical thresholds in both examples with nothing asserting agreement (criteria authoritative by design)
  - §4.1's "cannot express (a),(b),(e)" enumeration omits (d) and (f) (inherited from the handoff wording)
  - approved_datasets pattern is S2-verbatim and cannot enforce lowercase HF ids (correct as specified; future schema-version call)
  - CI on ubuntu-latest — ASSERTED (not executed; no push)
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (steps replayed locally in a clean Python 3.14 venv; no push yet)
VERDICT: FAIL
=== END RETURN ===