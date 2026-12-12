# QAQC Handoff — `CA-LOOP-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `6a39d8c`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` @ `aa8ba9a` — must stay UNTOUCHED.
> **Working tree at issue:** DIRTY — 4 modified (ci.yml, pyproject, harvest_request
> schema, test_schemas.py) + 3 new (corpus_architect/, test_cli_wrapper.py, report)
> **Task:** the CA CLI-wrapper v1 (the deterministic loop) — the CA repo's first
> implementation.

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash), the first QAQC pass
for CA-LOOP-1. Verify P1–P12 + the three adjudicated deviations. Skepticism, not
repair. Write only under `qa_qc/reports/`; no commits; never modify task files;
the harvester repo READ-ONLY (verify untouched); tests offline (fake harvester).

---

## 2. Binding inputs

- `handoffs/CA-LOOP-1_coder_handoff.md` (P1–P12, design decisions D1–D6).
- `docs/DESIGN_CLI_WRAPPER_V1.md` (architecture, owner-confirmed).
- Coder report: `qa_qc/reports/CA-LOOP-1_iter1_coder.md` (verbatim §3).

**Architect adjudications (apply; flag with evidence if you disagree):**
- Deviation 1 ACCEPTED: open/clear-request carry `--config <generated>` (verified
  rc 0 against the real harvester guard — `--config` is the base config flag, not
  a restricted modifier; the tombstone must land in the attempt state DB).
- Deviation 2 ACCEPTED: the fenced attempt_record schema holds ONE invocation
  (the decisive harvest call, matching HARVEST_HANDOFF §6 example); the full
  four-call rail persists as `invocations.json` workspace sidecar. The schema
  was NOT bent (no extra keys).
- Deviation 3 ACCEPTED as faithful to rule d (unconditional at ≥0.75) + the
  verdict triple: confidence ≥0.75 with mechanical BLOCKED → outcome
  pass-to-architect, accepted=false (the owner sees accepted=false and
  returns-for-archival). **Refer the semantic nuance to the auditor** (should
  mechanical BLOCKED force outcome=blocked? a possible v2 refinement, not a
  defect — the contract rule d is unconditional).
- run exit 0 whenever the attempt record persists (incl. blocked outcome); exit 1
  only for operator errors — ACCEPTED (documented in cli.py).

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-LOOP-1_iter1_coder.md`:

# CA-LOOP-1 iteration 1 — CODER report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop), P1–P12 (merged LOOP-1/2) |
| Role | CODER |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| Recorded BASE_COMMIT | `6a39d8c` (dispatch base `c539a61` = base + the handoff file) |
| HEAD at return | `c539a61` — **no commit made** |
| Tree at dispatch | CLEAN; at return: 4 modified + 3 untracked entries |
| Platform | Windows / PowerShell, Python 3.14.6, jsonschema 4.26.0, PyYAML 6.0.3, pytest 9.2.0, pyflakes 4.x |
| Suite | **115 passed** (63 prior, none weakened; +2 test_schemas, +50 test_cli_wrapper), exit 0 |
| Harvester reference | `C:\Git\Dataset Harvester` @ `aa8ba9a`, **untouched** (status clean) |

Binding contract read first: `handoffs/CA-LOOP-1_coder_handoff.md`, then
`docs/DESIGN_CLI_WRAPPER_V1.md`, `docs/HARVEST_HANDOFF.md` §3/§4.1/§6,
`docs/CONTRACT.md` §6/§7/§9a, both schemas, `tests/test_schemas.py`, and the
read-only harvester reference (`CONFIG_*_KEYS` :9527-9543, `validate_config`
:9589-9821, `VERIFIER_STRATEGIES` :3776-3782, `_ACTION_LEVERS` :10275,
`_validate_request_id` fullmatch :10245, manifest :9469-9500/:8222-8322/
:9883-9955, export report :10835-10995, exit codes :10060/:10065).

Module split (declared per handoff §4): `corpus_architect/` = `errors.py`
(bounded error types), `request.py` (P2 load/validate/fullmatch + record
validation), `configgen.py` (P3/D3 exact-key config generation + llm
resolution), `runner.py` (P4/P5 subprocess rail + D5 retry + lever guard),
`evaluate.py` (P6–P8 measure/criteria/verdict math), `loop.py` (P9–P10
orchestration + persistence), `cli.py` + `__main__.py` (P1).

## 2. Commands run + trimmed output (verbatim)

```text
$ python -m pytest tests -q
........................................................................ [ 62%]
...........................................                              [100%]
115 passed in 10.33s                                            exit=0

$ python -m pytest tests/test_schemas.py -q --collect-only | tail -1
65 tests collected in 0.09s        (63 baseline + 2 new P11 tests)

$ python -m pytest tests/test_cli_wrapper.py -q --collect-only | tail -1
50 tests collected in 0.11s

$ python -m pyflakes corpus_architect tests
                                      (no output)             exit=0

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile                                                 exit=0

$ python -m corpus_architect --help
usage: corpus-architect [-h] [--version] {run,validate} ...

Corpus Architect CLI-wrapper v1: the deterministic harvest loop.
...
    run           execute one harvest attempt
    validate      validate + full-match-check a harvest request (no harvester
                  invocation)                                          exit=0

$ git status --porcelain
 M .github/workflows/ci.yml
 M pyproject.toml
 M schemas/harvest_request.schema.json
 M tests/test_schemas.py
?? corpus_architect/
?? tests/test_cli_wrapper.py
(+ qa_qc/reports/CA-LOOP-1_iter1_coder.md when written)

$ git -C "C:\Git\Dataset Harvester" status --porcelain
warning: untracked cache is disabled on this system or location   (no entries = CLEAN)

$ python CR-byte-scan (repo *.py/*.json/*.md/*.toml/*.yml, excl. caches/qa_qc)
scanned 31 files; CR-bearing: NONE

$ python -c "import tomllib; ..."
scripts: {'corpus-architect': 'corpus_architect.cli:main'}
deps: ['jsonschema>=4,<5', 'PyYAML>=6']
packages: ['corpus_architect']

$ git diff --numstat
1  1  .github/workflows/ci.yml
9  3  pyproject.toml
2  2  schemas/harvest_request.schema.json
27 0  tests/test_schemas.py        (additions only — no existing test touched)
```

### Fake-harvester end-to-end `run` (the P12 acceptance run)

CLI run against a stub harvester (`python -m corpus_architect run --request
req.json --harvester fake_harvester.py`, env `FAKE_SPEC/FAKE_LOG` +
`CA_LLM_*`):

```text
attempt_record: attempts\REQ-2026-12-11-001\attempt-1\attempt_record.json
outcome: pass-to-architect confidence: 0.75 accepted: True   exit=0
```

Stub-side rail log — four separate invocations, one action lever each:

```text
{"phase": "open-request", "argv": ["--config", "attempts/REQ-2026-12-11-001/attempt-1/categories.yaml", "--open-request", "REQ-2026-12-11-001"]}
{"phase": "harvest", "argv": ["--config", "attempts/REQ-2026-12-11-001/attempt-1/categories.yaml", "--category", "python-exercises", "--timeout", "600", "--workers", "1"]}
{"phase": "export-check", "argv": ["--config", ".../categories.yaml", "--export-check"]}
{"phase": "clear-request", "argv": ["... ", "--clear-request", "REQ-2026-12-11-001"]}
```

Persisted `attempt_record.json` verdict block (abridged; full file at
`%TEMP%\opencode\caloop1-e2e\attempts\REQ-2026-12-11-001\attempt-1\attempt_record.json`,
schema-VALIDATED — `Draft202012Validator(schema).validate(record)` printed
`e2e attempt_record.json VALID`):

```json
"measured": { "new_rows": 312, "dup_ratio": 0.17894736842105263, "providers": ["huggingface"] },
"verdict": {
  "accepted": true,
  "reason": "3/4 criteria satisfied (confidence 0.75); mechanical-pass True (export gate: 0 BLOCKED contributor(s), 0 REVIEW, 0 view failure(s))",
  "decided_at": "2026-12-12T21:54:37Z",
  "confidence": 0.75,
  "criteria_results": [ C-01 true "new_rows 312 >= 200"; C-02 true "dup_ratio 0.1789 <= 0.5";
                        C-03 true "providers ['huggingface'] ... missing none";
                        C-04 false "test-execution verifier unavailable: shape.verifier is
                        python_ast_exec, not python_io_exec (the EXEC-1 executor); never
                        silently passes (§4.1c)" ],
  "approved_datasets": ["nvidia/python-instruct"]
},
"outcome": "pass-to-architect"     (architect_decision ABSENT)
```

A second end-to-end pass with a crashing stub (harvest exit 1) produced the
blocked path record verbatim: `"reason": "harvest failed (exit 1) — no
package returned"`, all criteria `satisfied:false` with no-package evidence,
`"outcome": "blocked"`, tombstone cleared (clear-request was invocation 3) —
also schema-valid.

## 3. Per-criterion table

| # | Verdict | Evidence |
|---|---|---|
| P1 | MET | Package `corpus_architect/` (8 modules); `pyproject.toml:16` console entry, `:26` `packages = ["corpus_architect"]`, deps `jsonschema>=4,<5`+`PyYAML>=6`; `python -m corpus_architect --help` exit 0 (§2); `cli.py:28` build_parser with `run --request --harvester [--llm-config] [--attempt]` + `validate --request`; `test_cli_validate_exits_zero` asserts validate never invokes the harvester (`harness.phases() == []`). |
| P2 | MET | `request.py:98` `re.fullmatch` enforcement after Draft202012 validation; padded `\n` id passes the schema but `load_request` raises — `test_padded_request_id_rejected_loudly[\n]` asserts the full-match message; `test_cli_run_padded_id_no_workspace_no_invocation`: exit 1, no `attempts/` dir, empty stub log. |
| P3 | MET | `configgen.generate_configs` writes exactly `{harvester, categories}`; harvester keys = top_k/max_samples_per_dataset/eval_holdout_ratio(0.10, `configgen.py:47`)/output_dir/state_db/license_allowlist/license_missing_policy/local_llm; category keys = search_query/modality/seq_len/verifier; kaggle_pins.yaml/discovery.yaml only when present; `test_generated_config_uses_exactly_the_accepted_keys`, `test_optional_config_files_only_when_present`, `test_generated_config_passes_the_real_harvester_validate_config` (RAN — the 115-run shows no skips — real `validate_config` from the READ-ONLY reference accepts the generated config incl. `python_io_exec`; also pins the mirrored registries + `_ACTION_LEVERS` equal). |
| P4 | MET | `runner.py` builds 4 separate invocations via `subprocess.run([sys.executable, harvester, ...])`; `test_four_invocations_in_order_with_recorded_argv`: phases `open-request, harvest, export-check, clear-request`, ≤1 action lever per invocation, record `invocation` = full harvest argv + exit_code + started + elapsed_s; e2e rail quoted in §2. |
| P5 | MET | `test_exit2_bounded_retry_then_blocked`: exactly `HARVEST_MAX_ATTEMPTS == 3` harvest calls, no export-check, outcome `blocked`, record exit_code 2 (never a verdict from exit 2); `test_exit1_blocked_terminal`; `test_export_exit3_collected_not_fatal` (D6: REVIEW gate, exit 3 collected — run continues, mechanically passes); `test_exit2_recovers_within_retry_budget`. |
| P6 | MET | `evaluate.measure` (new_rows/dup_ratio null-on-zero-denom/providers from nonzero duplicate_sources sorted); `test_measurement_from_manifest` (312, 68/380≈0.1789, `["huggingface","kaggle"]`), `test_dup_ratio_null_on_zero_denominator`; package paths in `loop.py` (`harvest_manifest.json`/`export_gate_report.json` under output_dir) — e2e `package` block quoted above. |
| P7 | MET | `evaluate.evaluate_criteria` — rule (a) pinned by `test_criteria_coverage_exactly_once_and_confidence_rule_b` (declared == reported, confidence == satisfied/declared); per-type tests `test_min_new_rows_and_max_dup_ratio_boundaries`, `test_require_providers_unsatisfied_lists_missing`, three `min_test_pass_rate` tests (non-io_exec → false naming EXEC-1; io_exec no stats → false; io_exec stats → `18/20 >= 0.9` true); `test_io_exec_stats_aggregated_over_category`. Evidence strings cite manifest numbers (§2 quotes). |
| P8 | MET | `test_confidence_boundary_075_routes_pass_to_architect` (0.75 == gate, accepted, `architect_decision` absent); `test_below_gate_routes_request_more`; `test_exhaustion_routes_exhausted`; blocked-on-failure tests (P5); `test_mechanical_fail_blocked_export_falsifies_accepted` (D6: confidence 1.0 + BLOCKED contributor → accepted false, routing rule-(d) preserved); `test_d1_approvals_harvested_saved_allowed_only` (only HARVESTED+saved>0+ALLOWED approved; REVIEW/BLOCKED excluded and surfaced in lessons); `decided_at` `"2026-12-12T21:54:37Z"` ISO-8601 UTC (e2e). |
| P9 | MET | `test_attempt_record_persisted_and_valid` (on-disk record == in-memory, RECORD_VALIDATOR pass — also validated on the live e2e file); `handoff` == request verbatim; `test_request_and_protocol_persisted` (request.json + qaqc_protocol.md with all criteria ids + the 0.75 gate); `test_lessons_learned_appends_per_attempt` (2 entries after attempts 1+2 at request level; keys ask/measured/verdict/outcome/excluded_datasets). |
| P10 | MET | `test_tombstone_cleared_on_terminal_left_open_on_request_more`: terminal pass-to-architect → 4 phases ending `clear-request`; request-more → only 3 phases (tombstone stays OPEN); blocked terminal → clear (in `test_exit*_blocked*`); the clear is invocation 4, separate (`loop.py:264`, `TERMINAL_OUTCOMES` `loop.py:40`). |
| P11 | MET | `schemas/harvest_request.schema.json:42` enum now `["python_ast_exec","python_io_exec","java_static","sympy_symbolic","factual_qa"]` (additive, +description at :43); `tests/test_schemas.py:276` `test_python_io_exec_verifier_validates` + `test_verifier_enum_pins_the_harvester_accepted_spellings`; the `unknown_verifier` negative still uses `"python_exec"` (test_schemas.py:320 unchanged — numstat +27/-0); the real harvester `validate_config` accepts the `python_io_exec` config (§2, P3 row). |
| P12 | MET | `tests/test_cli_wrapper.py` 50 tests + 2 schema tests, all offline against the embedded stub (`FAKE_SRC`); battery above: pytest 115 passed exit 0, pyflakes 0, schemas compile, cli help, CR NONE, harvester clean; CI updated (`ci.yml:21` now lints `corpus_architect tests`). |

## 4. Firsthand checks

1. **Baseline unweakened**: `git diff tests/test_schemas.py` = `27 0` — pure
   additions; the 63 baseline ids still collected (65 in file now); e2e
   before-change run: 63 passed.
2. **Reference test not silently skipped**: 115-run output shows only `.` —
   zero `s`; `test_generated_config_passes_the_real_harvester_validate_config`
   executed against `aa8ba9a` and asserted the mirror registries and
   `runner.ACTION_LEVERS == hv._ACTION_LEVERS`.
3. **Never imports the harvester**: `test_wrapper_never_imports_the_harvester`
   — `gemma_dataset_harvester` not in `sys.modules`, no
   `spec_from_file_location`/import of it in any package module.
4. **Full-match ids**: `request.py` uses the byte-identical
   `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` and `re.fullmatch`; a
   `\n`-padded request passes jsonschema (the pinned artifact) and is
   refused by the wrapper before any workspace exists.
5. **E2E twice**: success path (quoted §2) and the exit-1 blocked path
   (schema-valid, tombstone cleared).
6. **No orphans/temp leak**: after the full battery, recent python processes
   = 0; repo `git status --porcelain -uall` shows only the intended files —
   no `attempts/` or scratch dirs inside the repo (tests chdir into pytest
   tmp dirs; the quoted e2e artifact lives in the approved opencode temp).

## 5. Scope / byte-identity / EOL / coverage

- Modified ONLY the handoff's allowed set: `pyproject.toml`,
  `.github/workflows/ci.yml`, `schemas/harvest_request.schema.json` (P11),
  `tests/test_schemas.py` (P11 additions). New: `corpus_architect/` (8
  files), `tests/test_cli_wrapper.py`, this report.
- Fenced byte-identical (empty `git diff --stat`):
  `schemas/attempt_record.schema.json`, `docs/CONTRACT.md`,
  `docs/HARVEST_HANDOFF.md`, `docs/DESIGN_CLI_WRAPPER_V1.md`, `README.md`,
  `LICENSE`, `.gitattributes`, `.gitignore`, `tests/fixtures/*`,
  `qa_qc/cycle_log.md`, `handoffs/*`.
- Harvester repo `git status --porcelain` → no entries @ `aa8ba9a` (READ-ONLY honored).
- EOL: CR byte scan across 31 in-scope text files → NONE (new files included).
- Deps: no new runtime deps beyond the sanctioned `jsonschema>=4,<5` + `PyYAML>=6`.

## 6. Falsification results (mutation sandbox in the approved temp; task tree never mutated)

| Mutation | Expectation | Observed |
|---|---|---|
| M1: `min_test_pass_rate` returns `satisfied = True` for a non-io_exec verifier (rule-(c) violation) | suite must fail | `2 failed, 48 passed` — `test_min_test_pass_rate_non_io_exec_never_silently_passes`, `test_confidence_boundary_075_routes_pass_to_architect` |
| M2: `HARVEST_MAX_ATTEMPTS = 1` (D5 budget removed) | retry tests must fail | `2 failed, 48 deselected` — `test_exit2_bounded_retry_then_blocked`, `test_exit2_recovers_within_retry_budget` |
| M3: full-match check disabled in `load_request` | padded-id tests must fail | `2 failed` — `test_padded_request_id_rejected_loudly[\n]` (DID NOT RAISE), `test_cli_run_padded_id_no_workspace_no_invocation` |

Sandbox removed after the run; task tree re-verified unchanged by the
falsification pass (`git diff --numstat` identical to §2).

## 7. Failures

None. All P1–P12 acceptance items are MET; the battery is green.

## 8. Open flags for the next role (QAQC / auditor)

1. **Interpretation A (P4 argv shape):** `--open-request`/`--clear-request`
   invocations carry `--config <generated>`: the tombstone lives in the
   state DB the GENERATED config selects (harvester `run()` always reads
   `args.config`, reference :13117 — without it the tombstone would land in
   the default `categories.yaml` DB, not the attempt's). The handoff's
   "`--open-request <id>`" is treated as shorthand; no action lever is ever
   combined (design §8 rail holds).
2. **Interpretation B (P4 capture vs fenced schema):**
   `attempt_record.schema.json` (byte-fenced) holds ONE `invocation` object
   → the record carries the DECISIVE harvest call; the full four-call rail
   with phase/argv/exit_code/started/elapsed_s persists as
   `invocations.json` in the attempt workspace (pinned by
   `test_four_invocations_in_order_with_recorded_argv`).
3. **Interpretation C (P8 literal reading):** at confidence ≥ 0.75 with a
   BLOCKED export, `accepted` is false but the outcome still routes
   `pass-to-architect` — rule (d) is unconditional and P8 separates the two
   fields; the mechanical failure is visible via `accepted`/`reason`
   (pinned by `test_mechanical_fail_blocked_export_falsifies_accepted`).
4. **`run` process exit code:** 0 whenever an attempt record persists —
   including outcome `blocked` (routing is data; the CLI exits 1 only on
   operator errors). Documented in `cli.py` module docstring.
5. **package.staging_dir** is recorded as the convention path
   `<output_dir>/staging` (docs/HARVEST_HANDOFF §3.3/§6 example) without an
   existence probe — v1 reads the manifest and export report, not the tree.
6. The `pip install -e .` console-script binary was NOT executed locally
   (only `python -m corpus_architect`, which is the same `main`); CI's
   install step exercises it. Flagged UNVERIFIED below.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: c539a61
TREE_AT_RETURN: 4 modified, 3 untracked
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_coder.md
BATTERY:
  pytest:           PASS 115 passed
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  cli-help:         PASS exit 0
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  P1  MET — package + run/validate CLI + entry/deps declared; `python -m corpus_architect --help` exit 0; validate never invokes (test_cli_validate_exits_zero)
  P2  MET — request.py:98 re.fullmatch; padded-id test + no-workspace/no-invocation CLI test green
  P3  MET — exact accepted keys; real harvester validate_config accepts the generated config (test ran, not skipped)
  P4  MET — four separate invocations, argv/exit/timing recorded (test_four_invocations…; e2e rail quoted)
  P5  MET — exit2: 3 bounded attempts then blocked; exit1 blocked; export exit3 collected (3 tests)
  P6  MET — measured 312 / 0.1789 / providers from nonzero duplicate_sources; null on zero denom
  P7  MET — rules a/b/c pinned; io_exec stats path + never-silently-passes tests
  P8  MET — 0.75 boundary routing, D1 approvals, D6 mechanical-pass, ISO decided_at, architect_decision absent
  P9  MET — attempt_record.json schema-VALIDATED on disk; request.json + qaqc_protocol.md + lessons_learned.jsonl (2 appends)
  P10 MET — clear on pass-to-architect/blocked/exhausted; left open on request-more (tombstone test)
  P11 MET — enum additive (schema:42) + 2 positive tests; unknown_verifier negative untouched (+27/-0)
  P12 MET — 50+2 new offline fake-harvester tests; full battery green; harvester clean
FILES_CHANGED:
  - corpus_architect/{__init__,__main__,errors,request,configgen,runner,evaluate,loop,cli}.py — the v1 wrapper (new)
  - tests/test_cli_wrapper.py — 50 fake-harvester CLI-loop tests (new)
  - tests/test_schemas.py — P11 positive + enum-pin tests (additions only)
  - schemas/harvest_request.schema.json — P11/D2 verifier enum += python_io_exec
  - pyproject.toml — package, console entry, deps jsonschema+PyYAML
  - .github/workflows/ci.yml — pyflakes now lints corpus_architect tests
  - qa_qc/reports/CA-LOOP-1_iter1_coder.md — this evidence file (new)
TESTS_ADDED: 52
APPROACH:
  Design §3 steps 1-12 map 1:1 to modules: request.py (validate+fullmatch),
  configgen.py (D3 llm + exact-key categories.yaml/kaggle/discovery),
  runner.py (the four-invocation rail, D5 retry, lever-guard mirror),
  evaluate.py (P6-P8 pure functions: measure, four checks incl. rule-c,
  confidence, D1 approvals, D6 mechanical-pass), loop.py (workspace,
  request.json/qaqc_protocol.md/attempt_record.json persistence,
  lessons_learned.jsonl, D4 single attempt, P10 tombstone-clear on terminal
  only), cli.py/__main__.py (P1 surface). The fenced attempt_record schema
  holds one invocation object, so the record carries the decisive harvest
  call and the full rail persists as invocations.json in the workspace.
DEVIATIONS:
  - open/clear-request invocations carry --config (tombstone must live in the generated attempt state DB; handoff's bare "--open-request <id>" read as shorthand — no lever combining).
  - run exits 0 whenever the attempt record persists (incl. outcome blocked); exit 1 only for operator errors — documented in cli.py.
  - At confidence >= 0.75 with a mechanical (BLOCKED/view-failure) export the outcome still routes pass-to-architect while accepted=false (P8 field split + rule d unconditional).
RISKS_FOR_AUDITOR:
  - Scrutinise the three DEVIATIONS lines against the handoff intent.
  - Confirm the fenced attempt_record schema (single invocation) was not bent: no extra keys, verdict triple + rail sidecar as claimed.
  - Confirm the reference-tree test genuinely executed locally (no skips) and its skipif is CI-only.
  - Verify the real-harvester key-registry mirror (configgen/runner) against aa8ba9a once more.
UNVERIFIED:
  - pip install -e . producing the `corpus-architect` console binary — ASSERTED (not executed; only `python -m corpus_architect` run, which calls the same main; CI's install step exercises it)
  - A live run against the REAL harvester with network/model — ASSERTED (out of scope per handoff: offline fake-harvester contract)
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
python -m corpus_architect --help
python -m corpus_architect validate --request tests/fixtures/valid_request.json
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Expected: **115 passed** (63 prior schema tests unweakened + 52 new); pyflakes 0
(package + tests); schemas compile; CLI help exit 0; validate exit 0; harvester
repo CLEAN; CR=0; no orphans/temp dirs.

**Architect-observed at dispatch (compare, do not trust):** 115 passed (10.6 s);
pyflakes 0; schemas compile; CLI help works; verifier enum now includes
python_io_exec; harvester repo clean; scope 4 modified + 3 new; the package has
9 modules (cli/configgen/errors/evaluate/loop/request/runner/__init__/__main__);
--config+--open-request verified rc 0 against the real guard; routing read
(loop.py:196-217: confidence>=0.75 → pass-to-architect unconditional, accepted =
confidence>=0.75 AND mechanical-pass); D1 approvals exclude BLOCKED/REVIEW
(evaluate.py:213-248); mechanical_pass = no BLOCKED + no view failures, REVIEW
owner-resolved, missing report can't clear pass.

---

## 5. Firsthand requirements

1. **P1/P2 package + validate + normalize:** `python -m corpus_architect` +
   console entry; `validate` exits 0/1 without invoking the harvester; YOUR probe
   of a padded request_id (rejected loudly, no workspace/invocation); an invalid
   request (exit 1, no invocation).
2. **P3 config generation:** the generated categories.yaml uses EXACTLY the
   harvester's accepted keys; verify it passes the REAL harvester validate_config
   (the coder's reference-tree test genuinely executed, not skipped — check the
   skipif is CI-only); one category, single search_query, local_llm from
   --llm-config/env (D3); optional kaggle/discovery configs only when present.
3. **P4/P5 orchestration + retry:** YOUR fake-harvester e2e `run` — confirm FOUR
   separate invocations (open/harvest/export/clear), argv/exit/timing recorded,
   no combined action levers; exit-2 bounded retry (3) → blocked (never a verdict
   from exit 2); exit-1 → blocked; export exit-3 collected not fatal.
4. **P6 measurement:** new_rows = train_rows+eval_rows; dup_ratio formula (null on
   zero denom); providers from nonzero duplicate_sources. Verify against a canned
   manifest.
5. **P7 criteria:** all four checks; rule-a coverage exactly once; rule-b
   confidence = satisfied/declared; rule-c min_test_pass_rate never silently
   passes (no io_exec/stats → satisfied:false + verifier-unavailable evidence);
   the io_exec stats path (sum records_passed/records_attempted >= value).
6. **P8 verdict/routing/approvals:** confidence boundary 0.75; accepted =
   confidence>=0.75 AND mechanical-pass; D1 approvals (HARVESTED + records>0 +
   ALLOWED; REVIEW/BLOCKED excluded + surfaced); routing pass-to-architect/
   request-more/exhausted/blocked; deviation 3 (≥0.75 + BLOCKED → pass-to-architect,
   accepted=false) — confirm and flag the semantic nuance for the auditor;
   architect_decision absent; decided_at ISO-8601.
7. **P9 persistence:** YOUR e2e produces attempt_record.json VALIDATED against
   attempt_record.schema.json (no extra keys — deviation 2); request.json +
   qaqc_protocol.md + lessons_learned.jsonl; invocations.json sidecar holds the
   four-call rail.
8. **P10 tombstone:** clear on terminal (pass-to-architect/exhausted/blocked);
   left OPEN on request-more (verify via the fake harvester's --list-requests or
   the invocation sequence).
9. **P11 enum fix:** python_io_exec added (additive); a python_io_exec request
   validates; the unknown_verifier negative still uses a genuinely unknown
   spelling; the 63 prior schema tests unweakened (no deleted lines).
10. **P12 tests + hygiene:** the fake harvester is offline (no network/real
    corpus); no orphan processes/temp dirs; CR=0; harvester repo UNTOUCHED; the
    reference-tree test skipif is CI-only (executes locally).
11. **Truthfulness + scope:** read the package modules + the diff — every
    docstring/comment true; the wrapper never imports the harvester (subprocess
    only); generated configs use exact keys; no probe special-casing; the fenced
    files byte-identical (attempt_record schema, CONTRACT, HARVEST_HANDOFF,
    DESIGN record, README, LICENSE, .gitattributes, .gitignore, fixtures, cycle log).

---

## 6. Verdict rules

FAIL if any P criterion unmet, the attempt record doesn't validate, the
orchestration combines levers, ids not full-matched, any existing test weakened,
the harvester touched, scope drift, a false doc sentence, EOL broken, orphans, or
overclaim. PASS only when all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-LOOP-1_iter1_qa.md`; end it and your chat reply with the
identical block:

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  cli-help:         PASS exit 0 | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  P1 .. P12         MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..11>    PASS | FAIL | NOT RUN — <one-line result>
DISPOSITIONS:
  - the three deviations   ACCEPT | REQUIRE-CHANGE — <ruling>
FLAGS_FOR_AUDITOR:
  - <judgment call incl. the deviation-3 semantic nuance>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES with evidence and an
acceptance-testable required change.
