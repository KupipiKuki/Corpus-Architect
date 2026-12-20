# DBF-G5-EVIDENCE — CODER EVIDENCE (iteration 3)

- Task: DBF-G5-EVIDENCE, iteration 3 — bounded fix for the single real
  QAQC iteration-1 finding: `corpus_architect/evidence.py` accepted persisted
  manifests with CRLF (CR) line endings.
- Role: CODER (declared non-GLM fallback, opencode-go/qwen3.8-flash).
- Mode: A (repo access). Repo: `C:\Git\Corpus Architect`, HEAD `d2d36e6`
  (base `0a6139c`; QA evidence committed at `d2d36e6`; no commits made here).
- Iterations 1-2 implementation left in place; nothing reverted. Harvester
  repo (`C:\Git\Dataset Harvester`) untouched and clean.
- Scope of this iteration: `corpus_architect/evidence.py` (LF-only manifest
  fence) + `tests/test_evidence.py` (9 new regression cases).

## 1. Finding being fixed (QAQC iteration 1)

`qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa.md` FINDINGS item 1:
`corpus_architect/evidence.py:210-217,438-442,1019-1025` — "CRLF evidence
manifests are accepted": `_load_json_object()` parsed manifest bytes with no
byte-level EOL enforcement, so `verify_evidence`/`freeze_evidence` accepted a
CRLF `evidence_manifest.json` (`CRLF_VERIFY_ACCEPTED verified CR_BYTES 63`)
and `restore` accepted a CRLF `backup_manifest.json` / a CRLF embedded
evidence manifest with consistently recomputed outer pins
(`CRLF_RESTORE_ACCEPTED True CR_BYTES 63`).

## 2. Fix (`corpus_architect/evidence.py` only)

New single-purpose loader added right after `_load_json_object`,
`corpus_architect/evidence.py:222-232`:

```python
def _load_manifest_json(raw: bytes, fault: str) -> dict[str, Any]:
    """A persisted manifest is LF-only (the module writes UTF-8/LF and pins
    the exact bytes): ANY CR byte in the raw manifest — CRLF or a lone CR —
    is a bounded refusal BEFORE the document is parsed or its pins trusted.
    Only the line-ending fence is enforced; the JSON formatting itself is
    not (an LF manifest with any valid spacing still loads)."""
    if b"\r" in raw:
        raise _error(f"{fault}: manifest must use LF line endings (CR byte found)")
    if raw and not raw.endswith(b"\n"):
        raise _error(f"{fault}: manifest must end with a final LF byte")
    return _load_json_object(raw, fault)
```

Applied at exactly the three manifest loads named in the finding (all other
behaviour for LF manifests is unchanged; the record/seal loads at
`evidence.py:290` and `evidence.py:1009` deliberately keep
`_load_json_object`, they are not manifests):

| Load site | Line | Covers |
|---|---|---|
| `_load_manifest_strict` | `evidence.py:458` | `freeze_evidence` replay/refreeze, `verify_evidence`, `evidence --verify`, and `backup_command`'s evidence verification (`evidence.py:711` → `_load_manifest_strict`) |
| `_restore_verified` backup manifest | `evidence.py:972` | `restore` / `restore_command` reading `backup_manifest.json` |
| `_restore_verified` embedded manifest | `evidence.py:1039` | `restore` reading the bundle's `attempt-<n>/evidence_manifest.json` |

Both refusals are `_error(...)` (module `_bound`), i.e. one single-line
`EvidenceError` <= 400 chars, and they fire before any parse, pin trust or
write. Docstrings updated at `evidence.py:39-41` (module fence list),
`evidence.py:454-455` (`_load_manifest_strict`), `evidence.py:964-967`
(`_restore_verified`).

Observed messages (direct call, verbatim):

```text
REFUSED single_line=True len=73 :: evidence_manifest.json: manifest must use LF line endings (CR byte found)
REFUSED single_line=True len=73 :: evidence_manifest.json: manifest must use LF line endings (CR byte found)
REFUSED single_line=True len=60 :: backup_manifest.json: manifest must end with a final LF byte
LF_OK {'a': 1}
```

(the three inputs being a full CRLF document, a lone-CR document, and an LF
document with no final LF terminator; the fourth line shows an LF manifest
still loads.)

## 3. New regression tests (`tests/test_evidence.py`, 9 cases)

New section "EOL fence: persisted manifests are LF-only (iter 3)" plus helpers
`_crlf` (`tests/test_evidence.py:171`), `_repin_bundle_evidence`
(`:184`), `_bundle_pins_are_consistent` (`:201`):

| Test id | Pins |
|---|---|
| `test_verify_rejects_a_crlf_evidence_manifest` (`:629`) | `verify_evidence` raises `EvidenceError` matching `LF line endings`, message mentions CR, single line, <=400; manifest bytes unchanged and whole request dir unchanged (read-only); CLI `evidence --attempt 1 --verify` exits 1 with one bounded `error:` line (<=410 incl. prefix); LF bytes verify again |
| `test_verify_refuses_every_non_lf_manifest_shape` (`:681`, 4 params) | full CRLF, one mixed CRLF terminator, lone-CR (no LF), and missing final LF — each refused by `verify_evidence` AND `freeze_evidence`; bytes never normalized; pristine LF bytes verify again |
| `test_freeze_refuses_to_replay_a_crlf_manifest` (`:698`) | freeze does NOT treat a CRLF manifest as an idempotent replay: bounded error, manifest bytes unchanged, zero writes anywhere in the request dir, no `.tmp` leftover |
| `test_backup_refuses_a_crlf_evidence_manifest` (`:715`) | backup refuses through the same fence before staging: bundle absent, manifest bytes unchanged, no `.ca-*` leftovers |
| `test_restore_rejects_a_crlf_backup_manifest` (`:1143`) | `restore_command` refuses a CRLF `backup_manifest.json`: bounded single-line error, target absent, bundle byte-identical, no staging leftovers; CLI `restore` exits 1 with one `error:` line; LF bytes restore again |
| `test_restore_rejects_a_crlf_embedded_manifest_with_consistent_pins` (`:1172`) | the exact QAQC repro — embedded `attempt-1/evidence_manifest.json` converted to CRLF and the outer backup manifest `files[]` sha256/bytes + `evidence_manifest_sha256` recomputed consistently; `_bundle_pins_are_consistent` proves every hash still matches (so only the EOL fence can refuse); bounded error, target absent, bundle unchanged, no leftovers; LF bytes + re-pin restore and `verify_evidence(target, 1)` passes |

No existing test was deleted, skipped, xfailed or relaxed, and the six
mutant anchors (`_MUTANT_PATCHES`, `tests/test_evidence.py:1291+`) are
byte-unchanged (their anchor strings still match uniquely —
`test_falsification_mutant_killed` ×6 + the pristine control are green).

## 4. Battery (all commands run from `C:\Git\Corpus Architect`)

| Check | Command | Observed result |
|---|---|---|
| Targeted file | `python -m pytest tests/test_evidence.py -q` | `80 passed in 96.65s (0:01:36)` (71 pre-existing + 9 new); final re-run `80 passed in 94.45s (0:01:34)`, exit 0 |
| New fence only | `python -m pytest tests/test_evidence.py -q -k "crlf or non_lf"` | `9 passed, 71 deselected in 8.81s`, exit 0 |
| Six mutant anchors + control | `python -m pytest tests/test_evidence.py -q -k "falsification"` | `7 passed, 73 deselected in 41.84s` |
| Full suite | `python -m pytest tests -q` | `612 passed in 294.84s (0:04:54)` — 0 failed, 0 skipped (603 baseline + 9 new) |
| Lint | `python -m pyflakes corpus_architect tests` | exit 0, no output |
| CLI | `python -m corpus_architect --version` | `corpus-architect 0.11.0`, exit 0 |
| Harvester untouched | `git -C "C:\Git\Dataset Harvester" status --porcelain` | empty output, exit 0 (only the stderr untracked-cache warning) |
| No commits | `git rev-parse --short HEAD` | `d2d36e6` (unchanged) |
| EOL audit | per-file `read_bytes()` CR scan over all `git status --porcelain -uall` entries | `CLEAN CR_total=0 bare_CR=0` for all 13 entries, incl. `corpus_architect/evidence.py` and `tests/test_evidence.py` |

`pre_fix_check.py` (QA-owned instrument): NOT RUN — it builds disposable
worktrees of `0a6139c` via git and would race the concurrently-active QA
instrument in this checkout; the pre-fix acceptance was instead reproduced
independently on a temp copy (§5).

## 5. Falsification proof (the fence is load-bearing)

Script: `C:\Users\jmc53\AppData\Local\Temp\opencode\dbf_g5_iter3_falsify.py`
(copies `corpus_architect`, `tests`, `schemas`, `pyproject.toml` to a temp
dir; the repo itself is never mutated). In the mutant copy
`    if b"\r" in raw:` (unique) → `    if False:  # mutant: LF-only manifest
fence removed`, then `-k "crlf or non_lf"`:

```text
=== MUTANT (fence removed) — expected NONZERO ===
FAILED tests/test_evidence.py::test_verify_rejects_a_crlf_evidence_manifest
FAILED tests/test_evidence.py::test_verify_refuses_every_non_lf_manifest_shape[<lambda>-LF line endings0]
FAILED tests/test_evidence.py::test_verify_refuses_every_non_lf_manifest_shape[<lambda>-LF line endings1]
FAILED tests/test_evidence.py::test_verify_refuses_every_non_lf_manifest_shape[<lambda>-LF line endings2]
FAILED tests/test_evidence.py::test_freeze_refuses_to_replay_a_crlf_manifest
FAILED tests/test_evidence.py::test_backup_refuses_a_crlf_evidence_manifest
FAILED tests/test_evidence.py::test_restore_rejects_a_crlf_backup_manifest
FAILED tests/test_evidence.py::test_restore_rejects_a_crlf_embedded_manifest_with_consistent_pins
8 failed, 1 passed, 71 deselected in 8.99s
exit: 1
=== CONTROL (pristine copy) — expected 0 ===
.........                                                                [100%]
9 passed, 71 deselected in 11.07s
exit: 0
VERDICT: FENCE IS LOAD-BEARING (mutant killed)
```

Every failure is `Failed: DID NOT RAISE EvidenceError` — i.e. with the fence
removed the CRLF manifests are accepted again (the iteration-1 defect
reproduced), including the consistently-repinned embedded-manifest bundle.
The single surviving case is the fourth param (LF content, missing final LF),
refused by the separate final-LF check the mutant did not remove.

## 6. Scope check

`git status --porcelain -uall` at return (CA repo):

```text
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/configgen.py
 M corpus_architect/errors.py
 M corpus_architect/loop.py
 M corpus_architect/runner.py
 M pyproject.toml
 M qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/probe_g5.py
 M tests/test_disposition.py
?? corpus_architect/evidence.py
?? docs/OPERATING_EVIDENCE_ROLLBACK.md
?? qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa.md
?? qa_qc/reports/DBF-G5-EVIDENCE_iter3_coder.md
?? tests/test_evidence.py
```

Files this role touched: `corpus_architect/evidence.py`,
`tests/test_evidence.py`, and this report only. No schemas, no docs, no other
role's report or probe, no workflow/config, no commits; tree left dirty.
`M qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/probe_g5.py` was NOT
edited by this role — it appeared as modified (mtime 00:18:32, mid-session)
from a concurrent process that added its own CRLF probe checks; left as-is
and not run (§4). The architect should note that the probe's own scope check
(`ALLOWED_MODIFIED`, probe_g5.py:49-59, :324) does not list that path, so the
QAQC run will need to either commit/exclude it or expect one spurious scope
FAIL unrelated to the implementation.

## 7. Deviations

Two, both required to keep the fence and the existing suite mutually
consistent; neither weakens an assertion:

1. Three pre-existing *fixture writers* in `tests/test_evidence.py` used
   `Path.write_text(..., encoding="utf-8")` without `newline="\n"`, which on
   Windows emits CRLF: `_write_manifest` (`:154-160`), `_patch_backup_manifest`
   (`:1079-1081`) and the inline backup-manifest rewrite in
   `test_restore_refuses_unsafe_manifest_paths` (`:1219-1221`). Their
   tampered manifests were therefore CRLF, so with the fence in place they
   failed (or passed) for the EOL reason instead of the content reason the
   test claims. Fix: `newline="\n"` added to those three writers only — no
   assertion, expected message, parametrization or skip changed. With the
   fix, `test_freeze_pin_mismatch_never_overwritten`,
   `test_verify_rejects_stale_corrupt_and_malformed_manifests` and all 7
   `_patch_backup_manifest` pin params pass on their intended error text
   again (full suite green), and the §6 unsafe-path test now genuinely
   exercises `_safe_rel_path` rather than the new CR fence. This is also a
   cross-platform determinism fix for the fixtures.
2. The new fence also refuses a manifest whose only defect is a missing final
   LF (a stricter reading of "LF-only manifest bytes" than the CR byte alone);
   the module's own writer always emits a trailing LF
   (`evidence.py:195-197`), so no canonical document is affected. Called out
   here because the brief listed it as optional.

=== HANDOFF RETURN ===
TASK: DBF-G5-EVIDENCE (iteration 3 — CRLF manifest rejection fix + regression tests)
ROLE: CODER (declared non-GLM fallback, opencode-go/qwen3.8-flash)
ITERATION: 3
MODE: A (repo access)
BASE_COMMIT: 0a6139c (QA evidence committed at d2d36e6; no commits since)
HEAD_AT_RETURN: d2d36e6 (unchanged — no commits)
TREE_AT_RETURN: 9 modified, 5 untracked
REPORT_PATH: qa_qc/reports/DBF-G5-EVIDENCE_iter3_coder.md
BATTERY:
  pytest: PASS 612 passed (tests/test_evidence.py: 80 passed; 9 new)
  pyflakes: PASS exit 0
  version: PASS corpus-architect 0.11.0
  harvester-untouched: PASS clean
  eol: CLEAN
FILES_CHANGED:
  - corpus_architect/evidence.py — new `_load_manifest_json` LF-only fence (CR byte -> "manifest must use LF line endings (CR byte found)"; missing final LF -> "manifest must end with a final LF byte"), applied at `_load_manifest_strict` (:458), restore's backup manifest load (:972) and restore's embedded evidence manifest load (:1039); fence documented in module/_load_manifest_strict/_restore_verified docstrings; LF behaviour otherwise unchanged
  - tests/test_evidence.py — 9 new regression cases (CRLF verify API+CLI read-only, 4-shape non-LF matrix for verify+freeze, CRLF freeze replay refusal, CRLF backup refusal, CRLF backup_manifest restore refusal API+CLI, CRLF embedded evidence manifest with consistently recomputed outer pins) plus `_crlf`/`_repin_bundle_evidence`/`_bundle_pins_are_consistent` helpers; 3 existing fixture writers given `newline="\n"` (see report §7 deviation 1); no test weakened/removed/skipped, six mutant anchors unchanged
DEVIATIONS: 2 — fixture writers needed `newline="\n"` (Windows write_text emitted CRLF, §7.1); fence also refuses a missing final LF byte (§7.2). Also: `probe_g5.py` shows modified from a concurrent process, not edited by this role (§6)
VERDICT: DONE
=== END RETURN ===
