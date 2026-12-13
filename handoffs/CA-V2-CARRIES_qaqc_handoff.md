# QAQC Handoff — `CA-V2-CARRIES` (iterations 1–2, full task)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `de93c15`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` — must stay UNTOUCHED.
> **Working tree at issue:** DIRTY — iteration-1 delivery (C1–C8) + iteration-2
> (V1/V2 version reconciliation): 6 modified + both coder reports + evidence
> **Task:** the seven v2 carries (a–g) + the version-truthfulness fix. This is the
> FIRST QAQC pass (iteration 1 went to an architect V1 decision, not QAQC).

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash). Verify C1–C8 +
V1/V2 + the adjudicated flags. Skepticism, not repair. Write only under
`qa_qc/reports/`; no commits; never modify task files; harvester READ-ONLY;
tests offline (fake harvester).

---

## 2. Binding inputs + architect adjudications

- `handoffs/CA-V2-CARRIES_coder_handoff.md` (C1–C8) and
  `handoffs/CA-V2-CARRIES_coder_handoff_iter2.md` (V1/V2 + adjudications).
- `docs/DESIGN_CLI_WRAPPER_V2.md` §5 (the carries, owner-approved).
- Coder reports: `qa_qc/reports/CA-V2-CARRIES_iter1_coder.md` and
  `..._iter2_coder.md` (both verbatim in §3).

**Architect adjudications (apply; flag with evidence if you disagree):**
- V1 was an ISSUER recon error (`__init__.py:14` pinned 0.1.0; the handoff said
  no other pins). Fence lifted for `corpus_architect/__init__.py` ONLY; the
  literal is now 0.2.0; a literal-free drift pin was added (V2).
- C2 total-wins on inconsistent reports ACCEPTED (the harvester composes
  `view_failures_total` from the per-category lists — HV :10981-10983 — so
  disagreement is a fabricated shape; genuine reports unaffected).
- C1 providers scope ACCEPTED as shipped (binding C1 = dataset-id spelling ∪
  nonzero `duplicate_sources`; `measure` stays pure; the design's optional
  sidecar read is a v2-judge carry, NOT part of C1).
- Stale `staging_dir` strings in the fenced fixtures ACCEPTED (opaque
  schema-legal data, never recomputed; a future fixture refresh may realign).
- `tests/test_schemas.py` importing `corpus_architect` ACCEPTED (offline; CI
  installs `-e .`). Mirror-pin skip off-box ACCEPTED.

---

## 3. Coder reports (verbatim)

### Iteration 1 (C1–C8):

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


### Iteration 2 (V1/V2):

# CA-V2-CARRIES iteration 2 — CODER report

## 1. Header

- Task: `CA-V2-CARRIES` — the seven cleanups (iteration 2: V1 version reconciliation)
- Role: CODER · Iteration 2 of 3 · Mode A (repo access)
- Binding contract: `handoffs/CA-V2-CARRIES_coder_handoff_iter2.md`
- Repo: `C:\Git\Corpus Architect` · base commit `de93c15` (recorded handoff base); dispatch
  base / live `HEAD` at work time: `b7af490` (iter2 handoff-issue commit)
- Tree at start: DIRTY — iteration-1 delivery (5 modified + `qa_qc/reports/CA-V2-CARRIES_iter1_coder.md`)
- Tree at return: DIRTY — 6 modified (iter1's 5 + `corpus_architect/__init__.py`), untracked:
  iter1 report + this report + `qa_qc/reports/CA-V2-CARRIES_iter2_evidence/`
- Date: 2026-12-13
- Scope executed: §3 item 1 (one-line `__version__` bump) + §3 item 2 (additive drift pin in
  `tests/test_cli_wrapper.py`). Nothing else; all iteration-1 changes left exactly as delivered.

## 2. Commands run + trimmed output

### 2.1 Full suite (main tree, honest)

```
> python -m pytest tests -q
........................................................................ [ 53%]
..............................................................           [100%]
134 passed in 36.03s
exit 0   (134 = 133 iter1 + 1 drift pin — matches the handoff expectation)
```

### 2.2 Pyflakes

```
> python -m pyflakes corpus_architect tests
(no output)
exit 0
```

### 2.3 Version output

```
> python -m corpus_architect --version
corpus-architect 0.2.0
exit 0
```

### 2.4 Tree state (after edits, before report files were written)

```
> git status --porcelain
 M corpus_architect/__init__.py
 M corpus_architect/evaluate.py
 M corpus_architect/loop.py
 M pyproject.toml
 M tests/test_cli_wrapper.py
 M tests/test_schemas.py
?? qa_qc/reports/CA-V2-CARRIES_iter1_coder.md
> git rev-parse --short HEAD
b7af490
```

### 2.5 The literal bump (`git diff corpus_architect/__init__.py`)

```
@@ -11,4 +11,4 @@ from __future__ import annotations

 __all__ = ["__version__"]

-__version__ = "0.1.0"
+__version__ = "0.2.0"
```

`__all__` unchanged; one line, one file — exactly the V1 fence lift.

## 3. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| V1 — bump `__version__` to 0.2.0; `--version` prints 0.2.0 matching pyproject | **MET** | §2.5 diff; `python -m corpus_architect --version` → `corpus-architect 0.2.0` (§2.3); `cli.py:21,33` reads `from . import __version__` (untouched, fenced) |
| V2 — additive drift pin in `tests/test_cli_wrapper.py`: pyproject `[project] version` (tomllib) == `corpus_architect.__version__`; `--version` output contains `__version__`; no hard-coded literal | **MET** | `tests/test_cli_wrapper.py:1069-1087` `test_version_drift_pin`; `+import tomllib` at `:22`; parsed via `tomllib.load(fh)["project"]["version"]`; assertions use only the parsed value and `corpus_architect.__version__` — zero version literals in the test body; suite 134 passed (§2.1) |
| §3.3 Nothing else changes; iter1 delivery intact | **MET** | §5 scope table: only the two permitted files differ from the iter1-recorded state |
| Battery expectations | **MET** | 134 passed / pyflakes 0 / `corpus-architect 0.2.0` / CR=0 (§2.1–2.3, §5) |
| Mutation proof on a COPY under `qa_qc/reports/` | **MET** | §6: mutated copy `1 failed, 133 passed`; honest copy `134 passed` |
| Architect adjudications (C2, C1, staging_dir, test_schemas import, mirror-pin skip) — "ACCEPTED as shipped, no change" | **MET** | Zero edits to `evaluate.py`, `loop.py`, `test_schemas.py`, fixtures: their diffs vs HEAD are identical to the iter1-recorded values (§5) |

## 4. Firsthand checks

### 4.1 V1 — live binary truthfulness

After the bump, `python -m corpus_architect --version` printed `corpus-architect 0.2.0`
(exit 0) and `pyproject.toml:7` reads `version = "0.2.0"` (untouched this iteration; its
diff vs HEAD is still the single iter1 line `-version = "0.1.0"` / `+version = "0.2.0"`,
verified with `git diff pyproject.toml`). The two former pins now agree.

### 4.2 V2 — drift pin mechanics (no third literal)

The pin: opens `REPO_ROOT / "pyproject.toml"` in binary, `tomllib.load(fh)["project"]["version"]`
→ `declared`; asserts `corpus_architect.__version__ == declared`; then
`subprocess.run([sys.executable, "-m", "corpus_architect", "--version"], cwd=REPO_ROOT)`
and asserts returncode 0 and `corpus_architect.__version__ in proc.stdout`. Python 3.14.6
locally; `tomllib` is stdlib and `requires-python = ">=3.11"` (pyproject `:9`) bounds it.
The test is purely additive: `test_console_module_help` above it is byte-identical to the
iter1 delivery (its 10 lines re-appear verbatim in the edit's context), and no existing
test was modified.

### 4.3 Environment note

`corpus_architect` is not installed site-wide (import from `%TEMP%` fails); resolution is
via cwd (`python -m pytest`), so the mutation sandbox needed no isolation trick — running
inside the copy imports the copy.

## 5. Scope / byte-identity / EOL

`git diff --numstat` at return vs the iteration-1 report's recorded values
(`qa_qc/reports/CA-V2-CARRIES_iter1_coder.md` §5: pyproject 1/1, test_cli_wrapper 255/2,
evaluate/loop/test_schemas as delivered):

| Path | numstat now | iter1 | Delta this iteration |
|---|---|---|---|
| `corpus_architect/__init__.py` | 1/1 | 0/0 (fenced, untouched) | **the V1 bump (permitted)** |
| `tests/test_cli_wrapper.py` | 275/2 | 255/2 | +20 insertions, 0 deletions — exactly the new test block; existing hunks untouched |
| `pyproject.toml` | 1/1 | 1/1 | none (iter1 version bump intact) |
| `corpus_architect/evaluate.py` | 51/7 | 51/7 | none |
| `corpus_architect/loop.py` | 18/4 | 18/4 | none |
| `tests/test_schemas.py` | 55/1 | 55/1 | none |

Other fences: `git status --porcelain` shows no change to schemas/, docs/, README, LICENSE,
`.gitattributes`, `.gitignore`, ci.yml, fixtures, the cycle log, `configgen.py`,
`request.py`, `cli.py`, `runner.py`, `errors.py`, `__main__.py` — none appear as modified.
Harvester repo (`C:\Git\Dataset Harvester`) READ-ONLY respected: `git status --porcelain`
there returned empty (exit 0); no writes made.

EOL: CR byte-scan (byte 13) of every file I created/modified:
`corpus_architect/__init__.py` CR=0, `tests/test_cli_wrapper.py` CR=0,
`corpus_architect/evaluate.py` CR=0, `corpus_architect/loop.py` CR=0,
`pyproject.toml` CR=0, `tests/test_schemas.py` CR=0, sandbox `__init__.py` CR=0,
both evidence `.out.txt` files CR=0 (written via `[IO.File]::WriteAllText` with CRLF
normalized, LF-only) — and this report. The repo-wide scan additionally hits only
pre-existing artifacts (`LICENSE` at base and historical `qa_qc/reports/CA-SCHEMA-1_*`
evidence), none of them in this task's diff.

## 6. Falsification (mutation proof)

Copy of the full tracked tree (642 files) to
`qa_qc/reports/CA-V2-CARRIES_iter2_evidence/mutation_sandbox/` (no `.git`), with
`__version__` set back to `"0.1.0"` while the copy's `pyproject.toml` stays `"0.2.0"`
(`Select-String` confirmed `__init__.py:14: __version__ = "0.1.0"` / `pyproject.toml:7:
version = "0.2.0"`):

```
> python -m pytest tests -q          (run inside the mutated copy)
E       AssertionError: assert '0.1.0' == '0.2.0'
...
FAILED tests/test_cli_wrapper.py::test_version_drift_pin - AssertionError: as...
1 failed, 133 passed in 27.39s
```

The mutated copy also reproduced the V1 symptom live:
`python -m corpus_architect --version` → `corpus-architect 0.1.0` (the stale-attribute lie),
which is precisely the state the pin now forbids. Full capture:
`qa_qc/reports/CA-V2-CARRIES_iter2_evidence/mutation_pytest.out.txt`.

Honest control (same copy, `__version__` restored to `"0.2.0"`):

```
134 passed in 26.53s
sandbox --version => corpus-architect 0.2.0
```

Full capture: `qa_qc/reports/CA-V2-CARRIES_iter2_evidence/honest_sandbox_pytest.out.txt`.
The sandbox directory was deleted after the proof (`Test-Path` → `False`); only the two
`.out.txt` evidence files remain under `qa_qc/reports/CA-V2-CARRIES_iter2_evidence/`.
Main tree honest run: 134 passed (§2.1). No orphan processes; all commands ran in
foreground and returned.

## 7. Failures

None. (Battery all green; the only failing run in this report is the intentional mutation.)

## 8. Open flags for the next role

- None new. Carried-forward adjudication context (no action needed, already ruled
  ACCEPTED): C2 total-wins-on-inconsistent-reports ships as-is; C1 providers scope ships
  as-is (sidecar read deferred to a v2 carry); stale `staging_dir` strings in fixtures;
  `test_schemas.py` importing `corpus_architect`; mirror-pin skip off-box.
- The two evidence `.out.txt` captures were saved through PowerShell string capture; the
  em-dash in the mutated test's comment line renders as `?` in that console-decoded
  capture. The failure lines themselves (`assert '0.1.0' == '0.2.0'`, FAILED/summary) are
  verbatim; QAQC can re-run the mutation in seconds if byte-exact capture is wanted.

## 9. === HANDOFF RETURN === block

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups (iteration 2: V1 version reconciliation)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: b7af490
TREE_AT_RETURN: 6 modified, 3 untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter2_coder.md
BATTERY:
  pytest:           PASS 134 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.2.0
  scope:            CLEAN
  eol:              CLEAN
PRIOR_ITEMS:
  - V1    CLOSED — diff: -__version__ = "0.1.0" / +__version__ = "0.2.0" (corpus_architect/__init__.py:14); python -m corpus_architect --version -> "corpus-architect 0.2.0"
  - V2    CLOSED — tests/test_cli_wrapper.py::test_version_drift_pin (tomllib pyproject version == __version__; --version stdout contains __version__; no version literal); mutation proof on copy under qa_qc/reports/: 0.1.0 vs pyproject 0.2.0 -> "1 failed, 133 passed" (assert '0.1.0' == '0.2.0'); honest copy -> "134 passed"; honest main tree -> "134 passed"
FILES_CHANGED:
  - corpus_architect/__init__.py — __version__ "0.1.0" -> "0.2.0" (one line; __all__ unchanged)
  - tests/test_cli_wrapper.py — additive: +import tomllib (:22), +test_version_drift_pin (:1069-1087); no existing test changed (+20/-0 vs iter1)
  - qa_qc/reports/CA-V2-CARRIES_iter2_coder.md — this report (new)
  - qa_qc/reports/CA-V2-CARRIES_iter2_evidence/mutation_pytest.out.txt — mutation capture (new)
  - qa_qc/reports/CA-V2-CARRIES_iter2_evidence/honest_sandbox_pytest.out.txt — honest-copy capture (new)
TESTS_ADDED: 1
DEVIATIONS: NONE
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff de93c15 --stat -- schemas    # must be EMPTY (fenced)
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Expected: **134 passed** (116 baseline + 17 carries + 1 drift pin); pyflakes 0;
`corpus-architect 0.2.0`; schemas compile + byte-identical; harvester CLEAN;
CR = 0; no orphans/temp dirs.

**Architect-observed (compare, do not trust):** 134 passed (28 s); pyflakes 0;
`--version` prints `corpus-architect 0.2.0`; pyproject `0.2.0` ==
`__version__` `0.2.0`; schemas diff empty; harvester clean; CR=0 in the three key
files; the drift pin (`test_version_drift_pin`, test_cli_wrapper.py:1069-1085)
is literal-free (tomllib + live `--version`).

---

## 5. Firsthand requirements

1. **C1 providers:** `measure` derives providers from manifest per-dataset
   dataset-id spelling (`kaggle:` → kaggle, else huggingface) UNION nonzero
   `duplicate_sources`; a kaggle-only dataset with ZERO skipped duplicates still
   yields `kaggle`; a fresh all-HF package yields `huggingface`;
   `require_providers` consumes the widened set. (Read evaluate.py; run the
   tests; the widened set must fail at base for the right reason.)
2. **C2 view-failure single source:** `mechanical_pass` reads ONE source; a
   genuine report with 1 view failure reports 1 (not 2); the boolean unchanged;
   the total-wins-on-inconsistent choice matches the adjudication.
3. **C3:** the exit-0-no-manifest branch (loop.py:223) is pinned — blocked,
   schema-valid record, tombstone cleared.
4. **C4:** `HARVESTER_REFERENCE` reads `CA_HARVESTER_REFERENCE` (default the
   literal); the skip reason names the env truthfully; the reference test
   executes locally (1 passed).
5. **C5:** `package.staging_dir` records `<output_dir>/<category>/staging` (the
   TRUE path); the old flat `<output_dir>/staging` is gone; a fake-harvester e2e
   witnesses the path exists.
6. **C6:** the dead `_harvest_failure_outcome(harvest_exit)` param is
   removed/used; a caller passing custom `max_attempts` gets a reason naming it
   (e.g. 2 → "after 2 bounded attempts").
7. **C7:** the test gate constant is pinned equal to `evaluate.CONFIDENCE_GATE`
   (no drift); a constructed record at confidence in [0.7,0.75) routes BELOW the
   gate (not pass-to-architect); the boundary pins (:570/:576) intact.
8. **C8:** 134 green; schemas byte-identical; pyproject 0.2.0; falsification at
   61c73a5 (coder reported 11 failed / 122 passed — verify the failures are the
   new behavior/defect tests failing right-reason, the passes legitimate).
9. **V1/V2:** `--version` 0.2.0; the drift pin is literal-free and FAILS if
   `__version__` is reverted (mutation proof on YOUR copy); only
   `corpus_architect/__init__.py` (1 line) + the additive test changed vs the
   iteration-1 state; no existing test weakened.
10. **Flags as adjudicated:** no unadjudicated drift from the five accepted
    flags; the fenced fixtures unchanged; test_schemas importing the package is
    offline-safe.
11. **Truthfulness + scope:** read the diff — every docstring/comment true; no
    print() in library code; the wrapper never imports the harvester; no probe
    special-casing; the 116 baseline tests unweakened; CR=0; harvester untouched.

---

## 6. Verdict rules

FAIL if any C/V criterion unmet, any existing test weakened beyond the
adjudicated changes, the drift pin survives a revert, schemas touched, scope
drift, a false doc sentence, EOL broken, orphans, or overclaim. PASS only when
all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-V2-CARRIES_iter1_qa.md` (one report covering both
iterations); end it and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups + version reconciliation (iterations 1-2)
ROLE: QAQC
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_qa.md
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
FIRSTHAND:
  - <item 1..11>    PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES.
