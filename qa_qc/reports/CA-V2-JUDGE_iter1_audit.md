> Persisted 2026-12-14 by the Architect from the read-only `vibe_audit.ps1` dispatch
> (Mistral Large 4, `mistral-large-4-0`; evidence `%TEMP%\opencode\vibe\CA-V2-JUDGE-audit-1\evidence`;
> `tree_unchanged: true`, `outcome: finished`, exit 0).

All evidence is in hand. Here is the complete audit report.

---

# CA-V2-JUDGE ΓÇö AUDITOR report (iteration 1, final gate)

**Scope of review.** I read the binding contract (`handoffs/CA-V2-JUDGE_auditor_handoff.md`), both coder handoffs, the iter1/iter2 coder reports, all three QAQC reports (iter1 FAIL-procedural, iter2 FAIL-probe-defect, iter3 PASS), the probe instrument, the design (`docs/DESIGN_CLI_WRAPPER_V2.md` ┬º2/┬º8), and the changed code end-to-end (`judge.py`, `loop.py`, `cli.py`, `errors.py`, `tests/test_judge.py`, the CA-V2-JUDGE section of `tests/test_cli_wrapper.py`), plus the schema overlay and `request.validate_attempt_record` / `configgen.resolve_llm` (the mirror target). I re-ran the read-only battery and performed my own independent probes; the tree is unchanged (`git status`: 3 modified, 0 untracked; HEAD `dc220e8`).

## Dimension 1 ΓÇö Advisory invariant: HOLDS (structural + behavioral)

- **Structural.** In `loop.py`, `suitability_review` appears exactly twice in code: the `review_attempt(...)` call at :236 and the record-literal placement at :300 (after `verdict`, before `outcome`). `accepted`, `outcome`, `reason`, `confidence`, `criteria_results`, `approved` are computed at :228ΓÇô261 solely from `evaluate.*` outputs, all *before* the review exists; no verdict computation reads `suitability_review` (grep-confirmed). `validate_attempt_record` only validates. The schema places `suitability_review` as a top-level optional object, outside `verdict`.
- **Behavioral.** The twin-run tests (`test_advisory_invariance_judge_score_zero_keeps_verdict`, `..._score_one_keeps_below_gate_routing`, `test_corrupt_split_..._verdict_unchanged`) compare all six fields via `_verdict_triple` (accepted/reason/confidence/criteria_results/approved_datasets/outcome) against judge-free twins and pass in the 281-green suite.
- **Falsification (first-hand).** On a temp copy I inserted `if suitability_review["score"] < 0.5: accepted = False` after the accepted assignment: `rc=1, FAILED tests/test_cli_wrapper.py::test_advisory_invariance_judge_score_zero_keeps_verdict`; pristine control copy `rc=0`. The twin test is non-vacuous and the invariant is enforced by test, not by inspection.

## Dimension 2 ΓÇö D3 egress: AIRTIGHT when unconfigured

- `resolve_judge(None, env={})` ΓåÆ `None`; api-key-only env ΓåÆ `None` (observed). Partial model/base_url ΓåÆ bounded `JudgeConfigError` (observed). Nothing derives a judge from `--llm-config`/`CA_LLM_*`: `cli.py:79` resolves the judge only from `--judge-config` + `CA_JUDGE_*` (grep-confirmed).
- `review_attempt` returns the D3 shape at the top, **before** any file read. First-hand probe with `load_split_rows` monkeypatched to raise and a corrupt `train.jsonl` on disk: the `judge=None` call still returned the verbatim D3 evidence `judge not configured (D3): no endpoint called; nothing sent` ΓÇö the read was never reached. A spy on `http_judge_caller` recorded **0 constructions** on both the `judge=None` and zero-rows paths; the caller factory is built only after a non-empty sample and only when `judge is not None` (`judge.py` :431). No socket exists on these paths (the factory only closes over a config; `urlopen` runs inside the returned caller, never invoked in tests).

## Dimension 3 ΓÇö J1 failure contract + persistence: HOLDS

- First-hand matrix: unconfigured / zero-rows / caller-raises / garbage payload / corrupt split all yield `assessed:false`, `judge_model:null`, `score:null`, `sampled:[]`, **exactly one** `judge_error` aspect with bounded evidence (corrupt split evidence names `CorpusArchitectError: train.jsonl line 1 ...`); success yields `assessed:true`, model-id-only, score, aspects, sorted-unique `sampled`, `reviewed_at` (observed: `judge-x`, `0.4`, `['org/ds']`).
- All six produced review shapes validate under `schemas/attempt_record.schema.json` (Draft202012) injected into the valid fixture (observed, 0 errors).
- The iter2 read/sample guard is present (`judge.py:417-423`): `load_split_rows`+`sample_records` inside `try/except Exception` ΓåÆ `_unassessed(...)`; the e2e test proves a successful harvest with a corrupt split still persists a schema-valid `attempt_record.json` with the verdict triple identical to the no-judge twin. The CLI surfaces only one bounded `error:` line (`CorpusArchitectError` handler; `RecordError`/`JudgeConfigError`/`JudgeResponseError` all subclass it) ΓÇö no traceback.

## Dimension 4 ΓÇö Asymmetric verification: ACCEPTABLE (CLI-only)

`assert_distinct_endpoint` rejects an identical `(base_url.rstrip('/'), model)` pair (trailing slash normalized ΓÇö tested), allows different model on same base_url; called in `cli.main` after both configs resolve, before `run_attempt` (cli.py:79-80), pinned by `test_cli_rejects_judge_identical_to_harvest_endpoint` (exit 1, one bounded line, no workspace/invocation). A direct `run_attempt` library caller bypasses it ΓÇö acceptable: the CLI is the operator surface and the design fence targets operator configuration; recorded as an observation, not a defect.

## Dimension 5 ΓÇö D1 determinism + 3/2 stratification: HOLDS

Independently recomputed the documented rank `sha256(f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}")`: got `[('train',1),('train',5),('train',0),('eval',3),('eval',1)]` == independent want; same-seed identical, seed-1 differs, no cross-split padding (`min(k, len(pool))`, observed on 2/0 pools); `sampled_dataset_ids` sorted-unique (observed `['d0/x','d1/x','d1/y','d2/x']`); index tiebreak pinned by test on a same-sha pool; pinned fixture indices (train 4,5,1 / eval 0,3) asserted with an independent in-test recompute.

## Dimension 6 ΓÇö Schema fidelity + allow_nan=False: HOLDS

Both schema blob hashes equal `7a568e3` (`90705fe5ΓÇª`, `f5b41ee9ΓÇª`); `git diff 7a568e3 -- schemas` is empty; both compile. Writer: `json.dumps(record, indent=2, allow_nan=False)` wrapped in a bounded `RecordError` (loop.py:309-315). `parse_judgement` rejects NaN/┬▒inf (the bare literals `json.loads` accepts) via `math.isfinite`, bool, out-of-range, and malformed aspects *before* the writer. The poisoned-NaN caller test asserts the persisted file contains no `NaN` constant (strict `parse_constant` re-load).

## Dimension 7 ΓÇö Protocol truthfulness: HOLDS

`write_protocol` emits "evaluation is deterministic, PLUS an ADVISORY semantic suitability judge (design option C)ΓÇª nothing is sent without an explicit judge config (owner decision D3)ΓÇª never changes the verdictΓÇª Gate: confidence >= 0.75"; the criteria list and 0.75 gate are kept; "deterministic evaluation only" no longer appears in emitted text (only in a docstring noting the lifted freeze). Pinned by `test_protocol_names_advisory_judge_and_d3` (green).

## Dimension 8 ΓÇö Test integrity: HOLDS

`python -m pytest tests -q` ΓåÆ **281 passed** (observed, 21.5s). vs `7a568e3`: the only removed line in `tests/test_cli_wrapper.py` is the import line (gained `judge`); `test_schemas.py` untouched; `test_judge.py` is new; the probe's AST check (docstrings stripped) reports `removed=[] changed=[] added=22` for the wrapper. All four mutants are valid programs and killed by their intended tests ΓÇö I reproduced all four first-hand on temp copies, control pristine: (a) `FAILED test_advisory_invariance_judge_score_zero_keeps_verdict`, (b) `FAILED test_review_attempt_unconfigured_j1_caller_never_invoked`, (c) `FAILED test_sample_records_pinned_indices_match_documented_rank` (compiles, rc=1 ΓÇö the iter2 probe defect is fixed), (d) `FAILED test_writer_refuses_nan_record_last_line_guard` (DID NOT RAISE), each rc=1, control exit codes [0,0,0,0]. Offline: no `socket`/`urlopen`/`requests` in tests (grep ΓÇö comments only); every caller is an injected fake/sentinel.

## Dimension 9 ΓÇö Scope/fences: CLEAN

`git status --porcelain`: 3 modified (`corpus_architect/judge.py`, `tests/test_cli_wrapper.py`, `tests/test_judge.py`), 0 untracked ΓÇö exactly the iter2 subset of the declared changed set. `git diff 7a568e3` on all fenced paths (schemas, docs, fixtures, README, LICENSE, dotfiles, .github, cycle_log, evaluate/runner/configgen/request) = **0 bytes**. Harvester repo `C:\Git\Dataset Harvester` status: clean (0 lines). CR=0 on every changed file (byte scan). Version 0.5.0 in both `pyproject.toml` and `__init__.py`; `test_version_drift_pin` green; `python -m corpus_architect --version` ΓåÆ `corpus-architect 0.5.0`. `pyflakes corpus_architect tests` exit 0.

## Dimension 10 ΓÇö Design coherence + residual risks

- Faithful to option C + D1/D3/J1-J3: top-level advisory `suitability_review`, separate judge config, deterministic 3/2 sample, J1 persistence, model-id-only.
- **Whole-package sampling** (not only `approved_datasets`): consistent with the binding live-attempt note (verified live: `attempts/REQ-2026-12-12-001/attempt-1` has `approved_datasets == []` and must stay reviewable) and with design ┬º2. It never misrepresents approval: `sampled` lives outside `verdict`, and the schema describes it as "datasets the review sampled rows from". Consistent.
- **`{}` explicit config** ΓåÆ bounded partial-config `JudgeConfigError` (observed). Defensible: "unconfigured" is literal (no file AND both model/base_url env empty); an explicit file signals intent to configure.
- **`temperature: 0` wire field** (`judge.py:344`): extra field not pinned by the handoff; harmless on OpenAI-compatible endpoints. Suggestion only.
- **Broad `except Exception`** around read/sample and caller/parse: catches every judge-side fault into J1 (never aborts the attempt); `KeyboardInterrupt`/`SystemExit` are `BaseException` and not caught. Side effect: an internal judge-code bug also degrades to J1 ΓÇö acceptable for an advisory layer whose record still persists and validates.
- **Untested live HTTP path**: `http_judge_caller`'s socket round-trip is code-reviewed only (offline fence); its failure paths are exercised via injected fakes at the `review_attempt` level. Residual risk, disclosed by the coder, not a defect under the fence.

**Verdict: no verdict influence, no egress when unconfigured, J1 persists and validates, schema byte-identical, no test weakened, no material defect survives.**

=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE ΓÇö advisory suitability judge (option C)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, read-only)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: dc220e8
TREE_AT_RETURN: 3 modified, 0 untracked
REPORT_PATH: NONE (body in chat; architect persists)
BATTERY:
  pytest:           PASS 281 passed
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.5.0
  schemas-compile:  PASS
  schema-fenced:    PASS byte-identical
  harvester-untouched: PASS clean
  scope:            CLEAN
  eol:              CLEAN
CRITERIA:
  D1 MET ΓÇö independent sha256 rank recompute matches [('train',1),('train',5),('train',0),('eval',3),('eval',1)] @ seed 0; same-seed identical, seed-1 differs, no cross-split padding, sampled sorted-unique
  D3 MET ΓÇö judge=None returns before any file read (load_split_rows sentinel never fired on corrupt data), 0 http_judge_caller constructions, no caller; verbatim D3 evidence recorded; judge never derived from --llm-config/CA_LLM_*
  J1 MET ΓÇö all six failure shapes (unconfigured/zero-rows/caller-raises/garbage/corrupt-split) yield assessed:false, null pair, sampled:[], exactly one judge_error aspect, schema-valid and persisted (incl. iter2 read/sample guard, e2e corrupt-split test)
  J2 MET ΓÇö judge_model carries model id only (observed 'judge-x', no URL); assert_distinct_endpoint pair-equality at cli.main before run_attempt, CLI test exit 1 bounded line no invocation
  J3 MET ΓÇö sampled carries sorted-unique qualified source_dataset ids, same spelling as approved_datasets (observed ['org/ds'] / ['d0/x','d1/x','d1/y','d2/x'])
INVARIANT:
  advisory-only     HOLDS ΓÇö suitability_review only at loop.py:236 (call) and :300 (record placement, after verdict before outcome); verdict fields computed from evaluate.* before the review; twin tests green; mutant (a) first-hand killed rc=1 FAILED test_advisory_invariance_judge_score_zero_keeps_verdict (control rc=0)
  no-egress-unconfigured HOLDS ΓÇö resolve_judge(None,{}) -> None; review_attempt returns before any read/caller/socket; spy on http_judge_caller = 0 constructions on None/empty paths
  j1-persists       HOLDS ΓÇö J1 record persisted and validates in e2e tests and in my 6-shape schema validation (0 errors); CLI prints one bounded error line, never a traceback
MUTATIONS:
  - accepted flip ΓÇö KILLED (auditor-reproduced on copy: rc=1 FAILED tests/test_cli_wrapper.py::test_advisory_invariance_judge_score_zero_keeps_verdict; control rc=0)
  - J1 rename ΓÇö KILLED (auditor-reproduced: rc=1 FAILED tests/test_judge.py::test_review_attempt_unconfigured_j1_caller_never_invoked; control rc=0)
  - inverted rank ΓÇö KILLED (auditor-reproduced, mutant compiles: rc=1 FAILED tests/test_judge.py::test_sample_records_pinned_indices_match_documented_rank; control rc=0)
  - allow_nan=True ΓÇö KILLED (auditor-reproduced: rc=1 FAILED tests/test_cli_wrapper.py::test_writer_refuses_nan_record_last_line_guard; control rc=0)
FINDINGS:
  1. [observation] cli.py:79-80 ΓÇö asymmetric verification is enforced only at the CLI; a direct run_attempt library caller bypasses assert_distinct_endpoint ΓÇö acceptable (operator surface is the CLI; pinned by CLI test), residual noted
  2. [observation] judge.py:344-345 ΓÇö HTTP payload sends an extra "temperature": 0 wire field not pinned by the handoff; harmless on OpenAI-compatible endpoints
  3. [observation] judge.py:417-429 ΓÇö broad except Exception also degrades internal judge-code bugs to J1 (BaseException not caught); acceptable for advisory semantics, record still persists and validates
  4. [observation] judge.py:111-119 ΓÇö an explicit empty {} --judge-config raises bounded partial-config JudgeConfigError rather than returning None (observed); "unconfigured" is literal: no file AND both model/base_url env empty
  5. [observation] loop.py:236 ΓÇö the judge samples the WHOLE finalized package, not only approved_datasets; consistent with the binding live-attempt note (attempts/REQ-2026-12-12-001/attempt-1 has approved_datasets == []) and never misrepresents approval (sampled sits outside verdict, schema describes it as review-sampled)
REQUIRED-CHANGES:
  NONE
SUGGESTIONS:
  - pin or drop the "temperature": 0 wire field in a future contract revision ΓÇö owner: architect (coder to implement)
  - document that run_attempt does not itself re-run assert_distinct_endpoint (CLI-only enforcement) ΓÇö owner: coder (docstring note)
UNVERIFIED:
  - http_judge_caller live socket round-trip (headers, timeout, response shape) ΓÇö ASSERTED by code review only; offline fence means no test opens a connection
VERDICT: APPROVE
=== END RETURN ===