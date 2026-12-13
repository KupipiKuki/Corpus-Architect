# Coder Handoff — `CA-V2-CARRIES` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `61c73a5`, baseline 116 passed)
> **Working tree at issue:** CLEAN
> **Authority:** `docs/DESIGN_CLI_WRAPPER_V2.md` §5 (carries a–g, owner-approved
> 2026-12-13) + the v2 reconnaissance (exact locations). The cleanups firm the
> base BEFORE the judge/refine/feedback tasks. Schema extensions are a SEPARATE
> task (CA-V2-SCHEMA) — schemas are FENCED here.

---

## 1. Your role

You are the **CODER**. Implement exactly **one** task: the seven live-confirmed
carries (a–g). You do not verify your own work — an independent QAQC pass follows.

Rules: scope discipline; no drive-by refactors; do not weaken/delete/skip
existing tests except forced updates the behavior change necessitates (enumerate);
no new dependencies; no commits; UTF-8/LF (CR=0); the wrapper never imports the
harvester (subprocess only); tests offline (fake harvester); no orphans/temp dirs.

---

## 2. Objective

**Acceptance criteria (verbatim — every one needs named evidence):**

> **C1 (carry a — providers).** `evaluate.measure` derives `providers` from the
> manifest per-dataset entries' dataset-id spelling (the harvester's
> `provider_of_dataset_id` semantics: a `kaggle:` prefix → `kaggle`, else
> `huggingface`) UNION the nonzero `duplicate_sources` keys — so a provider with
> no skipped duplicates still appears. (HF sidecars carry no provider key; the
> dataset-id is the source.) `require_providers` consumes the widened set. Tests:
> a manifest whose only `kaggle:` dataset has zero skipped duplicates still
> yields `kaggle` in providers; a fresh all-HF package yields `huggingface`.
>
> **C2 (carry b — view-failure single source).** `evaluate.mechanical_pass` uses
> ONE view-failure source (the top-level `view_failures_total` OR the
> per-category lists, not both — they compose the same total). The boolean
> `passed` is unchanged; the note string reports the TRUE count. Test: an export
> report with 1 view failure reads as 1 (not 2) in the note; the pass/fail
> boolean unchanged.
>
> **C3 (carry c — exit-0-no-manifest pin).** Add a test pinning the loop.py:223
> branch: harvest exit 0 with no manifest → outcome `blocked`, schema-valid
> record, tombstone cleared (terminal). The branch behavior is unchanged; it is
> now pinned.
>
> **C4 (carry d — env-overridable reference path).** `tests/test_cli_wrapper.py`
> `HARVESTER_REFERENCE` reads `CA_HARVESTER_REFERENCE` env (default the current
> literal path); the skipif reason names the env var truthfully (it now exists).
> The reference-tree test still executes locally when the path is present.
>
> **C5 (carry e — staging_dir true path).** `loop.py` records the TRUE
> per-category staging path (`<output_dir>/<category>/staging`) in
> `package.staging_dir`, not the non-existent `<output_dir>/staging` convention.
> Test: the recorded staging_dir exists in a fake-harvester e2e that produces
> per-category staging (or is the correct computed path); the old convention
> path is gone.
>
> **C6 (carry f — dead param + retry count).** Remove or use the dead
> `_harvest_failure_outcome(harvest_exit)` param; thread the ACTUAL max_attempts
> into the exit-2 reason (no hardcoded `HARVEST_MAX_ATTEMPTS` lie when a caller
> overrides it). Test: a caller passing a custom max_attempts gets a reason
> naming that count.
>
> **C7 (carry g — threshold-drift pin).** Pin the test gate constant equal to
> `evaluate.CONFIDENCE_GATE` (import it or cross-check — they must not drift);
> add a constructed record at confidence in [0.7, 0.75) (e.g. 7/10 = 0.7)
> routing below the gate (request-more/refine, NOT pass-to-architect), closing
> the threshold-drift gap the auditor found. The existing boundary pins
> (:570/:576) stay.
>
> **C8 (battery + scope).** CA pytest green (116 prior + new; forced updates
> enumerated, none weakened); `python -m pyflakes corpus_architect tests` exit 0;
> both schemas compile (FENCED byte-identical); CR=0; the harvester repo
> UNTOUCHED; no orphans/temp dirs. Falsification: the new tests fail at the base
> `61c73a5` for the right reasons (worktree, never stash, removed). Bump
> `pyproject.toml` version 0.1.0 → 0.2.0 (the carries change observable behavior:
> providers/staging_dir/note); no other version pins exist.

---

## 3. Binding context (recon-located)

- (a) `evaluate.measure` providers at evaluate.py:51-55 (duplicate_sources-scoped);
  `require_providers` check :126-133. HV `provider_of_dataset_id` semantics
  (HV :7623): text before the first ':' in QUALIFIED_KEY_PROVIDERS → that
  provider, else huggingface; HF ids raw. Manifest per-dataset entries carry
  dataset_id + category. HF sidecars have NO provider key (HV :4103-4113 non-HF
  only) — dataset-id is the HF provider source.
- (b) `evaluate.mechanical_pass` :172-199 sums view_failures_total AND per-category
  lists; HV :10981-10983 shows view_failures_total IS the sum of the per-category
  lists → double read. Boolean `passed = blocked==0 and view_failures==0`
  unaffected; the note is 2×.
- (c) loop.py:223-224 exit-0-no-manifest → blocked (via _harvest_failure_outcome).
- (d) tests/test_cli_wrapper.py:44-46 HARVESTER_REFERENCE literal; :322-324 skipif
  reason names CA_HARVESTER_REFERENCE (no env lookup exists).
- (e) loop.py:239 staging_dir = output_dir/"staging" (doesn't exist); HV staging
  is per-category `<out>/<category>/staging` (HV :4001-4008, category-scoped
  out_dir). Live attempt confirms `harvested_datasets/python/staging/...`.
- (f) loop.py:131-132 `_harvest_failure_outcome(harvest_exit)` ignores the param;
  :218-222 exit-2 reason hardcodes runner.HARVEST_MAX_ATTEMPTS (=3, runner.py:28);
  harvest_with_retry takes max_attempts (runner.py:152) but loop.py:170-181
  doesn't pass/thread it. backoff_s IS threaded (contrast).
- (g) test_schemas.py:44-45 re-declares CONFIDENCE_GATE=0.75 (stdlib/pytest/
  jsonschema imports only, never imports corpus_architect); evaluate.py:18
  CONFIDENCE_GATE=0.75; nothing pins them equal. Boundary pins :570/:576;
  accepted-rule pin :714-739; no fixture in [0.7,0.75).
- Version: pyproject 0.1.0; cli.py --version reads it; no test pins the version.

---

## 4. Expected file set

- Modified: `corpus_architect/evaluate.py` (a, b), `corpus_architect/loop.py`
  (e, f), `corpus_architect/runner.py` (f, if threading max_attempts),
  `tests/test_cli_wrapper.py` (d, + new tests for a/b/c/e/f), `tests/test_schemas.py`
  (g), `pyproject.toml` (version 0.2.0).
- New: `qa_qc/reports/CA-V2-CARRIES_iter1_coder.md`; a near-gate fixture if used
  (declare it).
- Fenced byte-identical: both schemas (CA-V2-SCHEMA is separate), `configgen.py`,
  `request.py`, `cli.py` (unless --version needs nothing), `errors.py`,
  `__init__.py`, `__main__.py`, docs/, README, LICENSE, .gitattributes,
  .gitignore, ci.yml, existing fixtures (unless g adds one), cycle log, harvester
  repo (READ-ONLY).
- Forced-update carve-out: any existing test whose expectation the behavior
  change necessitates (e.g. a providers assertion) — minimal, enumerated; no
  weakening.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git -C "C:\Git\Dataset Harvester" status --porcelain   # must be CLEAN
```

Plus: falsification worktree at `61c73a5`; CR byte scan; orphan/temp check; a
fake-harvester e2e confirming the true staging_dir + providers.

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-CARRIES_iter1_coder.md`; end it
and your chat reply with the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven live-confirmed cleanups (a-g)
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 61c73a5
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  C1 .. C8          MET | UNMET — <one-line evidence each>
FILES_CHANGED:
  - <path> — <what changed>
FORCED_UPDATES:
  - <file:line> — <old expectation> -> <new> (why necessitated)
TESTS_ADDED: <n>
APPROACH:
  <3-6 sentences>
DEVIATIONS: NONE | <one line each>
RISKS_FOR_AUDITOR:
  - <what to scrutinise>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.

---

## 7. Definition of done

- C1–C8 met with named evidence; providers widened, view-failure note true,
  staging_dir real, retry reason honest, reference path env-overridable,
  exit-0-no-manifest pinned, gate constant pinned + near-gate fixture; schemas
  fenced; battery green; falsification proven; CR=0; harvester untouched.
