# Coder Handoff — `DBF-G1-POLICY` (iteration 1, SIGNED OFF — owner 2026-12-17)

> **STATUS: SIGNED OFF** (owner direction 2026-12-17, "Lets move through G1 and
> G2"). The agreement rows in `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`
> and the G1 design choices in `docs/DESIGN_DATABASE_FINALIZATION.md` §2 are approved.
>
> **Execution mode:** MODE_A_REPO_ACCESS
> **Repo:** `C:\Git\Corpus Architect` (base `ced76ba`, v0.7.0; Harvester
> `e6daa72` / handoff commit `0294cff`, READ-ONLY)
> **Working tree at issue:** CLEAN
> **Task:** G1 — owner-approved license-policy snapshot applied to the attempt's
> Harvester state DB via the supported `--decide-license` CLI, after contributor
> discovery and before the export report Corpus Architect evaluates.

---

## 1. Your role

You are the **CODER** (GLM 5.3 via the Mistral CLI adapter `qa_qc/vibe_coder.ps1`,
or the roster's current primary coder). Implement exactly **one** task: the G1
license-policy application phase, its snapshot validation, receipt, lessons block
and tests. You do not verify your own work — an independent QAQC pass follows.

Rules: no schema change (`schemas/` byte-identical); no docs/fixtures/README
change; the Harvester repo is READ-ONLY; no new dependencies (stdlib + existing
PyYAML/jsonschema); no commits; UTF-8/LF (CR=0); tests offline (use the existing
fake-harvester `_Harness`; the reference-gated real-harvester test skips when the
reference is absent); never write the checkout's state/output dirs.

---

## 2. Acceptance criteria (verbatim — each needs named evidence)

> **P1 — snapshot loader/validator.** New `corpus_architect/license_policy.py`
> with `load_policy_snapshot(path) -> dict` (returning the validated snapshot and
> its source sha256; or a small dataclass/NamedTuple) and a bounded
> `LicensePolicyError(CorpusArchitectError)` in `errors.py`. Explicit path only;
> no env fallback/default. Strict YAML/JSON mapping: required keys exactly
> `snapshot_id, scope, approved_by, approved_at, approval_reference, entries`;
> unknown keys rejected at every level; `scope` must equal `"private-internal"`
> (the only accepted scope this rollout); `entries` is a non-empty list of
> mappings with required keys exactly
> `dataset_id, category, revision, decision, reviewer, rationale,
> evidence_reference`; all strings non-empty; `decision` in `{"allow","block"}`;
> `revision` matches `^[0-9a-f]{40}$` (concrete git revision; reject wildcard,
> prefix, `unknown` sentinel, uppercase? — lowercase 40-hex; state the rule);
> unique `(dataset_id, category, revision)` within the snapshot; bounded field
> lengths (`snapshot_id` 120, `approved_by` 120, `approval_reference` 300,
> `dataset_id` 300, `category` 120, `reviewer` 120, `rationale` 500,
> `evidence_reference` 300). Any violation → bounded `LicensePolicyError` naming
> the field/entry.
>
> **P2 — CLI + sequence.** `corpus-architect run` gains `--license-policy PATH`
> (explicit only). `cli.main` validates the snapshot **before** `run_attempt`
> (invalid/missing snapshot → bounded error; no workspace, no Harvester
> invocation). `run_attempt` gains a keyword-only `license_policy=None` parameter
> (resolved snapshot mapping + path + sha256). **Without** a snapshot the loop is
> byte-behavior-identical to today: exactly one `export_check` and the same
> record (all prior tests green). **With** a snapshot, after harvest exit 0:
> (1) discovery `export_check` (existing runner call) → load the discovery report
> → preserve it at `<output_dir>/export_gate_report.discovery.json`; contributors =
> its contributors for the request category; (2) match/apply (§P3);
> (3) final `export_check` → load `export_gate_report.json`, verify (§P4);
> (4) evaluate that final report with the existing routing/approval logic.
> Both export-check invocations are recorded in the rail (phase `export-check`,
> in order).
>
> **P3 — exact matching + application.** Match each snapshot entry against the
> discovery contributors by exact
> `(dataset_id, category, revision)`:
> - no contributor with that exact key → outcome `unmatched` (never applied, no
>   CLI call, NOT a failure; contributors not matched by any snapshot entry are
>   `unlisted`, untouched — never auto-allowed);
> - matched contributor whose discovery verdict is decision-derived
>   (`verdict == "ALLOWED" and reason == "DECISION_ALLOW"` = existing allow;
>   `verdict == "BLOCKED" and reason == "DECISION_BLOCK"` = existing block):
>   same as the snapshot decision → `already_applied` (no CLI call); different →
>   `conflict`;
> - otherwise invoke the Harvester one-action CLI through a new
>   `runner.decide_license(harvester, config_path, category, dataset_id,
>   decision, revision, reviewer, note)`:
>   `[sys.executable, harvester, "--config", config_path, "--category",
>   category, "--decide-license", dataset_id, "--decision", decision,
>   "--decision-sha", revision, "--decided-by", reviewer, "--decision-note",
>   note]` where `note` is the deterministic bounded string
>   `"scope=private-internal; policy=<snapshot_id>; evidence=<evidence_reference>;
>   rationale=<rationale>"` (≤ 1000 chars). exit 0 → `applied`; non-zero →
>   `apply_failed`. Each call is a separate rail entry (phase `decide-license`,
>   argv, exit_code, started, elapsed_s). The runner's one-action guard must
>   accept the argv (only `--decide-license` as the action lever).
>
> **P4 — final-report verification.** From the final `export_gate_report.json`,
> each `applied`/`already_applied` key must show the contributor with
> `verdict == "ALLOWED" and reason == "DECISION_ALLOW"` for `allow`, or
> `verdict == "BLOCKED" and reason == "DECISION_BLOCK"` for `block`; mismatch
> (or a missing contributor) → `verify_failed`. A `block` decision yields a
> BLOCKED contributor → the existing mechanical-pass/accepted logic keeps
> accepted false (no special case).
>
> **P5 — receipt + lessons + block finalization.** Write
> `<attempt_dir>/license_policy_receipt.json` atomically (UTF-8/LF,
> `allow_nan=False`) and freeze the snapshot bytes to
> `<attempt_dir>/license_policy.snapshot.yaml`: receipt keys `schema_version: 1`,
> `snapshot_id`, `snapshot_path`, `snapshot_sha256`, `scope`, `approved_by`,
> `approved_at`, `approval_reference`, `frozen_snapshot_path`,
> `generated_config_path`, `state_db` (the generated config's `state_db` value),
> `discovery_report_path` + `discovery_report_sha256`, `final_report_path` +
> `final_report_sha256` (null if stopped before the final check), `ca_version`,
> `generated_at`, `status` (`applied` | `blocked`), `entries` (each:
> `dataset_id, category, revision, decision, outcome`, `cli_exit_code`,
> `final_verdict`, `final_reason`), `contributors` (discovery inventory:
> `dataset_id, category, revision, verdict, reason`), `counts` (applied,
> already_applied, unmatched, unlisted, conflict, apply_failed, verify_failed).
> On success, the lessons entry gains an additive
> `license_policy: {snapshot_id, scope, applied, already_applied, unmatched,
> unlisted, receipt}` block (receipt path posix-relative to the request dir or
> attempt dir — state which). Any `conflict`, `apply_failed` or `verify_failed`
> **blocks finalization**: write the receipt (partial outcomes) + frozen snapshot
> + rail, then raise a bounded `LicensePolicyError` **before** building/
> validating/persisting `attempt_record.json` (no record, no seal, exit 1, one
> bounded `error:` line from the CLI handler). Do not build/route a record on a
> blocked policy path.
>
> **P6 — fail-closed / absence.** No `--license-policy` → no discovery copy, no
> apply step, no receipt, no lessons `license_policy` block, single
> `export_check` (existing behavior). Invalid snapshot or missing/unreadable
> file → bounded error before any Harvester invocation. Matching is exact only
> (no wildcard/prefix/case-folding/family matching; an entry for another
> category/revision is `unmatched`).
>
> **P7 — no Harvester change.** The Harvester repo is read-only. Add a
> reference-gated contract test (skipped when the Harvester reference is absent,
> like the existing reference tests) proving the real Harvester accepts the
> produced argv shape for `--decide-license` on a disposable temp
> config/state DB (no network; records the decision; a second `--export-check` is
> not required if the full live chain needs a corpus — at minimum assert the
> CLI returns 0 and the decision row is recorded via the Harvester's own
> `--export-check`/report or a follow-up read in the temp workspace).
>
> **P8 — battery / falsification / fences / version.** New
> `tests/test_license_policy.py` (snapshot validation positives/negatives;
> matching matrix: applied / already_applied / conflict / unmatched / unlisted;
> flow with the fake-harvester stub: discovery → decide-license invocations →
> final report → evaluate; apply_failed; verify_failed; receipt contents;
> lessons block; no-policy path unchanged; CLI flag validation before
> invocation; reference-gated real Harvester contract test). Full prior suite
> green; pyflakes 0; both schemas compile; version **0.8.0** in both literals
> with the drift pin green; CR=0; fences byte-identical (`schemas/`, docs,
> fixtures, README/LICENSE, the Harvester repo). Falsification on copies:
> (a) apply an unmatched entry (invoke the CLI) → test red; (b) skip the conflict
> block → test red; (c) skip final verification → test red; (d) treat an
> `unlisted`/unknown-revision contributor as allowed → test red; (e) run the
> discovery/final split when no policy is configured → test red; (f) accept a
> wildcard/non-40-hex revision → validation test red.

---

## 3. Binding context

- Design record: `docs/DESIGN_DATABASE_FINALIZATION.md` §1 (verified baseline),
  §2 (owner sign-off choices), §3 (G1 design).
- Agreement: `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md`.
- CA code: `configgen.py:140` (`state_db` per attempt), `loop.py:188-242`
  (open → harvest → export_check → load → evaluate → route), `loop.py:297-326`
  (record build, lessons), `runner.py` (`invoke`, `export_check`, one-action
  guard), `cli.py` (`run`/`validate`/`lessons` dispatch), `errors.py`.
- Harvester contract: `--decide-license` flags and table (see design §1);
  `--export-check` report contributor shape
  (`dataset_id, category, revision, rows, views, verdict, reason,
  state_license, state_status`); decisions win over policy (`ALLOWED /
  DECISION_ALLOW`, `BLOCKED / DECISION_BLOCK`).
- The generated `categories.yaml` is written in the attempt dir with relative
  paths resolved from the CA process cwd; the runner invokes the Harvester with
  the inherited cwd.
- The live F6 records (`attempts/REQ-2026-12-15-001/attempt-1/`) are read-only
  scratch references (four REVIEW/LICENSE_MISSING contributors, revisions
  `5e8f3f77…`, `eb555dd6…`, `efc1d3b4…`, `80cba922…`) — do not write them.

---

## 4. Expected file set

- New: `corpus_architect/license_policy.py`; `tests/test_license_policy.py`;
  `qa_qc/reports/DBF-G1-POLICY_iter1_coder.md`.
- Modified: `corpus_architect/loop.py`, `corpus_architect/cli.py`,
  `corpus_architect/runner.py`, `corpus_architect/errors.py`,
  `pyproject.toml` + `corpus_architect/__init__.py` (0.8.0).
- Fenced: `schemas/` (byte-identical), `docs/`, `tests/fixtures/`, README,
  LICENSE, the Harvester repo.

---

## 5. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain   # must stay CLEAN
```

---

## 6. Return contract

Leave the tree dirty. Write `qa_qc/reports/DBF-G1-POLICY_iter1_coder.md` and end it
and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: DBF-G1-POLICY — license policy snapshot + pre-export --decide-license application
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: ced76ba
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/DBF-G1-POLICY_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.8.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  P1 .. P8          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) apply unmatched entry — KILLED by <test> | SURVIVED
  - (b) skip conflict block — KILLED by <test> | SURVIVED
  - (c) skip final verification — KILLED by <test> | SURVIVED
  - (d) allow unlisted contributor — KILLED by <test> | SURVIVED
  - (e) no-policy split — KILLED by <test> | SURVIVED
  - (f) wildcard revision accepted — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
