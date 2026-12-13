# CA-V2-CARRIES — QAQC report (iterations 1–2, first QAQC pass)

## 1. Header

- **Task:** CA-V2-CARRIES — the seven v2 carries (a–g) + the version-truthfulness fix (V1/V2).
- **Role:** QAQC (MiniMax M3.1 Flash) · **Iteration:** 2 (gate over iterations 1–2) · **Mode:** A (repo access)
- **Repo:** `C:\Git\Corpus Architect` · **Base:** `de93c15` · **HEAD at return:** `57cbb3a`
- **Binding contract:** `handoffs/CA-V2-CARRIES_qaqc_handoff.md` (verbatim; the two coder reports on disk were
  confirmed to be embedded verbatim in it), `handoffs/CA-V2-CARRIES_coder_handoff.md` (C1–C8),
  `handoffs/CA-V2-CARRIES_coder_handoff_iter2.md` (V1/V2 + adjudications), `docs/DESIGN_CLI_WRAPPER_V2.md` §5.
- **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — untouched (verified, §5).
- **Discipline:** no task file modified; evidence only under `qa_qc/reports/CA-V2-CARRIES_iter1_evidence/`;
  no commits; every falsification/mutation ran in a `git worktree` or a copy under `qa_qc/reports/`, both removed.
- **Date:** 2026-12-13

## 2. Commands run + trimmed output (mandatory battery — all executed by me)

```
> python -m pytest tests -q
134 passed in 23.36s                       exit 0     (first run of the session: 134 passed in 27.52s)

> python -m pyflakes corpus_architect tests
(no output)                                exit 0

> python -m corpus_architect --version
corpus-architect 0.2.0                     exit 0

> python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile                            exit 0

> git status --porcelain
 M corpus_architect/__init__.py
 M corpus_architect/evaluate.py
 M corpus_architect/loop.py
 M pyproject.toml
 M tests/test_cli_wrapper.py
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-CARRIES_iter1_coder.md
?? qa_qc/reports/CA-V2-CARRIES_iter1_evidence/
?? qa_qc/reports/CA-V2-CARRIES_iter2_coder.md
?? qa_qc/reports/CA-V2-CARRIES_iter2_evidence/

> git diff de93c15 --stat -- schemas
(empty — schemas byte-identical to the fenced base)

> git -C "C:\Git\Dataset Harvester" status --porcelain
warning: untracked cache is disabled on this system or location
(porcelain body EMPTY = clean; `git diff --stat` there also empty)

CR byte-scan (read_bytes().count(b"\r")):
  corpus_architect/__init__.py CR=0 (515 B) · corpus_architect/evaluate.py CR=0 (13054 B)
  corpus_architect/loop.py CR=0 (13053 B) · pyproject.toml CR=0 (632 B)
  tests/test_cli_wrapper.py CR=0 (50052 B) · tests/test_schemas.py CR=0 (38823 B)
```

Baseline reproduced for reference (worktree at `61c73a5`, base source + base tests, removed afterwards):
`python -m pytest tests -q` → **116 passed** (the coder's baseline claim is exact).

## 3. Criterion disposition table

| # | Verdict | Evidence (observed by me) |
|---|---------|---------------------------|
| C1 | **MET** | `evaluate.py:51-62` `provider_of_dataset_id` (partition-first-':', mirror of live HV `:7623-7647`), `:79-88` `measure` unions dataset-id provenance with nonzero `duplicate_sources`; `:158-165` `require_providers` consumes the widened set. My probe: kaggle-with-zero-dups → `['kaggle']`; all-HF → `['huggingface']`; category-scoped union → `['huggingface','kaggle']`; `require_providers` → `satisfied True`, evidence `…missing none`. Base reproduces `[] == ['kaggle']`. |
| C2 | **MET** | `evaluate.py:219-226` — one source. My probe: composed 1-failure report → note `…1 view failure(s)`, boolean `False`; clean → `True`/`0`; absent total → lists summed (`2`); inconsistent (total 5 / list 1) → `5` = the adjudicated total-wins; non-int total falls back to the lists; bool total not treated as int. Base reads `2 view failure(s)` → right-reason red. |
| C3 | **MET** | `loop.py:226/233-234` exit-0-no-manifest → `outcome="blocked"`, reason `harvest exited 0 but no harvest_manifest.json was produced — no package`; `TERMINAL_OUTCOMES` (`loop.py:40`) contains `blocked` → `clear-request` phase = tombstone cleared. Pin test `test_exit0_without_manifest_blocked_pinned` passes and asserts the phase list `["open-request","harvest","export-check","clear-request"]` + `RECORD_VALIDATOR.validate(record)`. |
| C4 | **MET** | `test_cli_wrapper.py:47-54` `HARVESTER_REFERENCE = Path(os.environ.get("CA_HARVESTER_REFERENCE", r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py"))`. Named run with the default path: the reference test **EXECUTED** (`test_generated_config_passes_the_real_harvester_validate_config PASSED`), not skipped. With `CA_HARVESTER_REFERENCE=C:\nonexistent\hv.py`: `SKIPPED [1] … :337: no harvester reference file at the CA_HARVESTER_REFERENCE path (env-overridable)` (truthful). Base-state probe I ran myself: base test file + env set → `HARVESTER_REFERENCE = C:\Git\Dataset Harvester\gemma_dataset_harvester.py` (env ignored); current file + env set → `C:\nonexistent\probe_hv.py`; current + env unset → the default literal. |
| C5 | **MET** | `loop.py:253` `"staging_dir": (output_dir / category / "staging").as_posix()`; the old flat path is gone from the source. e2e test asserts the recorded path `== attempt_dir/harvested_datasets/<category>/staging`, `is_dir()`, `sample.jsonl` present, and `not (attempt_dir/harvested_datasets/staging).exists()`. Live-HV layout confirmed at source level: module docstring `:10-11` `<out>/<category>/staging/`, layout comment `:3868`, per-category `out_dir` `:5577`/`:8194`, staging helpers `:3962/:3970/:4792`. |
| C6 | **MET** | `loop.py:131` `_harvest_failure_outcome()` — the dead param is removed (signature `() -> str`); `:145` keyword-only `max_attempts: int = runner.HARVEST_MAX_ATTEMPTS`; `:155-156` guard `max_attempts must be >= 1`; `:189` threaded into `runner.harvest_with_retry(max_attempts=…)`; `:230` the exit-2 reason names the actual budget (`after {max_attempts} bounded attempts`; the `runner.HARVEST_MAX_ATTEMPTS` literal is gone from the reason). Tests: custom 2 → 2 harvests + `after 2 bounded attempts` and no `3 bounded attempts`; default → names `runner.HARVEST_MAX_ATTEMPTS`; 0 → `CorpusArchitectError`. Base: `TypeError: run_attempt() got an unexpected keyword argument 'max_attempts'`. `runner.harvest_with_retry` (`runner.py:143-179`) already accepted `max_attempts` and only returns exit 2 when the budget was exhausted → the reason is truthful. |
| C7 | **MET** | `test_schemas.py:37` `from corpus_architect import evaluate`; `:53` `CONFIDENCE_GATE = evaluate.CONFIDENCE_GATE` (alias, no re-declaration); `:593` `assert CONFIDENCE_GATE == evaluate.CONFIDENCE_GATE == 0.75` (alias + owner value). Near-gate witness `:601` constructs a 10-criterion / 7-satisfied record (0.7), validates it against `REQUEST_VALIDATOR`+`RECORD_VALIDATOR`, asserts `0.7 <= confidence < evaluate.CONFIDENCE_GATE`, `confidence < CONFIDENCE_GATE`, `outcome != "pass-to-architect"`, `_routes_through_the_gate(record)`. Production routing pin `test_cli_wrapper.py:780` drives 0.70 → `request-more`. Boundary pins `test_record_fixture_sits_exactly_on_the_gate` (`:578`) and `test_below_gate_record_sits_below_the_gate` (`:584`) are byte-unchanged (§5). |
| C8 | **MET** | 134 green (116 baseline + 18 new, all 116 baseline tests unweakened — §5); pyflakes exit 0; schemas compile **and** byte-identical (`git diff de93c15 --stat -- schemas` empty); `pyproject.toml:7 version = "0.2.0"`; CR=0 in all six modified files; harvester clean; falsification re-run by me at `61c73a5` → **11 failed / 123 passed**, all failures right-reason (§6). |
| V1 | **CLOSED** | `corpus_architect/__init__.py:14` `-__version__ = "0.1.0"` / `+__version__ = "0.2.0"` (one line, `__all__` unchanged); `python -m corpus_architect --version` → `corpus-architect 0.2.0`; `pyproject.toml` 0.2.0 == `__version__` 0.2.0 (probe). |
| V2 | **CLOSED** | `tests/test_cli_wrapper.py:1069-1087` `test_version_drift_pin`: `tomllib.load(fh)["project"]["version"]` == `corpus_architect.__version__`, and the live `--version` stdout contains `__version__`. Literal-free: AST-extracted body → `VERSION_LITERALS_IN_BODY: []` (no `0.x` literal anywhere in the test). Mutation proof in **my** copy → the pin FAILS (§6). |

## 4. Firsthand checks (handoff §5, items 1–11)

1. **C1 providers widened** — PASS. See §3/C1. Additional shape checks I ran: providers stay a *sorted list*; a dataset entry of another category is excluded; a `kaggle:` id with `duplicate_sources {huggingface:0,kaggle:0}` still yields `kaggle`; the widening reaches the persisted record (`measured.providers == ["huggingface","kaggle"]`).
2. **C2 single source** — PASS. Composed 1-failure report reads `1 view failure(s)` (not 2); boolean unchanged (`False`); absent-total fallback sums the lists; inconsistent report → total wins (the architect's ACCEPTED adjudication) — and I confirmed the premise in the live harvester: `report["view_failures_total"] = report.get("view_failures_total", 0) + len(view_failures)` (HV `:10983`), i.e. the total IS the sum of the per-category lists, so a disagreement is a fabricated shape.
3. **C3 exit-0-no-manifest pinned** — PASS. See §3/C3 (blocked, `accepted False`, `confidence 0.0`, reason names `exited 0` + `no harvest_manifest.json`, schema-valid, tombstone cleared).
4. **C4 env reference path** — PASS. See §3/C4 (executes locally; truthful skip; base-state probe).
5. **C5 true staging path** — PASS. See §3/C5 (true path recorded, old flat path gone, e2e witnesses existence).
6. **C6 dead param + custom budget reason** — PASS. See §3/C6.
7. **C7 gate constant + near-gate band** — PASS. See §3/C7 (alias + owner-value pin; `[0.7,0.75)` witness routes below the gate; boundary pins intact and unmodified).
8. **C8 battery/scope/falsification** — PASS. 134 green; schemas byte-identical; pyproject 0.2.0; my own falsification at `61c73a5` → 11 failed / 123 passed, every failure right-reason (§6). The coder's `11F/122P` was measured before the iteration-2 drift pin existed; the delta is exactly the one new test that legitimately passes at base (both version pins are `0.1.0` there) — no overclaim, no discrepancy.
9. **V1/V2** — PASS. `--version` → `corpus-architect 0.2.0`; the drift pin is literal-free; **my** mutation (revert `__version__` to `0.1.0` in a copy under `qa_qc/reports/`) → `1 failed, 133 passed`, `AssertionError: assert '0.1.0' == '0.2.0'`; the reverse mutation (pyproject → `0.1.0`, `__version__` 0.2.0) also fails the pin; the honest copy → `134 passed`. Scope vs the iteration-1 state: only `corpus_architect/__init__.py` (1 line) and the additive test changed — independently reconstructed by deleting the iter2 additions from the current test file: numstat vs base **255/2** (exactly the iteration-1 report's recorded value) vs the current **275/2**, i.e. iter2 = **+20/−0**, additive, no existing test touched.
10. **The five adjudicated flags / no unadjudicated drift** — PASS. C2 total-wins: shipped as adjudicated, nothing else changed. C1 scope: `measure` stays pure over the manifest (no sidecar/disk reads in `evaluate.py`; the diff adds no I/O). Stale `staging_dir` strings: the three fenced fixtures are byte-identical to base (`git diff de93c15 --stat -- tests/fixtures` empty) and still carry the old flat string (opaque, schema-legal). `test_schemas.py` importing `corpus_architect`: offline-safe — `corpus_architect/evaluate.py` imports only `re` + `typing` (stdlib) and the whole suite runs offline in ~24 s. Mirror-pin skip off-box: the two harvester-dependent tests are `skipif(not HARVESTER_REFERENCE.is_file())` and both **executed** on this box. No unadjudicated drift: the working-tree diff is exactly the six expected files, and every hunk was read (§5).
11. **Truthfulness + scope** — PASS. Full diff read. Library diffs contain no `print(` (the only `print(` in the package are in `cli.py`, the CLI entry point: lines 60/65/68/69), no `try/except` swallowing, no fixture/probe special-casing (scan for `sample.jsonl|fake|REQ-2026|python-exercises|pytest|CA_HARVESTER` in `corpus_architect/*.py` → empty), and no harvester import (only a docstring and an argparse help string mention the file name). The wrapper never imports the harvester (pre-existing `test_wrapper_never_imports_the_harvester` PASSED). 116 baseline tests unweakened (§5). CR=0. Harvester untouched.

## 5. Scope / byte-identity / EOL / coverage

Working-tree diff vs `de93c15` (the diff vs base also contains the two handoff-issue commits `b7af490`, `57cbb3a` — handoff files only):

```
git diff --numstat
1   1   corpus_architect/__init__.py      <- V1 fence lift (adjudicated: one line)
51  7   corpus_architect/evaluate.py      <- C1 (a) + C2 (b)
18  4   corpus_architect/loop.py          <- C5 (e) + C6 (f)
1   1   pyproject.toml                    <- version 0.1.0 -> 0.2.0
275 2   tests/test_cli_wrapper.py         <- C1..C6 tests + C4 env + V2 drift pin
55  1   tests/test_schemas.py             <- C7 (g) alias/pin + near-gate witness
```

- Modified set == the handoff's expected set (iteration-1 five + `__init__.py` for V1). `corpus_architect/runner.py` unchanged (it already accepted `max_attempts`, `runner.py:152`).
- **Byte-identical (diff vs base EMPTY):** `schemas/` (both), `docs/`, `README.md`, `LICENSE`, `.gitattributes`, `.gitignore`, `.github/`, `tests/fixtures/`, `corpus_architect/configgen.py`, `request.py`, `cli.py`, `errors.py`, `__main__.py`, `runner.py`.
- **Baseline unweakened (AST proof, `qa_qc/reports/CA-V2-CARRIES_iter1_evidence/cmp_tests.py`):** comparing every function of the base (61c73a5) test files with the current ones —
  `tests/test_cli_wrapper.py`: base 58 functions → current 74; **REMOVED: 0**; **ADDED: 16** (15 carries + `test_version_drift_pin`); **CHANGED: 1** — `test_generated_config_passes_the_real_harvester_validate_config`, whose *only* delta is the `skipif` **reason** string; the skipif **condition** (`not HARVESTER_REFERENCE.is_file()`) is identical, so the test still runs whenever the file is present (it PASSED here).
  `tests/test_schemas.py`: base 59 → current 61; **REMOVED: 0**; **ADDED: 2**; **CHANGED: 0**.
  Decorator deltas across both files: exactly one (the reason string above) — no new `skip`/`xfail` marker anywhere.
  The **only three deleted lines** in the whole test diff are the mandated ones: the C4 literal path line, the C4 skip-reason line, and the C7 `CONFIDENCE_GATE = 0.75` literal (replaced by the alias). No existing assertion, threshold or expectation was altered.
- **EOL:** CR=0 in all six modified files (§2).
- **New fixtures:** none — the C7 near-gate witness is constructed in-test; the fenced fixtures are untouched.
- **Orphans / temp dirs:** `Get-CimInstance Win32_Process -Filter "Name like 'python%'"` shows no task-related process (only unrelated `mistral-vibe` / `LLM_to_NCM_Platform` processes). Both `git worktree`s I created (`ca_v2_falsify`, `ca_v2_basecount`) were removed — `git worktree list` shows only `C:/Git/Corpus Architect 57cbb3a [main]`, and both directories are gone. The mutation sandbox copy was deleted (`Test-Path` → False). The repo's untracked set is only the two coder reports, the two evidence directories and this QAQC evidence directory.
- **Harvester:** `git -C "C:\Git\Dataset Harvester" status --porcelain` → empty (only the unrelated "untracked cache is disabled" warning); `git diff --stat` there → empty. Read-only use only (source reads for the provider/staging/export-report semantics).

## 6. Falsification / mutation summary (my own runs, on copies)

**(a) Falsification at the pre-fix base `61c73a5`** — `git worktree add <temp> 61c73a5 --detach`, then the *current* `tests/test_cli_wrapper.py` + `tests/test_schemas.py` copied in (base source kept), `python -m pytest tests -q`:

```
11 failed, 123 passed in 25.31s
FAILED tests/test_cli_wrapper.py::test_provider_mirror_pins_the_harvester_semantics
FAILED tests/test_cli_wrapper.py::test_exit2_custom_max_attempts_reason_names_actual_count
FAILED tests/test_cli_wrapper.py::test_run_attempt_rejects_nonpositive_max_attempts
FAILED tests/test_cli_wrapper.py::test_providers_include_kaggle_with_zero_skipped_duplicates
FAILED tests/test_cli_wrapper.py::test_providers_huggingface_for_fresh_all_hf_package
FAILED tests/test_cli_wrapper.py::test_providers_category_scoped_union_of_both_sources
FAILED tests/test_cli_wrapper.py::test_require_providers_consumes_the_widened_set
FAILED tests/test_cli_wrapper.py::test_e2e_widened_providers_persist_in_the_record
FAILED tests/test_cli_wrapper.py::test_view_failure_note_counts_one_source
FAILED tests/test_cli_wrapper.py::test_view_failure_note_single_source_e2e
FAILED tests/test_cli_wrapper.py::test_staging_dir_records_true_per_category_path
```

Right-reason samples (verbatim): `AttributeError: module 'corpus_architect.evaluate' has no attribute '_QUALIFIED_KEY_PROVIDERS'` ·
`TypeError: run_attempt() got an unexpected keyword argument 'max_attempts'` ·
`assert [] == ['kaggle']` · `assert ['huggingface'] == ['huggingface', 'kaggle']` · `assert False is True` ·
`assert '1 view failure(s)' in 'export gate: 0 BLOCKED contributor(s), 0 REVIEW, 2 view failure(s)'` ·
`assert WindowsPath('.../harvested_datasets/staging') == .../harvested_datasets/python-exercises/staging`.

The 7 new tests that pass at base are legitimately base-green: the C3/C7 pin tests (they pin already-correct behaviour), the V2 drift pin (both version pins are `0.1.0` at base → no drift), the C4 env probe (carry d lives entirely in the test file — base-state failure proven separately by the direct probe in §3/C4), the C6 default-budget pin, and the C7 near-gate band (both gates are 0.75 at base). Capture: `qa_qc/reports/CA-V2-CARRIES_iter1_evidence/falsify_base_61c73a5.out.txt`.

**(b) V2 drift-pin mutation (my copy under `qa_qc/reports/`)** — tracked tree copied (643 files), `__version__` reverted:

```
E   AssertionError: assert '0.1.0' == '0.2.0'
FAILED tests/test_cli_wrapper.py::test_version_drift_pin
1 failed, 133 passed in 23.51s
(mutated binary) python -m corpus_architect --version -> corpus-architect 0.1.0
```

Honest control (same copy, unmutated): `134 passed in 25.69s`, `corpus-architect 0.2.0`. Reverse mutation
(pyproject → `0.1.0`, `__version__` 0.2.0) → the pin also fails. The sandbox was deleted afterwards.
Captures: `mut_revert.out.txt`, `mut_honest.out.txt`.

## 7. Failures

None. Every acceptance criterion (C1–C8) and both version items (V1, V2) are met on observed evidence;
the mandatory battery is green; no existing test was weakened, deleted, skipped or made vacuous;
no scope drift; no schema byte changed; no false canonical sentence found; EOL and byte-identity hold;
no orphan or temp directory left behind; the harvester is untouched.

## 8. Flags for the auditor (non-blocking, explicitly not failures)

- **F1 — C2 docstring precision.** `evaluate.mechanical_pass`'s docstring says "the top-level total is trusted
  when present, else the lists are summed", while the implementation trusts the total only when it is an
  `int` (not `bool`), clamps a negative total to 0, and falls back to the lists for a non-numeric total
  (the base raised `ValueError` on a non-numeric total). The reachable difference is limited to report shapes
  the harvester cannot emit (`view_failures_total` is composed as an int sum at HV `:10983`); a one-clause
  wording tweak would make the sentence exact. Not a criterion breach — the adjudicated semantics are shipped
  as ruled.
- **F2 — C1 evidence label.** `evaluate_criteria` now emits
  `manifest: providers from dataset-id provenance + duplicate_sources [...]` — a user-visible change to the
  persisted record's evidence text. No test asserted the previous wording, and the new text is accurate.
- **F3 — fenced fixtures still carry the old flat `staging_dir` string** (three `valid_attempt_record*.json`),
  byte-identical to base (adjudicated ACCEPTED). A future fixture refresh will be needed for cosmetic
  consistency with the corrected `package.staging_dir`.
- **F4 — C4's env override is test-side only.** `CA_HARVESTER_REFERENCE` changes the test module's reference
  constant; production behaviour is unchanged (the CLI takes the harvester path via `--harvester`), which
  matches C4's wording ("`tests/test_cli_wrapper.py` `HARVESTER_REFERENCE` reads `CA_HARVESTER_REFERENCE`").
- **F5 — falsification count delta.** My run reports `11 failed / 123 passed` where the coder reported
  `11 failed / 122 passed`; the delta is exactly the iteration-2 drift pin, which legitimately passes at the
  pre-fix base. Not a discrepancy in substance.
- **F6 — the two harvester-dependent tests skip off-box** (`skipif(not HARVESTER_REFERENCE.is_file())`),
  adjudicated ACCEPTED; the five provider tests (and all other C1 coverage) run everywhere.

## 9. UNVERIFIED (asserted by the coder, not executed here)

- The C5 comment's "live attempt confirms `harvested_datasets/<cat>/staging`" — I verified the per-category
  layout from the harvester **source** (docstring `:10-11`, layout comment `:3868`, `out_dir` composition
  `:5577`/`:8194`, staging helpers `:3962/:3970/:4792`), not from a live harvest run (the harvester is
  READ-ONLY and the test mandate is offline).
- A live end-to-end harvest against the real harvester was not run (out of scope; the suite is fake-harvester
  offline by contract).

## 10. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups + version reconciliation (iterations 1-2)
ROLE: QAQC
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: 57cbb3a
TREE_AT_RETURN: 6 modified, 5 untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_qa.md
BATTERY:
  pytest:           PASS 134 passed (116 baseline + 18 new)
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.2.0
  schemas-compile:  PASS (and byte-identical to base — fenced)
  harvester-untouched: PASS clean
  scope:            CLEAN (6 modified == handoff expected set; runner.py/configgen.py/cli.py/schemas/fixtures untouched)
  byte-identity:    CLEAN (schemas, fixtures, docs, runner, cli, configgen, request, errors, __main__ all diff-empty vs base)
  eol:              CLEAN (CR=0 in all six modified files)
CRITERIA:
  C1                MET — evaluate.py:51/:79-88 providers = dataset-id spelling UNION nonzero duplicate_sources; kaggle-with-zero-dups -> ['kaggle'], all-HF -> ['huggingface']; require_providers consumes it; base reds right-reason
  C2                MET — evaluate.py:219-226 single source; 1-failure report reads "1 view failure(s)", boolean unchanged; total-wins adjudicated and the premise confirmed in live HV (:10983)
  C3                MET — loop.py:226/:233-234 exit-0-no-manifest -> blocked, schema-valid, tombstone cleared (blocked in TERMINAL_OUTCOMES); pinned
  C4                MET — test_cli_wrapper.py:47-54 env lookup; reference test EXECUTED (PASSED); skip reason names the env truthfully; base file provably ignores the env
  C5                MET — loop.py:253 <out>/<category>/staging; e2e witnesses the path exists; old flat path gone; HV per-category layout confirmed at source level
  C6                MET — loop.py:131/:145/:155/:189/:230 dead param removed, max_attempts threaded + guarded, reason names the actual budget
  C7                MET — test_schemas.py:37/:53/:593 alias + owner-value pin; :601 and cli_wrapper:780 [0.7,0.75) witnesses route below the gate; boundary pins unmodified
  C8                MET — 134 green; schemas byte-identical; pyproject 0.2.0; CR=0; harvester clean; my falsification at 61c73a5 = 11 failed / 123 passed, all right-reason
  V1                CLOSED — __init__.py:14 0.1.0 -> 0.2.0 (one line); --version -> corpus-architect 0.2.0; pyproject 0.2.0 == __version__ 0.2.0
  V2                CLOSED — test_cli_wrapper.py:1069-1087 literal-free tomllib pin; my mutation (revert __version__) -> 1 failed / 133 passed (assert '0.1.0' == '0.2.0'); reverse mutation also reds; honest copy 134 passed
FIRSTHAND:
  - 1  C1 providers widened      PASS — probe: ['kaggle'] / ['huggingface'] / ['huggingface','kaggle']; require_providers satisfied
  - 2  C2 single source          PASS — note reads 1 not 2; boolean unchanged; inconsistent -> total wins (adjudicated)
  - 3  C3 exit-0-no-manifest     PASS — blocked / accepted False / confidence 0.0 / clear-request phase / schema-valid
  - 4  C4 env reference          PASS — executes locally (PASSED); truthful skip on a bad path; base ignores the env
  - 5  C5 true staging path      PASS — <out>/<cat>/staging recorded and present; old flat path absent
  - 6  C6 dead param + budget    PASS — signature (), keyword-only max_attempts, guard, threaded, reason names the actual count
  - 7  C7 gate pin + band        PASS — alias+owner-value pin; 0.7 witness routes request-more (not pass-to-architect); boundary pins intact
  - 8  C8 battery/scope/falsify  PASS — 134 green; schemas diff-empty; pyproject 0.2.0; my falsification 11F/123P right-reason
  - 9  V1/V2 version truth       PASS — 0.2.0 everywhere; literal-free pin; my mutation reds; iter2 = +20/-0 additive (reconstructed iter1 numstat 255/2 matches the coder report)
  - 10 adjudicated flags         PASS — five flags as ruled; no unadjudicated drift; fixtures byte-identical; test_schemas import is stdlib-only/offline
  - 11 truthfulness + scope      PASS — no print() outside cli.py; no harvester import; no probe special-casing; 116 baseline unweakened (AST: 0 removed, 1 reason-string change); CR=0; harvester untouched
FLAGS_FOR_AUDITOR:
  - F1 C2 docstring says the total is "trusted when present" while the code trusts an int only (bool excluded, negatives clamped, non-numeric falls back to the lists) — wording precision on impossible report shapes
  - F2 C1 changed the persisted record's providers evidence label (no test depended on the old text)
  - F3 the three fenced fixtures keep the stale flat staging_dir string (adjudicated ACCEPTED; a future fixture refresh should realign it)
  - F4 CA_HARVESTER_REFERENCE overrides the TEST-side constant only; production CLI behaviour unchanged (matches C4's wording)
  - F5 my falsification count is 11F/123P vs the coder's 11F/122P — the delta is the iteration-2 drift pin, legitimately base-green
  - F6 the two harvester-dependent tests skip off-box (adjudicated ACCEPTED); the five provider tests run everywhere
UNVERIFIED:
  - C5's "live attempt confirms harvested_datasets/<cat>/staging" — ASSERTED (not executed); layout verified from the harvester source instead
  - a live end-to-end harvest against the real harvester — NOT RUN (harvester READ-ONLY; offline test mandate)
VERDICT: PASS
=== END RETURN ===