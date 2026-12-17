All reads complete (~33 file reads, within budget). I have verified the implementation directly against all eight binding dimensions. Compiling the final report.

---

# AUDITOR REPORT ΓÇö DBF-G2-LIFECYCLE (gate after QAQC iter1 PASS, CR=0)

**Role:** AUDITOR (Mistral Large 4) ┬╖ **Mode:** A, READ-ONLY (read_file only; no shell executed by me) ┬╖ **Base:** `dc1766a` + working tree ┬╖ **HEAD at return:** `b8b7b4c`

## 1. What I verified directly (read-verified)

- **`corpus_architect/lifecycle.py` (full, 1393 lines):** no `sqlite3` import, no `.db`/tombstone-table reference anywhere (matches the fence test at `tests/test_lifecycle.py:1022-1026`). Seal is exclusive `O_CREAT|O_EXCL` with `record_sha256` + `payload_sha256` (`lifecycle.py:415-431`). Iteration-2 fixes present in the working tree: F1 `_is_exact_int` gating every int field in `_validate_status` (`:213, :235, :265, :290, :308`) and `_validate_seal` (`:393, :399`); F2 `_status_reflects_seal` + no-op return in `_ensure_status_after_seal` (`:469-496, :506-510`); F3 `with request_lock(request_dir):` around abandon's load/validate/write, with dir/actor/reason checks before the lock (`:864-899`). Lock is `msvcrt.locking`/`fcntl.flock` with bounded 60 s poll ΓåÆ bounded "request busy"; OS releases on crash (`:548-600`). `pre_run_check` implements replay/conflict/integrity/recovery/authorization exactly per design ┬º4.4 (`:790-880`); `finalize_attempt` is the idempotent tail (`:678-775`); `reconcile`/`_probe_tombstone`/`_adopt_legacy`/`_reconciliation_receipt` (`:1090-1393`) use only subprocess `[python, harvester, --config, ΓÇª, --list-requests|--clear-request]` with `cwd=os.getcwd()`, closed-only + actor/reason guard for `--close-local-markers`, per-attempt rc recorded, failure writes receipt then raises bounded error naming attempt/rc.
- **`loop.py` (full, 691 lines):** `run_attempt` takes the lock and runs `pre_run_check` before `_mkdir` (a refused run leaves no attempt dir) when `lifecycle=True`; `lifecycle=False` default is the declared deviation (a), CLI always passes `lifecycle=True` (`cli.py:214-224`). Incremental rail via `_note`/`_persist` ΓåÆ `write_rail` after every invocation; lifecycle path ends in `finalize_attempt`; `recovery_lessons_entry` rebuilds lessons deterministically. G1 blocked path raises `LicensePolicyError` before any record build ΓåÆ never seals.
- **`cli.py` (full):** `run --actor/--authorize-attempt`, replay note exit 0, bounded `error:` + exit 1; `status`/`abandon`/`reconcile` dispatched read-only/bounded before `load_request`.
- **`errors.py`:** `LifecycleError(CorpusArchitectError)` present. **Version:** `0.9.0` in both `pyproject.toml:6` and `corpus_architect/__init__.py:13`.
- **`license_policy.py:296-360`:** `match_and_apply(..., note=None)` ΓÇö additive keyword-only persist-only callback (deviation b), no G1 behavior change.
- **Docs:** `DESIGN_CLI_WRAPPER_V1.md:77-83` (step 12) and `:111-118` (D4), `CONTRACT.md:199-205`, `HARVEST_HANDOFF.md:421-428` all state the tombstone is a per-attempt local marker and CA owns `request_status.json` + seals; no stale "stays open across attempts" language in the sections read (the probe additionally asserts its absence across all docs).
- **`tests/test_lifecycle.py` (full, 1327 lines):** all L9 items pinned ΓÇö strict validation (18-way + 7-way bool/float parametrized), canonical fingerprint, exclusive seal, replay byte-identity + F2 clock-change no-write + self-heal, conflict refusals (sealed/unsealed, no mutation), sealed-record corruption never re-run, recovery without re-harvest + lessons-once + rebuild-once, incomplete re-run with incremental rail, authorization (beyond-first, closed-reopen with history `closedΓåÆreopenedΓåÆclosed`, first exempt), lock timeout + 2-thread single-publication, abandon open-only + F3 SpyLock, CLI surface, reconcile argv pins/open/absent/unknown/adopt-legacy/close-local-markers guards/failure receipt, UTF-8/LF fence, sqlite fence, and mutants aΓÇôg as tmp_path copy probes with a green control.
- **Probe `probe_g2.py` (selective):** independent generic stub (phase from argv, JSON spec), artifact-byte and argv assertions, AST test-integrity check vs `b2f0016`, git fences (fenced paths, docs set, Harvester clean), sqlite AST fence, copy-based mutants + control, `SUMMARY` gate. No fixture-name special-casing observed.
- **Reports/handoffs:** dispatch, binding handoff, iter1 coder (L1ΓÇôL9 + 4 declared deviations), iter2 coder (F1/F2/F3 + 10 tests), QAQC iter1 (PASS CR=0; 455 passed; probe 120/0; mutants killed; pre-fix `dc1766a` fails the 10 new regression tests for the intended defects; 77/77 existing CLI tests AST-identical; license-policy 55 passed).

## 2. Dimension verdicts

1. **Boundary fidelity ΓÇö MET.** CA owns `request_status.json` + seals; tombstones are attempt-local, probed/closed only via supported CLI; no sqlite3/`.db` anywhere in the lifecycle path (read-verified + fenced by test).
2. **Durable completion / single publication ΓÇö MET.** Exclusive seal with both hashes is the completion point; identical replay returns the existing record with no writes (F2); conflicting payload refused sealed and unsealed with no mutation; corrupt sealed record never re-run; per-request lock serializes duplicates (2-thread test: one harvest, one clear, one lessons, one seal); all four crash windows recover/self-heal and are pinned by tests.
3. **Recovery vs re-run ΓÇö MET.** Valid unsealed record with matching `handoff` payload recovered without re-harvest; invalid record not authoritative (falls through to re-run); canonical `payload_sha256` formula pinned incl. nested-change sensitivity.
4. **Authorization/lifecycle ΓÇö MET.** `--actor`+`--authorize-attempt` required for any attempt beyond the first and any run on a closed request (recorded in `authorizations`; closed ΓåÆ reopened with history); first attempt exempt; terminal closes with `closed_by_attempt`; non-terminal open; abandon open-only, now under the lock (F3).
5. **Reconciliation ΓÇö MET.** `--list-requests` probe / `--clear-request` close only; open/absent/unknown probes; `--adopt-legacy` scoped to absent store (declared deviation d, per spec) and deterministic (seals valid unsealed records, invalid recorded `legacy_unsealed`, no duplicate lessons/clear); `--close-local-markers` guarded closed-only + actor/reason, per-attempt `{attempt, argv, exit_code, elapsed_s, actor, reason, acted_at, post_state}`, non-zero ΓåÆ receipt + bounded error; receipt carries all L7 fields.
6. **Docs ΓÇö MET.** Exactly the three named docs changed (QAQC git-verified vs `b2f0016`); language truthful; stale sentence absent.
7. **Fences/version/tests ΓÇö MET (read-verified + QAQC-executed).** 0.9.0 both literals; schemas/fixtures/README/LICENSE byte-identical; Harvester clean; no test weakened (AST 77/77); mutants aΓÇôg killed with green control; CR=0.
8. **Residual risks ΓÇö ACCEPTABLE.** Lock portable (msvcrt/fcntl) and crash-released; stale lock file harmless (advisory, released on death). Relative config paths under reconcile use `cwd=os.getcwd()` consistently with run-time generation; the optional live-copy reconcile check was deliberately NOT RUN (safety) ΓÇö carried as UNVERIFIED. Legacy missing config ΓåÆ `unknown` probe (tested); missing rail ΓåÆ written by the tail. G1 blocked path never seals. Status tampering ΓåÆ bounded `LifecycleError`, never guessed.

**Declared deviations adjudicated:** (a) opt-in `lifecycle=False` ΓÇö accepted (CLI always on; pre-G2 suite byte-identical; G1 precedent); (b) additive `note=None` callback ΓÇö accepted (keyword-only, default preserves behavior, G1 suite green); (c) mutants as committed tmp_path pytest probe ΓÇö accepted (anchors uniqueness-asserted, control green); (d) adopt-legacy only when store absent ΓÇö accepted (spec scoping).

**Findings:** none material. No double publication, no accepted conflict, no missing authorization, no direct SQLite, no marker closure on an open/unauthorized request, no schema/Harvester change, no weakened test, no wrong version.

**Suggestions (owner: coder/architect):** (S1) consider a probe case for a non-terminal sealed replay against an abandoned (closed) store ΓÇö `_ensure_status_after_seal` will still write there (adds the attempt entry, keeps closed; self-heal-consistent, not a violation). (S2) the live-copy reconcile check remains unrun; run it once on a disposable copy with absolute `state_db` paths before production use.

**UNVERIFIED (I could not execute anything ΓÇö read-only):** the executed battery (455 passed, pyflakes 0, schemas compile, `--version`, probe 120/0, mutants, git porcelain/EOL/diffs) is QAQC-reported and cross-consistent with the code I read; I verified the code-level pins directly but did not re-run any command. `git status` of both repos at my return is dispatch/QAQC-reported (`b8b7b4c` HEAD; 2 modified tracked files + untracked evidence).

=== HANDOFF RETURN ===
TASK: DBF-G2-LIFECYCLE ΓÇö request status, attempt seals, replay/recovery/conflict, reconciliation
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access, READ-ONLY)
BASE_COMMIT: dc1766a + working tree
HEAD_AT_RETURN: b8b7b4c
TREE_AT_RETURN: 2 modified tracked (corpus_architect/lifecycle.py, tests/test_lifecycle.py) + untracked qa_qc/handoff evidence (per dispatch/QAQC; not re-executed by me)
BATTERY: pytest PASS 455 passed (QAQC-executed; not re-run by auditor); pyflakes PASS exit 0; version PASS corpus-architect 0.9.0 (both literals read-verified at pyproject.toml:6, __init__.py:13); schemas-compile PASS (QAQC); schema-fenced PASS byte-identical (QAQC); harvester-untouched PASS clean (QAQC); probe_g2 120 passed / 0 failed (QAQC); pre-fix dc1766a fails the 10 iter2 regression tests for the intended defects (QAQC); mutants a-g KILLED + pristine control (QAQC + committed pytest probe read-verified); EOL CR=0 (QAQC + in-test fences read-verified)
CRITERIA:
  L1 MET ΓÇö strict status store, atomic UTF-8/LF allow_nan=False, exact-int typing (F1), request_id mismatch refused (lifecycle.py:201-310; tests)
  L2 MET ΓÇö canonical payload_sha256 formula pinned, order/whitespace independent, nested-change sensitive (lifecycle.py:165-174)
  L3 MET ΓÇö 9-field seal, record_sha256 of exact bytes, exclusive O_CREAT|O_EXCL, corrupt seal = bounded integrity error (lifecycle.py:383-431)
  L4 MET ΓÇö per-request lock (msvcrt/fcntl, bounded 60s), replay no-write (F2), conflict refusal, integrity refusal, recovery, authorization + reopen, incremental rail (lifecycle.py:548-880; loop.py:297-360)
  L5 MET ΓÇö idempotent tail: record/lessons-once/rail/terminal clear via supported path/exclusive seal/atomic status; crash windows self-heal (lifecycle.py:678-775; tests)
  L6 MET ΓÇö run flags + replay note; status read-only/derived; abandon open-only under lock (F3); reconcile CLI (cli.py; lifecycle.py:902-1393)
  L7 MET ΓÇö supported CLI only, no sqlite3/.db in lifecycle path (read-verified whole file); open/absent/unknown; adopt-legacy (absent store); close-local-markers closed-only + actor/reason + rc recorded + bounded failure; complete receipt
  L8 MET ΓÇö exactly the three named docs changed; attempt-local marker language present; stale sentence removed (docs read; QAQC git + probe docs check)
  L9 MET ΓÇö 455 tests (QAQC), no test weakened (AST 77/77), version 0.9.0 both literals, fences clean, mutants a-g killed, CR=0
INVARIANTS: [ca-owns-request-status, tombstones-local-supported-only, single-publication-seal, replay-conflict-recovery, authorization-enforced, reconcile-supported-cli-only] ΓÇö all HELD
MUTATIONS: a KILLED; b KILLED; c KILLED; d KILLED; e KILLED; f KILLED; g KILLED; pristine control PASS
FINDINGS: none
REQUIRED-CHANGES: none
SUGGESTIONS: S1 (owner: coder) add a probe case for non-terminal sealed replay against an abandoned store (self-heal write, keeps closed ΓÇö cosmetic); S2 (owner: architect) run the optional live-copy reconcile check once on a disposable copy with absolute state_db paths
UNVERIFIED: all executed battery/probe/mutant/git/EOL results are QAQC-reported, not re-executed by this read-only auditor; live-copy reconcile check NOT RUN (safety, per QAQC); tree state at return taken from dispatch/QAQC
VERDICT: APPROVE
=== END RETURN ===