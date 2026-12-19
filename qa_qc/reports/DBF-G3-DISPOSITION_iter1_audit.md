All evidence read and cross-checked. I have everything needed for the verdict ΓÇö writing the final report now.

---

# AUDITOR REPORT ΓÇö DBF-G3-DISPOSITION (iteration 1, MODE A, READ-ONLY)

**Auditor:** Mistral Large 4. **Base:** `2b7243e` + working tree. **HEAD at return:** `8955bed`. **Method:** read-only file review per the dispatch reading order; no shell, no polling, no writes (adapter proves tree unchanged). Execution-based numbers (battery, probe, pre-fix) are quoted from the coder/QAQC reports and the instrument sources I read; I mark below what is read-verified vs. attested-only.

## 1. Dimension 1 ΓÇö Caller/owner/transport fidelity: VERIFIED

- Design (read): `docs/DESIGN_G3_G5_FINALIZATION.md` ┬º1 names the Project Architect as caller, CA as owner of persistence, sidecar + byte-identical outbox envelope + ack as transport, `decide` dispatched before `load_request`; agreement row G3 (`C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` ┬º3, G3 row) requires naming caller/owner, transport, correlation fields and one real trace ΓÇö all present.
- CLI (read): `corpus_architect/cli.py:149-180` adds the `decide` subparser (`--request-dir/--attempt/--decision/--actor/--reason/--outbox/--format`); `cli.py:235-247` dispatches it **before** `request = load_request(args.request)` (`cli.py:266`); all failures funnel through `except CorpusArchitectError` ΓåÆ one `error:` line + exit 1 (`cli.py:285-288`). `DispositionError(CorpusArchitectError)` at `corpus_architect/errors.py:54-58`.
- Persistence (read): `corpus_architect/disposition.py` writes exactly three artifacts ΓÇö `<attempt_dir>/architect_decision.json` (exclusive `O_CREAT|O_EXCL` via `_exclusive_write`, :181-194), `<outbox>/<DISP-id>.json` byte-identical (same `disposition_payload` written at :878), `<attempt_dir>/architect_decision.ack.json` (:882). Default outbox `<request_dir>/dispositions/` (:52 `OUTBOX_DIRNAME`, used at :810). Sealed `attempt_record.json`/`attempt_seal.json` are only ever read (`_load_seal` :222-236, `_load_sealed_record` :239-279); `test_decide_never_touches_sealed_record_bytes` pins bytes. **No code path writes them.**
- Rule (f) + composed schema (read): `_check_outcome_and_rule_f` (:281-297) refuses any `outcome != "pass-to-architect"` and refuses `submit` with empty `verdict.approved_datasets` (rule (f) message at :288-293); `return-for-archival` accepts empty (:294-297). `_validate_composed` (:304-314) validates `{**record, "architect_decision": ...}` with the existing `validate_attempt_record`. The schema's `architect_decision` property (`schemas/attempt_record.schema.json` :117-127: enum `submit|return-for-archival`, `additionalProperties: false`, required `decision`/`decided_at`) is **unchanged** ΓÇö pinned by `test_attempt_schema_untouched_shape`. Docs updated exactly at ┬º4.1(f) and ┬º6 (`docs/HARVEST_HANDOFF.md` :262-272, :425-433).
- Lock (read): `decide` (:793-818) runs `_decide_locked` inside `with lifecycle.request_lock(request_dir):`; `request_lock` is the G2 `.request.lock` class (`lifecycle.py:556-580+`). Probe lock-spy check confirms acquisition.

## 2. Dimension 2 ΓÇö Package correlation: VERIFIED

`_package_correlation` (:406-425) pins required `manifest`/`export_report`/`protocol` as `{path, sha256}` from `record["package"]` / `record["verdict"]["protocol"]`, optional `license_policy_receipt`/`license_policy_snapshot` (`null` when absent), plus record/payload/seal sha256 (:868-870), `approved_datasets`, `contributors` projected to exactly the 6 fields (`CONTRIBUTOR_KEYS` :98, projection at :400-402, strict 6-key re-validation `_validate_contributors` :540-556), destination, actor, `recorded_at`. Missing/unreadable required artifact refuses **before any write** (`_resolve_artifact` :317-343, error names "cannot be tied to the frozen package"; `_decide_locked` calls it at :856 before the first `_exclusive_write` at :875). Path resolution handles another cwd (as-is ΓåÆ attempt-name rebase ΓåÆ request/attempt-dir joins), exercised by the live-record trace run with `cwd=case` (`iter2_archival_trace.py`).

## 3. Dimension 3 ΓÇö Idempotency / single delivery: VERIFIED (the iter-2 fix is correctly implemented)

- Conflict: `_decide_locked` compares `_semantics(existing)` (decision, reason absent==None, actor, record/payload/seal sha256, destination; :606-617) against the request and raises `conflicting disposition for (<rid>, <n>): ...` with no mutation (:843-850) ΓÇö before any replay write.
- Replay: `_replay_existing` (:628-670) is **validate-before-write**: it reads/validates the sidecar bytes, then either `_replay_with_existing_ack` (:672-740 ΓÇö strict ack parse, 13-field consistency check, envelope-name shape, `_same_dir` outbox-switch refusal at :727-729, envelope byte-equality) or `_replay_without_ack` (:743-789 ΓÇö default-outbox delivery-evidence refusal at :763-772, target-envelope divergence fault), then recomputes the ack bytes and compares (:657-663). Only after all checks does the tail write missing artifacts exclusively (:665-670). Zero writes when all three exist validly; byte-exact self-heal of a missing envelope/ack; divergent/corrupt artifacts and outbox switches are bounded faults with nothing written. This kills exactly the three probe defect classes (divergent-ack+missing-envelope partial write; outbox-switch write-then-error; ack-deleted re-delivery).
- Tests (read): `tests/test_disposition.py:621-717` contains the six iteration-2 regression tests asserting absent paths stay absent, bytes + `st_mtime_ns` unchanged; `test_replay_is_zero_write` (:505) pins zero-write replay incl. no duplicate envelope; conflict tests :575-608.

## 4. Dimension 4 ΓÇö Fail-closed validation: VERIFIED

Unsealed (:222-232 "not sealed"), corrupt seal (via `lifecycle.read_seal` LifecycleError), key-mismatched seal (:266-271), missing/tampered/schema-invalid record (:241-264), payload mismatch (:273-279), non-pass outcome (:283-287), bad decision/actor/reason/attempt bounds (`_check_inputs` :205-220 ΓÇö actor Γëñ200, reason Γëñ1000 non-empty-when-present, exact-int attempt ΓëÑ1) ΓÇö all bounded single-line `DispositionError`, all before any write; CLI renders one Γëñ400-char `error:` line, exit 1 (`test_cli_decide_bounded_error_line`, test_disposition.py:770-792). `_serialize` uses `allow_nan=False` (:148-155); `_bound` truncates to 400 chars.

## 5. Dimension 5 ΓÇö Completion evidence: VERIFIED (code) / outputs ATTESTED

Both dispositions acknowledged and tied to frozen package hashes without duplicate delivery: `test_end_to_end_trace_two_attempts` (test_disposition.py:865-905) runs submit on attempt 1 (CLI JSON, destination `corpus/approved`) and return-for-archival on attempt 2 (destination `archive`), asserts ack hashes == file hashes == seal pins, both envelopes in one outbox, sealed bytes unchanged. Real live record copy trace: probe (`probe_g3.py:700-740`) copies `attempts/REQ-2026-12-15-001/attempt-1`, seals the copy, CLI-rules return-for-archival, checks the 6-field contributor projection and hash ties; `iter2_archival_trace.py` independently repeats it with replay (`replayed=True`, all artifact bytes unchanged). QAQC iter2 quotes both PASS. I read the instruments; I did not re-execute them.

## 6. Dimension 6 ΓÇö Fences/version/tests: VERIFIED (code + literals read) / executions ATTESTED

- Version 0.10.0 read directly: `corpus_architect/__init__.py:14`, `pyproject.toml:6`; `test_version_pin` (test_disposition.py:908-913) plus the pre-existing drift pin.
- Schemas byte-identical, only `docs/HARVEST_HANDOFF.md` under docs, fixtures/README/LICENSE untouched, no existing test modified, Harvester clean, CR=0: attested by `probe_g3.py:120-153` (working-tree `git status` scope check + fence diffs + Harvester check) and the iter2 QA report's quoted `git diff 2b7243e` output; the schema file I read carries the expected `architect_decision` shape. Not independently re-executed (read-only).
- Five copy-based mutants + pristine control read at test_disposition.py:960-1047 with unique-anchor assertions (`source.count(find) == 1`) and kill selectors; mutant (c) anchor matches the new validate-before-write tail I read at :665-668. Pre-fix falsification: `pre_fix_check.py` (read, :1-110) restores the iter-1 validate-after-write `_replay_existing` verbatim into a disposable worktree at `2b7243e`; control 6/6 green, pre-fix 5 red by expected assertion/`DID NOT RAISE`, 1 green; iter2 QA quotes `SUMMARY: 10 passed, 0 failed`. Battery 532 passed / pyflakes 0 / probe 99/0 ΓÇö quoted in iter2_qa.md; not re-run by me.

## 7. Dimension 7 ΓÇö Residual risks: reviewed, no blocker

- `decided_at` = `runner.utc_now()` at first write; `recorded_at == decided_at`, `acknowledged_at == recorded_at` (:455, :876) ΓÇö stable across replays because replay returns the existing doc's stamps.
- Outbox persistence: ack records `envelope_path`; replay with a different outbox refused both directions; ack-deleted + default-envelope evidence refuses re-delivery (:763-772). Covered by tests.
- Recorded package paths resolve from another cwd (`_resolve_artifact`); live trace ran from a different cwd.
- JSON safety: `allow_nan=False`, bounded error lines, bounded actor/reason.
- G1 policy-blocked attempts (no seal/record) ΓåÆ "not sealed" refusal; G2 `request_status.json` is never read or written by `decide` (deviation (e) confirmed in code ΓÇö `_decide_locked` touches only seal/record/disposition artifacts).

## 8. Deviations adjudicated

- **(a) Non-GLM coder fallback (Qwen3.8 Flash):** process deviation, recorded in the coder report; role families remain distinct (architect DeepSeek / coder Qwen / QAQC GPT-6 Luna / auditor Mistral Large 4). Adjudicated ACCEPTABLE ΓÇö no contract impact.
- **(b) `--decision` library-validated, not argparse `choices`:** deliberate to satisfy D6 (bounded `error:` + exit 1, pinned by `test_cli_decide_bounded_error_line` with `--decision accept` ΓåÆ exit 1, one line). ACCEPTABLE.
- **(c) Contributors projected to the exact 6 fields:** matches D3's "each {ΓÇª}" spec; input tolerates richer export-report entries, output and replay re-validation are exact 6-key. ACCEPTABLE.
- **(d) Replay identity = decision/reason/actor + three pins + destination:** matches D5. ACCEPTABLE.
- **(e) `decide` rules any sealed pass-to-architect attempt regardless of G2 request status:** design ┬º1 imposes no status gate; G2 status untouched. ACCEPTABLE; recorded as intended behavior.

## 9. Findings

None material. One observation (not a defect): on the fresh-decide path the sidecar is written before envelope/ack (:875-882), so a hard crash mid-sequence can leave a sidecar without envelope/ack ΓÇö this is the designed crash window and self-heals byte-identically on replay (verified at :628-670 and by `test_self_heal_*`).

---

=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION ΓÇö Project Architect disposition persistence + acknowledged transport
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, READ-ONLY)
BASE_COMMIT: 2b7243e + working tree
HEAD_AT_RETURN: 8955bed
TREE_AT_RETURN: 5 modified (corpus_architect/__init__.py, cli.py, errors.py, docs/HARVEST_HANDOFF.md, pyproject.toml); untracked corpus_architect/disposition.py, tests/test_disposition.py, qa_qc/reports/DBF-G3-DISPOSITION_* evidence
BATTERY (attested by iter2_qa.md + instruments read; not re-executed by auditor): pytest 532 passed; pyflakes 0; version corpus-architect 0.10.0; schemas compile; probe_g3 99/0; pre_fix_check 10/0; mutants a-e killed + pristine control; CR=0; schemas/fixtures/README/LICENSE byte-identical vs 2b7243e; only docs/HARVEST_HANDOFF.md under docs; Harvester clean; no existing test modified
CRITERIA:
  D1 sealed-attempt integrity + lock: MET ΓÇö disposition.py:222-279, lock :810-813, lifecycle.request_lock; tests incl. test_decide_never_touches_sealed_record_bytes
  D2 decision semantics + rule (f) + composed schema: MET ΓÇö disposition.py:281-314; schema architect_decision unchanged (schemas/attempt_record.schema.json:117-127)
  D3 immutable sidecar + package correlation: MET ΓÇö disposition.py:64-97 key orders, :317-425 pins/contributors, exclusive write :875
  D4 byte-identical envelope + 16-key ack: MET ΓÇö disposition.py:435-460, :877-882; test_default_outbox_envelope_and_ack
  D5 replay zero-write / self-heal / conflict / outbox faults: MET ΓÇö disposition.py:628-789 validate-before-write, :843-850 conflict; six regression tests test_disposition.py:621-717
  D6 CLI md/json, bounded exit-1, decide before load_request: MET ΓÇö cli.py:149-180 parser, :235-247 dispatch, :285-288 handler; test_cli_decide_*
  D7 docs + version 0.10.0 both literals + drift pin: MET ΓÇö __init__.py:14, pyproject.toml:6, HARVEST_HANDOFF.md ┬º4.1(f)/┬º6
  D8 tests/battery/fences/mutants/pre-fix falsification: MET ΓÇö test_disposition.py mutants :960-1047; pre_fix_check.py worktree proof; QA iter2 PASS CR=0
INVARIANTS: [caller-pa-owner-ca, sealed-record-immutable, rule-f-enforced, package-correlated, replay-zero-write, conflict-refused, no-duplicate-delivery] ΓÇö all HELD
MUTATIONS: (a) non-GLM coder fallback ΓÇö adjudicated acceptable; (b) --decision library-validated ΓÇö acceptable (D6 exit 1); (c) contributors 6-field projection ΓÇö acceptable (D3 spec); (d) replay identity incl. actor/reason/decision + pins ΓÇö acceptable (D5); (e) decide independent of G2 request status ΓÇö acceptable (design ┬º1; G2 untouched)
FINDINGS: NONE (one non-defect observation: fresh-decide crash window sidecar-before-envelope self-heals on replay, by design)
REQUIRED-CHANGES: NONE
SUGGESTIONS: (owner: QAQC/architect) normalize CRLF in the untracked qa_qc evidence scripts (iter2_adversarial.py, iter2_archival_trace.py show CRLF; outside the CR=0 task-file fence); (owner: architect) consider documenting deviation (e) in the G2/G3 design cross-reference
UNVERIFIED: executable outputs (pytest 532, pyflakes, probe 99/0, pre_fix 10/0, schemas-compile, git fence diffs, Harvester porcelain) were read from reports/instrument code, not re-executed ΓÇö this audit is read-only with no shell; all source-level claims above are read-verified
VERDICT: APPROVE
=== END RETURN ===