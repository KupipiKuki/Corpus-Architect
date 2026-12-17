# DBF-G1-POLICY iteration 2 coder report (small fix)

## Scope

Implements handoff `DBF-G1-POLICY_coder_handoff_iter2.md` (QAQC iter1
FAILURE 1). Base `7ac8d6f` (iteration-1 checkpoint; tests baseline 369
passed, v0.8.0). Tree at start: clean. No commits made; tree left dirty
with exactly the two source/test changes plus this report.

## Fix (F1 + F2, `corpus_architect/license_policy.py`)

- **F1 — bounded malformed `decision`.** `_validate_snapshot` now tests
  `not isinstance(entry["decision"], str) or entry["decision"] not in
  DECISIONS:` before any membership lookup, so a YAML list/dict (or any
  other non-string scalar: int/bool/null) raises the existing bounded
  single-line `LicensePolicyError` naming `entries[i].decision` and the
  allowed values — no raw `TypeError`, no traceback. No weakening: valid
  `allow`/`block` and non-`{"allow","block"}` strings behave exactly as
  before (same message).
- **F2 — type-safe unknown-key sorts.** Both unknown-key sorts
  (`sorted(set(data) - set(SNAPSHOT_TOP_KEYS))` top-level and
  `sorted(set(entry) - set(ENTRY_KEYS))` entry-level) now use `key=str`,
  so mixed non-string YAML mapping keys (e.g. `1:` and `"zzz":`) yield
  the bounded `LicensePolicyError` naming the unknown keys instead of a
  raw `TypeError` from `sorted`. The `missing` sorts are inherently
  all-string (they subtract from string-key tuples) and were left alone.
  No other restructuring.

## Tests added (`tests/test_license_policy.py`, +9 cases)

- `test_snapshot_rejects_non_string_decision_types` (5 params: YAML list,
  mapping, int 7, bool true, null) — each raises bounded
  `LicensePolicyError` matching `decision`, single-line, allowed values
  named, no `TypeError` in message.
- `test_snapshot_rejects_mixed_type_unknown_keys_top_level` and
  `test_snapshot_rejects_mixed_type_unknown_keys_in_entry` — mixed `1:` /
  `"zzz":` keys yield the bounded unknown-key error (top level names the
  top-level keys; entry level names `entries[0]` and `zzz`), no
  `TypeError`.
- `test_cli_run_rejects_malformed_decision_before_any_invocation`
  (2 params: list, mapping) — CLI-level proof following
  `test_cli_run_validates_snapshot_before_any_invocation`: `run
  --license-policy <bad>` exits 1 with ONE bounded error line (starts
  `error:`, <=400 chars, no `Traceback`/`TypeError`), creates NO
  workspace/attempt dir (`attempts/` absent) and performs NO Harvester
  invocation (`harness.phases() == []`).

No existing test was weakened, removed, or skipped.

## Battery

- `python -m pytest tests/test_license_policy.py -q`: **55 passed**
  (46 prior + 9 new), 13.54s.
- `python -m pytest tests -q` (run once, after all edits): **378 passed
  in 32.99s** (369 baseline + 9 new; 0 failed, 0 skipped-with-no-reason).
- `python -m pyflakes corpus_architect tests`: exit 0, no findings.
- `python -m corpus_architect --version`: `corpus-architect 0.8.0`
  (both literals + drift pin untouched — version code not edited; the
  suite's version pin test passes).
- Schemas compile: `attempt_record.schema.json` and
  `harvest_request.schema.json` both pass
  `jsonschema.validators.validator_for(...).check_schema(...)`.

## Fences

- `git diff 7ac8d6f -- schemas docs tests/fixtures README.md LICENSE`:
  empty (byte-identical).
- CR=0 on both changed files (byte-level `\r` count via Python).
- Harvester repo `git status --porcelain`: empty (READ-ONLY respected,
  never touched).
- No new dependency (no requirements/import changes). No commits; tree
  left dirty.
- Tests offline throughout (fake-harvester stub; the reference-gated
  real-Harvester test ran per its normal host gating and passed).

## Findings

None. One observation: the malformed-decision message reports the raw
value via `!r` (e.g. `got []`), which stays within the 400-char bound
via `_bound`; consistent with the other invalid-value messages and
unchanged from iteration 1 by design (no message-format churn in a small
fix).
