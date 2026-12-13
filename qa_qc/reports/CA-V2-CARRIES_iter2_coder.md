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
