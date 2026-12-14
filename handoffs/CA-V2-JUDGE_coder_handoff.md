# Coder Handoff — `CA-V2-JUDGE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (code baseline `7a568e3`, baseline 201 passed, version 0.4.0)
> **Working tree at issue:** CLEAN
> **Authority:** owner decisions D1 and D3 (confirmed 2026-12-14) + the CA-V2-
> SCHEMA/OVERLAY work already landed. Implement the ADVISORY suitability judge
> (design option C) on top of the existing deterministic loop.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the advisory semantic
suitability judge. It plugs between the deterministic evaluation and routing in
`corpus_architect/loop.py`, is configured by a **separate judge endpoint**, samples
the attempt's finalized train/eval rows deterministically, records a
`suitability_review`, and **never changes the verdict**. You do not verify your own
work — an independent QAQC pass follows.

Rules: schema changes are **NOT** allowed here (the schema already carries
`suitability_review` with the structural overlay — leave `schemas/` byte-identical).
No code behavior change except the judge annotation and the `allow_nan=False`
serialization hardening. No new dependencies (stdlib `urllib`, `json`, `hashlib`,
`math` only). No commits. UTF-8/LF (CR=0). Tests offline. Harvester READ-ONLY.

---

## 2. Owner decisions of record (binding)

- **D1 (sampling):** deterministic sample of **5** qualified records, stratified
  **3 train / 2 eval**, seed fixed in config (default `0`, `--judge-seed` override).
  Sampling never pads one split from the other: a short pool yields fewer samples.
- **D3 (egress):** nothing is ever sent unless an explicit judge endpoint is
  configured (`--judge-config` YAML or `CA_JUDGE_MODEL`/`CA_JUDGE_BASE_URL`/
  `CA_JUDGE_API_KEY`). With **no** judge config the run is **skipped** (no socket,
  no call) and the record is still marked **`assessed: false`** with **one
  `judge_error` aspect** naming "not configured". With a configured judge, a
  failed call also yields `assessed: false` + one `judge_error` aspect (J1) and
  the record still persists.
- **J1:** failed judge = `assessed:false`, `judge_model:null`, `score:null`, exactly
  **one** aspect named `judge_error`; the attempt record persists and validates.
  (Making "exactly one" a writer invariant answers the CA-V2-SCHEMA-OVERLAY
  auditor's open flag.)
- **J2:** `judge_model` carries the **model id only** — never the endpoint.
- **J3:** `sampled` carries qualified dataset-id strings (`source_dataset`), the same
  spelling as `verdict.approved_datasets`.
- **Asymmetric verification (design §2):** the judge must not be the same mechanism
  that harvested the data. Reject a judge config whose `(base_url, model)` pair is
  identical to the harvest endpoint's pair; a different model on the same base_url is
  allowed.

---

## 3. Acceptance criteria (verbatim)

> **J1 — Judge config resolution (D3).**
> New `judge.resolve_judge(config_path, env=None) -> dict[str, str] | None` in
> `corpus_architect/judge.py`, mirroring `configgen.resolve_llm`'s file-shape and
> precedence but with its own env names: YAML `{model, base_url, api_key}`; unknown
> keys rejected; non-string values rejected; per-key file-wins then
> `CA_JUDGE_MODEL` / `CA_JUDGE_BASE_URL` / `CA_JUDGE_API_KEY`; `api_key` may be `""`.
> **Unconfigured** (no file and both `model` and `base_url` env empty) returns
> `None` and NEVER raises. **Partially configured** (any of model/base_url present
> but model or base_url empty) raises a bounded `JudgeConfigError`. Add
> `--judge-config` and `--judge-seed` (int, default `0`) to `corpus-architect run`.
>
> **J2 — Asymmetric verification.**
> `judge.assert_distinct_endpoint(judge, llm)`: when `judge` is not `None` and its
> `(base_url.rstrip('/'), model)` equals the harvest `local_llm`'s pair, raise a
> bounded `JudgeConfigError` naming the shared endpoint; otherwise return `None`.
> Call it from `cli.main` after both configs resolve and before `run_attempt`.
> Different model on the same base_url, or a different base_url, is allowed.
>
> **J3 — Deterministic stratified sampling (D1).**
> `judge.load_split_rows(output_dir, category) -> (train_rows, eval_rows)` reads
> `<output_dir>/<category>/train.jsonl` and `.../eval.jsonl` line by line (missing
> file → `[]`; blank lines skipped; a non-object line is a bounded error).
> `judge.sample_records(train_rows, eval_rows, *, k_train=3, k_eval=2, seed=0)`
> returns `[{"split": "train"|"eval", "row": <row>}]`: per split, rank every row by
> ascending `sha256(f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}")`
> (UTF-8), take the first `min(k, len(pool))`; never pad across splits; same
> seed+input → identical selection; every chosen row is a member of its pool.
> `judge.sampled_dataset_ids(chosen)` → sorted unique `source_dataset` values.
>
> **J4 — Prompt + strict parse.**
> `judge.build_messages(request, chosen)` returns chat `messages`
> (`[{"role":"system",...},{"role":"user",...}]`) carrying `request.intent`, each
> `criteria[].description`, and the sampled rows with every text field bounded
> (truncate each string to ≤1500 chars; keep the total prompt bounded).
> `judge.parse_judgement(text) -> {"score": float, "aspects": [{"name",...}]}`
> requires a JSON object with a **finite** numeric `score` in `[0,1]` (bool is not
> a number) and a non-empty `aspects` list of objects with non-empty string
> `name`/`assessment`/`evidence`; anything else raises a bounded
> `JudgeResponseError` (a `CorpusArchitectError`). Extra top-level keys are ignored.
>
> **J5 — HTTP caller (stdlib only).** `judge.http_judge_caller(judge_config)`
> returns `caller(cfg, messages) -> str`: `urllib.request` POST to
> `base_url.rstrip('/') + '/chat/completions'`, `Content-Type: application/json`,
> `Authorization: Bearer <api_key>` only when `api_key` is non-empty, a bounded
> timeout; returns `choices[0].message.content`; transport/HTTP/JSON-shape errors
> raise. Tests never hit the network.
>
> **J6 — Review builder + J1 failure shape.** `judge.review_attempt(request,
> output_dir, judge, *, seed=0, caller=None) -> dict` ALWAYS returns a complete
> `suitability_review` dict:
> - `judge is None` → `assessed:false`, `judge_model:null`, `score:null`,
>   `sampled:[]`, exactly one aspect `{name:"judge_error", assessment:"not
>   assessed", evidence:"judge not configured (D3): no endpoint called; nothing
>   sent"}`; the caller is never invoked.
> - configured but zero sampleable rows → `assessed:false` + one `judge_error`
>   aspect with the "no sampleable rows" evidence; caller never invoked.
> - configured + rows, caller raises or returns an unparseable/bad payload →
>   `assessed:false` + one `judge_error` aspect naming the bounded failure.
> - success → `assessed:true`, `judge_model = judge["model"]` (id only), `score`
>   the parsed float, `aspects` the parsed list, `sampled` the sorted unique ids,
>   `reviewed_at = runner.utc_now()`.
> A present review with `assessed:false` carries **exactly one** aspect.
>
> **J7 — Loop integration (advisory only).** `run_attempt(...)` gains keyword-only
> `judge=None`, `judge_caller=None`, `judge_seed=judge.DEFAULT_JUDGE_SEED`. The
> persisted record gains a top-level `suitability_review` (placed after `verdict`,
> before `outcome`) and **nothing else changes**: `accepted`, `confidence`,
> `outcome`, `reason`, `criteria_results`, `approved_datasets` are byte-identical
> to a run without a judge. Serialize the record with
> `json.dumps(record, indent=2, allow_nan=False)`. The emitted `qaqc_protocol.md`
> gains a truthful advisory-judge line and drops the now-false "deterministic
> evaluation only" phrasing; the criteria list and the 0.75 gate stay.
>
> **J8 — Schema untouched; records valid.** `schemas/` byte-identical to baseline.
> Every persisted record — including the J1 `assessed:false` shape and an
> unconfigured run — validates under the existing schema + overlay and passes
> `request.validate_attempt_record`.
>
> **J9 — Battery + fences.** Baseline 201 tests green (except any test you must
> deliberately extend; enumerate every changed test) plus the new judge tests;
> pyflakes 0; both schemas compile; CR=0; harvester UNTOUCHED; no new dependency;
> `evaluate.py`, `runner.py`, `configgen.py`, `docs/`, the fixtures, README,
> LICENSE, `.gitattributes`, `.gitignore`, `ci.yml`, the cycle log byte-identical;
> version bumped to **`0.5.0`** in BOTH `pyproject.toml` and
> `corpus_architect/__init__.py` with the drift pin green.
>
> **J10 — Falsification (on copies).** Prove each mutant kills its intended test:
> (a) flip `accepted` when `score < 0.5` → the advisory-invariance test goes red;
> (b) make the `assessed:false` path emit two aspects or a non-`judge_error` name →
> the J1 test goes red; (c) invert the sampling rank order → the pinned-selection
> test goes red; (d) switch `allow_nan=False` to `allow_nan=True` and feed a NaN
> score through a poisoned caller → the finite-score persistence test goes red.

---

## 4. Binding context

- **Plug point:** `corpus_architect/loop.py` after `approved, excluded =
  evaluate.dataset_approvals(...)` (~:218) and before the routing `if
  harvest_exit == 0 and package_ok:` (~:220); the record dict is built at ~:251.
- **Schema is already there.** `schemas/attempt_record.schema.json:114-157` defines
  `suitability_review`; the top-level `allOf` (`:201-246`) structurally couples
  `assessed` to `judge_model`/`score`. An incoherent review raises `RecordError` at
  `loop.py:282` after the harvest ran — so the writer must emit a coherent review
  even on failure (J6). Do not edit the schema.
- **Rows:** the finalized splits are `<output_dir>/<category>/train.jsonl` and
  `eval.jsonl` (verified live). Each row is a dict with at least `domain`,
  `header`, `full_code`, `unit_tests`, `source_dataset`, `sha`, `harvested_at`.
  `source_dataset` is the qualified dataset id (e.g.
  `evanellis/Codeforces-Python-Submissions_correct`). `sha` is the **dataset
  revision** sha (shared by every row of a dataset), so the sampling tiebreak must
  include the 0-based line index (J3 does).
- **Existing helpers to reuse, not duplicate:** `runner.utc_now()`,
  `errors.CorpusArchitectError`. Add `JudgeConfigError` and `JudgeResponseError`
  to `errors.py` (bounded messages; the CLI prints one `error: ...` line).
- **Live reference attempt** (read-only, do not modify):
  `attempts/REQ-2026-12-12-001/attempt-1/` has 4 datasets, train 170 / eval 30,
  and `verdict.approved_datasets == []` (all contributors REVIEW). The judge must
  still sample from the split rows (it reviews the harvested package, not only the
  approved subset) so this attempt is reviewable.
- **`configgen.resolve_llm`** is the pattern to mirror (file wins per key, env
  fallback, bounded `LlmConfigError`), but `resolve_judge` must return `None` when
  unconfigured rather than raise.
- **The wrapper never imports the harvester** (subprocess only). The judge calls its
  own HTTP endpoint with `urllib`; it must NOT route through the harvester.

---

## 5. Expected file set

- **New:** `corpus_architect/judge.py`; `tests/test_judge.py`;
  `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md`.
- **Modified:** `corpus_architect/loop.py` (thread the judge, place the field,
  `allow_nan=False`, protocol line), `corpus_architect/cli.py` (`--judge-config`,
  `--judge-seed`, `assert_distinct_endpoint`), `corpus_architect/errors.py`
  (two error classes), `tests/test_cli_wrapper.py` (loop-integration + protocol +
  advisory-invariance + allow_nan tests), `pyproject.toml` and
  `corpus_architect/__init__.py` (0.5.0).
- **Fenced byte-identical:** `schemas/`, `docs/`, `tests/fixtures/`, `README.md`,
  `LICENSE`, `.gitattributes`, `.gitignore`, `.github/`, `qa_qc/cycle_log.md`,
  `corpus_architect/evaluate.py`, `corpus_architect/runner.py`,
  `corpus_architect/configgen.py`, `corpus_architect/request.py`; the harvester
  repo `C:\Git\Dataset Harvester` (READ-ONLY).

---

## 6. Test plan (minimum; QAQC will extend)

In `tests/test_judge.py` (pure, no network):
1. `resolve_judge`: unconfigured (no file, no env) → `None`; file-only; env-only;
   file wins per key; unknown key → `JudgeConfigError`; partial (model without
   base_url) → `JudgeConfigError`; `api_key` may be empty.
2. `assert_distinct_endpoint`: identical pair → raises; different model same
   base_url → passes; different base_url → passes; `judge=None` → passes.
3. `sample_records`: exactly 3 train + 2 eval on ample pools; short pools → `min`;
   never pads across splits; same seed → identical; different seed changes the
   selection on a chosen fixture; every chosen row is a pool member; ranks use the
   documented key (pin exact chosen line indices for a small fixture).
4. `parse_judgement`: valid payload; extra keys ignored; rejects non-object,
   missing score, bool score, NaN/±inf score, score <0 or >1, empty aspects,
   aspect missing/empty fields; NaN and inf both rejected.
5. `build_messages`: includes intent, each criterion description, and bounded
   fields (a 5000-char field is truncated to 1500).
6. `review_attempt`: unconfigured → J1 shape, caller never called (use a caller
   that raises/records); configured + no rows → J1 shape; caller raises → J1 shape;
   caller returns garbage → J1 shape; success → assessed true, model id only, score,
   aspects, sampled ids, `reviewed_at` set. Exactly one aspect whenever
   `assessed:false`.

In `tests/test_cli_wrapper.py` (with the existing `_Harness`):
7. A passing attempt with a fake judge returning `score: 0.0` → record still
   `pass-to-architect`, `accepted: true`, same `confidence`; `suitability_review`
   present and coherent; validates.
8. A below-gate attempt with a fake judge returning `score: 1.0` → record still
   `request-more`/`exhausted`, `accepted: false`; the judge did not change routing.
9. An unconfigured run (`judge=None`) → no caller invoked, `assessed:false`, one
   `judge_error` aspect, record persists and validates.
10. The emitted `qaqc_protocol.md` names the advisory judge and D3, and no longer
    says "deterministic evaluation only" (adjust the existing protocol test only if
    it asserts the old phrase; it currently checks criterion ids + "0.75" — keep
    those).
11. `allow_nan=False`: a poisoned caller returning a NaN score is caught by
    `parse_judgement` (J1 shape) and the persisted file is valid JSON (no `NaN`).
12. `--judge-config`/`--judge-seed` parse and thread through `cli.main`.

---

## 7. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Plus the J10 mutants on copies, the CR byte scan, and a byte-identity check of the
fenced files against `7a568e3`.

---

## 8. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-JUDGE_iter1_coder.md` and end it
and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-JUDGE — advisory suitability judge (option C)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 7a568e3
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-JUDGE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.5.0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  J1 .. J10         MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
CHANGED_TESTS:
  - <test id> — <old assertion> -> <new assertion> (or NONE)
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - <J10 mutant> — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only. The version literal in the return block is 0.5.0.

---

## 9. Definition of done

- J1–J10 met with named evidence; the schema is byte-identical; the judge is
  configured only from `--judge-config`/`CA_JUDGE_*`; unconfigured runs skip with
  no egress and record `assessed:false` + one `judge_error` aspect; sampling is
  deterministic 3/2 with a fixed seed; the judge never changes the verdict; the
  record serializes with `allow_nan=False`; J1 persists and validates; version
  0.5.0; battery green; the four mutants are killed; CR=0; harvester untouched.
