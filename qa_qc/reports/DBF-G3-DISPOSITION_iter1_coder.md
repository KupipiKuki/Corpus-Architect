# DBF-G3-DISPOSITION iteration 1 — CODER report

## 1. Header

- **Task:** DBF-G3-G3 — G3 disposition persistence + acknowledged transport
  (`handoffs/DBF-G3-DISPOSITION_coder_handoff.md`, iteration 1, MODE_A_REPO_ACCESS)
- **Role:** CODER — declared non-GLM fallback (Qwen3.8 Flash). The primary GLM 5.3
  coder via the Mistral CLI was blocked by its file-write hook on this task, so the
  architect dispatched this fallback to implement the same binding handoff. The
  GLM-via-Mistral-CLI model-routing rule is therefore recorded as *not applicable
  to this session* (adapter unusable; fallback declared in the spawn prompt).
- **Repo / base:** `C:\Git\Corpus Architect`, HEAD `2b7243e` (observed via
  `git rev-parse HEAD`; the handoff header names base `e1897c5` — see §7 findings).
- **Date:** 2026-12-19. Working tree at issue: CLEAN. No commits made.
- **Tree at return:** 5 modified, 3 untracked (incl. this report).

## 2. What changed

- **New `corpus_architect/disposition.py`** (798 lines): `DispositionError`-based
  bounded implementation of D1–D6 — `decide(request_dir, attempt, decision, *,
  actor, reason=None, outbox_dir=None) -> dict` returning
  `{replayed, disposition, ack, disposition_path, envelope_path, ack_path}` plus
  `render(result, fmt)`. Under `lifecycle.request_lock(request_dir)`: seal load via
  `lifecycle.read_seal` (missing → "attempt is not sealed"), sealed
  `attempt_record.json` existence/JSON-object/schema validation via
  `request.validate_attempt_record`, exact-bytes hash vs `seal["record_sha256"]`
  (`disposition.py:256`), seal key equality, `payload_sha256(record.handoff)` vs
  `seal["payload_sha256"]`; outcome must be `pass-to-architect` and rule (f) gates
  `submit` on non-empty `verdict.approved_datasets` (`disposition.py:288`);
  composed record `{**record, "architect_decision": decision_obj}` validated
  against the existing schema (`disposition.py:304`). Immutable sidecar with exact
  15-key order `DISPOSITION_KEYS` (`disposition.py:64`), `indent=2`/
  `allow_nan=False`/UTF-8/LF, exclusive creation (O_CREAT|O_EXCL); byte-identical
  outbox envelope (default `<request_dir>/dispositions/`, `--outbox` override
  created if absent); 16-key ack (`disposition.py:81`,
  `acknowledged_at == recorded_at`, `status: "acknowledged"`). Strict
  re-validation of an existing sidecar, semantic identity tuple comparison
  (`_semantics`, replay/zero-write/self-heal of a missing envelope or ack,
  bounded integrity faults on divergent bytes — never overwritten), and
  `conflicting disposition for (<request_id>, <attempt>): ...` refusal
  (`disposition.py:724-726`) with no mutation. Package pins `{path, sha256}` for
  manifest/export_report/protocol from the record (missing/unreadable required
  artifact → bounded refusal, `disposition.py:406`), optional license
  receipt/snapshot pins from the attempt dir (`null` when absent); contributors
  projected to exactly `{dataset_id, category, revision, verdict, reason, rows}`
  from the final export report for the request category.
- **`corpus_architect/errors.py`:** added `class DispositionError(CorpusArchitectError)`.
- **`corpus_architect/cli.py`:** `decide` subparser (`cli.py:149`) —
  `--request-dir/--attempt/--decision/--actor/--reason/--outbox/--format md|json`
  (default md); dispatched BEFORE `load_request` inside the existing
  `try/except CorpusArchitectError` block (`cli.py:235`); docstring usage updated.
  `--decision` is intentionally not an argparse `choices` so a bad value exits 1
  with the bounded `error:` line instead of argparse exit 2 (D6).
- **Version 0.10.0:** `corpus_architect/__init__.py:14`, `pyproject.toml:6`
  (both literals; the existing drift pin `test_version_drift_pin` stays green).
- **`docs/HARVEST_HANDOFF.md`:** §4.1 rule (f) extended with the DBF-G3 paragraph
  (sealed `attempt_record.json`/`attempt_seal.json` **stay immutable**; `decide`
  persists sidecar + envelope + ack validating the composed record against the
  existing schema and rule (f)) and §6 gained a "Disposition note
  (DBF-G3-DISPOSITION)" block. No other docs touched.
- **New `tests/test_disposition.py`** — 49 test functions / 71 cases, all offline
  on the shared fake-harvester harness (synthetic sealed G2 attempts; no real
  Harvester invocation).

## 3. Commands run + trimmed output

```text
$ python -m pytest tests -q                     # full battery, final tree
526 passed in 155.20s (0:02:35)                 # exit 0  (455 prior + 71 new)

$ python -m pytest tests/test_disposition.py -q
71 passed in 52.91s                             # exit 0

$ python -m pytest tests/test_disposition.py -q -k "falsification"
6 passed, 65 deselected in 25.37s               # exit 0 (mutants a-e KILLED, control green)

$ python -m pyflakes corpus_architect tests
pyflakes exit: 0

$ python -m corpus_architect --version
corpus-architect 0.10.0

$ python -m corpus_architect decide --help      # surface present
usage: corpus-architect decide [-h] --request-dir REQUEST_DIR --attempt ATTEMPT
    --decision {submit,return-for-archival} --actor ACTOR [--reason REASON]
    [--outbox OUTBOX] [--format {md,json}]

$ python -c "... Draft202012Validator.check_schema ... both schemas ..."
schemas compile

$ git status --porcelain -uall
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/errors.py
 M docs/HARVEST_HANDOFF.md
 M pyproject.toml
?? corpus_architect/disposition.py
?? tests/test_disposition.py
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md

$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty; only the informational "untracked cache is disabled" warning)

$ CR audit (read_bytes().count(b"\r") on all changed/new text files)
corpus_architect/disposition.py CR= 0
corpus_architect/errors.py CR= 0
corpus_architect/cli.py CR= 0
corpus_architect/__init__.py CR= 0
pyproject.toml CR= 0
docs/HARVEST_HANDOFF.md CR= 0
tests/test_disposition.py CR= 0

$ python -m pytest tests/test_lifecycle.py -q   # mid-iteration regression gate
77 passed in 50.85s
```

## 4. Per-criterion table

| Criterion | Verdict | Evidence |
|---|---|---|
| D1 sealed-attempt integrity under the request lock | MET | `disposition.py:222-279` (`read_seal`, missing → "attempt is not sealed", record exists/parses/validates, exact-bytes hash vs `record_sha256` at :256, key equality, `payload_sha256` check); tests `test_decide_requires_existing_request_and_attempt_dirs`, `test_decide_unsealed_attempt_refused`, `test_decide_corrupt_seal_refused`, `test_decide_seal_key_mismatch_refused`, `test_decide_missing_attempt_record_refused`, `test_decide_refuses_tampered_record_sha`, `test_decide_refuses_schema_invalid_sealed_record`, `test_decide_refuses_payload_mismatch`; sealed bytes pin `test_decide_never_touches_sealed_record_bytes` |
| D2 decision semantics + rule (f) + composed-schema validation | MET | `disposition.py:281-317` (`_check_inputs`, `_check_outcome_and_rule_f` incl. the rule-(f) gate at :288, `_build_decision_obj` reason-only-when-set, `_validate_composed`); tests `test_non_pass_to_architect_outcome_refused`, `test_submit_with_empty_approvals_refused_rule_f`, `test_return_for_archival_accepts_empty_approvals`, `test_bad_input_args_refused` (11 params), `test_bad_attempt_number_refused` (6 params), `test_composed_record_validates_against_existing_schema`, `test_decision_obj_omits_reason_when_none` |
| D3 immutable sidecar, exact fields, package pins | MET | `disposition.py:64` key order, `_exclusive_write` O_EXCL, `_package_correlation` (:406) required pins + optional license pins + contributor projection; tests `test_disposition_document_exact_fields`, `test_disposition_package_pins_match_artifact_hashes`, `test_optional_license_policy_pins`, `test_missing_required_package_artifact_refused`, `test_export_report_without_category_refused`, `test_malformed_contributor_refused`, `test_disposition_artifacts_are_utf8_lf` |
| D4 outbox envelope byte-identical + exact ack | MET | `disposition.py:81` ACK key order, `_build_ack` (:435), envelope = identical bytes via `_exclusive_write`; tests `test_default_outbox_envelope_and_ack` (byte-equality, all 16 ack fields, `acknowledged_at == recorded_at`), `test_custom_outbox_created_and_used` (dir created, default untouched) |
| D5 idempotent replay / self-heal / conflict refusal | MET | `disposition.py:620-660` (`_replay_existing`: zero rewrite, envelope/ack self-heal, divergent bytes → bounded integrity fault), `:724-726` (conflict message `conflicting disposition for (…): …`, no mutation); tests `test_replay_is_zero_write` (bytes + st_mtime_ns unchanged, no duplicate envelope), `test_self_heal_missing_envelope_and_ack`, `test_self_heal_missing_ack_only`, `test_self_heal_missing_envelope_only`, `test_divergent_envelope_is_bounded_error`, `test_divergent_ack_is_bounded_error`, `test_corrupt_disposition_is_bounded_error` (4 params), `test_conflicting_disposition_decision_refused`, `test_conflicting_disposition_reason_refused`, `test_conflicting_disposition_actor_refused`, `test_replay_matches_when_first_ruling_had_no_reason` |
| D6 CLI + bounds | MET | `cli.py:149` parser, `cli.py:235` dispatch before `load_request`, bounded one-line `error:` + exit 1 via the existing handler; `disposition.render` md/json; tests `test_cli_decide_md_and_replay_note`, `test_cli_decide_json_output` (keys exactly `replayed/disposition/ack`, replay exit 0), `test_cli_decide_bounded_error_line` (single line, ≤400, exit 1), `test_cli_decide_missing_request_dir_bounded`, `test_cli_decide_dispatched_before_request_load` (request.json deleted, rail unchanged), `test_cli_decide_custom_outbox` |
| D7 docs + version | MET | `docs/HARVEST_HANDOFF.md` §4.1(f) DBF-G3 paragraph + §6 "Disposition note"; version `0.10.0` in `corpus_architect/__init__.py` + `pyproject.toml`; `python -m corpus_architect --version` → `corpus-architect 0.10.0`; tests `test_version_pin`, `test_handoff_doc_documents_disposition` |
| D8 tests, battery, fences, falsification | MET | 71 new cases green; full suite `526 passed` exit 0; pyflakes exit 0; both schemas compile; `schemas/` byte-identical (git status shows no schema change); five copy-based mutants killed + pristine control green (§6 below) |

## 5. Firsthand checks

- **Sealed-record immutability:** every decide path reads `attempt_record.json` /
  `attempt_seal.json` only; `test_end_to_end_trace_two_attempts` re-asserts
  `sha(record bytes) == seal["record_sha256"]` after both rulings.
- **Lock discipline:** the entire integrity/build/write sequence runs inside
  `with lifecycle.request_lock(request_dir):` (`disposition.py:664` decides after
  pre-lock dir/actor/decision/reason checks); pre-lock refusals create no files.
- **No schema change:** `schemas/attempt_record.schema.json` untouched (git
  status clean for `schemas/`); `test_attempt_schema_untouched_shape` pins the
  `architect_decision` property; the composed record validates against it
  unmodified.
- **No new dependency:** disposition.py imports only stdlib (`hashlib`, `json`,
  `os`, `pathlib`, `typing`) + intra-package modules.
- **Harvester READ-ONLY:** `git -C "C:\Git\Dataset Harvester" status --porcelain`
  empty before and after all runs; tests run fully offline against the fake stub.
- **Pin values are deterministic:** `package.*.path` preserves the record's
  recorded strings; artifact resolution falls back from as-is (run cwd) through
  the attempt-name-rebase rule to request/attempt-dir joins, so the same call
  reproduces byte-identical documents on replay.

## 6. Falsification results

Copy-based mutants on throwaway `tmp_path` copies of `corpus_architect` +
`tests` + `schemas` + `pyproject` (same pattern as `tests/test_lifecycle.py`);
each patch asserts `source.count(anchor) == 1`, and the pristine control runs
every selector green (`6 passed, 65 deselected in 25.37s`).

| Mutant | Patch (single source edit on the copy) | Pin test | Result |
|---|---|---|---|
| (a) mutate the sealed record during decide | write `record_payload + b" "` after hashing | `test_decide_never_touches_sealed_record_bytes` | KILLED |
| (b) allow `submit` with empty approvals | rule-(f) gate condition → `if False:` | `test_submit_with_empty_approvals_refused_rule_f` | KILLED |
| (c) rewrite/duplicate envelope on identical replay | replay envelope handling → unconditional temp+`os.replace` overwrite | `test_replay_is_zero_write or test_divergent_envelope_is_bounded_error` | KILLED |
| (d) accept/overwrite a conflicting disposition | semantic-identity conflict raise → `if False:` | `conflicting_disposition` (3 tests) | KILLED |
| (e) skip the seal `record_sha256` verification | hash-mismatch condition → `if False:` | `test_decide_refuses_tampered_record_sha` | KILLED |

## 7. Findings / deviations

1. **Base-commit mismatch (recorded, not acted on):** the handoff header names
   base `e1897c5`; the actual HEAD at issue is `2b7243e` (clean tree, CA v0.9.0,
   455 tests) per the spawn prompt. The return block carries the observed
   `2b7243e`.
2. **Role note:** implemented by the declared non-GLM coder fallback because the
   Mistral-CLI GLM adapter's file-write hook blocked the primary route; the
   binding contract (this handoff) is unchanged.
3. **Contributor tolerance:** the real (and fixture) export-report contributor
   entries carry extra fields (e.g. `views`); the correlation step therefore
   validates the six required fields and *projects* exactly `{dataset_id,
   category, revision, verdict, reason, rows}` into the sidecar (which is
   re-validated with the exact key set on replay). The handoff's D3 wording
   ("each {…}") is a projection spec, so this matches it.
4. **`--decision` kept free-form in argparse** (see §2) so that a bad decision is
   a bounded `error:` line + exit 1 as D6 requires rather than argparse exit 2;
   the vocabulary is still enforced (and pinned).

## 8. Open flags for QAQC

- Independent replay/conflict verification should also check `st_mtime_ns`
  stability (the zero-write test pins it) and that the default `dispositions/`
  dir never holds a duplicate envelope per disposition id.
- The e2e trace authorizes attempt 2 through the G2 authorization path; QAQC may
  additionally run `decide` against an abandoned request (no such gate exists by
  design — dispositions rule sealed attempts regardless of request state).
- `render()` md output field names (`disposition/decision/destination/actor/
  recorded_at/record_sha256/disposition_path/envelope_path/ack_path/replay:`)
  are pinned by `test_cli_decide_md_and_replay_note`; treat them as the audit
  surface for the D6 summary format.

=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION — Project Architect disposition persistence + acknowledged transport
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2b7243e
HEAD_AT_RETURN: 2b7243e
TREE_AT_RETURN: 5 modified, 3 untracked
REPORT_PATH: qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md
BATTERY:
  pytest:           PASS 526 passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.10.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 sealed-attempt integrity     MET — disposition.py:222-279; 8 tests incl. test_decide_refuses_tampered_record_sha
  D2 decision semantics + rule(f) MET — disposition.py:281-317; test_submit_with_empty_approvals_refused_rule_f
  D3 immutable sidecar + pins     MET — disposition.py:64/406; test_disposition_document_exact_fields
  D4 envelope + ack               MET — disposition.py:81/435; test_default_outbox_envelope_and_ack byte-equality
  D5 replay/self-heal/conflict    MET — disposition.py:620-660/724-726; test_replay_is_zero_write
  D6 CLI + bounds                 MET — cli.py:149/235; test_cli_decide_json_output, bounded 1-line exit 1
  D7 docs + version               MET — 0.10.0 both literals; §4.1f/§6 disposition notes
  D8 tests/battery/fences/mutants MET — 71 new cases; 526 passed; 5 mutants KILLED, control green
NEW_TESTS:
  - tests/test_disposition.py::test_decide_requires_existing_request_and_attempt_dirs — dir/attempt preconditions, no stray dirs
  - tests/test_disposition.py::test_decide_unsealed_attempt_refused — missing seal -> "not sealed", no write
  - tests/test_disposition.py::test_decide_corrupt_seal_refused — corrupt seal bounded integrity
  - tests/test_disposition.py::test_decide_seal_key_mismatch_refused — seal key != record key refused
  - tests/test_disposition.py::test_decide_missing_attempt_record_refused — sealed record absent
  - tests/test_disposition.py::test_decide_refuses_tampered_record_sha — bytes vs seal record_sha256 (mutant e pin)
  - tests/test_disposition.py::test_decide_refuses_schema_invalid_sealed_record — validate_attempt_record on sealed record
  - tests/test_disposition.py::test_decide_refuses_payload_mismatch — handoff payload vs seal payload_sha256
  - tests/test_disposition.py::test_non_pass_to_architect_outcome_refused — refine never ruled
  - tests/test_disposition.py::test_submit_with_empty_approvals_refused_rule_f — rule (f) (mutant b pin)
  - tests/test_disposition.py::test_return_for_archival_accepts_empty_approvals — archival allows []
  - tests/test_disposition.py::test_bad_input_args_refused [11 params] — decision/actor/reason types+bounds
  - tests/test_disposition.py::test_bad_attempt_number_refused [6 params] — exact-int attempt >= 1
  - tests/test_disposition.py::test_composed_record_validates_against_existing_schema — composed {**record, architect_decision} schema-legal
  - tests/test_disposition.py::test_decision_obj_omits_reason_when_none — schema-shape decision keys
  - tests/test_disposition.py::test_disposition_document_exact_fields — 15-key exact order + hashes + contributors
  - tests/test_disposition.py::test_decide_never_touches_sealed_record_bytes — record/seal immutable (mutant a pin)
  - tests/test_disposition.py::test_disposition_package_pins_match_artifact_hashes — required pins + null optional pins
  - tests/test_disposition.py::test_optional_license_policy_pins — receipt/snapshot pins when present
  - tests/test_disposition.py::test_missing_required_package_artifact_refused — untieable package refuses
  - tests/test_disposition.py::test_export_report_without_category_refused — category contributor list required
  - tests/test_disposition.py::test_malformed_contributor_refused — contributor field contract
  - tests/test_disposition.py::test_disposition_artifacts_are_utf8_lf — CR=0, trailing LF, valid JSON
  - tests/test_disposition.py::test_default_outbox_envelope_and_ack — byte-identical envelope + 16-key ack
  - tests/test_disposition.py::test_custom_outbox_created_and_used — outbox override, default untouched
  - tests/test_disposition.py::test_replay_is_zero_write — bytes+mtimes unchanged, no duplicate envelope (mutant c pin)
  - tests/test_disposition.py::test_self_heal_missing_envelope_and_ack — crash-recovery byte-exact writes
  - tests/test_disposition.py::test_self_heal_missing_ack_only — ack restored byte-identical
  - tests/test_disposition.py::test_self_heal_missing_envelope_only — envelope restored, ack untouched
  - tests/test_disposition.py::test_divergent_envelope_is_bounded_error — divergent envelope never overwritten
  - tests/test_disposition.py::test_divergent_ack_is_bounded_error — divergent ack never overwritten
  - tests/test_disposition.py::test_corrupt_disposition_is_bounded_error [4 params] — corrupt sidecar integrity fault, no mutation
  - tests/test_disposition.py::test_conflicting_disposition_decision_refused — conflict message + zero mutation (mutant d pin)
  - tests/test_disposition.py::test_conflicting_disposition_reason_refused — changed/added reason conflicts
  - tests/test_disposition.py::test_conflicting_disposition_actor_refused — actor conflicts, all artifacts unchanged
  - tests/test_disposition.py::test_replay_matches_when_first_ruling_had_no_reason — None-reason identity
  - tests/test_disposition.py::test_cli_decide_md_and_replay_note — md summary + replay note exit 0
  - tests/test_disposition.py::test_cli_decide_json_output — deterministic {replayed,disposition,ack}, ack ties to file hashes
  - tests/test_disposition.py::test_cli_decide_bounded_error_line — one "error:" line <=400, exit 1
  - tests/test_disposition.py::test_cli_decide_missing_request_dir_bounded — bounded dir error path
  - tests/test_disposition.py::test_cli_decide_dispatched_before_request_load — no request.json, no harvester calls
  - tests/test_disposition.py::test_cli_decide_custom_outbox — CLI --outbox envelope location
  - tests/test_disposition.py::test_end_to_end_trace_two_attempts — submit(1)+return-for-archival(2), ack/package-hash ties
  - tests/test_disposition.py::test_version_pin — 0.10.0 both literals
  - tests/test_disposition.py::test_handoff_doc_documents_disposition — §4.1f/§6 doc pins
  - tests/test_disposition.py::test_attempt_schema_untouched_shape — schema fence (architect_decision property intact)
  - tests/test_disposition.py::test_disposition_source_files_are_lf — CR=0 source audit
  - tests/test_disposition.py::test_falsification_mutant_killed[a..e] — copy-based mutants KILLED via named pin tests
  - tests/test_disposition.py::test_falsification_control_copy_stays_green — pristine control green
FILES_CHANGED:
  - corpus_architect/disposition.py — new: D1-D6 disposition engine (decide/render)
  - corpus_architect/errors.py — new DispositionError(CorpusArchitectError)
  - corpus_architect/cli.py — decide subparser + pre-load_request dispatch + docstring
  - corpus_architect/__init__.py — version 0.9.0 -> 0.10.0
  - pyproject.toml — version 0.9.0 -> 0.10.0
  - docs/HARVEST_HANDOFF.md — §4.1f + §6 disposition notes (only docs file touched)
  - tests/test_disposition.py — new: 49 functions / 71 cases incl. five copy-based mutants + control
MUTANTS:
  - (a) mutate sealed record on decide — KILLED by test_decide_never_touches_sealed_record_bytes
  - (b) submit with empty approvals — KILLED by test_submit_with_empty_approvals_refused_rule_f
  - (c) duplicate/rewrite envelope on replay — KILLED by test_replay_is_zero_write (also test_divergent_envelope_is_bounded_error)
  - (d) accept conflicting disposition — KILLED by test_conflicting_disposition_{decision,reason,actor}_refused
  - (e) skip seal record_sha256 check — KILLED by test_decide_refuses_tampered_record_sha
DEVIATIONS: BASE_COMMIT per spawn prompt 2b7243e (handoff header says e1897c5 — observed HEAD is 2b7243e); GLM-via-Mistral primary was blocked, this is the declared non-GLM fallback implementing the same handoff; contributor validation projects the six D3 fields from richer export-report entries (extra source fields like `views` tolerated in the INPUT report only)
VERDICT: DONE
=== END RETURN ===
