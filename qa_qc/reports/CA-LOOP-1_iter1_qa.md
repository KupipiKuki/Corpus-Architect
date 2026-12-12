# CA-LOOP-1 iteration 1 — QAQC report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop), P1–P12 |
| Role | QAQC (MiniMax M3.1 Flash; coder: Qwen3.8 Flash) — independent pass #1 |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `6a39d8c` (design record) |
| HEAD at return | `8b9d77f` (handoff commit; **no commit made by me**) |
| Tree at return | 4 modified + 21 untracked (11 of them task files; 10 are QAQC evidence incl. this report) |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, jsonschema 4.26.0, PyYAML 6.0.3 |
| Harvester reference | `C:\Git\Dataset Harvester` @ `aa8ba9a` — **UNTOUCHED** (verified clean before and after every run) |
| Evidence | `qa_qc/reports/CA-LOOP-1_iter1_qa_evidence/` (4 probe scripts + 5 captured outputs) |

Binding inputs read in full: `handoffs/CA-LOOP-1_qaqc_handoff.md` (§1–§7),
`handoffs/CA-LOOP-1_coder_handoff.md` (P1–P12, D1–D6),
`docs/DESIGN_CLI_WRAPPER_V1.md` (§1–§8), `docs/HARVEST_HANDOFF.md` (§4.1, §6),
`docs/CONTRACT.md` (§7, §9b/§9d), both schemas, and the coder report
`qa_qc/reports/CA-LOOP-1_iter1_coder.md` (reproduced verbatim in the QAQC handoff §3).

**Nothing in the task tree was modified by me.** All my writes are under
`qa_qc/reports/CA-LOOP-1_iter1_qa_evidence/` and this report. The harvester repo
was only ever read or invoked with a config/state DB pointing into the approved
opencode temp scratch.

---

## 2. Mandatory battery (observed by me)

```text
$ python -m pytest tests -q
115 passed in 10.57s                                      exit=0

$ python -m pyflakes corpus_architect tests
(no output)                                               exit=0

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile                                            exit=0

$ python -m corpus_architect --help
usage: corpus-architect [-h] [--version] {run,validate} ...   exit=0
    run           execute one harvest attempt
    validate      validate + full-match-check a harvest request (no harvester invocation)

$ python -m corpus_architect validate --request tests/fixtures/valid_request.json
request OK: REQ-2026-12-11-001                           exit=0

$ git status --porcelain
 M .github/workflows/ci.yml
 M pyproject.toml
 M schemas/harvest_request.schema.json
 M tests/test_schemas.py
?? corpus_architect/{__init__,__main__,cli,configgen,errors,evaluate,loop,request,runner}.py
?? tests/test_cli_wrapper.py
?? qa_qc/reports/CA-LOOP-1_iter1_coder.md
(+ qa_qc/reports/CA-LOOP-1_iter1_qa_evidence/* and this report — QAQC evidence only)

$ git -C "C:\Git\Dataset Harvester" status --porcelain
warning: untracked cache is disabled on this system or location      (no entries = CLEAN)
$ git -C "C:\Git\Dataset Harvester" rev-parse --short HEAD
aa8ba9a
```

| Battery item | Result |
|---|---|
| pytest | **PASS** — 115 passed, 0 failed, **0 skipped** |
| pyflakes (package + tests) | **PASS** — exit 0, zero findings |
| schemas compile | **PASS** — both Draft 2020-12 schemas check |
| cli help | **PASS** — exit 0, `run` + `validate` subcommands |
| validate | **PASS** — exit 0 on the fixture request |
| harvester-untouched | **PASS** — clean @ `aa8ba9a` (no diff, no untracked) |
| scope | **CLEAN** — 4 modified + 11 new task files, exactly the handoff's expected set |
| byte-identity | **CLEAN** — every fenced file byte-identical to `6a39d8c` |
| eol | **CLEAN** for the task file set (see §5 for the pre-existing `LICENSE` CR bytes) |
| orphans / temp | **CLEAN** — 0 orphan python processes; my scratch dirs and the git worktree removed |

Test collection counts (the "+52 new" claim): `test_cli_wrapper.py` = **50**
(all new), `test_schemas.py` = **65** (63 baseline + 2 new) → **115** total.

---

## 3. Firsthand checks (handoff §5, items 1–11)

### 3.1 Item 1 — P1/P2 package + validate + id normalization — **PASS**

- `python -m corpus_architect --help` → exit 0; `pyproject.toml` declares
  `[project.scripts] corpus-architect = "corpus_architect.cli:main"` and
  `packages = ["corpus_architect"]`; deps `jsonschema>=4,<5`, `PyYAML>=6`.
- **My own padded-id probe** (independent fake harvester, `qa_qc/…/probe_e2e.py`):
  a request whose `request_id` is `"REQ-2026-12-11-001\n"` is **accepted by the
  JSON schema** (the documented jsonschema `$` artifact — `jsonschema valid=True`)
  and **rejected by the wrapper**: `run` → `exit 1`,
  `error: request_id 'REQ-2026-12-11-001\n' is not a full-match CA request id
  (pattern ^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$); padded ids are rejected,
  never issued (ID-LOCKSTEP-1)`; **no `attempts/` workspace created**, **no
  harvester invocation** (rail log empty), no traceback. `validate` → exit 1 too.
- Invalid request (`shape.verifier = "python_exec"`) → `run` exit 1, bounded
  single-line `error: harvest_request failed schema validation: shape/verifier:
  'python_exec' is not one of [...]`, no workspace, no invocation.
- `request.py:98` enforces `re.fullmatch` on the CA pattern; the error is
  bounded and the id is never issued.

### 3.2 Item 2 — P3 config generation (exact harvester keys) — **PASS**

- `qa_qc/…/probe_real_harvester.py` imports the **real** harvester reference
  (in the probe only) and runs its real `validate_config` on a config the
  wrapper generated: **accepted** (no exception).
- The wrapper's mirrors are equal to the real registries at `aa8ba9a`:
  `CONFIG_HARVESTER_KEYS` (real `:9528-9541`, 10 keys), `CONFIG_CATEGORY_KEYS`
  (real `:9543`), `CONFIG_LOCAL_LLM_KEYS` (real `:9542`),
  `ACTION_LEVERS == frozenset(hv._ACTION_LEVERS)` (real `:10275`).
- Generated config (my e2e): top level exactly `{harvester, categories}`;
  `harvester` block exactly `{top_k, max_samples_per_dataset, eval_holdout_ratio,
  output_dir, state_db, license_allowlist, license_missing_policy, local_llm}`;
  **one** category named by `request.category`; `search_query` = the single
  `search` element (`"python exercises"`); `modality/seq_len/verifier` from
  `shape`; `output_dir`/`state_db` under the attempt dir; `local_llm` =
  `{model, base_url, api_key}` resolved from the `CA_LLM_*` env fallback
  (D3) and, in a second run, from a `--llm-config` file (the file wins).
- Optional `kaggle_pins.yaml` / `discovery.yaml` are written **only** when the
  request carries them (absent → `generated.kaggle_config`/`discovery_config`
  are `null` and no file exists).
- **The reference-tree test genuinely executed**: `pytest -v` shows
  `tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config PASSED`
  (not skipped). Its skipif is `not HARVESTER_REFERENCE.is_file()` — CI-only in
  practice (the path does not exist on a CI runner).

### 3.3 Item 3 — P4/P5 orchestration, retry, exit codes — **PASS**

My own e2e (`probe_e2e.py`, an **independently written** fake harvester, not the
coder's `FAKE_SRC`) drove the CLI as a subprocess:

- **FOUR separate invocations**, in order: `open-request → harvest →
  export-check → clear-request`; **≤ 1 action lever per invocation**
  (lever counts `[1, 0, 1, 1]`); the harvest argv carries
  `--config <generated> --category python-exercises --timeout 600 --workers 1
  [--kaggle-config …] [--discovery-config …]` and **no** action lever.
- The real harvester confirms the rail is mandatory: two levers in one call →
  `rc=1` (LEVER-GUARD-1); a harvest knob beside an action lever → `rc=1`.
- **exit 2**: harvest exits `[2,2,2]` → exactly **3** harvest invocations, **no**
  export-check, `outcome=blocked`, `accepted=false`, `confidence=0.0`, the
  record's decisive `invocation.exit_code = 2`, every criterion unsatisfied,
  tombstone cleared, record still schema-valid, CLI exit 0. `[2,0]` → 2
  harvests, not blocked. Exit 2 never becomes a verdict.
- **exit 1** → `outcome=blocked`, no export-check, tombstone cleared, CLI exit 0.
- **export exit 3** → collected, not fatal: 4 phases, run continues,
  `accepted=true` (REVIEW is owner-resolved, D6), the REVIEW dataset is
  **excluded** from approvals and surfaced in `lessons_learned.jsonl`.
- argv + exit_code + timing recorded: `invocations.json` holds all four
  entries with `phase/argv/exit_code/started/elapsed_s`; `started` is ISO-8601
  UTC `Z`, `elapsed_s` is a float.

### 3.4 Item 4 — P6 measurement vs a canned manifest — **PASS**

Canned manifest `train_rows 240, eval_rows 72, duplicates_skipped 68,
duplicate_sources {huggingface: 68, kaggle: 0}` →
`measured = {"new_rows": 312, "dup_ratio": 0.17894736842105263, "providers": ["huggingface"]}`.
Hand-computed: `240+72 = 312` ✓; `68/(68+312) = 0.178947…` ✓; providers = the
**nonzero** `duplicate_sources` keys only (`kaggle: 0` excluded) ✓.
Zero denominator → `dup_ratio = null`, `new_rows = 0` ✓.
(Verified against the real harvester's manifest semantics: `train_rows`/`eval_rows`
are incremented once per saved record — `gemma_dataset_harvester.py:9127`.)

### 3.5 Item 5 — P7 criteria (rule a/b/c + the io_exec stats path) — **PASS**

- **rule (a)**: `criteria_results` = `['C-01','C-02','C-03','C-04']` — every
  declared criterion exactly once, in order (4/4).
- **rule (b)**: `confidence = satisfied/declared` — 4/4 → `1.0`; 3/4 → `0.75`;
  1/4 → `0.25`, each recomputed independently.
- **rule (c)**: with `shape.verifier = python_ast_exec`, C-04 is
  `satisfied: false` with evidence
  `test-execution verifier unavailable: shape.verifier is python_ast_exec, not
  python_io_exec (the EXEC-1 executor); never silently passes (§4.1c)`;
  with `python_io_exec` but **no** `executed_test_stats` →
  `executed_test_stats absent: … never silently passes (§4.1c)`.
- **io_exec stats path**: `18/20` ≥ 0.9 → satisfied with evidence
  `manifest executed_test_stats: 18/20 records_passed/records_attempted = 0.9 >= 0.9`;
  aggregation is category-scoped (a third-category dataset is not counted).
- Every criterion result carries a non-empty evidence string citing the
  manifest numbers.

### 3.6 Item 6 — P8 verdict / routing / approvals — **PASS**

- **Boundary**: 3/4 → `confidence == 0.75` exactly → `outcome = pass-to-architect`,
  `accepted = true`. Below the gate → `request-more` (tombstone left OPEN).
  Source exhaustion (`yield_exhausted 3`, `new_rows 0`) → `exhausted` (terminal).
  Harvest failure → `blocked` (terminal).
- **Accepted formula**: `accepted = (confidence >= 0.75 AND mechanical-pass)`.
  A BLOCKED export contributor at confidence 1.0 → `accepted=false`; view
  failures → `accepted=false`; a **missing** export report → mechanical-pass
  false (cannot clear the pass).
- **D1 approvals**: only `HARVESTED` + `records_saved > 0` + export verdict
  `ALLOWED` is approved (`["org/allowed"]`); `REVIEW`/`BLOCKED`/`HARVESTED_EMPTY`
  excluded, and the excluded REVIEW/BLOCKED datasets are surfaced in
  `lessons_learned.jsonl` with reasons.
- `architect_decision` is **absent** from the record (v1 never sets it);
  `decided_at` is ISO-8601 UTC (`2026-12-12T22:02:33Z`).
- **Deviation 3 confirmed**: confidence 1.0 + a BLOCKED contributor →
  `accepted=false`, `outcome=pass-to-architect`, approvals `[]`. This matches
  the contract's normative `accepted` definition (HARVEST_HANDOFF §4.1: *"`accepted`
  is … `true` if and only if `confidence >= 0.75` **and** the harvester's
  mechanical checks passed"*) and rule (d)'s unconditional gate routing. The
  semantic nuance is referred to the auditor (§7, flag 1).

### 3.7 Item 7 — P9 persistence — **PASS**

My e2e's `attempt_record.json` **validates against the fenced
`attempt_record.schema.json`** (`Draft202012Validator.iter_errors` → empty list;
the schema's `additionalProperties: false` at every level means **no extra
keys** — deviation 2 did not bend the schema). Also persisted:
`request.json` (byte-equal to the handoff as issued), `qaqc_protocol.md`
(every criterion id + the `0.75` gate + rules a–d + the D1/D6 rules),
`lessons_learned.jsonl` (one line at the **request** level with
`ask/measured/verdict/outcome/excluded_datasets`), and the
`invocations.json` rail sidecar (four entries).

### 3.8 Item 8 — P10 tombstone — **PASS**

`pass-to-architect` → 4 phases ending in `clear-request`; `blocked` (exit 2 and
exit 1) → cleared; `exhausted` → cleared; `request-more` → **only 3 phases,
no `clear-request`** (the tombstone is left OPEN for the caller's re-invocation,
D4). Independently confirmed against the **real** harvester: the wrapper's
`--config <generated> --open-request <id>` returns **rc 0** and the tombstone row
lands in the **generated** config's `state_db`
(`SELECT request_id FROM request_tombstones` → `[('REQ-2026-12-11-001',)]`);
`--clear-request` returns rc 0 and the row is gone.

### 3.9 Item 9 — P11 enum fix — **PASS**

- `schemas/harvest_request.schema.json:42` enum is now
  `["python_ast_exec","python_io_exec","java_static","sympy_symbolic","factual_qa"]`
  — **additive** (the four original spellings are unchanged; the diff is 2 lines
  replaced by 2 lines + a description).
- A `python_io_exec` request validates (`test_python_io_exec_verifier_validates`);
  the enum is pinned against the harvester's accepted spellings.
- The `unknown_verifier` negative still uses a genuinely unknown spelling
  (`"python_exec"`, not an internal strategy name) — untouched.
- **The 63 prior schema tests are unweakened**: `git diff 6a39d8c --
  tests/test_schemas.py` = `27 additions, 0 deletions` (0 deleted lines);
  base test functions 39 → current 41 with **REMOVED: []** and exactly the two
  new P11 tests added; the base worktree at `6a39d8c` runs **63 passed**, and
  with the new file copied in it is **2 failed, 63 passed** — the two failures
  are exactly the two new P11 tests, failing for the right reason (the enum
  lacks `python_io_exec`).

### 3.10 Item 10 — P12 tests + hygiene — **PASS**

- The fake harvester is a self-contained script driven by env vars
  (`FAKE_SPEC`/`QA_FAKE_SPEC`, `FAKE_LOG`/`QA_FAKE_LOG`); it writes canned JSON
  and exits with a controlled code. **No network, no real corpus, no model
  endpoint** anywhere in the suite; my own probes used an independently written
  stub with the same offline properties.
- The new wrapper tests cannot run at the pre-fix commit: in a `git worktree`
  at `6a39d8c` with `tests/test_cli_wrapper.py` copied in →
  `ModuleNotFoundError: No module named 'corpus_architect'` (collection error).
- **No orphan processes** (`Get-Process python` → 0) and **no temp/orphan
  dirs** left in the repo: the git worktree was removed
  (`git worktree list` → only the main tree) and every scratch dir I created
  under the approved opencode temp was deleted. No `attempts/` directory exists
  in the CA repo (the suite chdirs into pytest tmp dirs).
- **CR = 0** across the task file set (see §5).
- The harvester repo is untouched (clean @ `aa8ba9a`), verified after every run.
- The reference-tree test's skipif is CI-only (it executes here).

### 3.11 Item 11 — truthfulness + scope — **PASS**

I read all nine package modules (`cli`, `configgen`, `errors`, `evaluate`,
`loop`, `request`, `runner`, `__init__`, `__main__`), the full diff and both
schemas. Findings:

- **Every docstring/comment I checked is true**: `configgen.py` cites the
  registries at `gemma_dataset_harvester.py:9527-9543` (verified: `:9528`,
  `:9542`, `:9543`); `runner.py` cites `_ACTION_LEVERS` at `:10275` (verified);
  `evaluate.py` cites the EXEC-1B stats keys at `:3299-3311` (verified:
  `records_attempted`/`records_passed` at `:3304-3305`); `request.py`'s claim
  that "jsonschema … ACCEPTS one trailing newline, so a padded id that passes
  the schema is rejected HERE" is **confirmed by my own probe**
  (`jsonschema valid=True` for the `\n`-padded id);
  `loop.py`'s claim that the fenced schema holds ONE invocation object is true
  (`attempt_record.schema.json:25-38`);
  `cli.py`'s exit-code docstring matches the observed behaviour (exit 0 on a
  persisted record incl. `blocked`; exit 1 for invalid request / unresolved
  llm / missing harvester — all four verified).
- **The wrapper never imports the harvester**: no `import gemma_dataset_harvester`,
  no `importlib`, no `spec_from_file_location` anywhere in `corpus_architect/`;
  `subprocess` appears only in `runner.py`. Importing the package leaves
  `'gemma_dataset_harvester' in sys.modules` → **False**.
- **Exact config keys** (item 3.2) — no unknown key is emitted.
- **No probe/fixture special-casing**: grepping the package for
  `REQ-2026|nvidia|python-exercises|valid_request|fixture|pytest|FAKE|test_`
  yields only the words `executed_test_stats` / `min_test_pass_rate` in
  comments and identifiers — no request id, dataset id, category name or test
  hook anywhere in the implementation.
- **Fenced files byte-identical** (§5).
- The `qaqc_protocol.md` the wrapper writes states rules (a)–(d), the gate and
  the D1/D6 rules **as the contract states them** (checked line by line
  against HARVEST_HANDOFF §4.1).

---
## 4. Falsification / mutation summary (my own runs, on copies)

`qa_qc/reports/CA-LOOP-1_iter1_qa_evidence/probe_mutations.py` copies the CA tree
into the approved temp scratch, applies **one behavioural mutation at a time**
and runs the suite there. The task tree is never mutated.

| # | Mutation | Caught by | Result |
|---|---|---|---|
| Q1 | `min_test_pass_rate` returns `satisfied=True` for a non-io_exec verifier (rule-c violation) | `test_min_test_pass_rate_non_io_exec_never_silently_passes`, `test_confidence_boundary_075_routes_pass_to_architect` | 2 failed, 113 passed — **caught** |
| Q2 | `HARVEST_MAX_ATTEMPTS = 1` (D5 retry budget removed) | `test_exit2_bounded_retry_then_blocked`, `test_exit2_recovers_within_retry_budget` | 2 failed, 113 passed — **caught** |
| Q3 | full-match id check weakened to a prefix match | `test_padded_request_id_rejected_loudly[\n]`, `test_cli_run_padded_id_no_workspace_no_invocation` | 2 failed, 113 passed — **caught** |
| Q4 | `accepted` ignores the mechanical export-gate pass | `test_mechanical_fail_blocked_export_falsifies_accepted`, `test_view_failures_fail_mechanical_pass` | 2 failed, 113 passed — **caught** |
| Q5 | D1: REVIEW datasets approved instead of excluded | `test_export_exit3_collected_not_fatal`, `test_d1_approvals_harvested_saved_allowed_only` | 2 failed, 113 passed — **caught** |
| Q6 | the tombstone is never cleared on a terminal outcome | `test_four_invocations_in_order_with_recorded_argv`, `test_exit2_bounded_retry_then_blocked`, `test_exit1_blocked_terminal`, `test_tombstone_cleared_on_terminal_left_open_on_request_more` | 4 failed, 111 passed — **caught** |
| Q7 | `new_rows` omits the eval rows | `test_measurement_from_manifest`, `test_lessons_learned_appends_per_attempt` | 2 failed, 113 passed — **caught** |

**0 survivors / 7 mutations.** The suite is not vacuous on any of the pinned
behaviours. In addition, the new tests fail against the pre-fix state (item
3.9/3.10): at `6a39d8c` the two P11 tests fail (`2 failed, 63 passed`) and the
wrapper tests cannot even be collected (`ModuleNotFoundError`).

---

## 5. Scope / byte-identity / EOL / coverage

### 5.1 Scope

`git diff --numstat 6a39d8c` (task files only; the two `handoffs/*.md` entries
are the architect's own handoff commits, expected):

```text
1   1   .github/workflows/ci.yml
9   3   pyproject.toml
2   2   schemas/harvest_request.schema.json
27  0   tests/test_schemas.py        (additions only — 0 deleted lines)
```

New (untracked) task files: `corpus_architect/{__init__,__main__,cli,configgen,
errors,evaluate,loop,request,runner}.py` (9) + `tests/test_cli_wrapper.py` (1)
+ `qa_qc/reports/CA-LOOP-1_iter1_coder.md` (1) = **11**. This is exactly the
handoff §4 expected set (the handoff permits "a sensible module split —
declare it"; the coder declared 8 modules + `__main__` = 9 files). No drive-by
refactor, no unrelated file touched. `ci.yml` changes one line
(`pyflakes tests` → `pyflakes corpus_architect tests`) — required by P12.

### 5.2 Byte-identity (fences)

`git diff --stat 6a39d8c -- schemas/attempt_record.schema.json docs/CONTRACT.md
docs/HARVEST_HANDOFF.md docs/DESIGN_CLI_WRAPPER_V1.md README.md LICENSE
.gitattributes .gitignore tests/fixtures qa_qc/cycle_log.md` → **empty**, and
`git status --porcelain` on those paths → **empty**. Every fenced file is
byte-identical to the base; the working tree did not touch them either.

### 5.3 EOL / CR bytes

A byte scan of the 26 task-scope text files (9 package modules,
`tests/test_cli_wrapper.py`, `tests/test_schemas.py`, both schemas,
`pyproject.toml`, `ci.yml`, the three docs, README, LICENSE, `.gitattributes`,
`.gitignore`, the three fixtures, `qa_qc/cycle_log.md`) reports **CR = 0 and
BOM = 0** for every file this task created or modified.

One pre-existing exception, **not introduced by this task**: `LICENSE` carries
**201 CR bytes** — identical at the base commit (`git show 6a39d8c:LICENSE` →
201 CR bytes; `git diff 6a39d8c -- LICENSE` → empty). It is a fenced,
untouched file. The coder's report says "CR byte scan across 31 in-scope text
files → NONE"; that claim is true for the set they scanned, but `LICENSE` (a
CRLF file) was evidently not in it — a scope nuance in the claim, not a task
defect. A repo-wide scan also finds CR bytes in the **previous** cycle's
committed evidence artifacts under `qa_qc/reports/CA-SCHEMA-1_*` (also
untouched by this task).

### 5.4 Coverage

All twelve P-items have named, executed evidence in §3; every new test in
`tests/test_cli_wrapper.py` maps to a P-item, and the 7 independent mutations
in §4 show the pins bite. No test is skipped, xfailed, or made vacuous;
`pytest -rs` reports **0 skipped**.

---

## 6. Failures

**None.** Every battery item passes, every P1–P12 acceptance criterion is MET
with first-hand evidence, no existing test was weakened, the fenced files are
byte-identical, the harvester repo is untouched, the CR discipline holds for the
task's files, no orphan processes or temp dirs remain, and I found no
overclaim in the coder's report (see §7 for the one claim-nuance and the
non-blocking flags).

---

## 7. Flags for the auditor (non-blocking, explicitly not failures)

1. **Deviation-3 semantic nuance (referred to the auditor by the architect).**
   Confirmed as implemented: at confidence ≥ 0.75 with a mechanical BLOCKED
   export, the wrapper records `accepted=false` **and**
   `outcome=pass-to-architect`. This is faithful to HARVEST_HANDOFF §4.1's
   *normative* definition of `accepted` ("`true` if and only if `confidence >=
   0.75` **and** the harvester's mechanical checks passed") and to rule (d)'s
   unconditional gate routing ("At confidence ≥ 0.75 the route to
   `pass-to-architect` is **unconditional**"). **However**, the same §4.1
   section states one sentence later: "Hence `accepted == (confidence >= 0.75)`
   on every well-formed record, pinned by `test_accepted_equals_the_gate_judgement`"
   — a sentence that is literally false for a mechanically-failed record, and
   `test_accepted_equals_the_gate_judgement` only exercises the *fixtures*
   (all mechanically clean). Two v2 questions for the owner/auditor:
   (a) should a mechanical BLOCKED force `outcome=blocked` (which would
   contradict the unconditional rule (d), or require a rule-(d) amendment)?
   (b) should §4.1's summary sentence be reworded to
   "`accepted == (confidence >= 0.75) AND mechanical-pass`"? The
   implementation is defensible as-is; the **document** is what carries the
   tension.
2. **The view-failure count in `verdict.reason` is double-counted.** The real
   export report already carries `view_failures_total` as the sum of the
   per-category `view_failures` lists; `evaluate.mechanical_pass` adds both
   together. One real view failure is recorded as "2 view failure(s)" (my
   probe: `mechanical-pass False (export gate: 0 BLOCKED contributor(s), 0
   REVIEW, 2 view failure(s))`). **The verdict is unaffected** (any non-zero
   count fails the mechanical pass) and the per-criterion evidence strings
   (which cite the manifest numbers, as P7 requires) are correct — only this
   summary phrase over-counts. A v2 one-line fix (use the top-level total, or
   the per-category lists, not both) would remove it.
3. **`providers` is derived only from `duplicate_sources`** — i.e. from the
   providers whose rows were *skipped as duplicates*, not from the provenance of
   the rows that entered the corpus. This is exactly what handoff P6/P7 and
   design §3 step 8 prescribe ("providers from `duplicate_sources` nonzero
   keys"), and the design §4 table lists "provenance `provider` fields /
   manifest `duplicate_sources`" — so the implementation is contract-faithful.
   But the semantic consequence is worth an owner look in v2: a package with
   zero duplicates reports `providers: []` (a `require_providers` criterion can
   then only fail), and a package whose *duplicates* came from huggingface but
   whose datasets came from elsewhere reports huggingface as a provider.
4. **"Harvest exit 0 but no `harvest_manifest.json`" routes to `blocked`**
   (terminal → the tombstone is cleared), with the reason string
   `harvest exited 0 but no harvest_manifest.json was produced — no package`.
   The contract is silent on this case (P5 covers exit 0 as "proceed"; the
   routing rules assume a package). The conservative choice is safe and the
   branch is **not covered by any test** — a v2 pin (and possibly
   `request-more` instead of `blocked`, which would keep the tombstone open)
   would remove the ambiguity. My probe confirms the current behaviour is at
   least self-consistent: the record persists, every criterion is unsatisfied,
   and the reason explains it.
5. **The harvester reference path in the test is hard-coded**
   (`C:\Git\Dataset Harvester\gemma_dataset_harvester.py`) and is **not**
   env-overridable, so on any machine that stores the harvester elsewhere the
   reference test silently skips. The skipif is CI-only *on this box* (as the
   handoff requires), but a `CA_HARVESTER_REFERENCE` env override would make
   the pin portable. (The skip reason string mentions "CA_HARVESTER_REFERENCE
   path", which reads as if such an env var is consulted — it is not.)
6. **`package.staging_dir` is recorded as the convention path
   (`<output_dir>/staging`) without an existence probe** — v1 reads the
   manifest and the export report, not the tree. Faithful to the §6 example;
   flagged so the auditor knows the path is a convention, not an observation.
7. **The recorded `invocation.argv[0]` is the absolute `sys.executable` path**
   (the §6 contract example writes `"python"`). Cosmetic and more faithful to
   what actually ran; noted only because the example is machine-checked
   elsewhere.
8. **Workspace paths are CWD-relative.** The generated config's `output_dir` /
   `state_db` and the record's `package.*` paths are relative to the process
   CWD (`attempts/<id>/attempt-<n>/…`), matching the design's convention; they
   are only meaningful relative to the CWD the run was launched from. A v2
   could record the run root (or absolute paths) so an archived attempt is
   self-describing.
9. **`LICENSE` holds 201 pre-existing CR bytes** (§5.3) and the previous
   cycle's committed evidence artifacts under `qa_qc/reports/CA-SCHEMA-1_*`
   also carry CR bytes. Out of CA-LOOP-1's scope, but it means the repo-wide
   "CR = 0" property is not literally true today.
10. **The coder's "CR byte scan … 31 files → NONE" claim** is true only for
    the file set scanned (it evidently excluded `LICENSE`); the task's own
    files are CR-free. Recorded as a claim-nuance, not a failure.

---

## 8. Unverified

- **A live run against the REAL harvester with network/model access** —
  ASSERTED (not executed). Out of scope by the contract (the handoff requires
  an offline fake-harvester). Everything reachable offline *was* executed
  against the real `aa8ba9a` reference: the real `validate_config` on the
  generated config, the real LEVER-GUARD-1 refusals, the real
  `--open-request`/`--clear-request` rc-0 + tombstone-in-the-generated-state-DB
  behaviour, and the real full-match id refusal.
- **The `pip install -e .` console script** — the coder left this UNVERIFIED;
  **I closed it**: in an isolated venv (`python -m venv --system-site-packages`,
  `pip install -e <copy> --no-deps --no-build-isolation --no-index`, fully
  offline) the installed `corpus-architect` binary runs `--help` (usage banner)
  and `validate --request tests/fixtures/valid_request.json` → `request OK:
  REQ-2026-12-11-001` (exit 0), and the entry point resolves to
  `corpus_architect.cli:main`. The venv and the repo copy were deleted
  afterwards; nothing was installed into the user's environment and nothing was
  written into either repo.

---

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: 8b9d77f
TREE_AT_RETURN: 4 modified, 21 untracked (11 task files + 10 QAQC evidence files incl. this report)
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_qa.md
BATTERY:
  pytest:           PASS 115 passed (10.57s), 0 skipped
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  cli-help:         PASS exit 0
  harvester-untouched: PASS clean @ aa8ba9a
  scope:            CLEAN — 4 modified (ci.yml, pyproject, harvest_request schema, test_schemas) + 11 new task files
  byte-identity:    CLEAN — every fenced file byte-identical to 6a39d8c
  eol:              CLEAN for the task file set (CR=0, BOM=0); LICENSE holds 201 PRE-EXISTING CR bytes (untouched, flagged)
CRITERIA:
  P1  MET — package (9 files) + console entry corpus-architect=corpus_architect.cli:main + deps jsonschema/PyYAML; `python -m corpus_architect --help` exit 0; `validate` exit 0 and never invokes the harvester
  P2  MET — request.py:98 re.fullmatch; MY padded-id probe: schema accepts "\n"-padded, wrapper rejects (exit 1, "full-match"), NO workspace, NO invocation; invalid request exit 1, bounded error
  P3  MET — exact accepted keys (real registries verified equal); the REAL harvester validate_config ACCEPTS the generated config; one category, single search_query, local_llm from --llm-config/env; optional kaggle/discovery only when present
  P4  MET — MY e2e: FOUR separate invocations (open/harvest/export/clear), <=1 action lever each, argv+exit_code+started+elapsed_s recorded (invocations.json + the decisive harvest call in the record)
  P5  MET — exit 2: exactly 3 bounded attempts then blocked, never a verdict, no export-check; exit 1 -> blocked; export exit 3 collected, run continues
  P6  MET — 240+72=312 new_rows, 68/380 dup_ratio, providers = nonzero duplicate_sources keys, null on a zero denominator (vs a canned manifest and the real manifest semantics)
  P7  MET — all four criteria; rule (a) coverage exactly once; rule (b) confidence=satisfied/declared; rule (c) never silently passes (verifier-unavailable + stats-absent evidence); io_exec stats path 18/20>=0.9
  P8  MET — 0.75 boundary -> pass-to-architect; accepted = (confidence>=0.75 AND mechanical-pass); missing export report cannot clear the pass; D1 approvals (ALLOWED only, REVIEW/BLOCKED excluded + surfaced); routing pass-to-architect/request-more/exhausted/blocked; architect_decision absent; decided_at ISO-8601 UTC
  P9  MET — MY e2e attempt_record.json VALIDATES against the fenced schema (no extra keys); request.json verbatim; qaqc_protocol.md (all criterion ids + the 0.75 gate); lessons_learned.jsonl at the request level; invocations.json rail sidecar
  P10 MET — clear-request on pass-to-architect/exhausted/blocked; LEFT OPEN on request-more (3 phases only); confirmed against the REAL harvester (rc 0, tombstone in the generated state DB)
  P11 MET — enum additive (+python_io_exec) and pinned; a python_io_exec request validates; the unknown_verifier negative still uses a genuinely unknown spelling; 63 prior schema tests unweakened (0 deleted lines; base 39 -> 41 functions, none removed)
  P12 MET — 52 new offline fake-harvester tests (50 + 2), no network/real corpus; the reference-tree test EXECUTED here (not skipped; CI-only skipif); CR=0 on the task files; harvester clean; no orphans/temp; my own console-script check in an isolated offline venv passed
FIRSTHAND:
  1  P1/P2 package + validate + id normalization   PASS — 7/7 probe checks (padded id rejected loudly, no workspace, no invocation)
  2  P3 config generation                          PASS — 14/14 probe checks (real validate_config accepts; registries equal; exact keys; optional files only when present)
  3  P4/P5 orchestration + retry                   PASS — MY fake-harvester e2e: 4 separate invocations, exit-2 x3 -> blocked, exit-1 -> blocked, export exit-3 collected
  4  P6 measurement                                PASS — 312 / 0.178947… / ["huggingface"] vs a canned manifest; null on a zero denominator
  5  P7 criteria                                   PASS — rule a/b/c + the io_exec stats path, evidence cites the numbers
  6  P8 verdict/routing/approvals                  PASS — 0.75 boundary, accepted formula, D1, routing, deviation 3 confirmed, architect_decision absent, ISO decided_at
  7  P9 persistence                                PASS — the on-disk record validates; request.json / qaqc_protocol.md / lessons_learned.jsonl / invocations.json all present
  8  P10 tombstone                                 PASS — cleared on terminal, OPEN on request-more; real-harvester rc 0 + tombstone row verified
  9  P11 enum fix                                  PASS — additive; the 63 prior tests unweakened; the 2 new tests FAIL at 6a39d8c (2 failed, 63 passed)
  10 P12 tests + hygiene                           PASS — offline stub only; 0 skips; worktree removed; 0 orphan processes; CR=0 on the task files; harvester clean
  11 truthfulness + scope                          PASS — 9 modules + diff read; every docstring checked is TRUE; the wrapper never imports the harvester; no probe special-casing; fenced files byte-identical
  +  7/7 own mutations CAUGHT, 0 survivors; base-commit worktree: the new wrapper tests cannot even be collected (ModuleNotFoundError)
DISPOSITIONS:
  - deviation 1 (open/clear carry --config)        ACCEPT — verified against the REAL harvester: rc 0 and the tombstone lands in the GENERATED config's state_db; --config is not a restricted modifier; the rail stays one-lever-per-invocation
  - deviation 2 (one invocation object + invocations.json sidecar)  ACCEPT — the fenced schema holds ONE invocation object (attempt_record.schema.json:25-38) and was NOT bent (the on-disk record validates with additionalProperties:false); the sidecar carries the full four-call rail; the HARVEST_HANDOFF §6 example likewise carries one invocation
  - deviation 3 (>=0.75 + mechanical BLOCKED -> pass-to-architect, accepted=false)  ACCEPT — faithful to the §4.1 normative `accepted` definition and to rule (d)'s unconditional routing; semantic nuance referred to the auditor (flag 1)
  - run exit 0 whenever the record persists (incl. blocked); exit 1 only for operator errors   ACCEPT — verified for invalid request, unresolved llm, missing harvester and blocked outcome; documented in cli.py
FLAGS_FOR_AUDITOR:
  - deviation-3 semantic nuance: should a mechanical BLOCKED force outcome=blocked (contradicting rule d)? and §4.1's sentence "accepted == (confidence >= 0.75) on every well-formed record" is literally false for a mechanically-failed record — a v2 doc/rule reconciliation, not a code defect
  - verdict.reason double-counts view failures (top-level total + per-category lists): 1 real failure reads as 2; the verdict itself is unaffected
  - providers is derived only from duplicate_sources (skipped-duplicate providers), exactly as handoff P6/P7 prescribe, but semantically narrow for require_providers
  - "harvest exit 0 with no manifest" routes to blocked (terminal, tombstone cleared); the contract is silent and no test covers it — v2 pin suggested
  - the harvester reference path in the test is hard-coded and not env-overridable -> the reference test silently skips off this box
  - package.staging_dir is a convention path (no existence probe); argv[0] is the absolute sys.executable; workspace paths are CWD-relative
  - LICENSE holds 201 PRE-EXISTING CR bytes (and the previous cycle's committed evidence artifacts carry CR) — the task's own files are CR=0/BOM=0; the coder's "CR byte scan -> NONE" claim is scoped to its file set
  - the console-script UNVERIFIED item is now CLOSED (isolated offline venv: corpus-architect --help and validate both work)
UNVERIFIED:
  - a live run against the REAL harvester with network/model access — ASSERTED (not executed; out of scope per the offline fake-harvester contract; every offline-reachable behaviour WAS executed against the real aa8ba9a reference)
VERDICT: PASS
=== END RETURN ===
```
