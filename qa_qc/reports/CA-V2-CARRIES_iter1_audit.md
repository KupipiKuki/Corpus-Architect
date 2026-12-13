# CA-V2-CARRIES — AUDITOR report (iterations 1–2)

**Auditor:** GLM via `opencode-go/glm-5.4` (the handoff named `mistral/zai-glm-5-4`,
which the `mistral` key scope rejected: `Model zai-glm-5-4 is not available for API
key with scope APIKeyScope.vibe`; same GLM family, so four-family independence holds).
**Iteration:** 2 (gate over 1–2) · **Mode:** A · **Base:** `de93c15` · **HEAD:** `14a2b17`
**Tree at return:** 6 modified, 5 untracked · **Harvester:** `4e280c7` untouched.
**Precondition:** QAQC PASS (`qa_qc/reports/CA-V2-CARRIES_iter1_qa.md`).

> **Persistence note:** the auditor's `write` tool was denied by the harness for every
> path it tried, so this report was persisted by the architect verbatim from the
> auditor's chat return. No audit content was altered.

## Battery (auditor-run)

`pytest` 134 passed / 0 skipped · pyflakes exit 0 · `corpus-architect 0.2.0` ·
schemas compile · harness fences diff-empty vs base · CR=0 · harvester clean.

## Criteria

| # | Verdict | Evidence |
|---|---|---|
| C1 | MET | `evaluate.py:27-28/:51-62/:78-88`; the mirror equals the harvester (`gemma_dataset_harvester.py:7620-7647`) over 26 edge ids, 3,906 exhaustive short strings and 80,000 seeded fuzz ids, zero disagreements; zero-dup `kaggle:` → `['kaggle']`, all-HF → `['huggingface']`; union sorted, category-scoped; `require_providers` `:158-165`; 6 provider tests red at base |
| C2 | MET | `evaluate.py:220-228` one source; a composed 1-failure report reads 1 (base read 2); boolean equal to base on all six harvester-emittable shapes; HV `:10846/:10983` confirm the total is the list sum |
| C3 | MET | `tests/test_cli_wrapper.py:540` pins `loop.py:226/:233-234`: exit 0 with no manifest → blocked, schema-valid, clear-request issued; routing mutation reds it |
| C4 | MET | `tests/test_cli_wrapper.py:47-54` env lookup; both harvester-dependent tests PASSED locally; `CA_HARVESTER_REFERENCE` has no reader outside the test file |
| C5 | MET | `loop.py:253` `<output_dir>/<category>/staging`; the owner's real E2E workspace has `harvested_datasets/python/staging` and no flat `staging`; test `:936`; flat-path mutation reds it |
| C6 | MET | `loop.py:131/:145/:155-156/:189/:230`; budget 2 → 2 harvests and "after 2 bounded attempts"; tests `:493/:511/:519`; hardcode/not-threaded mutations each red `:493` |
| C7 | MET | `tests/test_schemas.py:37/:53/:593` alias + owner-value pin; `:601` and `tests/test_cli_wrapper.py:781` witness `[0.7,0.75)` below the gate; gate 0.70 → 5 red, 0.80 → 10 red |
| C8 | MET | 134 passed (116 + 18); pyflakes 0; schemas compile, diff-empty; fences diff-empty; CR=0; harvester clean; falsification at `61c73a5` = 11 failed / 123 passed (same set); AST: 0 baseline defs removed, 1 changed (skipif reason string only) |
| V1 | CLOSED | `__init__.py:14` = `"0.2.0"` (only changed line); `pyproject.toml:7` = `"0.2.0"`; `--version` → `corpus-architect 0.2.0` |
| V2 | CLOSED | `tests/test_cli_wrapper.py:1069-1085` has no version literal; on a copy, reverting `__version__` → 1 failed / 133 passed; reverse revert red; CLI hardcode red; restored copy green |

## Findings (all `[observation]`; none material)

1. `evaluate.py:78-82` — **providers ignores dataset status.** A `kaggle:` entry that is
   `FAILED`, `REJECTED_BY_GEMMA`, `LICENSE_BLOCKED`, or has `records_saved 0` still yields
   `kaggle`, so `require_providers: ["kaggle"]` can be satisfied with **no staged Kaggle
   content**. Binding C1 semantic and adjudicated scope; the deferred provenance carry is
   the place to close it. **Weigh before the judge layer reads `measured.providers`.**
2. `tests/test_cli_wrapper.py:390` — the first-`:` rule and the provider namespace are pinned
   only on-box (mutations K7/K10 leave the suite green off-box: 132 passed, 2 skipped) —
   inside the adjudicated F6 class.
3. `evaluate.py:211-214` vs `:220-228` (F1) — docstring says the total is "trusted when
   present"; the code trusts a non-bool int only, clamps a negative int to 0 and still trusts
   it (no list fallback), and falls back for bool/None/str/float. A negative total is thus not
   a fallback case. Five fabricated shapes pass where base failed/raised; none reachable from
   the harvester.
4. `tests/test_cli_wrapper.py:1085` — the `--version` assertion is a substring test (pins at
   `0.2`, binary printing `0.2.0` still passes).
5. `tests/test_cli_wrapper.py:1069-1085` — version truth is two literals plus a test-time pin,
   not a structural single source; judged **sufficient** (installed-metadata derivation fails
   on an uninstalled checkout; the battery catches bump-one-forget-the-other).
6. `docs/HARVEST_HANDOFF.md:161-162/:178/:201/:385` — §3.3 staging row, §4 `require_providers`
   evidence source and §6 example `staging_dir` are behind the shipped wrapper and the real
   layout (fenced; same class as the adjudicated fixture strings).
7. `loop.py:155-156` — the `max_attempts` guard checks `< 1` only (`2.5` → unbounded
   TypeError; `True` → "after True bounded attempts"); the CLI never passes it.
8. `loop.py:131-135` — `_harvest_failure_outcome()` is now a zero-argument function returning
   a constant.
9. `tests/test_cli_wrapper.py:8-10` — the module docstring still lists only the key-registry
   pin and the `validate_config` probe as uses of the harvester reference.
10. `tests/test_cli_wrapper.py:390` — a second by-path import of the harvester reference; a
    stale bytecode cache would be rewritten into the read-only harvester checkout (not
    triggered: cache dated 2026-12-12 13:54:34).
11. `evaluate.py:163` (F2) — the evidence label is accurate, not confusing; it omits
    "non-zero" before `duplicate_sources` (wording only).
12. **Flags F1–F6 all ruled acceptable as shipped** — F1 wording (finding 3), F2 (finding 11),
    F3 (finding 6), F4 confirmed test-side only and consistent with C4's wording, F5 no
    discrepancy (11 failed / 123 passed reproduced), F6 (finding 2).

## Suggestions (carries)

- **v2 (provider rule, runs everywhere):** three assertions — `kaggle:a:b` → kaggle;
  `a:b:c`, `weird:literal`, `huggingface:org/x` → huggingface.
- **architect (CI):** check out the harvester at a pinned ref and set
  `CA_HARVESTER_REFERENCE` so the mirror pin runs off-box (the C4 override has no CI
  consumer today).
- **v2:** reword the `mechanical_pass` docstring to match the code; decide whether a
  present-but-malformed `view_failures_total` (bool/str/float/negative) should fail closed.
- **v2:** tighten the drift pin to exact equality with `corpus-architect {__version__}`.
- **architect:** if releases are tagged, move to a single version literal (setuptools
  dynamic version).
- **architect (fixture/doc refresh):** the three fixture `staging_dir` strings and the
  HARVEST_HANDOFF §3.3/§4/§6 rows.
- **v2 (small cleanups):** inline `_harvest_failure_outcome`; int guard for `max_attempts`;
  update the test-module docstring; stop tests writing bytecode into the harvester checkout.
- **v2 (provenance/judge):** decide whether providers should mean "with staged content";
  resolve `package.staging_dir` inside the attempt dir before reading it (category is an
  unconstrained string, `schemas/harvest_request.schema.json:15-19`).
- **architect (naming):** give CA-V2-REFINE's attempt cap a name distinct from
  `run_attempt(max_attempts=…)` (the D5 harvest retry budget).

## Unverified

- A live end-to-end harvest with the new wrapper against the real harvester — NOT RUN
  (offline mandate; harvester read-only); the layout witness is the owner's pre-fix E2E
  workspace read from disk.
- The installed console script `corpus-architect --version` — NOT RUN (package not installed
  on this box; only `python -m corpus_architect --version`).
- A GitHub Actions run — NOT RUN (off-box behaviour simulated with `CA_HARVESTER_REFERENCE`
  pointing at a missing path in a sandbox copy).
- Persistence of the report/evidence under `qa_qc/reports/` — NOT DONE by the auditor
  (write denied); persisted here by the architect.

## Return

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups + version reconciliation (iterations 1-2)
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: 14a2b17
TREE_AT_RETURN: 6 modified, 5 untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter1_audit.md (persisted by the architect from the auditor return; auditor write denied)
BATTERY:
  pytest:           PASS 134 passed, 0 skipped
  pyflakes:         PASS exit 0
  version:          PASS corpus-architect 0.2.0
  schemas-compile:  PASS
  harvester-untouched: PASS clean
  scope:            CLEAN
  byte-identity:    CLEAN
  eol:              CLEAN
CRITERIA:
  C1 MET / C2 MET / C3 MET / C4 MET / C5 MET / C6 MET / C7 MET / C8 MET
  V1 CLOSED / V2 CLOSED
REQUIRED-CHANGES: none
VERDICT: APPROVE
=== END RETURN ===
```
