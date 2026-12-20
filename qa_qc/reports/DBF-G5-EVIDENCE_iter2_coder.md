# DBF-G5-EVIDENCE — CODER EVIDENCE (iteration 2)

- Task: DBF-G5-EVIDENCE, iteration 2 — runner `ACTION_LEVERS` parity for the
  Harvester G4 levers (`--release-build`, `--release-gate`).
- Role: CODER (declared non-GLM fallback, opencode-go/qwen3.8-flash).
- Mode: A (repo access). Repo: `C:\Git\Corpus Architect` @ `0a6139c` (no commits).
- Iteration-1 implementation left untouched; this iteration adds exactly one
  minimal edit required to make the pre-existing cross-repo drift test green.

## 1. Problem

`tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config`
failed at `tests/test_cli_wrapper.py:427`:

```python
assert runner.ACTION_LEVERS == frozenset(hv._ACTION_LEVERS)
```

Baseline run (pre-edit, verbatim key lines):

```text
E       AssertionError: assert frozenset({'-...report', ...}) == frozenset({'-...report', ...})
E
E         Extra items in the right set:
E         '--release-gate'
E         '--release-build'
tests\test_cli_wrapper.py:427: AssertionError
1 failed in 2.47s
```

Cause: the read-only Harvester reference grew its lever tuple in G4 —
`gemma_dataset_harvester.py:10804-10810` now ends with
`"--release-build", "--release-gate",` — while the mirrored frozenset in
`corpus_architect/runner.py:32` lacked both entries.

## 2. Fix (one file, two lines)

`corpus_architect/runner.py` — added the two G4 levers to `ACTION_LEVERS`,
after `"--duplicate-report",`, matching the Harvester order and the file's
one-flag-per-line style. No comment/docstring change was needed: the mirror
comment (`runner.py:31`) describes the set without enumerating it, and the
`:10275` anchor is pre-existing G1 text outside this drift fix.

Observed diff (verbatim):

```text
@@ -45,6 +45,8 @@ ACTION_LEVERS = frozenset(
         "--retire-source",
         "--defer-source",
         "--duplicate-report",
+        "--release-build",
+        "--release-gate",
     }
 )
```

No test file edited. No other source file edited. Harvester repo not touched.

## 3. Battery (all commands run from `C:\Git\Corpus Architect`)

| Check | Command | Result |
|---|---|---|
| Targeted test | `python -m pytest tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config -q` | `1 passed in 2.23s` (was `1 failed`) |
| Full suite | `python -m pytest tests -q` | `603 passed in 211.83s (0:03:31)` — 0 failed, 0 skipped |
| Lint | `python -m pyflakes corpus_architect tests` | exit 0, no output |
| CLI | `python -m corpus_architect --version` | `corpus-architect 0.11.0`, exit 0 |
| Harvester untouched | `git -C "C:\Git\Dataset Harvester" status --porcelain` | empty output, exit 0 (clean; only a stderr untracked-cache warning) |
| EOL audit | `python -c "...read_bytes()..."` on `corpus_architect/runner.py` | `CR_COUNT= 0`, `UTF8_OK` |

## 4. Scope check

`git status --porcelain -uall` at return (CA repo): the only new entry this
iteration is `M corpus_architect/runner.py`; all other modified/untracked
entries are the pre-existing iteration-1 working set:

```text
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/configgen.py
 M corpus_architect/errors.py
 M corpus_architect/loop.py
 M corpus_architect/runner.py
 M pyproject.toml
 M tests/test_disposition.py
?? corpus_architect/evidence.py
?? docs/OPERATING_EVIDENCE_ROLLBACK.md
?? qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md
?? qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/pre_fix_check.py
?? qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/probe_g5.py
?? qa_qc/reports/DBF-G5-EVIDENCE_iter2_coder.md
?? tests/test_evidence.py
```

HEAD unchanged at `0a6139c`; nothing committed by this role.

Counted from the listing above: 8 modified, 7 untracked (the iter2 report
included).

## 5. Deviations

None.

=== HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE (iteration 2 — runner ACTION_LEVERS parity for Harvester G4 levers)
ROLE: CODER (declared non-GLM fallback, opencode-go/qwen3.8-flash)
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 0a6139c
HEAD_AT_RETURN: 0a6139c (unchanged — no commits)
TREE_AT_RETURN: 8 modified, 7 untracked
REPORT_PATH: qa_qc/reports/DBF-G5-EVIDENCE_iter2_coder.md
BATTERY:
  pytest: PASS 603 passed
  pyflakes: PASS exit 0
  version: PASS corpus-architect 0.11.0
  harvester-untouched: PASS clean
  eol: CLEAN
FILES_CHANGED:
  - corpus_architect/runner.py — added --release-build and --release-gate to ACTION_LEVERS (mirror parity with Harvester _ACTION_LEVERS)
DEVIATIONS: NONE
VERDICT: DONE
=== END RETURN ===
