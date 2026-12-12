# CA-LOOP-1 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop), P1–P12 (merged LOOP-1/2) |
| Role | AUDITOR (DeepSeek V4.1 Flash; coder Qwen3.8 Flash, QAQC MiniMax M3.1 Flash — three families; architect Qwen4 Max shares the coder family, gate not absorbed) |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `6a39d8c` |
| HEAD at dispatch | `5a73934` (diff vs base = handoff issue commits only) |
| Tree at return | 4 modified + 8 untracked entries (4 task files + coder report + QA evidence dir + this report + the QAQC report) |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, pyflakes 4.x, jsonschema 4.26.0, PyYAML 6.0.3 |
| Harvester reference | `C:\Git\Dataset Harvester` @ `aa8ba9a` — **UNTOUCHED** (verified clean before and after every read) |
| Precondition | QAQC **PASS** (`qa_qc/reports/CA-LOOP-1_iter1_qa.md`) |

Read in full: the auditor handoff (binding gate), the coder handoff (P1–P12, D1–D6),
`docs/DESIGN_CLI_WRAPPER_V1.md` (owner-confirmed), `docs/HARVEST_HANDOFF.md` §4.1,
`docs/CONTRACT.md` §3, both schemas, the coder report, the QAQC report, all nine
`corpus_architect/` modules, `tests/test_cli_wrapper.py`, the `tests/test_schemas.py`
diff, `qa_qc/cycle_log.md` (prior CA-SCHEMA-1 context). I read the code myself and
re-ran the battery; I also drove the package with my **own** fake harvester to
firsthand-confirm the four flags I must rule on.

---

## 2. Mandatory battery (observed by me)

```text
$ python -m pytest tests -q
115 passed in 10.62s                                        exit=0

$ python -m pytest tests/test_cli_wrapper.py -q -rs
50 passed  (0 skipped)                                      <- reference test EXECUTED
$ python -m pytest "tests/test_cli_wrapper.py::test_generated_config_passes_the_real_harvester_validate_config" -v
1 passed in 1.44s                                           <- NOT skipped

$ python -m pyflakes corpus_architect tests
(no output)                                                 exit=0

$ python -c "...Draft202012Validator.check_schema... both schemas ..."
schemas compile                                             exit=0

$ python -m corpus_architect --help
usage: corpus-architect [-h] [--version] {run,validate} ...  exit=0

$ git diff --numstat 6a39d8c -- ci.yml pyproject schemas/harvest_request tests/test_schemas
1 1 ci.yml | 9 3 pyproject.toml | 2 2 harvest_request.schema.json | 27 0 tests/test_schemas.py
$ git diff --stat 6a39d8c -- <all fenced files>             (empty)  byte-identical

$ CR-byte scan of the 15 in-scope task text files  -> CR = 0
$ git -C "C:\Git\Dataset Harvester" status --porcelain   -> (empty)  CLEAN @ aa8ba9a
$ Get-Process python | count                              -> 0   (no orphans)
$ Test-Path attempts                                      -> False (no workspace leaked into repo)
```

All green. No skips. The reference-tree test genuinely runs on this box; its
`skipif` is the file-absence guard (CI-only in practice).

---

## 3. Firsthand evidence I produced (independent of coder/QAQC)

My own fake-harvester probe (kept under the approved opencode temp, never in the
repo) drove `loop.run_attempt` on the checked-out package. Results:

```json
A_deviation3: {confidence 1.0, accepted false, outcome "pass-to-architect",
               schema_errors [], triple_split_observed true,
               reason "4/4 criteria satisfied (confidence 1.0); mechanical-pass False
                       (export gate: 1 BLOCKED contributor(s), 0 REVIEW, 0 view failure(s))"}
B_view_double_count:  {passed false, note "... 2 view failure(s)"}   <- 1 real failure, listed once + total once
B2_list_only:         {passed false, note "... 1 view failure(s)"}
C_providers_all_fresh: {new_rows 312, dup_ratio 0.1789..., providers []}          <- no duplicates => []
C2_provider_misattrib: {new_rows 312, dup_ratio 0.1789..., providers ["huggingface"]} <- skips-attributed only
D_exit0_no_manifest:  {outcome "blocked", accepted false, schema_errors [],
                       phases [open-request, harvest, export-check, clear-request]}  <- tombstone CLEARED
D2_exit2_blocked:     {outcome "blocked", accepted false, invocation_exit 2, schema_errors []}
```

These confirm, firsthand: (a) the deviation-3 triple on a **well-formed, schema-valid**
record; (b) the view-failure reason double-counts; (c) `providers` is
skipped-duplicate-scoped; (d) the exit-0-no-manifest branch routes terminal `blocked`
and **no test covers it**.

---

## 4. Review dimensions

### 4.1 Architecture coherence — FIRM

The package split maps 1:1 onto design §3: `request.py` (validate + `re.fullmatch`),
`configgen.py` (D3 llm + exact-key `categories.yaml` / optional kaggle / discovery),
`runner.py` (the four separate invocations, D5 retry, lever mirror), `evaluate.py`
(measure / four checks / confidence / approvals / mechanical-pass), `loop.py`
(workspace, persistence, lessons, single-attempt loop, tombstone-clear on terminal),
`cli.py`+`__main__.py` (surface). The wrapper **never imports** the harvester
(`subprocess` only in `runner.py`; `test_wrapper_never_imports_the_harvester` plus a
source scan for `spec_from_file_location` — I re-read every module, no import path).
The four-invocation rail is real: separate `subprocess.run` calls, <=1 action lever
each, `_assert_one_action` mirror pinned `== hv._ACTION_LEVERS`. Full-match ids
(`request.py:98`), exact config keys (real `validate_config` accepts — verified), and
state ownership §9a hold: request state (config/attempt/lessons/rail) lives under the
CA attempt workspace; the tombstone lives in the HV state DB the generated config
selects (`--config` rides open/clear; real `--open-request` rc 0, tombstone row in the
*generated* state DB). This is a firm v1 surface: `attempt_record.json` (schema-valid)
+ `invocations.json` rail + `lessons_learned.jsonl` give v2 everything it needs to
attach semantic judgement / refine planning / feedback without re-wiring the loop.

### 4.2 v1 scope fidelity — CLEAN

Deterministic loop only. No semantic judgement, no refine planning, no feedback loop;
`architect_decision` is never set (v1 records; the owner judges — `test_confidence_
boundary_075_routes_pass_to_architect` asserts absent). D1 conservative approvals,
D3 `--llm-config`+env, D4 single attempt, D5 bounded exit-2 retry, D6 mechanical-pass —
all as owner-confirmed. No drive-by scope.

### 4.3 The ten QAQC flags — rulings

1. **(a) deviation-3 / §4.1 tension — RULING: verdict-triple split is the correct
   intended semantics; the defect is in the DOC + the canonical pin, not the code.**
   The *implementation* is faithful to §4.1's **normative** `accepted` definition
   ("true iff confidence >= 0.75 **and** mechanical checks passed") and to CONTRACT §3
   ("this layer may only add *stricter* checks — it cannot accept what the harvester
   refused to export"). Forcing `outcome=blocked` on a mechanical failure would
   **contradict** rule (d) (unconditional at the gate) and the outcome enum's meaning
   ("routing — who decides next, not whether the data was good"). So `accepted`
   carries the mechanical veto (strictly correct), `outcome` carries the confidence
   routing (rule d), and the two must NOT be collapsed. The real gaps: the §4.1
   sentence *"Hence `accepted == (confidence >= 0.75)` on every well-formed record"*
   is **literally false** for a mechanically-failed record, and
   `test_accepted_equals_the_gate_judgement` only loops `_all_valid_records()` (all
   mechanically clean) so it does not pin the split. But (i) the sentence lives in a
   **fenced doc, not code** (the handoff's verdict rule explicitly says the §4.1 doc
   tension "is a design-record matter, not a code defect"), and (ii) the wrapper-level
   invariant **IS** pinned (`test_mechanical_fail_blocked_export_falsifies_accepted`
   asserts accepted=false **and** outcome=pass-to-architect on a schema-valid record).
   This is already a **queued carry** (cycle log CA-SCHEMA-1 suggestion "(2) one clause
   reconciling the verdict-triple's two forms"). -> SUGGESTION to architect/v2:
   reword to `accepted == (confidence >= 0.75) AND mechanical-pass` and add a
   mechanically-failed record to the canonical test set. **Not material.**
2. **(b) view double-count — cosmetic, confirmed.** `evaluate.mechanical_pass`
   (`evaluate.py:183-188`) sums the top-level `view_failures_total` **and** the
   per-category `view_failures` lists. My probe: 1 real failure -> "2 view failure(s)".
   The verdict is unaffected (any nonzero count fails the pass; a list-only report still
   fails). -> SUGGESTION (v2): use one source, not both.
3. **(c) providers from `duplicate_sources` — v1 limitation to carry, not a defect.**
   Handoff P6/P7 + design §3.8/§4 **prescribe** this. I verified the harvester seeds
   `duplicate_sources` over `{huggingface, kaggle}` only (`:8246-8249`), counting rows
   that did **not** enter the corpus, attributed to the owning provider
   (`:8238-8244`). Consequence (my probe): a flush package -> `providers: []`; and
   provider presence reflects *skipped-duplicate owners*, not *contributed* rows. So
   `require_providers` can only fail toward "missing", never false-positive on a
   provider that contributed. Contract-faithful; worth a v2 reconsideration
   (provenance-sidecar `provider` fields). -> SUGGESTION (v2). **Not material.**
4. **(d) exit-0-no-manifest -> blocked, untested — RULING: non-material v2 pin.**
   Reproduced: `blocked`, `accepted=false`, **schema-valid**, tombstone **cleared**
   (terminal). The contract is silent (P5 treats exit 0 as "proceed" and assumes a
   package). The chosen behavior is conservative, self-consistent and truthful. It is
   genuinely **unpinned** (no test), which the handoff names as the candidate
   load-bearing gap. I judge it **not material** because: (i) it weakens no
   data-integrity invariant (leak/freshness/provenance untouched); (ii) the current
   route is *safe terminal* and the record is valid; (iii) the contract has not decided
   the case, and v2 may legitimately reverse it to `request-more` (keep-open) — pinning
   a soon-to-change decision is churn. -> SUGGESTION (v2): pin the branch once the
   intended route (blocked vs request-more) is decided. **Not material.**
5. **(e) hard-coded harvester reference path — observation.** `HARVESTER_REFERENCE`
   (`tests/test_cli_wrapper.py:44`) is a literal `C:\Git\Dataset Harvester\...`; off-box
   it silently skips. The skip reason string references "CA_HARVESTER_REFERENCE" as if
   an env var existed — it does not. -> SUGGESTION: read a `CA_HARVESTER_REFERENCE` env
   var (fallback to the literal). Non-blocking (executes here; the pin is CI-skipped by
   design).
6. **(f) staging_dir / argv[0] / CWD-relative — observation, contract-faithful.**
   `loop.py:239` writes `staging_dir = <output_dir>/staging` — **exactly** the §6
   example (`docs/HARVEST_HANDOFF.md:382`), never read back (record-only). The real
   harvester nests staging per-category (`<out>/<category>/staging/`, harvester `:11`),
   so the recorded flat path is a convention, not an observation — harmless in v1
   (nothing consumes it), a v2 self-describing-archive nicety. `argv[0]` is the
   absolute `sys.executable` (more faithful than the §6 `"python"` literal). Paths are
   CWD-relative (design convention). -> SUGGESTION (v2): record the run root + the true
   per-category staging path.
7. **(g) LICENSE 201 CR bytes — pre-existing, out of scope.** Confirmed untouched
   (`git diff 6a39d8c -- LICENSE` empty) and CR=0 across all 15 task files (my own
   scan). -> observation only.
8. **(h) console-script closed.** QAQC closed it in an isolated offline venv; not
   re-litigated (no need to re-run; the entry point resolves).
9. **(i) `_harvest_failure_outcome(harvest_exit)`** (`loop.py:131,216`) ignores its
   parameter and always returns `"blocked"` — a dead parameter. Harmless craft.
10. **(j) exit-2 reason string** (`loop.py:220`) hardcodes `HARVEST_MAX_ATTEMPTS` even
    though `harvest_with_retry` accepts `max_attempts`; the loop always uses the default,
    so it is accurate today. Craft.

### 4.4 Security / operational posture — SOUND

Subprocess-only `[sys.executable, harvester, ...]`, no shell (`subprocess.run` argv list).
Writes only under the attempt workspace + CA state; exercises no network in tests
(offline stub only). The tombstone lifecycle is correct: open at start, cleared only on
`{pass-to-architect, exhausted, blocked}` (`TERMINAL_OUTCOMES`), left OPEN on
`request-more` (D4 re-invocation). exit-2 never yields a verdict (retry x3 -> blocked).
Full-match ids refuse padded ids before any workspace exists.

### 4.5 Test adequacy — STRONG

52 new offline fake-harvester tests (115 total, 0 skips) + QAQC's 100 checks + 7/7
mutations caught. Every P-item has a pin; rule-(a) coverage, rule-(b) confidence,
rule-(c) never-silently-passes (non-io_exec, io_exec-no-stats, io_exec-stats), the 0.75
boundary, D1 approvals (REVIEW/BLOCKED excluded + surfaced), D6 mechanical-pass (BLOCKED
and view-failures), the four-invocation rail + recorded argv, exit-2 retry, exit-1
blocked, export exit-3 collected, tombstone clear/open, lessons append, the enum fix.
The one load-bearing branch without a test is exit-0-no-manifest (flag 4d) — a
contract-silent, safe-terminal edge; judged non-material (see 4.3.4). Baseline tests
unweakened (`+27/-0`, 63 prior preserved).

### 4.6 Coherence for v2 / EXEC-1C — FIRM

The recorded attempt, `lessons_learned.jsonl` (ask/measured/verdict/outcome/excluded),
and `invocations.json` rail give v2 (semantic judgement, refine planning, feedback) a
clean attach point. The `min_test_pass_rate` io_exec path reads EXEC-1B's
`records_passed/records_attempted` (`:3304-3305`) and ties directly to EXEC-1B; EXEC-1C
(strong isolation) is downstream and not pre-judged by this change. No decision here
corners a later task: single-attempt + tombstone-stays-open is exactly the D4 contract
the caller re-invokes against.

---

## 5. Findings

- **[material] — none.** No guard bypass, no schema-invalid record, no false canonical
  sentence in CODE, no weakened test, no behavior beyond scope, no material
  load-bearing v1 test gap.
- **[observation] `evaluate.py:183-188`** — view-failure reason double-counts
  (confirmed: 1->"2"); verdict unaffected.
- **[observation] `evaluate.py:51-55` + `loop.py:239`** — `providers` is
  `duplicate_sources`-scoped (contract-prescribed; universe `{huggingface,kaggle}`);
  `staging_dir` is the §6 convention path (`<out>/staging`), not the harvester's true
  `<out>/<category>/staging/`.
- **[observation] `loop.py:223-224`** — exit-0-no-manifest -> terminal `blocked`,
  schema-valid, tombstone cleared, **untested**; contract-silent.
- **[observation] `tests/test_cli_wrapper.py:44`** — hard-coded harvester path; skip
  reason mentions an env var that does not exist.
- **[observation] `loop.py:131`** — `_harvest_failure_outcome` ignores its parameter;
  `loop.py:220` hardcodes `HARVEST_MAX_ATTEMPTS`. Craft only.
- **[observation] `docs/HARVEST_HANDOFF.md:250-251`** — the §4.1 summary sentence is
  literally false for a mechanically-failed record (already a queued cycle-log carry);
  `tests/test_schemas.py:681` `test_accepted_equals_the_gate_judgement` scopes only
  clean fixtures. Defensible implementation; doc + canonical-pin reconciliation.

---

## 6. Fenced-return block

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: 5a73934
TREE_AT_RETURN: 4 modified, 8 untracked
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_audit.md
BATTERY:
  pytest:           PASS 115 passed (0 skipped; reference test executed)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  cli-help:         PASS exit 0
  harvester-untouched: PASS clean @ aa8ba9a
  scope:            CLEAN — 4 modified (ci.yml, pyproject, harvest_request schema, test_schemas) + task files; +27/-0 on test_schemas
  byte-identity:    CLEAN — every fenced file byte-identical to 6a39d8c
  eol:              CLEAN — CR=0 on the 15 task files; LICENSE 201 CR PRE-EXISTING (untouched, out of scope)
CRITERIA:
  P1  MET — package (9 files) + console entry corpus-architect=corpus_architect.cli:main + deps jsonschema/PyYAML; python -m corpus_architect --help exit 0; validate never invokes (test_cli_validate_exits_zero)
  P2  MET — request.py:98 re.fullmatch; padded-id rejected loudly (schema-accepted "\n"), no workspace, no invocation (test_cli_run_padded_id_no_workspace_no_invocation)
  P3  MET — exact accepted keys; REAL harvester validate_config ACCEPTS the generated config (test executed, not skipped); optional kaggle/discovery only when present; local_llm file>env
  P4  MET — four separate invocations via subprocess.run([sys.executable,harvester,...]); <=1 action lever each; argv+exit_code+started+elapsed_s in invocations.json; decisive harvest call in record
  P5  MET — exit2: exactly 3 bounded attempts then blocked (never a verdict), no export-check; exit1 -> blocked; export exit3 collected, run continues (D6)
  P6  MET — new_rows=train+eval; dup_ratio null on zero denom; providers = nonzero duplicate_sources keys sorted (my probe: 312 / 0.1789 / [])
  P7  MET — rule (a) exactly-once, rule (b) satisfied/declared, rule (c) never-silently-passes (non-io_exec + io_exec-no-stats), io_exec stats path 18/20>=0.9
  P8  MET — 0.75 boundary -> pass-to-architect; accepted=(conf>=0.75 AND mechanical-pass); missing report cannot clear; D1 ALLOWED-only (+REVIEW/BLOCKED surfaced); routing pass/request-more/exhausted/blocked; architect_decision absent; ISO decided_at
  P9  MET — attempt_record.json schema-VALIDATED on disk (additionalProperties:false, no extra keys); request.json verbatim; qaqc_protocol.md; lessons_learned.jsonl request-level; invocations.json rail
  P10 MET — clear on pass-to-architect/exhausted/blocked; left OPEN on request-more; clear is invocation 4 (my probe: D_exit0 + D2 both clear-and-terminal)
  P11 MET — enum additive += python_io_exec (+description); 2 positive tests; unknown_verifier negative untouched (+27/-0)
  P12 MET — 50+2 offline fake-harvester tests; battery green; CR=0 on task files; harvester clean; no orphans
FINDINGS:
  1. [observation] evaluate.py:183-188 — view-failure reason double-counts top-level total + per-category lists (1 reads as 2); verdict unaffected
  2. [observation] evaluate.py:51-55 + loop.py:239 — providers is duplicate_sources-scoped (contract-prescribed; universe {huggingface,kaggle}); staging_dir is the §6 convention <out>/staging, not the harvester's true <out>/<category>/staging/
  3. [observation] loop.py:223-224 — exit-0-no-manifest -> terminal blocked, schema-valid, tombstone cleared, UNTESTED; contract silent
  4. [observation] tests/test_cli_wrapper.py:44 — hard-coded harvester reference path; off-box silent skip; skip reason names a non-existent CA_HARVESTER_REFERENCE env var
  5. [observation] loop.py:131 / loop.py:220 — _harvest_failure_outcome ignores its parameter; exit-2 reason hardcodes HARVEST_MAX_ATTEMPTS (accurate today). Craft
  6. [observation] docs/HARVEST_HANDOFF.md:250-251 — §4.1 summary sentence literally false for a mechanically-failed record (queued cycle-log carry); tests/test_schemas.py:681 canonical test scopes clean fixtures only. Implementation defensible
REQUIRED-CHANGES: (none — verdict APPROVE)
SUGGESTIONS:
  - (a) Reword §4.1 to "accepted == (confidence >= 0.75) AND mechanical-pass" and add a mechanically-failed record to test_accepted_equals_the_gate_judgement; the verdict-triple split is the correct intended semantics — do NOT force outcome=blocked (would contradict rule d) — owner: architect / v2 doc
  - (b) mechanical_pass: use ONE view-failure source (top-level total OR per-category lists) — owner: v2
  - (c) reconsider providers from provenance sidecars (contributed, not skipped-duplicate, providers) for require_providers — owner: v2
  - (d) pin the exit-0-no-manifest branch once its intended route (blocked vs request-more) is decided — owner: v2
  - (e) make the harvester reference path env-overridable (CA_HARVESTER_REFERENCE) to match the skip-reason wording — owner: v2 / architect
  - (f) record the run root + the true per-category staging path for a self-describing archive — owner: v2
UNVERIFIED:
  - a live run against the REAL harvester with network/model — ASSERTED (out of scope per the offline fake-harvester contract; every offline-reachable real-harvester behaviour WAS executed: validate_config, LEVER-GUARD refusals, open/clear rc 0 + tombstone in the generated state DB, full-match refusal)
VERDICT: APPROVE
=== END RETURN ===
```