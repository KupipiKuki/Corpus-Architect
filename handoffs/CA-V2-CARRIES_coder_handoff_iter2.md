# Coder Handoff — `CA-V2-CARRIES` (iteration 2)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, opencode-go/deepseek-v4.1-flash)
> **Repo:** `C:\Git\Corpus Architect` (base `de93c15`; iteration-1 delivery DIRTY in tree)
> **Working tree at issue:** DIRTY — iteration-1 delivery (5 modified + coder report)
> **Budget:** iteration 2 of 3. Iteration 1 (C1–C8) is ACCEPTED; this iteration
> fixes ONLY flag V1 (version truthfulness). The fence is LIFTED for exactly one
> file: `corpus_architect/__init__.py`.

---

## 1. Your role

You are the **CODER**, iteration 2. Iteration 1 delivered the seven carries and
passed the architect's verification (133 tests, pyflakes 0, schemas byte-identical,
harvester untouched, CR=0). One defect remains, and the recon error was the
architect's: `cli.py --version` reads `corpus_architect/__init__.py:14`
(`__version__ = "0.1.0"`), so after the required pyproject bump to 0.2.0 the
binary still prints 0.1.0.

Fix exactly that. Do NOT redo the carries.

---

## 2. Architect adjudications (binding)

> **V1 — FENCE LIFTED for `corpus_architect/__init__.py` ONLY.** Bump
> `__version__` `"0.1.0"` → `"0.2.0"` (a one-line change; the module's `__all__`
> stays). `python -m corpus_architect --version` must print `0.2.0`, matching
> `pyproject.toml`.
>
> **V2 — add a drift pin.** A test (in `tests/test_cli_wrapper.py`, additive)
> that parses `pyproject.toml`'s `[project] version` and asserts it equals
> `corpus_architect.__version__`, and asserts the `--version` output contains
> `__version__`. No hard-coded version literal in the test (a third pin is
> exactly what caused V1). The pyproject parse may use `tomllib` (stdlib, 3.11+)
> or a bounded regex — `tomllib` preferred.
>
> **C2 total-wins-on-inconsistent-reports — ACCEPTED** as shipped: the harvester
> composes `view_failures_total` from the per-category lists, so disagreement is
> a fabricated report shape; genuine reports are unaffected. Documented, no change.
>
> **C1 providers scope — ACCEPTED** as shipped: the binding C1 text defines
> providers as dataset-id spelling ∪ nonzero `duplicate_sources`; `measure` stays
> pure over the manifest. The design's optional sidecar read is a v2-judge /
> provenance carry, not part of C1. No change.
>
> **Stale `staging_dir` strings in the fenced fixtures — ACCEPTED** (schema-legal
> opaque data, never recomputed); a future fixture-refresh task can realign them.
> **`test_schemas.py` importing `corpus_architect` — ACCEPTED** (offline; CI
> installs `-e .`). **Mirror-pin skip off-box — ACCEPTED** (the five provider
> tests run everywhere).

---

## 3. Required change (exact scope)

1. `corpus_architect/__init__.py` — `__version__ = "0.2.0"` (one line; `__all__`
   unchanged).
2. `tests/test_cli_wrapper.py` — add the V2 drift pin (+ the `--version` output
   assertion). Additive only; no existing test changed.
3. Nothing else. All iteration-1 changes stay exactly as they are.

**Fenced byte-identical:** every other file at its iteration-1 state — both
schemas, `evaluate.py`, `loop.py`, `configgen.py`, `request.py`, `runner.py`,
`cli.py`, `errors.py`, `__main__.py`, `pyproject.toml` (already 0.2.0), docs/,
README, LICENSE, .gitattributes, .gitignore, ci.yml, the fixtures, the cycle log,
the harvester repo.

---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
git status --porcelain
```

Expected: **134 passed** (133 + 1 drift pin); pyflakes 0; `--version` prints
`corpus-architect 0.2.0`; CR = 0. Plus a mutation proof on a COPY under
`qa_qc/reports/`: set `__version__` back to `"0.1.0"` (keeping pyproject 0.2.0)
→ the drift pin FAILS; honest tree green.

---

## 5. Return contract

Write `qa_qc/reports/CA-V2-CARRIES_iter2_coder.md`; end it and your chat reply
with the identical block (ROLE: CODER; ITERATION: 2; BASE_COMMIT: de93c15):

```
=== HANDOFF RETURN ===
TASK: CA-V2-CARRIES — the seven cleanups (iteration 2: V1 version reconciliation)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: de93c15
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-CARRIES_iter2_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.2.0 | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
PRIOR_ITEMS:
  - V1    CLOSED | OPEN — <the literal bump + --version output>
  - V2    CLOSED | OPEN — <drift pin + mutation proof>
FILES_CHANGED:
  - <path> — <what changed>
TESTS_ADDED: <n>
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```

Observed values only.
