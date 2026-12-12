# Coder Handoff — `CA-LOOP-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `6a39d8c`, baseline 63 passed)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` @ `aa8ba9a` — the harvester
> the wrapper invokes; DO NOT modify it.
> **Working tree at issue:** CLEAN
> **Authority:** `docs/DESIGN_CLI_WRAPPER_V1.md` (owner-confirmed 2026-12-12:
> D1 exclude REVIEW, D3 --llm-config + env fallback, D4 single attempt, naming
> corpus_architect/corpus-architect). The CA-LOOP-1/2 split is MERGED into this
> one task (the attempt_record schema requires verdict+outcome at persistence).

---

## 1. Your role

You are the **CODER**. Implement the CA CLI-wrapper v1 — the deterministic loop
(design record §1–§5). You do not verify your own work — an independent QAQC pass
follows. This is the CA repo's FIRST implementation module.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip the
existing 63 schema tests; no new runtime deps beyond `jsonschema` + `PyYAML`
(both already available; add PyYAML to the CA dependencies — it is needed for
config generation/parsing); UTF-8/LF (CR=0); the wrapper NEVER imports the
harvester (subprocess only); tests are OFFLINE (a fake harvester, no network, no
real corpus); no commits.

---

## 2. Objective

**Acceptance criteria (verbatim — every one needs named evidence):**

> **P1 (package + CLI).** A `corpus_architect/` package (pyproject `packages`
> updated from `[]`; console entry `corpus-architect` = `corpus_architect.cli:main`;
> `python -m corpus_architect` works). CLI v1: `run --request <path> --harvester
> <path-to-gemma_dataset_harvester.py> [--llm-config <path>] [--attempt N]` and
> `validate --request <path>`. Runtime deps: `jsonschema>=4,<5`, `PyYAML>=6`.
> `--llm-config` is a YAML `{model, base_url, api_key}`; env fallback
> `CA_LLM_MODEL`/`CA_LLM_BASE_URL`/`CA_LLM_API_KEY` (D3). `validate` validates the
> request and exits 0/1 without invoking the harvester.
>
> **P2 (validate + normalize).** Load the request; validate against
> `schemas/harvest_request.schema.json` (Draft202012Validator); **full-match/
> normalize `request_id`** (ID-LOCKSTEP: `re.fullmatch`, reject/strip trailing
> whitespace — a padded id is rejected loudly, never issued). Invalid request →
> bounded error, exit 1, no harvester invocation, no workspace created.
>
> **P3 (config generation).** Generate `categories.yaml` under the attempt
> workspace using EXACTLY the harvester's accepted keys
> (`CONFIG_HARVESTER_KEYS`/`CONFIG_CATEGORY_KEYS` — read them from the harvester
> reference): one category named by `request.category`, `search_query` = the
> single `search` element, `modality/seq_len/verifier` from `shape`,
> `top_k/max_samples_per_dataset` from `limits`, `eval_holdout_ratio` (a documented
> default, e.g. 0.10), `license_allowlist/license_missing_policy` from `license`,
> `output_dir`/`state_db` under the attempt dir, `local_llm` from --llm-config/env.
> Optional `kaggle_pins.yaml`/`discovery.yaml` from `sources.kaggle_pins`/
> `sources.discovery` (only when present). The generated config MUST pass the
> harvester's `validate_config` (test this against the real harvester validator
> imported in TESTS ONLY, or a fake — but the keys must be exactly the accepted
> set; unknown keys are hard-rejected by the harvester).
>
> **P4 (orchestration — four invocations).** `run` invokes the harvester via
> `subprocess.run([sys.executable, <harvester>, ...])` in FOUR separate
> invocations (the one-action guard): (1) `--open-request <id>`; (2) harvest
> `--config <gen> --category <name> --timeout <limits.timeout_seconds> --workers
> <limits.workers> [--kaggle-config …] [--discovery-config …]`; (3)
> `--export-check --config <gen>`; (4) `--clear-request <id>` on a TERMINAL
> outcome. NEVER combine action levers. Capture argv + exit_code + timing into
> the attempt record's `invocation`.
>
> **P5 (exit codes + retry).** Harvest exit 0 → proceed; exit 2 (lock held) →
> bounded retry (D5: 3 attempts with backoff), then outcome `blocked` (never a
> verdict from exit 2); exit 1 → category failed → outcome `blocked`. The
> export-check exit 3 (blocked/review) is collected, not fatal (D6: REVIEW is
> owner-resolved; BLOCKED contributors fail mechanical-pass).
>
> **P6 (collect + measure).** Collect `package.{manifest, staging_dir,
> export_report}` paths (manifest at `<output_dir>/harvest_manifest.json`, export
> at `<output_dir>/export_gate_report.json`). Measure from the manifest category
> summary: `new_rows = train_rows + eval_rows`; `dup_ratio = duplicates_skipped /
> (duplicates_skipped + new_rows)` (null if denominator 0); `providers` from
> `duplicate_sources` nonzero keys.
>
> **P7 (criteria evaluation).** Evaluate every declared criterion (rule a:
> `criteria_results` covers every `criteria.id` exactly once): `min_new_rows`
> (new_rows >= value), `max_dup_ratio` (dup_ratio <= value), `require_providers`
> (all required in providers), `min_test_pass_rate` (when `shape.verifier ==
> python_io_exec`: package pass rate `sum(records_passed)/sum(records_attempted)`
> from per-dataset `executed_test_stats` >= value; **no stats / no io_exec →
> satisfied:false, evidence naming the unavailable verifier — rule c, never
> silently passes**). Each result has a bounded evidence string citing the
> manifest numbers. `confidence = satisfied_count / declared_count` (rule b).
>
> **P8 (verdict + routing + approvals).** `verdict.accepted = (confidence >= 0.75
> AND mechanical-pass)` where mechanical-pass = the export gate has no BLOCKED
> contributor and no view failures (D6). `verdict.approved_datasets` (D1) =
> package datasets with status HARVESTED, records_saved > 0, AND export
> contributor verdict allowed (REVIEW/BLOCKED excluded, surfaced in
> lessons_learned). `outcome`: confidence >= 0.75 → `pass-to-architect`; below →
> `request-more` (or `exhausted` if the manifest reports source exhaustion —
> yield_exhausted/error_exhausted datasets and no new rows); `blocked` on harvest
> failure. `verdict.decided_at` ISO-8601 UTC. `architect_decision` is NOT set by
> v1 (the owner records it later). submit ⇒ ≥1 approval is the owner's later
> concern; v1 routing to pass-to-architect may carry ≥0 approvals (documented).
>
> **P9 (persistence).** Write `attempt_record.json` under the attempt workspace,
> VALIDATED against `schemas/attempt_record.schema.json` (handoff = the request
> verbatim; generated/invocation/package/measured/verdict/outcome). Persist
> `request.json` (the handoff) + `qaqc_protocol.md` (v1: the declared criteria as
> the protocol). Append a structured `lessons_learned.jsonl` entry (ask, measured,
> verdict, outcome, excluded REVIEW/BLOCKED datasets) at the request level.
>
> **P10 (tombstone).** Open at request start (invocation 1); CLEAR on terminal
> outcome (pass-to-architect/exhausted/blocked); leave OPEN on request-more/
> refine (the request continues; D4 single attempt per invocation, caller
> re-invokes). The clear is invocation 4, separate.
>
> **P11 (D2 verifier enum fix).** Add `python_io_exec` to
> `schemas/harvest_request.schema.json` `shape.verifier` enum (the verified
> CA↔HV divergence). Additive; the existing `unknown_verifier` negative test
> still uses a genuinely unknown spelling; add a positive test that a
> `python_io_exec` request validates.
>
> **P12 (tests + battery).** New tests (`tests/test_cli_wrapper.py` or a tests/
> package) with a FAKE harvester (a stub script the wrapper invokes via
> subprocess, producing canned manifest + export_gate_report.json and a
> controlled exit code) — OFFLINE, no network, no real corpus. Cover: request
> validation + id normalization (padded rejected); config generation (exact keys,
> passes the harvester validator); the 4-invocation sequence + argv recorded;
> exit-2 bounded retry → blocked; exit-1 → blocked; measurement; all four criteria
> (incl. min_test_pass_rate rule-c never-silently-passes + the io_exec stats
> path); confidence boundary (0.75); routing (pass-to-architect/request-more/
> exhausted/blocked); D1 approvals (REVIEW excluded); attempt_record schema
> validation; tombstone open/clear-on-terminal/open-on-request-more;
> lessons_learned append; the enum fix. Battery: CA pytest green (63 prior
> unweakened + new; exact count); `python -m pyflakes corpus_architect tests`
> exit 0 (CI updated to lint the package); both schemas compile; CR=0; the
> harvester repo UNTOUCHED (git status clean there).

---

## 3. Binding context

- Design record `docs/DESIGN_CLI_WRAPPER_V1.md` (§1–§8) is the architecture;
  owner confirmed D1/D3/D4/naming.
- CA schemas (read them): `harvest_request.schema.json` (required fields, criteria
  oneOf four checks, shape.verifier enum), `attempt_record.schema.json` (verdict
  required confidence/criteria_results/approved_datasets; outcome enum NO accept;
  architect_decision optional). The attempt record MUST validate.
- HARVEST_HANDOFF.md §3 (generated config shape, invocation, return package),
  §4.1 (criteria mapping, confidence, gate routing, rules a–f, verdict triple).
- Harvester reference (READ-ONLY): `CONFIG_HARVESTER_KEYS`/`CONFIG_CATEGORY_KEYS`
  (~:9527-9543), `validate_config` (~:9589-9821), `VERIFIER_STRATEGIES`
  (~:3776-3782, includes python_io_exec), the one-action guard `_ACTION_LEVERS`
  (~:10275), `_validate_request_id` fullmatch (~:10245), manifest structure
  (run/categories/datasets; per-dataset status/records_saved/duplicates_skipped/
  test_payload_census/executed_test_stats/duplicate_of_provider; category summary
  train_rows/eval_rows/duplicates_skipped/duplicate_sources/yield_exhausted/
  error_exhausted), export_gate_report.json shape (contributors verdict
  BLOCKED/REVIEW/allowed, view_failures), staging/provenance layout.
- CA test pattern (tests/test_schemas.py): module-level setup, Draft202012Validator,
  parametrized mutation negatives with keyword+path anchoring, doc-example
  extraction. Follow it. No conftest.py exists yet (add one if useful for the
  fake-harvester fixture).
- The wrapper invokes the harvester as a subprocess; the fake harvester in tests
  is a small Python script writing canned JSON + exiting with a controlled code.
  Tests must not require the real harvester, network, or a model endpoint.

---

## 4. Expected file set

- New: `corpus_architect/__init__.py`, `corpus_architect/cli.py`,
  `corpus_architect/loop.py` (or a sensible module split — declare it),
  `corpus_architect/__main__.py`, `tests/test_cli_wrapper.py` (+ a fake-harvester
  fixture/helper, + conftest.py if used), `qa_qc/reports/CA-LOOP-1_iter1_coder.md`.
- Modified: `pyproject.toml` (packages, console entry, deps jsonschema+PyYAML),
  `.github/workflows/ci.yml` (pyflakes the package), `schemas/harvest_request.schema.json`
  (P11 enum + description if needed), `tests/test_schemas.py` (P11 positive test;
  no existing test weakened).
- Fenced byte-identical: `schemas/attempt_record.schema.json`, `docs/CONTRACT.md`,
  `docs/HARVEST_HANDOFF.md`, `docs/DESIGN_CLI_WRAPPER_V1.md`, README, LICENSE,
  .gitattributes, .gitignore, the existing fixtures, the cycle log, the harvester
  repo (READ-ONLY).

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
python -m corpus_architect --help
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN (untouched)
```

Plus: a fake-harvester end-to-end `run` producing a valid attempt_record.json
(quote it); CR byte scan; no orphan processes/temp dirs.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-LOOP-1_iter1_coder.md`; end it and
your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL <n> failed (<test ids>)
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  cli-help:         PASS exit 0 | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  P1 .. P12         MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences: design -> module mapping>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only; NOT RUN needs a reason.

---

## 7. Definition of done

- P1–P12 met with named evidence; a fake-harvester `run` produces a schema-valid
  attempt_record with correct criteria/confidence/routing/approvals; the
  4-invocation rail + full-match ids enforced; the enum fixed; the harvester
  untouched; battery green; CR=0; no orphans.
