# QAQC Handoff — `DBF-G5-EVIDENCE` (iteration 1, SIGNED OFF — owner 2026-12-19)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** at dispatch, after owner sign-off and the coder return (architect,
> session model)
> **Repo:** `C:\Git\Corpus Architect` (base: the G5 design+handoffs commit;
> CA v0.10.0 → 0.11.0 under test, baseline 532 passed; Harvester
> `C:\Git\Dataset Harvester` READ-ONLY and must stay clean)
> **Precondition:** the coder's report exists; owner approved the G5 scope
> "Full: redact + evidence + backup/restore + doc"
> (`docs/DESIGN_G3_G5_FINALIZATION.md` §3).
> **Task:** verify G5 — secret redaction, frozen evidence manifest/verify,
> quiescent DB+output backup/restore, operating rule (V1–V8).

---

## 1. Your role

You are **QAQC** (GPT-6 Luna; coder GLM 5.3). Verify V1–V8 independently;
skepticism, not repair. Write only under `C:\Git\Corpus Architect\qa_qc\reports\`;
no commits; no task-file edits; CA repo only (NEVER write into
`C:\Git\Dataset Harvester`); tests offline; mutations on COPIES.

---

## 2. Binding inputs

- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` G5 row.
- Design: `docs/DESIGN_G3_G5_FINALIZATION.md` §3 (G5; refined redaction
  mechanism = in-place post-run redaction + evidence-freeze redaction).
- Contract: `handoffs/DBF-G5-EVIDENCE_coder_handoff.md` (V1–V8).
- Coder report: `qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md`.
- Existing code: `configgen.py`, `loop.py`, `cli.py`, `errors.py`,
  `lifecycle.py` (seal/lock/status), `disposition.py` (decision artifacts),
  `license_policy.py` (receipt/frozen snapshot), `tests/test_cli_wrapper.py`
  `_Harness`, `tests/test_lifecycle.py` helpers.

---

## 3. What to verify (independent evidence required)

1. **V1 redaction.** With a distinct secret API key: run a normal sealed
   attempt via the fake-harvester harness; assert `attempt-1/categories.yaml`
   has `local_llm.api_key == ""`, model/base_url/state_db/output_dir preserved,
   LF; the secret string appears in NO file under the request dir; rail argv
   config path == `record.generated.config` (unchanged); G1 policy-block path
   (license policy error) redacts too; G2 replay/recovery paths redact too;
   existing configgen direct test still sees keyed config before run (runtime).
2. **V2/V3 evidence manifest + freeze/verify.** Manifest exact shape/order and
   artifacts sorted posix request-relative with sha256/bytes recomputed;
   required record/seal/config (missing → bounded error); optional artifacts
   included when present (policy receipt/snapshot, decision/ack + disposition
   envelope, request_status, lessons, tombstone reconciliation); unredacted
   config is redacted during freeze before hashing; freeze replay zero-write
   (bytes+mtimes unchanged, replayed true); changed artifact / corrupt or
   tampered manifest → bounded integrity error never overwritten; unsealed /
   corrupt seal / tampered record / payload mismatch refused; `--verify`
   read-only (no files/lock created) passes and rejects tampered/missing/extra
   file, corrupt manifest, pin mismatch; `--attempt` omitted multi-attempt +
   none; JSON shape `{results:[...]}` + md; CLI before load_request; bounded
   one-line error exit 1.
3. **V4 backup.** Requires sealed attempt + valid frozen evidence manifest
   (missing/stale/tampered refused); under `.request.lock`; Harvester
   `<state_db>.lock` present → bounded refusal nothing built; missing DB/output
   dir refused; `--out` non-empty/file refused; bundle layout exact
   (attempt-<n>/harvester_state.db, harvested_datasets/** byte-exact,
   evidence_manifest.json, every evidence artifact) + `backup_manifest.json`
   exact fields/files sorted/recomputed `state_db_sha256`/`output_tree_sha256`
   formula/`evidence_manifest_sha256`/record/seal/payload pins;
   `harvester_lock_absent: true`; source untouched; temp cleaned; JSON/md.
4. **V5 restore.** Full round-trip: bundle → fresh target reproduces every
   file byte-identical (DB + output tree together + evidence artifacts);
   restore preconditions/refusals: missing/corrupt/wrong-kind manifest,
   missing/extra file, tampered file bytes, state_db/output_tree/evidence/
   record/seal pin mismatch, non-empty/file target → bounded error, target
   untouched/absent (no partial writes), temp cleaned; JSON/md; `evidence.py`
   has no sqlite3 import/use (AST/source check); byte-copy only.
5. **V6 docs/CLI/version.** `docs/OPERATING_EVIDENCE_ROLLBACK.md` covers
   serialization (G2 lock + Harvester lock), durable completion point (seal),
   recovery checkpoints, redaction, frozen evidence, backup/restore, rollback
   reference, destination scope; only that new file added under docs; CLI
   subcommands help/dispatch before load_request; version 0.11.0 both literals
   + drift pin; no schema change.
6. **V7/V8 tests/battery/falsification/fences.** Full suite green (532 prior +
   new; no existing test modified/weakened — AST-compare existing tests vs
   base); pyflakes 0; version 0.11.0; schemas compile/byte-identical;
   fixtures/README/LICENSE untouched; Harvester clean; CR=0 on changed/new;
   six copy-based mutants (a–f) each killed by intended test + pristine
   control (re-run independently on copies).
7. **Disposable-workspace witness (agreement QAQC).** Demonstrate on a
   disposable workspace: known secret absent after run/freeze/backup/restore;
   manifest/backup hashes recomputed and consistent; backup→restore
   byte-identical; tampered bundle refused with no target writes; Harvester
   run lock blocks backup.

Own adversarial cases: evidence freeze on an attempt whose `categories.yaml`
was manually given a secret after run (redacted + manifest records redacted
config; secret absent from manifest bytes/backup); verify after deleting an
optional artifact listed in manifest; backup then modify source attempt (bundle
unchanged); restore into an existing empty dir; restore where only the state DB
file in the bundle is swapped with another valid DB (hash mismatch refused);
manifest with extra unknown key; backup manifest missing `output_tree_sha256`;
evidence manifest/backup manifest with CRLF injected (verify/hash handling);
restore failure leaves no partial target dir; re-freeze after a legitimate
post-freeze change (must refuse, not silently update).

---

## 4. Verdict rules

PASS only if V1–V8 are independently evidenced, the secret never persists in
the durable attempt config/frozen evidence/bundle/restored target, evidence
manifest/verify is deterministic and fail-closed, backup/restore is quiescent,
verify-before-write, restores DB+output generation together and refuses
tampering with no partial target, docs/version/tests/mutants/fences are clean.
FAIL for: secret persisting after run or in evidence/backup/restore; unfrozen
or unverified backup; restore writing before verifying or partial target;
evidence verify trusting tampered files; restore omitting the output tree or
DB; backup ignoring Harvester lock; wrong version/schema/fence/weakened test —
with reproduction and acceptance-testable required change.

---

## 5. Return contract

Write `C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-EVIDENCE_iter1_qa.md`; end
the file and your chat reply with the exact `=== HANDOFF RETURN ===` block:
TASK / ROLE QAQC / ITERATION 1 / MODE A / BASE_COMMIT / HEAD_AT_RETURN /
TREE_AT_RETURN / REPORT_PATH / BATTERY (pytest count, pyflakes, version,
schemas compile, schema-fenced, harvester-untouched, scope, eol) / PROBE
(checks executed + result; mutants a–f + control) / HAND_CHECKS (one line per
§3 item 1–7) / CRITERIA V1..V8 MET/UNMET with evidence / MUTANTS a–f + control /
FINDINGS (file:line) / VERDICT PASS|FAIL. If PASS state CR=0. FAIL requires
numbered FAILURES entries with evidence and acceptance-testable required
changes.

---

## 6. Dispatch addendum (iteration 1 QAQC)

- **Current tree at QAQC dispatch:** base commit is `0a6139c` (G5 design +
  handoffs; the handoff path-safety addendum is commit `0a6139c` on top of
  `77defab`). QA evidence (coder reports, this handoff, `probe_g5.py`,
  `pre_fix_check.py`) is committed; the G5 implementation remains
  uncommitted/dirty: modified `corpus_architect/{__init__,cli,configgen,errors,loop,runner}.py`,
  `pyproject.toml`, `tests/test_disposition.py`; untracked
  `corpus_architect/evidence.py`, `tests/test_evidence.py`,
  `docs/OPERATING_EVIDENCE_ROLLBACK.md`. Harvester repo is clean and read-only.
- **Coder reports:** `qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md` (GLM 5.3)
  and `qa_qc/reports/DBF-G5-EVIDENCE_iter2_coder.md` (declared non-GLM
  fallback Qwen3.8 Flash; dirty tree prevents the GLM adapter clean-checkout
  check).
- **Iteration-2 change (adjudicated in scope):** `corpus_architect/runner.py`
  `ACTION_LEVERS` now mirrors the read-only Harvester G4 levers
  (`--release-build`, `--release-gate`), fixing the pre-existing at-base
  failure of `tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config`
  (AssertionError on the parity pin, verified pre-existing at `0a6139c`).
  Full suite after the fix: **603 passed** (532 prior + 71 new).
- **Adjudicated mechanical test edit:** `tests/test_disposition.py`
  `test_version_pin` literal `0.10.0` -> `0.11.0` (two literal lines only;
  mandated V6 version bump 0.11.0). Verify the diff is exactly those two
  lines and no other existing test changed.
- **Reproduce the QA instruments yourself (do not trust this summary):**
  from `C:\Git\Corpus Architect`:
  - `python qa_qc\reports\DBF-G5-EVIDENCE_iter1_qa_evidence\probe_g5.py`
    (69 checks; expected 69 passed, 0 failed)
  - `python qa_qc\reports\DBF-G5-EVIDENCE_iter1_qa_evidence\pre_fix_check.py`
    (10 checks; expected 10 passed, 0 failed; disposable worktrees at
    `0a6139c`, cleaned up)
  Then perform your own independent hand-checks on fresh disposable
  workspaces per §3 items 1-7 plus your adversarial cases (do not merely
  re-run the probe; demonstrate at least: secret absent after run/freeze/
  backup/restore; your own tampered-bundle restore leaves no partial target;
  Harvester run lock blocks backup; evidence verify fails on a deleted
  optional artifact; CRLF-injected evidence manifest refused by verify/restore).
- **Report path (ABSOLUTE; write ONLY here):**
  `C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-EVIDENCE_iter1_qa.md`.
  NEVER write into `C:\Git\Dataset Harvester`; Harvester must be clean at
  return. Do not edit task files; do not commit.
- **CR witness:** quote direct byte counts (`Path(p).read_bytes().count(b"\r")`)
  for every changed/new task file in the report (expect 0 everywhere).

---

## 7. Iteration-2 QAQC addendum (after iteration-1 FAIL + coder iteration 3)

QAQC iteration 1 FAILED on one real finding: CRLF evidence manifests were
accepted by `verify_evidence` (and freeze) and by `restore` (CRLF embedded
evidence manifest with consistently recomputed outer pins / CRLF backup
manifest). Coder iteration 3 (declared non-GLM fallback Qwen3.8 Flash, report
`qa_qc/reports/DBF-G5-EVIDENCE_iter3_coder.md`) added a bounded LF-only fence
`_load_manifest_json(raw, fault)` in `corpus_architect/evidence.py`, applied
at `_load_manifest_strict` (freeze/verify/`evidence --verify`/backup's evidence
verification), restore's `backup_manifest.json` load, and restore's embedded
`evidence_manifest.json` load: any CR byte (`manifest must use LF line
endings (CR byte found)`) or a missing final LF byte (`manifest must end with
a final LF byte`) is a single-line bounded `EvidenceError` before any write.
Nine new regression tests were added to `tests/test_evidence.py` (new file
from this task; 3 fixture writer helpers in that new file gained
`newline="\n"` so Windows temp fixtures are LF — no prior-baseline test
touched, no assertion weakened, six mutant anchors unchanged). Full suite is
now **612 passed** (532 prior + 80 in `tests/test_evidence.py`).

For this QAQC iteration-2 re-verification:
- Re-run the updated `probe_g5.py` (now 72 checks including independent CRLF
  evidence-manifest verify/freeze refusal and CRLF backup-manifest and
  CRLF-embedded-evidence-manifest restore refusals; expects 612 passed),
  `pre_fix_check.py` (10 checks; base `0a6139c` unchanged), full pytest
  (612 passed), pyflakes, version 0.11.0, schema compile, fences, Harvester
  clean, direct CR byte counts = 0.
- Re-run ALL six mutants a-f and the pristine control (probe does this).
- Independently reproduce the QAQC iteration-1 CRLF repros and confirm they
  now FAIL closed with bounded one-line errors and no target writes:
  (a) CRLF-converted `evidence_manifest.json` -> `evidence --verify` and
  freeze refused, manifest bytes unchanged; (b) CRLF `backup_manifest.json`
  -> restore refused, target absent; (c) CRLF embedded evidence manifest with
  recomputed outer pins -> restore refused, target absent/empty untouched,
  no temp leftovers; also mixed/lone-CR/no-final-LF shapes refused.
  Confirm LF manifests still verify/restore/round-trip byte-identically.
- Verify `corpus_architect/evidence.py` still never imports sqlite3; docs only
  the new operating doc; only `tests/test_disposition.py` two-line version pin
  differs among prior tests.
- Write your report at the ABSOLUTE path
  `C:\Git\Corpus Architect\qa_qc\reports\DBF-G5-EVIDENCE_iter2_qa.md` (never
  write into `C:\Git\Dataset Harvester`; Harvester must stay clean; no
  commits; no task-file edits). End with the same `=== HANDOFF RETURN ===`
  block labeled ITERATION 2, VERDICT PASS|FAIL, CR=0 if PASS.


