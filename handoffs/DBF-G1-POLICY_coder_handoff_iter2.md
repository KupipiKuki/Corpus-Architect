# Coder Handoff — `DBF-G1-POLICY` (iteration 2, small fix)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-17 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base: the iteration-1 checkpoint commit; `tests` baseline **369 passed**, version 0.8.0)
> **Working tree at issue:** CLEAN
> **Trigger:** QAQC iteration 1 (`qa_qc/reports/DBF-G1-POLICY_iter1_qa.md`) **FAIL** —
> FAILURE 1: `corpus_architect/license_policy.py:203` evaluates
> `entry["decision"] not in DECISIONS` before a string type check, so a malformed
> YAML `decision: []` or `decision: {}` raises a raw `TypeError`
> (`cannot use 'list' as a set element`) instead of the bounded
> `LicensePolicyError` required by P1. All other criteria were MET and the
> battery/mutants were green.

---

## 1. Your role

You are the **CODER**. Implement exactly this one small validation fix and its
regression tests in `C:\Git\Corpus Architect`. Do not change anything else. An
independent QAQC re-verification follows.

Rules: no schema change (`schemas/` byte-identical); no docs/fixtures/README/LICENSE
change; no new dependency; no commits; UTF-8/LF (CR=0); tests offline (fake-harvester
stub); `C:\Git\Dataset Harvester` READ-ONLY; leave the tree dirty.

---

## 2. Binding fix (QAQC FAILURE 1)

**F1 — unhashable/malformed `decision` must be a bounded error.** In
`corpus_architect/license_policy.py` `_validate_snapshot`, check that
`entry["decision"]` is a string before testing membership in `DECISIONS` (e.g.
`if not isinstance(entry["decision"], str) or entry["decision"] not in DECISIONS:`),
raising the existing bounded single-line `LicensePolicyError` naming
`entries[i].decision` and the allowed values. No raw `TypeError`, no traceback, no
validation weakening: valid `allow`/`block` unchanged; strings outside
`{"allow","block"}` still rejected as before.

**F2 — sibling unhashable/mixed-key audit (same P1 contract).** While in
`_validate_snapshot`, confirm no other malformed-input path can escape as a raw
Python exception instead of `LicensePolicyError` — in particular the unknown-key
set difference/sort at top level and inside each entry (`sorted(set(data) - set(...))`,
`sorted(set(entry) - set(...))`) can raise `TypeError` when unknown YAML mapping
keys are mixed non-string types (e.g. keys `1` and `"zzz"`). Make those sorts
type-safe (e.g. `key=str`) so any malformed keys still yield the bounded
`LicensePolicyError` with the unknown keys named. Do not otherwise restructure the
validator.

---

## 3. Acceptance criteria

> **K1 — bounded validation.** `load_policy_snapshot` raises
> `LicensePolicyError` (single line, `\n` not in message, ≤400 chars) for
> `decision: []`, `decision: {}`, `decision: 7`, `decision: true`, `decision: null`
> (all malformed decision types), and for mixed-type unknown mapping keys at top
> level and entry level. No raw `TypeError`/traceback escapes. Existing behavior
> for all valid/other-invalid snapshots is unchanged.
>
> **K2 — regression tests.** Add focused tests to `tests/test_license_policy.py`:
> 1. `decision` as a YAML list and as a YAML mapping (and at least one other
>    non-string scalar type) → `pytest.raises(LicensePolicyError)` matching
>    `decision`, bounded single-line message;
> 2. a CLI-level proof: invoking `corpus_architect run --license-policy <bad>`
>    with a list/dict `decision` snapshot exits 1 with ONE bounded error line and
>    creates NO workspace/attempt dir and performs NO Harvester invocation (follow
>    the existing `test_cli_run_validates_snapshot_before_any_invocation` pattern);
> 3. a test that mixed-type unknown mapping keys (e.g. `1:` and `"zzz":`) yield
>    bounded `LicensePolicyError` at top level and inside an entry.
> Keep all 369 prior tests passing (do not weaken/remove/skip any existing test);
> report the exact new total.
>
> **K3 — battery + fences.** Full `python -m pytest tests -q` passes; pyflakes 0
> on `corpus_architect` and `tests`; `python -m corpus_architect --version` still
> `0.8.0` (both literals + drift pin unchanged); both schemas compile; `schemas/`,
> `docs/`, `tests/fixtures/`, `README.md`, `LICENSE` untouched vs base; CR=0 on
> changed files; Harvester repo clean; no new dependency; no commits; leave the
> tree dirty.

---

## 4. Return contract

Write `qa_qc/reports/DBF-G1-POLICY_iter2_coder.md` and end your final reply with the
exact `=== HANDOFF RETURN ===` block:

```
=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY
ROLE: CODER
ITERATION: 2
MODE: A
BASE_COMMIT: <short sha of iteration-1 checkpoint>
HEAD_AT_RETURN: <short sha; unchanged — no commits>
TREE_AT_RETURN: <changed paths vs base>
REPORT_PATH: qa_qc/reports/DBF-G1-POLICY_iter2_coder.md
BATTERY:
  pytest: <exact count + time>
  pyflakes: <exit + findings>
  version: <output>
  schemas-compile: <result>
  fences: <schemas/docs/fixtures/README/LICENSE untouched; CR=0; harvester clean>
CHANGES: <one line per changed file: what + why>
TESTS_ADDED: <names + what each asserts>
FINDINGS: <none or observation with file:line>
=== END HANDOFF RETURN ===
```

TURN BUDGET: edit in small steps; run `python -m pytest tests/test_license_policy.py -q`
while iterating; run the full suite ONCE at the end (~35 s); write the report and
return block before running out of turns. Do not poll long commands.
