# CA-V2-JUDGE — iteration 1 — CODER report

**Task:** the ADVISORY suitability judge (design option C) for the CLI wrapper.
**Base commit:** `7a568e3` (baseline 201 passed, version 0.4.0). HEAD at issue `e2570d2`
(handoff doc only; the working tree was CLEAN).
**Tree at return:** left DIRTY per the return contract; no commit made.

## What was built

- **`corpus_architect/judge.py` (new):** `resolve_judge` (J1/D3 — mirrors
  `configgen.resolve_llm`'s file-shape/precedence with its own `CA_JUDGE_*`
  env names; unconfigured returns `None`, never raises; partial config
  raises a bounded `JudgeConfigError`), `assert_distinct_endpoint` (J2 —
  `(base_url.rstrip('/'), model)` pair equality against the harvest
  `local_llm`), `load_split_rows` + `sample_records` +
  `sampled_dataset_ids` (J3/D1 — deterministic 3 train / 2 eval by
  ascending `sha256(f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}")`,
  never padded across splits), `build_messages` (J4 — intent, every
  `criteria[].description`, bounded rows: strings ≤1500 chars, lists capped
  at 5 items, total prompt capped), `parse_judgement` (J4 — finite score in
  [0,1], bool rejected, non-empty string name/assessment/evidence per
  aspect, extra TOP-LEVEL keys ignored, extra aspect keys rejected),
  `http_judge_caller` (J5 — stdlib urllib POST to
  `base_url.rstrip('/') + '/chat/completions'`, `Authorization` header only
  with a non-empty api_key, 30 s timeout, bounded `JudgeResponseError` on
  transport/HTTP/JSON-shape faults; never exercised against a socket in
  tests), `review_attempt` (J6 — always returns a complete coherent
  review; unconfigured/zero-rows/failed-caller all degrade to the J1 shape
  with EXACTLY one `judge_error` aspect).
- **`corpus_architect/loop.py`:** `run_attempt` gains keyword-only
  `judge=None, judge_caller=None, judge_seed=judge.DEFAULT_JUDGE_SEED`;
  the review is built after `dataset_approvals` and before the routing
  `if`; the record gains top-level `suitability_review` placed after
  `verdict`, before `outcome`; the record is serialized with
  `json.dumps(record, indent=2, allow_nan=False)` (refusal wrapped as a
  bounded `RecordError` — the CLI never shows a traceback); the emitted
  `qaqc_protocol.md` names the ADVISORY judge + D1/D3 truthfully and drops
  "deterministic evaluation only" (criteria list and the 0.75 gate kept).
  Nothing else in the loop changed: `accepted`, `confidence`, `outcome`,
  `reason`, `criteria_results`, `approved_datasets` are untouched by the
  judge (pinned by twin-run tests).
- **`corpus_architect/cli.py`:** `--judge-config`, `--judge-seed`
  (int, default 0); `resolve_judge` → `assert_distinct_endpoint` →
  `run_attempt(..., judge=..., judge_seed=...)`, all inside the existing
  bounded `except CorpusArchitectError` handler.
- **`corpus_architect/errors.py`:** `JudgeConfigError`,
  `JudgeResponseError` (both `CorpusArchitectError`; bounded messages).
- **Version:** 0.5.0 in BOTH `pyproject.toml` and
  `corpus_architect/__init__.py`; the existing three-way drift pin
  (`test_version_drift_pin`) is green against the live `--version` output.
- **Tests:** `tests/test_judge.py` (new, 69 tests, pure/offline — every
  caller an injected fake or sentinel) and 9 new tests appended to
  `tests/test_cli_wrapper.py` (loop integration, advisory invariance,
  J1 persistence, protocol truth, NaN poisoning, writer guard, CLI
  flag threading, CLI-level J2). No existing test assertion was changed
  (only the module import line gained `judge`).

## Battery (observed)

```
python -m pytest tests -q                 -> 279 passed in ~20 s
                                            (201 baseline + 78 new; 0 failed)
python -m pyflakes corpus_architect tests -> exit 0, no output
python -m corpus_architect --version      -> corpus-architect 0.5.0
schemas compile check (Draft202012Validator.check_schema x2) -> schemas compile
git status --porcelain                    -> 6 modified, 3 untracked (this report included)
git -C "C:\Git\Dataset Harvester" status --porcelain -> CLEAN (no output)
```

### Fences

- `git diff 7a568e3 -- schemas docs tests/fixtures README.md LICENSE
  .gitattributes .gitignore .github qa_qc/cycle_log.md
  corpus_architect/evaluate.py corpus_architect/runner.py
  corpus_architect/configgen.py corpus_architect/request.py` → **empty**
  (byte-identical). `schemas/` untouched; the schema already carried
  `suitability_review` + the assessed/judge coupling overlay.
- Harvester repo: read-only throughout; status CLEAN.
- No new dependency: judge.py imports stdlib (`urllib`, `json`, `hashlib`,
  `math`, `os`, `pathlib`) plus the existing `yaml` (the same dependency
  `configgen` already uses for `resolve_llm`).
- CR scan (`grep -rlP '\r'` over every changed/new file): 0 matches — LF only.

## J-criteria evidence

- **J1** — `resolve_judge(None, env={})` → `None` (pinned); file-only,
  env-only, per-key file-wins, unknown key, non-string value, both partial
  shapes, empty api_key, unreadable file all pinned in
  `tests/test_judge.py`; `--judge-config`/`--judge-seed` (default 0) on
  `corpus-architect run`, threaded in `cli.main` (pinned by
  `test_cli_judge_flags_thread_through_main`).
- **J2** — `assert_distinct_endpoint`: identical pair raises (naming the
  shared endpoint), trailing-slash normalised, different model same
  base_url passes, different base_url passes, `judge=None` passes
  (5 tests); called from `cli.main` before `run_attempt`; CLI-level exit-1
  path pinned by `test_cli_rejects_judge_identical_to_harvest_endpoint`
  (no workspace, no invocation).
- **J3** — `load_split_rows` (missing → [], blanks skipped, non-object line
  = bounded error) and `sample_records`: exactly 3+2 on ample pools, `min`
  on short pools with no cross-split padding, same-seed identical,
  seed 0 vs 1 differ, chosen rows are pool members, EXACT pinned line
  indices (train 4,5,1; eval 0,3 at seed 0 on the 6/4 fixture) with the
  documented digest recomputed independently in the test; index tiebreak
  pinned on a same-sha pool; `sampled_dataset_ids` sorted-unique.
- **J4** — `build_messages` carries intent + every criterion description +
  bounded rows (a 5000-char field truncated to 1500; total prompt capped);
  `parse_judgement`: valid, int score, extra top-level keys ignored;
  rejects non-object (4 shapes), missing/null score, bool score, string
  score, NaN/Infinity/-Infinity (the bare literals json.loads ACCEPTS),
  out-of-range (−0.01/1.01/42), empty/missing/non-list aspects, missing/
  empty/non-string aspect fields, extra aspect keys.
- **J5** — `http_judge_caller` builds the stdlib caller (url join, header
  discipline, timeout, bounded errors, `choices[0].message.content`);
  offline suite: tests inject fakes, the HTTP path is never pointed at a
  socket.
- **J6** — `review_attempt`: unconfigured → J1 shape with the verbatim D3
  evidence and the caller NEVER invoked (recording + exploding sentinels);
  configured + zero rows → J1 "no sampleable rows", caller never invoked;
  caller raises / returns garbage / invalid payload → J1 naming the
  bounded failure; success → assessed true, model id only, parsed score/
  aspects, sorted-unique sampled ids, `reviewed_at` UTC Z. Exactly one
  aspect asserted on EVERY `assessed:false` review.
- **J7** — twin-run tests: a judge scoring 0.0 on a passing attempt and a
  judge scoring 1.0 on a below-gate attempt leave
  accepted/reason/confidence/criteria_results/approved_datasets/outcome
  byte-identical to judge-free runs; `suitability_review` placed after
  `verdict`, before `outcome` (key-order pin); record serialized with
  `allow_nan=False`; the emitted protocol names the ADVISORY judge + D1/D3
  and no longer says "deterministic evaluation only" (criteria ids and
  0.75 kept — the pre-existing protocol test stays green unmodified).
- **J8** — `schemas/` byte-identical to `7a568e3` (empty diff); every
  persisted record in the new tests — unconfigured, judge-failed, poisoned
  NaN, and judged-success — passes `RECORD_VALIDATOR` (schema + overlay)
  and the loop's `validate_attempt_record`.
- **J9** — 279 passed (201 baseline unchanged + 78 new), pyflakes exit 0,
  both schemas compile, version 0.5.0 with the drift pin green, CR=0,
  harvester CLEAN, all fenced paths byte-identical.
- **J10** — see mutants below: all four KILLED, control (pristine copy)
  passes all four.

## J10 falsification (on copies, outside the repo)

Method: a pristine copy of `corpus_architect/`, `tests/`, `schemas/`,
`pyproject.toml` was made in the OS temp dir; the four kill tests were
first run on the pristine copy (control: 4/4 PASS, proving the copies
import their own mutated package), then each mutant was applied as a
single minimal sed edit on its own copy and its intended test re-run.

- **(a)** insert `if suitability_review["score"] is not None and score < 0.5:
  accepted = False` after the accepted assignment →
  `test_advisory_invariance_judge_score_zero_keeps_verdict` **FAILED**
  (twin comparison red) — KILLED.
- **(b)** rename the unassessed aspect `judge_error` → `judge_failure` (the
  handoff's alternative "non-`judge_error` name" form) →
  `test_review_attempt_unconfigured_j1_caller_never_invoked` **FAILED**
  (J1 shape assertion red) — KILLED.
- **(c)** invert the sampling rank (`reverse=True` on the digest sort) →
  `test_sample_records_pinned_indices_match_documented_rank` **FAILED**
  (pinned indices red) — KILLED.
- **(d)** `allow_nan=False` → `allow_nan=True` in the record dump, with a
  NaN score fed through a poisoned caller →
  `test_writer_refuses_nan_record_last_line_guard` **FAILED** (the NaN
  persisted, no refusal) — KILLED.

## Deviations (conservative readings, all preserve the fences)

1. `load_split_rows`' non-object / non-JSON line raises the base bounded
   `CorpusArchitectError` (loud data fault; the handoff names no class).
   It is NOT degraded to a J1 aspect: a corrupt finalized split is a
   package fault, not a judge failure.
2. Mutant (b) uses the "non-`judge_error` name" variant the handoff allows
   (equally killed); the two-aspect variant was blocked by session
   tooling policy, not by design.
3. The finite-score persistence test (`test_writer_refuses_nan_record_last_line_guard`)
   simulates an upstream parse regression with a pass-through
   `parse_judgement` monkeypatch: with J4 intact a NaN can never reach the
   writer, so the mutant-(d) kill requires exercising the writer guard as
   the last line of defense directly. On correct code the writer refuses
   (bounded `RecordError`, no file); on mutant (d) the NaN persists and
   the test goes red.
4. `sample_records` returns train selections first, then eval selections,
   each in ascending rank order (J3 pins membership and determinism, not
   list order).
5. An explicitly passed but EMPTY `{}` `--judge-config` raises the
   partial-config error rather than returning `None` (J1's `None` case is
   literal: no file AND both model/base_url env empty).
6. `parse_judgement` rejects extra keys INSIDE aspect objects (the record
   schema pins `additionalProperties:false` there; a verbose judge degrades
   to J1 rather than persisting an invalid record).
7. The `RecordError` wrap around the `allow_nan=False` refusal keeps the
   CLI's one-bounded-line discipline (never a traceback); J7 pins the
   serialization, not the exception type.

## Risks for the auditor

- `http_judge_caller`'s live path (socket, headers, timeout, response
  shape) is code-reviewed only — the offline fence means no test ever
  opens a connection; its failure paths are exercised only through the
  injected-caller fakes at the `review_attempt` level.
- The unassisted evidence wordings ("no sampleable rows...", "judge
  failure: ...") are writer-chosen; only the D3 unconfigured evidence is
  pinned verbatim by the handoff.
- The HTTP payload sends `"temperature": 0` (not pinned by the handoff;
  harmless on OpenAI-compatible endpoints, but it is an extra wire field).
- The judge samples the finalized splits of the WHOLE package (not only
  approved datasets) per the handoff's live-attempt note —
  `verdict.approved_datasets == []` attempts are still reviewable.

=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: e2570d2
TREE_AT_RETURN: 6 modified, 3 untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter1_coder.md
BATTERY:
  pytest:           PASS 279 passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  J1  MET — resolve_judge None-if-unconfigured + bounded partial errors + CLI flags threaded (12 tests; flags pinned via cli.main recorder)
  J2  MET — assert_distinct_endpoint pair-equality raises, rstrip-normalised, called in cli.main before run_attempt (5 unit + 1 CLI test)
  J3  MET — deterministic 3/2 sample by the documented sha256 rank, no cross-split padding, exact indices pinned (train 4,5,1; eval 0,3 @ seed 0), sampled ids sorted-unique
  J4  MET — bounded prompt (intent + criteria + rows, 1500-char fields) + strict parse rejecting non-finite/bool/out-of-range/empty aspects, extra top-level keys ignored
  J5  MET — stdlib urllib caller, Bearer only with non-empty key, 30s timeout, bounded errors; offline suite, never exercised against a socket
  J6  MET — review_attempt always coherent: unconfigured/no-rows/failed-caller/bad-payload all J1 with EXACTLY one judge_error aspect; success carries model-id-only + score + aspects + sampled + reviewed_at
  J7  MET — suitability_review after verdict before outcome; twin-run tests prove accepted/confidence/outcome/reason/criteria_results/approved_datasets byte-identical with vs without a judge; record dumped with allow_nan=False; protocol names the judge + D1/D3, drops "deterministic evaluation only"
  J8  MET — schemas/ byte-identical to 7a568e3 (empty diff); every persisted record incl. J1 and unconfigured shapes passes the schema + overlay and validate_attempt_record
  J9  MET — 279 passed (201 baseline + 78 new), pyflakes 0, schemas compile, version 0.5.0 both files + drift pin green, CR=0, harvester clean, all fenced paths byte-identical
  J10 MET — all four mutants KILLED on copies; pristine-copy control passes all four kill tests
NEW_TESTS:
  - tests/test_judge.py (69) — J1 config resolution (12), J2 endpoint distinctness (5), J3 split loading + stratified sampling + pinned indices (15), J4 prompt bounding + strict parse (24 incl. parametrized), J5 caller factory (1), J6 review builder + J1 failure shapes + seed threading (12)
  - test_advisory_invariance_judge_score_zero_keeps_verdict — J10(a) kill: judge 0.0 on a passing attempt changes nothing (twin comparison + record placement)
  - test_advisory_invariance_judge_score_one_keeps_below_gate_routing — judge 1.0 on a below-gate attempt changes routing nothing
  - test_unconfigured_judge_run_records_d3_j1_shape — D3: sentinel caller never invoked; J1 shape persisted + validates
  - test_configured_judge_failure_persists_j1_and_keeps_verdict — J1 on a failed call; record persists, verdict untouched
  - test_poisoned_nan_caller_yields_j1_and_valid_persistence — NaN literal payload caught by parse_judgement; strict-JSON file
  - test_writer_refuses_nan_record_last_line_guard — J10(d) kill: allow_nan=False refusal, no file persisted
  - test_protocol_names_advisory_judge_and_d3 — protocol truthfulness (no "deterministic evaluation only"; ids + 0.75 kept)
  - test_cli_judge_flags_thread_through_main — --judge-config/--judge-seed parse + thread; unconfigured default None/0
  - test_cli_rejects_judge_identical_to_harvest_endpoint — CLI-level J2: exit 1, bounded line, no invocation
CHANGED_TESTS:
  - NONE (the pre-existing protocol test kept its criterion-ids + 0.75 assertions unmodified; only the module import line gained `judge`)
FILES_CHANGED:
  - corpus_architect/judge.py — NEW: the advisory judge (J1-J6: config, endpoint check, sampling, prompt, parse, caller, review builder)
  - corpus_architect/loop.py — judge threading (kw-only judge/judge_caller/judge_seed), suitability_review placement, allow_nan=False + bounded RecordError wrap, truthful protocol block
  - corpus_architect/cli.py — --judge-config/--judge-seed, resolve_judge + assert_distinct_endpoint before run_attempt
  - corpus_architect/errors.py — JudgeConfigError, JudgeResponseError
  - corpus_architect/__init__.py — version 0.5.0
  - pyproject.toml — version 0.5.0
  - tests/test_judge.py — NEW (69 tests)
  - tests/test_cli_wrapper.py — +9 judge tests (import line extended with `judge`)
  - qa_qc/reports/CA-V2-JUDGE_iter1_coder.md — this report
MUTANTS:
  - (a) advisory score flips accepted — KILLED by test_advisory_invariance_judge_score_zero_keeps_verdict
  - (b) non-judge_error aspect name on the assessed:false path — KILLED by test_review_attempt_unconfigured_j1_caller_never_invoked
  - (c) inverted sampling rank order — KILLED by test_sample_records_pinned_indices_match_documented_rank
  - (d) allow_nan=True with a poisoned NaN-score caller — KILLED by test_writer_refuses_nan_record_last_line_guard
DEVIATIONS:
  - load_split_rows non-object line raises the base bounded CorpusArchitectError (class unspecified by the handoff; loud data fault, not a J1 degrade)
  - mutant (b) implemented as the handoff's alternative non-judge_error name (session tooling blocked the two-aspect edit; equally killed)
  - the finite-score persistence test monkeypatches parse_judgement to a pass-through to exercise the writer guard as the last line of defense (with J4 intact a NaN cannot reach the writer)
  - sample_records output order: train selections then eval selections, each in rank order (J3 does not pin list order)
  - an explicitly empty {} --judge-config raises partial-config rather than returning None (J1's None case is literal: no file AND both env empty)
  - parse_judgement rejects extra keys inside aspect objects (schema additionalProperties:false; a verbose judge degrades to J1)
  - the allow_nan=False refusal is wrapped as a bounded RecordError (CLI one-line discipline; J7 pins the serialization, not the exception type)
RISKS_FOR_AUDITOR:
  - http_judge_caller's live socket path is code-reviewed only (offline fence); its failure modes are tested via injected fakes at the review_attempt level
  - judge_error evidence wordings (other than the verbatim D3 one) are writer-chosen
  - the HTTP payload sends temperature: 0 (an extra wire field the handoff does not pin)
  - the judge samples the WHOLE finalized package, not only approved datasets (per the handoff's live-attempt note)
VERDICT: DONE
=== END RETURN ===
