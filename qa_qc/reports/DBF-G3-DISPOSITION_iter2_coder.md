# DBF-G3-DISPOSITION iteration 2 — CODER report

## 1. Header

- **Task:** DBF-G3-DISPOSITION — iteration 2 (small fix): replay
  validation-order + outbox consistency in `corpus_architect/disposition.py`
  `_replay_existing` (architect pre-QAQC probe defect class, reproduced three
  ways via `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`).
- **Role:** CODER (declared non-GLM fallback continues; Mistral-CLI GLM route
  still blocked by its file-write hook).
- **Repo / base:** `C:\Git\Corpus Architect`, HEAD `2b7243e`, iteration-1 work
  uncommitted in the tree. No commits made this iteration.
- **Date:** 2026-12-19. Tree at return: 5 modified, 5 untracked (incl. this
  report; the pre-QAQC `probe_g3.py` evidence dir is the architect's artifact,
  untouched).

## 2. What changed

All inside `corpus_architect/disposition.py` (fix) and `tests/test_disposition.py`
(regression tests + mutant-c anchor). No schema/docs/version/CLI change.

- **`_replay_existing` (disposition.py:628) rewritten validate-before-write:**
  it now reads and fully validates every existing artifact and the requested
  outbox, and only THEN performs writes; the tail (`disposition.py:664`)
  creates the outbox dir and writes a missing artifact exclusively ONLY if all
  checks passed, and writes nothing when both envelope and ack exist validly.
- **`_replay_with_existing_ack` (disposition.py:672):** strict ack parse
  (corrupt/unreadable/non-object/unknown-or-missing keys → bounded
  `disposition integrity fault` with no writes), full field-consistency
  validation against the immutable sidecar (ids, decision string, destination,
  actor, the three correlation hashes, `disposition_sha256` vs the actual
  sidecar bytes, `disposition_path`, `acknowledged_at == recorded_at`,
  `status == "acknowledged"`), envelope-name shape check, then the recorded
  outbox from `ack["envelope_path"]` is compared to the requested outbox via
  resolved/normalized directory identity (`_same_dir`,
  disposition.py:620) — a mismatch raises
  `conflicting replay outbox: ... was already delivered to <path>; replay with
  a different outbox is refused` BEFORE any write. The envelope at the
  recorded/target path is checked for byte-equality with the immutable
  disposition (differs → bounded fault; missing → the self-heal candidate with
  exactly the disposition bytes). The recomputed expected ack bytes are
  compared to the existing ack (divergent → bounded fault before any write).
- **`_replay_without_ack` (disposition.py:743):** with the ack absent, if the
  requested outbox differs from the DEFAULT outbox (`request_dir/dispositions`)
  and an envelope for this disposition id exists in the default outbox whose
  bytes equal the immutable disposition document, a bounded
  `already delivered to the default outbox ... refused` conflict is raised
  BEFORE creating the requested outbox or writing anything (a divergent
  default-outbox envelope is likewise a bounded fault — never overwritten,
  never re-delivered). Otherwise the target envelope is validated (divergent →
  bounded fault) and the missing artifacts self-heal into the requested outbox
  byte-exactly, the ack pinning the target envelope path/bytes actually used.
- **Behavior kept:** identical replay through the same outbox stays zero-write
  (bytes + `st_mtime_ns` pinned); byte-exact self-heal of a missing
  envelope/ack in the same outbox (default or custom) works, including the
  ack-only/ envelope-only/both-missing crash windows; conflict refusal on
  decision/reason/actor; corrupt sidecar/envelope/ack bounded errors; the
  sealed `attempt_record.json`/`attempt_seal.json` are still never touched.
- **Mutant (c) anchor refreshed** to the new self-heal tail block (patch =
  unconditional temp+`os.replace` envelope overwrite on every replay);
  anchors (a)(b)(d)(e) unchanged. Uniqueness re-verified (`count == 1`).

## 3. Commands run + trimmed output

```text
$ python -m pytest tests -q                        # full battery, final tree
532 passed in 154.42s (0:02:34)                    # exit 0 (526 iter-1 + 6 new)

$ python -m pytest tests/test_disposition.py -q -k "not falsification"
71 passed, 6 deselected in 39.88s                  # exit 0

$ python -m pytest tests/test_disposition.py -q -k "falsification"
6 passed, 71 deselected in 23.12s                  # exit 0 (mutants a-e KILLED, control green)

$ python -m pyflakes corpus_architect tests
pyflakes exit: 0

$ python -m corpus_architect --version
corpus-architect 0.10.0

$ python -c "... check_schema both schemas ..."
schemas compile

$ git diff --stat -- schemas                       # empty — schemas byte-identical

$ git status --porcelain -uall
 M corpus_architect/__init__.py
 M corpus_architect/cli.py
 M corpus_architect/errors.py
 M docs/HARVEST_HANDOFF.md
 M pyproject.toml
?? corpus_architect/disposition.py
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md
?? qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py   (architect's pre-QAQC artifact, untouched)
?? tests/test_disposition.py

$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty; informational untracked-cache warning only)

$ CR audit (read_bytes().count(b"\r"))
corpus_architect/disposition.py CR= 0
tests/test_disposition.py CR= 0
docs/HARVEST_HANDOFF.md CR= 0
pyproject.toml CR= 0
corpus_architect/__init__.py CR= 0
corpus_architect/cli.py CR= 0
corpus_architect/errors.py CR= 0
```

## 4. Per-criterion table (fix scope)

| Probe case | Verdict | Evidence |
|---|---|---|
| 1. divergent ack + missing envelope → error, no envelope written | FIXED | `_replay_with_existing_ack` consistency-check raises before the tail; test `test_divergent_ack_missing_envelope_refused_no_write` (asserts `not paths["envelope"].exists()`, ack bytes unchanged); corrupt variant `test_corrupt_ack_missing_envelope_refused_no_write` |
| 2. default-outbox delivery, replay with different `--outbox` → error before any create/write | FIXED | outbox-switch fault at disposition.py:727-729 (and mirrored default→custom refusal); tests `test_replay_with_different_outbox_refused_no_write` (asserts the new dir is never created, all tracked mtimes unchanged), `test_replay_custom_delivery_with_default_outbox_refused` |
| 3. ack deleted, default envelope present, replay with different `--outbox` → refusal, no duplicate delivery | FIXED | `_replay_without_ack` default-envelope evidence check at disposition.py:763-766; test `test_missing_ack_other_outbox_delivery_refused` (new outbox absent, default envelope kept byte-identical, ack still absent) |
| Same-outbox replay/self-heal preserved | MET | `test_replay_is_zero_write`, `test_self_heal_missing_envelope_and_ack`, `test_self_heal_missing_ack_only`, `test_self_heal_missing_envelope_only`, new `test_same_custom_outbox_replay_zero_write_and_self_heal` (custom outbox zero-write + ack-only self-heal byte-exact) |

## 5. Firsthand checks

- All three probe scenarios are now exercised as committed pytest regression
  tests, each asserting the refused replay leaves the filesystem untouched
  (absent paths stay absent, directories uncreated, bytes and `st_mtime_ns`
  unchanged on every artifact incl. record/seal).
- `_replay_existing` contains exactly two `_exclusive_write` call sites (the
  validate-passed tail) and one `_ensure_outbox_dir`; both run only after the
  helpers return, so no fault path can write (grep: disposition.py:664-670).
- Outbox comparison is resolved-path/casefold based (`_same_dir`), so the
  refusal is not sensitive to separator or relative/absolute spelling.
- Sealed-record immutability unchanged; no docs/schema/version edits this
  iteration; version stays 0.10.0; Harvester repo clean.

## 6. Falsification results (re-run on the final code)

`test_falsification_mutant_killed[a..e]` + control: **6 passed in 23.12s** —
(a) KILLED by `test_decide_never_touches_sealed_record_bytes`; (b) KILLED by
`test_submit_with_empty_approvals_refused_rule_f`; (c) anchor refreshed to the
new validate-before-write tail, KILLED by `test_replay_is_zero_write`; (d)
KILLED by `test_conflicting_disposition_*`; (e) KILLED by
`test_decide_refuses_tampered_record_sha`; pristine control green.

## 7. Findings

1. The fix also hardened a latent hole found while implementing: an ack whose
   `envelope_path` basename doesn't name the disposition's envelope (or whose
   `disposition_path`/`disposition_sha256` disagree with the sidecar) is now a
   bounded integrity fault instead of relying solely on the byte recompute.
2. `test_divergent_ack_is_bounded_error` (iter-1) now trips the field-consistency
   check before the byte recompute; its message still names the acknowledgement
   receipt, so the assertion is unchanged and green.
3. The architect's probe file `qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py`
   is an untracked pre-QAQC artifact of another role; left untouched.

## 8. Open flags for QAQC

- Re-run the three probe scenarios (they map 1:1 to the new tests) and also
  confirm the refusal messages bound at one <=400-char line through the CLI
  error path (`error: ...` + exit 1).
- Consider a probe with BOTH a divergent default-outbox envelope and an absent
  ack (refused with the "diverges" fault, nothing written) — covered by the
  `_replay_without_ack` divergent-bytes branch.

=== HANDOFF RETURN ===
TASK: DBF-G3-DISPOSITION — replay validate-before-write + outbox consistency (iteration 2 fix)
ROLE: CODER
ITERATION: 2
MODE: A (repo access)
BASE_COMMIT: 2b7243e
HEAD_AT_RETURN: 2b7243e
TREE_AT_RETURN: 5 modified, 5 untracked
REPORT_PATH: qa_qc/reports/DBF-G3-DISPOSITION_iter2_coder.md
BATTERY:
  pytest:           PASS 532 passed in 154.42s | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.10.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN (CR=0 all changed files) | VIOLATION <paths>
CHANGES:
  - corpus_architect/disposition.py — _replay_existing rewritten validate-before-write (:628); new _replay_with_existing_ack (:672) with strict ack parse/consistency + recorded-outbox switch refusal (:727-729); new _replay_without_ack (:743) with default-outbox delivery evidence refusal (:763-766) and target-envelope divergence fault; _same_dir (:620); byte recompute of the existing ack still enforced; writes only in the validated tail (:664-670)
  - tests/test_disposition.py — 6 regression tests added; mutant (c) anchor refreshed to the new self-heal tail block
TESTS_ADDED:
  - test_replay_with_different_outbox_refused_no_write — probe case 2: bounded error, new outbox never created, artifacts bytes+mtimes unchanged
  - test_replay_custom_delivery_with_default_outbox_refused — mirrored switch: custom delivery replayed via default is refused, default outbox stays absent
  - test_divergent_ack_missing_envelope_refused_no_write — probe case 1: error AND envelope remains absent, ack unchanged
  - test_corrupt_ack_missing_envelope_refused_no_write — corrupt ack + missing envelope: bounded fault, nothing written
  - test_missing_ack_other_outbox_delivery_refused — probe case 3: ack-deleted + other outbox -> refused; default envelope kept, ack still absent, no file in new outbox
  - test_same_custom_outbox_replay_zero_write_and_self_heal — same custom outbox replay zero-write (bytes+mtimes) + byte-exact ack self-heal
MUTANTS:
  - (a) mutate sealed record on decide — KILLED by test_decide_never_touches_sealed_record_bytes
  - (b) submit with empty approvals — KILLED by test_submit_with_empty_approvals_refused_rule_f
  - (c) duplicate/rewrite envelope on replay — KILLED by test_replay_is_zero_write (anchor refreshed to the new tail; re-verified count==1, control green)
  - (d) accept conflicting disposition — KILLED by test_conflicting_disposition_{decision,reason,actor}_refused
  - (e) skip seal record_sha256 check — KILLED by test_decide_refuses_tampered_record_sha
FINDINGS: fix also pins ack envelope-name/disposition-path consistency (latent hole closed); iter-1 divergent-ack test now trips the field-consistency check first — message still names the acknowledgement receipt, stays green; probe_g3.py (architect pre-QAQC artifact) left untouched
VERDICT: DONE
=== END RETURN ===
