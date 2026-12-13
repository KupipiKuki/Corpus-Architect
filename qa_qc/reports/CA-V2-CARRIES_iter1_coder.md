# CA-V2-CARRIES iteration 1 — CODER report

## 1. Header

- **Task:** CA-V2-CARRIES — the seven live-confirmed cleanups (a–g)
- **Role:** CODER · **Iteration:** 1 · **Mode:** A (repo access)
- **Repo:** `C:\Git\Corpus Architect` · **Base:** `61c73a5` · **Dispatch base:** `de93c15` (diff = handoff file only)
- **Baseline observed at start:** `python -m pytest tests -q` → **116 passed** · tree clean
- **Binding contract:** `handoffs/CA-V2-CARRIES_coder_handoff.md` (C1–C8 verbatim, §5 battery, §6 return)
- **Date:** 2026-12-13

## 2. Commands run + trimmed output (verbatim)

```powershell
python -m pytest tests -q
# 133 passed in 30.46s                     (116 prior + 17 new; exit 0)
python -m pyflakes corpus_architect tests
#                                          (no output) exit 0
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
# schemas compile
git status --porcelain
#  M corpus_architect/evaluate.py
#  M corpus_architect/loop.py
#  M pyproject.toml
#  M tests/test_cli_wrapper.py
#  M tests/test_schemas.py
git -C "C:\Git\Dataset Harvester" status --porcelain
#  warning: untracked cache is disabled on this system or location   (only; porcelain output EMPTY = clean)
```

Named runs:

```powershell
python -m pytest "tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config" -v
# PASSED — 1 passed in 2.60s               (reference test EXECUTES locally, not skipped → C4)
$env:CA_HARVESTER_REFERENCE="C:\nonexistent\hv.py"; python -m pytest <same test> -rs
# SKIPPED [1] tests\test_cli_wrapper.py:336: no harvester reference file at the CA_HARVESTER_REFERENCE path (env-overridable)
python -m pytest "tests/test_cli_wrapper.py::test_staging_dir_records_true_per_category_path" "tests/test_cli_wrapper.py::test_e2e_widened_providers_persist_in_the_record" -v
# 2 passed in 2.61s                        (fake-harvester e2e: true staging_dir + widened providers)
python -m corpus_architect --version
# corpus-architect 0.1.0                   (reads FENCED __init__.py:14 — see §8 flag V1)
```

Note: the generic battery line `python gemma_dataset_harvester.py --help` belongs to the harvester
repo; superseded here by the handoff §5 battery (harvester is READ-ONLY reference for this task).

## 3. Per-criterion table

| # | Verdict | Evidence (observed) |
|---|---------|---------------------|
| C1 | **MET** | `corpus_architect/evaluate.py:27` (`_QUALIFIED_KEY_PROVIDERS = frozenset({"kaggle"})`), `:51` `provider_of_dataset_id` (partition-first-':', mirror of HV :7623-7647 verified against the reference), `measure` unions dataset-id provenance (`:79-83`) with nonzero duplicate_sources; consumed by require_providers (`:158-165`). Tests: `tests/test_cli_wrapper.py:613` (kaggle-with-zero-dups → `["kaggle"]`), `:623` (all-HF → `["huggingface"]`), `:633` (category-scoped union), `:644` (require_providers satisfied on widened set), `:662` (e2e record), `:389` (mirror pinned equal to live HV `QUALIFIED_KEY_PROVIDERS`/`HF_PROVIDER`/`provider_of_dataset_id` over 6 probe ids). All pass; 6 fail at base (`[] == ['kaggle']`, `['huggingface'] == ['huggingface','kaggle']`, `assert False is True`). |
| C2 | **MET** | `evaluate.py:219-226` — single source: integer `view_failures_total` trusted when present, else per-category lists summed; never both (HV :10981-10983 proves the total IS the list sum). Boolean `passed = blocked == 0 and view_failures == 0` unchanged (`:235`). Tests `tests/test_cli_wrapper.py:866` (composed 1-failure report → note contains `1 view failure(s)`, not `2 view failure(s)`; boolean False unchanged; clean → True/0; absent-total fallback → 2) and `:889` (e2e reason names 1). At base: `assert '1 view failure(s)' in 'export gate: 0 BLOCKED contributor(s), 0 REVIEW, 2 view failure(s)'` — fails right-reason. |
| C3 | **MET** | Pin test `tests/test_cli_wrapper.py:539`: harvest exit 0, spec writes no manifest → `record["outcome"] == "blocked"`, `accepted is False`, `confidence == 0.0`, reason contains `exited 0` + `no harvest_manifest.json`, `RECORD_VALIDATOR.validate(record)` passes, phases `["open-request","harvest","export-check","clear-request"]` (terminal → tombstone cleared). Behavior unchanged — passes at base by design (it is a pin of loop.py:232-233). |
| C4 | **MET** | `tests/test_cli_wrapper.py:47-54`: `HARVESTER_REFERENCE = Path(os.environ.get("CA_HARVESTER_REFERENCE", r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py"))`; skipif reason (`:338`) names the env truthfully. Reference test executed locally (`1 passed in 2.60s`); with env → absent path it SKIPS with the honest reason. New probe test `:360` re-executes the module with the env set in a fresh interpreter → constant follows the env; at the base file the lookup did not exist (manual probe: `BASE test file, CA_HARVESTER_REFERENCE set -> C:\Git\Dataset Harvester\gemma_dataset_harvester.py` — env ignored). |
| C5 | **MET** | `corpus_architect/loop.py:253`: `"staging_dir": (output_dir / category / "staging").as_posix()` (HV layout :3868/5577/8194 verified in reference). FAKE_SRC (`tests/test_cli_wrapper.py:112-119`) now mirrors the per-category staging layout. Test `:935`: recorded == `attempt_dir/harvested_datasets/<category>/staging`, `is_dir()` True, `sample.jsonl` exists, old flat `<out>/staging` not created, record schema-valid. At base: `WindowsPath('.../harvested_datasets/staging') == .../harvested_datasets/python-exercises/staging` fails right-reason. |
| C6 | **MET** | `loop.py:131` dead `harvest_exit` param removed (call site `:226`); `run_attempt` gains keyword-only `max_attempts` (`:145`, guard `:155-156`), threaded into `runner.harvest_with_retry(max_attempts=…)` (`:189`) and the exit-2 reason now names the actual budget (`:230`). `runner.py` needs NO change (harvest_with_retry already took `max_attempts`, :152). Tests: `:492` custom budget 2 → 2 harvests, reason `after 2 bounded attempts`, no `3 bounded attempts`, schema-valid; `:510` default reason == constant (3); `:518` nonpositive budget raises `CorpusArchitectError`. At base: `TypeError: run_attempt() got an unexpected keyword argument 'max_attempts'`. |
| C7 | **MET** | `tests/test_schemas.py:37` now imports `corpus_architect.evaluate` (the drift gap the auditor found), `:53` `CONFIDENCE_GATE = evaluate.CONFIDENCE_GATE` (no re-declaration), `:593` pins `CONFIDENCE_GATE == evaluate.CONFIDENCE_GATE == 0.75` (alias + owner literal). Near-gate witness: `:601` constructed 10-criteria record at 7/10 = 0.7 — `REQUEST_VALIDATOR`+`RECORD_VALIDATOR`-valid, band assertion `0.7 <= confidence < evaluate.CONFIDENCE_GATE` (drops to ≤0.7 gate ⇒ suite fails), `_routes_through_the_gate` True, outcome `request-more`, never pass-to-architect; plus production routing pin `tests/test_cli_wrapper.py:780` (e2e 0.70 → request-more). Boundary pins `test_record_fixture_sits_exactly_on_the_gate` / `test_below_gate_record_sits_below_the_gate` present and unchanged. Pin tests pass at base by design (they guard FUTURE drift). |
| C8 | **MET** | `133 passed` (116 prior unmodified + 17 new), pytest exit 0; pyflakes exit 0; schemas compile and are byte-identical to HEAD (`git diff -- schemas` empty); all other fenced paths byte-identical (§5); CR=0 in every modified file; harvester porcelain clean; falsification at `61c73a5`: **11 failed, 122 passed** (all behavior-change carries fail right-reason, §6); worktree removed; `pyproject.toml:7` → `version = "0.2.0"`; no other tracked-tree version pins (remaining `0.1.0` hits are the fenced `__init__.py:14` — see flag V1 — and historical `qa_qc/reports/**` evidence artifacts); no orphan processes, no stray temp dirs. |

## 4. Firsthand checks (against the READ-ONLY harvester reference)

- `provider_of_dataset_id` rule (HV :7623-7647): `prefix, sep, _rest = str(dataset_id).partition(":"); if sep and prefix in QUALIFIED_KEY_PROVIDERS: return prefix; return HF_PROVIDER` — mirrored exactly (`evaluate.py:51-62`); live cross-check passes over `"org/raw-hf", "kaggle:org/pin", "weird:literal", "a:b:c", "unknown", ""` (test `:389`).
- `QUALIFIED_KEY_PROVIDERS = frozenset({KAGGLE_PROVIDER})` (HV :7620), `HF_PROVIDER = "huggingface"` (HV :6413), `KAGGLE_PROVIDER = "kaggle"` (HV :6581) — mirror equality pinned live.
- HV export report ( :10981-10983 ): `report["view_failures_total"] += len(view_failures)` per category → the total composes the lists; reading both double-counts (confirms C2's premise).
- HV staging layout: `out_dir = Path(global_cfg["output_dir"]) / category` (HV :5577, :8194) + `out_dir / "staging" / …` (HV :4008, layout comment :3868) → `<output_dir>/<category>/staging` (confirms C5).
- HV sidecars: `provider` written only for non-HF (HV :4103-4113) → HF dataset-id is the provider source (confirms C1's parenthetical).

## 5. Scope / byte-identity / EOL / coverage

```
git diff --numstat
51  7   corpus_architect/evaluate.py
18  4   corpus_architect/loop.py
1   1   pyproject.toml
255 2   tests/test_cli_wrapper.py
55  1   tests/test_schemas.py
```

- Modified set == handoff §4 expected set. `corpus_architect/runner.py` NOT modified — the handoff
  lists it as "(f, if threading max_attempts)"; `harvest_with_retry` already accepted the parameter
  (runner.py:152), only the loop needed to pass it.
- `git diff --stat -- schemas` → empty (both schemas FENCED byte-identical).
- `git diff --stat -- configgen.py request.py cli.py errors.py __init__.py __main__.py docs README.md LICENSE .gitattributes .gitignore .github tests/fixtures` → empty (fences clean).
- Deleted lines in tests (all 3 are the mandated changes, no existing assertion touched):
  the literal default line of `HARVESTER_REFERENCE` (replaced by the env lookup + default), the old
  skipif reason string, and `CONFIDENCE_GATE = 0.75` (replaced by the evaluate alias).
  The FAKE_SRC staging block is additive; all 116 prior tests pass unchanged → **0 forced updates.**
- CR byte scan: `CR count = 0` for all five modified files (read_bytes().count(b'\r')).
- New fixtures: NONE — C7's near-gate witness is constructed in-test (declared; fenced fixtures untouched).
- Orphans: `Get-CimInstance Win32_Process -Filter "Name like 'python%'"` matching `fake_harvester|cw_probe` → empty.
  Repo status shows no new stray files; the d-probe temp dir reported `probe dir removed -> True`.

## 6. Falsification results (worktree at `61c73a5`, never stash, removed)

`git worktree add <temp> 61c73a5 --detach` + copy of ONLY the two updated test files (base source kept):

```
python -m pytest tests -q
FAILED tests/test_cli_wrapper.py::test_provider_mirror_pins_the_harvester_semantics
FAILED tests/test_cli_wrapper.py::test_exit2_custom_max_attempts_reason_names_actual_count
FAILED tests/test_cli_wrapper.py::test_run_attempt_rejects_nonpositive_max_attempts
FAILED tests/test_cli_wrapper.py::test_providers_include_kaggle_with_zero_skipped_duplicates
FAILED tests/test_cli_wrapper.py::test_providers_huggingface_for_fresh_all_hf_package
FAILED tests/test_cli_wrapper.py::test_providers_category_scoped_union_of_both_sources
FAILED tests/test_cli_wrapper.py::test_require_providers_consumes_the_widened_set
FAILED tests/test_cli_wrapper.py::test_e2e_widened_providers_persist_in_the_record
FAILED tests/test_cli_wrapper.py::test_view_failure_note_counts_one_source - ...
FAILED tests/test_cli_wrapper.py::test_view_failure_note_single_source_e2e - ...
FAILED tests/test_cli_wrapper.py::test_staging_dir_records_true_per_category_path
11 failed, 122 passed in 29.01s
```

Right-reason samples: `assert [] == ['kaggle']`; `['huggingface'] == ['huggingface', 'kaggle']`;
`assert '1 view failure(s)' in '…2 view failure(s)'`; `WindowsPath('.../harvested_datasets/staging') == .../python-exercises/staging`;
`TypeError: run_attempt() got an unexpected keyword argument 'max_attempts'`.

The 6 passing new tests at base are by design: c/g tests PIN unchanged behavior (loop.py:232 branch,
gate equality, the [0.7,0.75) band at gate=0.75 — they guard future drift and cannot red-light on the
base that is already correct), and carry d lives entirely in the test file, whose base-state failure was
proven by the direct probe (§2: base file + env set → literal path returned, env ignored).
Cleanup: `git worktree remove --force <temp>`; `git worktree list` → main only; `Test-Path` → False.

## 7. Failures

None. Every acceptance criterion met; battery green; no red anywhere in the run set.

## 8. Open flags for the next role (QAQC / auditor)

- **V1 (handoff recon vs reality, needs architect ack):** handoff §3 says "cli.py --version reads
  [pyproject]" and C8 says "no other version pins exist" — both inaccurate. `cli.py --version` reads
  `corpus_architect/__init__.py:14` (`__version__ = "0.1.0"`), a live second pin that is FENCED.
  I followed the handoff (bumped pyproject only). Consequence observed: `corpus-architect --version`
  still prints `0.1.0` while pyproject says `0.2.0`. Reconciling (un-fencing `__init__.py` for a
  one-line bump, or making `__version__` dynamic) is an architect decision, out of my scope.
- **C2 adjudication detail:** with an inconsistent crafted report (integer top-level total present
  but disagreeing with the per-category lists) the TOTAL wins — defensible because HV composes the
  total from the lists (:10981-10983), so disagreement is a fabricated shape; the boolean for genuine
  HV reports is unchanged. Scrutinise if you hold the opposite preference (lists-first).
- **C1 note:** design §5(a)'s "read the per-category staging sidecars for non-HF provider confirmation"
  is NOT implemented — C1 verbatim (the binding text) defines providers as dataset-id spelling ∪ nonzero
  duplicate_sources, and measure() stays pure-over-the-manifest (sidecar reads would touch disk).
- **Stale strings in fenced fixtures:** all three `valid_attempt_record*.json` keep the old
  `harvested_datasets/staging` string in `package.staging_dir` (fenced byte-identical; schema-legal
  opaque strings, never recomputed). Only a future fixture refresh task can realign them.
- **test_schemas.py isolation changed by design:** it now imports `corpus_architect.evaluate` (the
  carry-g fix). `evaluate` is pure stdlib-level, so the suite remains offline; CI installs `-e .`
  (ci.yml:18) so the import resolves there.
- The mirror pin `test_provider_mirror_pins_the_harvester_semantics` (and the pre-existing reference
  test) skip where the harvester tree is absent (CI) — the widened semantics stay pinned by the
  five provider tests which run everywhere.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven live-confirmed cleanups (a-g)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 61c73a5
HEAD_AT_RETURN: de93c15
TREE_AT_RETURN: 5 modified, 1 untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_coder.md
BATTERY:
  pytest:           PASS 133 passed (116 prior + 17 new)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS (and byte-identical to HEAD — fenced)
  harvester-untouched: PASS clean
  scope:            CLEAN (modified == handoff §4 set; runner.py not needed)
  eol:              CLEAN (CR=0 in all 5 modified files)
CRITERIA:
  C1              MET — evaluate.py:51/:79-88 widened providers; 6 tests green, red at base ("[] == ['kaggle']")
  C2              MET — evaluate.py:219-226 single source; note reads 1 not 2 (base: "2 view failure(s)")
  C3              MET — test_cli_wrapper.py:539 exit-0-no-manifest → blocked, schema-valid, tombstone cleared
  C4              MET — test_cli_wrapper.py:47-54 env lookup; reference test executed locally (1 passed); skip reason truthful
  C5              MET — loop.py:253 <out>/<category>/staging; test:935 path exists, old flat path gone
  C6              MET — loop.py:131/145/189/230; custom budget 2 → reason "after 2 bounded attempts"
  C7              MET — test_schemas.py:37/:53/:593 gate alias+pin; :601 + cli_wrapper:780 [0.7,0.75) band routed below
  C8              MET — 133 passed; fences byte-identical; CR=0; harvester clean; falsification 11 failed/122 passed at 61c73a5 (worktree removed); pyproject 0.2.0
FILES_CHANGED:
  - corpus_architect/evaluate.py — (a) provider_of_dataset_id mirror + measure() providers widened; (b) mechanical_pass single view-failure source; require_providers evidence label
  - corpus_architect/loop.py — (e) true per-category staging_dir; (f) dead param removed, max_attempts threaded (param+guard+retry call+exit-2 reason)
  - pyproject.toml — version 0.1.0 → 0.2.0
  - tests/test_cli_wrapper.py — (d) env-overridable HARVESTER_REFERENCE + truthful skip reason; FAKE_SRC mirrors per-category staging; 14 new tests (a×5+mirror, b×2, c, d, e, f×3)
  - tests/test_schemas.py — (g) imports evaluate, gate constant aliased + owner-value pin, near-gate band record; 3 new tests
FORCED_UPDATES:
  NONE — no existing test's expectation changed (test-file deletions are only the C4 constant/reason and the C7 alias lines; all 116 prior tests pass verbatim)
TESTS_ADDED: 17
APPROACH:
  Each carry landed as the handoff's named fix at the recon-located line, with the harvester
  reference re-verified firsthand (provider semantics, staging layout, view-failure composition).
  Behavior-change carries (a/b/e/f) got paired unit/e2e tests designed to fail at base for the
  exact defect; unchanged-behavior carries (c/g) got pure pin tests plus the band witness pinned
  against the production gate. The fake harvester was extended additively to mirror the real
  per-category staging layout so staging_dir existence is witnessed, not just string-equality.
  No schema, runner, CLI, or fixture file was touched; runner.py needed nothing because
  harvest_with_retry already accepted max_attempts — only the loop failed to pass it.
DEVIATIONS: NONE for the implementation; flag V1 — the handoff recon's "cli.py --version reads
  [pyproject]/no other version pins exist" is inaccurate (__init__.py:14 pins 0.1.0, fenced, so
  --version still prints 0.1.0 after the pyproject bump); C8's literal instruction was followed.
RISKS_FOR_AUDIT:
  - mechanical_pass total-wins-on-inconsistent-reports choice (§8 flag 2)
  - __version__/pyproject divergence until V1 is decided
  - fenced fixtures still carry the old flat staging_dir string (schema-legal opaque data)
  - test_schemas.py now imports corpus_architect (intended; offline-safe; CI installs the package)
VERDICT: DONE
=== END RETURN ===
