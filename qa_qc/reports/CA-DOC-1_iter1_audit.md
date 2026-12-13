# CA-DOC-1 iteration 1 — AUDITOR report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation |
| Role | AUDITOR (DeepSeek V4.1 Flash; coder Qwen3.8 Flash, QAQC MiniMax M3.1 Flash — three families; architect Qwen4 Max shares the coder family, gate not absorbed) |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `2d956a5` |
| HEAD at dispatch / at return | `40d5631` (no commits by me) |
| Tree at return | 2 modified, 3 untracked (checkout as dispatched, + this audit report) |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, pyflakes 4.x, jsonschema 4.26.0 |
| Harvester | `C:\Git\Dataset Harvester` @ `bce6e46` — **UNTOUCHED** (porcelain empty; only the untracked-cache warning) |
| Precondition | QAQC **PASS** (`qa_qc/reports/CA-DOC-1_iter1_qa.md`) |

Read in full: this task's auditor handoff (binding gate), `handoffs/CA-DOC-1_coder_handoff.md`
(D1–D4), my CA-LOOP-1 ruling (`qa_qc/reports/CA-LOOP-1_iter1_audit.md`, flag a), the coder
report (`..._iter1_coder.md`), the QAQC report (`..._iter1_qa.md`, PASS), the coder's three
adjudicated flags (ACC in the architect's adjudications — not re-litigated). I read
`docs/HARVEST_HANDOFF.md:242-254`, the canonical pin, the new fixture, `evaluate.py:40-199`,
`loop.py:190-219`, and `tests/test_schemas.py:60-148,495-786` myself, and ran my own probes
below. **No task file modified.**

---

## 2. Mandatory battery (observed by me, final tree)

```text
$ python -m pytest tests -q
116 passed in 17.55s                                        exit=0

$ python -m pyflakes corpus_architect tests
(no output)                                                 exit=0

$ python -c "...Draft202012Validator.check_schema... both schemas ..."
schemas compile                                             exit=0

$ git status --porcelain
 M docs/HARVEST_HANDOFF.md
 M tests/test_schemas.py
?? qa_qc/reports/CA-DOC-1_iter1_coder.md
?? qa_qc/reports/CA-DOC-1_iter1_qa.md
?? tests/fixtures/valid_attempt_record_mechanical_fail.json

$ git diff --numstat
5   2   docs/HARVEST_HANDOFF.md
55  4   tests/test_schemas.py

$ git diff 2d956a5 --stat -- corpus_architect schemas docs/CONTRACT.md docs/DESIGN_CLI_WRAPPER_V1.md README.md LICENSE .gitattributes .gitignore pyproject.toml .github tests/test_cli_wrapper.py qa_qc/cycle_log.md tests/fixtures/valid_attempt_record.json tests/fixtures/valid_attempt_record_below_gate.json tests/fixtures/valid_request.json
(empty)                                                     byte-identical

$ CR byte scan (docs/HARVEST_HANDOFF.md, tests/test_schemas.py, fixture)
CR=0 / CR=0 / CR=0                                          LF-only

$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty; only the untracked-cache warning)                  harvester clean @ bce6e46
$ @(Get-Process python).Count
0
$ git worktree list
C:/Git/Corpus Architect 40d5631 [main]                      (my falsification worktree removed)
```

---

## 3. Firsthand evidence I produced (independent of coder / QAQC)

### 3.1 Test-ID diff vs base — strengthening confirmed

Collected IDs at a disposable detached worktree at `2d956a5` (115) and in the current tree
(116):

```text
base_ids=115  current_ids=116
=== ONLY IN BASE (removed/renamed) ===
(none)
=== ONLY IN CURRENT (added) ===
tests/test_schemas.py::test_mechanical_fail_record_fixture_validates
```

Zero removals, zero renames, zero skips/xfails. The canonical pin was updated, and one new
validation test was added. **The old clean-fixture sweep and both boundary asserts are
preserved** — `tests/test_schemas.py:729-730` (`VALID_RECORD accepted is True`, boundary;
`VALID_RECORD_BELOW_GATE accepted is False`) survive verbatim; the old clean record set is
still swept at `:726` with `mechanical_pass=True`.

### 3.2 My own conjunct-drop mutation — pin FAILS, right reason

In the **worktree copy only** (repo tree never mutated, task files copied in, then mutated), I
replaced `accepted is (gate and mechanical_pass)` with `accepted is gate` (`:728`):

```text
=== MUTATION: full suite ===
FAILED tests/test_schemas.py::test_accepted_equals_the_gate_judgement - Asser...
1 failed, 115 passed in 19.13s

=== MUTATION: targeted pin ===
>           assert record["verdict"]["accepted"] is gate, record["request_id"]
E           AssertionError: REQ-2026-12-12-003
E           assert False is True
tests\test_schemas.py:728: AssertionError
```

The drop-conjunct mutation fails on **the mechanical-fail witness (`REQ-2026-12-12-003`)**, not
on any clean record — right reason. D2's central requirement holds.

### 3.3 My independent rule probe — the pin pins the RULE, not the fixture

I applied the same per-record pair set (`_records_with_mechanical_pass()` in-memory: the three
clean records True, the mechanical-fail fixture False) and evaluated **eight** candidate verdict
rules through a generic loop, independent of the test's own asserts:

```text
pairs: [('REQ-2026-12-11-001', True), ('REQ-2026-12-11-002', True),
        ('REQ-2026-12-12-003', False), ('REQ-2026-12-09-001', True)]
SURVIVES: correct (gate AND mechanical)
DETECTED: WRONG drop conjunct (c>=G)               (first break REQ-2026-12-12-003)
DETECTED: WRONG drop confidence (mechanical)       (first break REQ-2026-12-11-002)
DETECTED: WRONG OR (c>=G or mp)                    (first break REQ-2026-12-11-002)
DETECTED: WRONG not (c>=G)                         (first break REQ-2026-12-11-001)
DETECTED: WRONG c>G (strict) AND mp                (first break REQ-2026-12-11-001)
SURVIVES: WRONG c>=0.7 AND mp                      (no fixture in [0.7, 0.75))
DETECTED: WRONG not mechanical (c>=G and not mp)   (first break REQ-2026-12-11-001)
```

The only surviving wrong rule is a mis-stated **threshold** (`0.7`), which no record in the
set can distinguish from `0.75` because no valid fixture sits in `[0.7, 0.75)`. That floor is
separately pinned on data at `test_record_fixture_sits_exactly_on_the_gate` (`:570`: 3/4 =
0.75, pass) and `test_below_gate_record_sits_below_the_gate` (`:576`: 2/4, refine). So the
canonical pin is genuinely a rule pin, and the one residual gap (threshold drift into
`[0.7,0.75)`) is covered elsewhere — **not** by this pin alone. Observed, non-blocking (see
SUGGESTIONS).

### 3.4 Fixture validity — schema-valid, internally faithful

Independent validation against the **fenced** schemas:

```text
record errors 0 []
handoff errors 0 []
extra top-level keys []
conf 1.0 accepted False outcome pass-to-architect approvals []
criteria types ['min_new_rows', 'max_dup_ratio', 'require_providers']
has architect_decision False
rid REQ-2026-12-12-003
```

Beyond "schema-valid", I re-derived each criterion's `satisfied` from `measured` exactly as
`evaluate.evaluate_criteria` would (`evaluate.py:109-133`):

```text
measured {'new_rows': 312, 'dup_ratio': 0.18, 'providers': ['huggingface', 'kaggle']}
re-derived truth {'C-01': True, 'C-02': True, 'C-03': True}
reported satisfied {'C-01': True, 'C-02': True, 'C-03': True}
consistent True
confidence 1.0 = satisfied/declared: 1.0
```

So the asserted 1.0 / 3-satisfied is **faithful to the evaluation logic**, not merely a literal
in the fixture. The record is a mechanical-fail at ≥ gate: `accepted=false`,
`outcome=pass-to-architect`, `approved_datasets=[]`, no `architect_decision` (a submit ruling
with `[]` is the incoherent shape rule (f) pins against). Coherent.

### 3.5 `git diff 2d956a5 -- corpus_architect schemas` — empty (code + schemas fenced)

Confirmed empty; wider fenced list empty (§2). `evaluate.mechanical_pass`
(`evaluate.py:172-199`) and `loop.py:209` (`accepted = confidence >= CONFIDENCE_GATE and
mechanical`) are byte-identical to base.

### 3.6 `§4.1` sentence truthfulness — matches the code

Re-read `docs/HARVEST_HANDOFF.md:242-254` myself. The reworded sentence (`:250-254`) states
`accepted == (confidence >= 0.75 AND mechanical-pass)`, the veto-at-gate case
(`accepted: false`, `outcome` stays `pass-to-architect`), and rule-(d) routing on confidence
alone. This matches:

- `corpus_architect/loop.py:201-202` — `if confidence >= CONFIDENCE_GATE: outcome = "pass-to-architect"` (unconditional at gate).
- `corpus_architect/loop.py:209` — `accepted = confidence >= CONFIDENCE_GATE and mechanical`.
- `corpus_architect/evaluate.py:172-199` — `mechanical_pass` False on BLOCKED contributor / view failure / missing report; `REVIEW` is owner-resolved (not a mechanical failure).

The definition at `:242-248` ("true if and only if confidence >= 0.75 and the harvester's
mechanical checks passed") is intact; the doc diff is one hunk and touches only the Hence
sentence. No false clause.

### 3.7 Hygiene

`git worktree list` → main checkout only; my falsification worktree removed (`Test-Path` →
False). `@(Get-Process python).Count` → 0. Harvester clean @ `bce6e46` (advanced from
CA-LOOP-1's `aa8ba9a` independently — not by me and untouched: porcelain empty). CR=0 on all
three task files.

---

## 4. Review dimensions (handoff §3)

1. **Truthfulness — PASS.** §4.1:250-254 states the code's rule; definition 242-248 intact; no
   false clause. (§3.6)
2. **Pin strengthened, not weakened — PASS.** General rule `accepted is (gate and mechanical_pass)`
   over per-record pairs; mechanical-fail witness exercised; my conjunct-drop mutation FAILS
   (`:728`); old clean sweep + both boundary asserts preserved; test-ID diff 115→116, zero
   removals; the fixture is in `_all_valid_records()` and load-bearing in the loops (§3.1–3.3;
   QAQC independently proved 8/8 rule mutations DETECTED from the fixture alone, and the pin adds
   the ninth). `mechanical_pass` is modelled test-side (`_records_with_mechanical_pass`,
   `:142-146`), keyed by `request_id`, **not** a schema field — schema stays closed.
3. **Fixture validity — PASS.** Schema-valid, no new fields; internally faithful (re-derived
   criteria); shape as specified; `min_test_pass_rate` omission is rule-c coherent (three
   deterministic criteria all satisfied → 1.0; the live rule-(c) pin `:534` is unmodified and
   green). QAQC UNVERIFIED item (BLOCKED-export semantics not backed by an export-report fixture
   file): see §5 finding 3 — non-material, the veto semantics are pinned at the wrapper layer.
4. **Flags — ACCEPTED as adjudicated.** Fixture-in-`_all_valid_records()` = intended
   strengthening (no loop relaxed); no prose-pin (accepted); `min_test_pass_rate` omission =
   rule-c coherence (accepted). The coder's "Test-Path attempts → False" side-claim is
   inaccurate (see §5 finding 4) — a report-accuracy observation, not a CA-DOC-1 artifact.
5. **Scope/coherence — CLEAN.** Code/schemas untouched; §4.1 verdict-triple now consistent
   across code + doc + pin; closes CA-LOOP-1 flag-a carry. No later-task prejudgement
   (the task touched only a doc sentence + a test).

---

## 5. Findings

- **[material] — none.** No false canonical sentence, no weakened pin (the conjunct-drop
  mutation survives: **no** — it fails), no schema-invalid fixture, no code/schema touch, no
  scope drift.
- **[observation] `tests/test_schemas.py:714-739`** — the canonical pin detects 6/7
  semantically-wrong rule variants I probed; a wrong threshold (`gate→0.7`) survives because no
  valid fixture sits in `[0.7, 0.75)` — that boundary is separately pinned on data at
  `test_record_fixture_sits_exactly_on_the_gate` (`:570`). Non-blocking.
- **[observation] `tests/test_schemas.py:739`** — `(fail["verdict"]["confidence"] >= CONFIDENCE_GATE) is not fail["verdict"]["accepted"]`
  is a deliberate bool-identity divergence witness; redundant with `:736` (`accepted is False`) +
  `:735` (`confidence >= gate`) but harmless and pytest-rewrite-safe.
- **[observation] `tests/fixtures/valid_attempt_record_mechanical_fail.json` (package.export_report + verdict.reason)** —
  describes "1 BLOCKED contributor" but no export-report fixture file exists in the repo (I
  searched: none); the fixture is a *record*, not a package. The mechanical-veto semantics are
  pinned at the wrapper layer (`tests/test_cli_wrapper.py:631 test_mechanical_fail_blocked_export_falsifies_accepted`,
  green in the 116) and by `evaluate.mechanical_pass` reading. Faithful; **UNVERIFIED at the
  record level** (asserted, not exercised) — QAQC correctly flagged this; not material.
- **[observation] `qa_qc/reports/CA-DOC-1_iter1_coder.md:141`** — the coder's side-claim
  "`Test-Path attempts` → False" is **inaccurate**: `attempts/REQ-2026-12-12-001/attempt-1/` exists
  (gitignored by `.gitignore:6`, 0 tracked files under `attempts/`, 08:15–08:32 mtimes). It is
  the base-commit CA-LOOP-1 live-e2e scratch (different request id than this task's
  `REQ-2026-12-12-003`), **not** a CA-DOC-1 leak; the tracked scope is clean. Report-accuracy
  observation only — the underlying condition (a clean tracked scope) is what matters and is true.
- **[observation] `corpus_architect/loop.py:131` / `:220`** — pre-existing `_harvest_failure_outcome`
  ignores its parameter / hardcoded `HARVEST_MAX_ATTEMPTS`; fenced, out of scope, carried from
  CA-LOOP-1.

---

## 6. Verdict rationale

Every criterion is on observed firsthand evidence: §4.1 now states the code's rule, the
canonical pin is genuinely load-bearing (my own drop-conjunct mutation fails on the witness), the
fixture is schema-valid and internally faithful, code + schemas are byte-identical, battery green
(116 / pyflakes 0 / compile), CR=0, harvester clean, no orphans, my worktree removed. The one
UNVERIFIED item (record-level export-report) is a provenance nicety pinned at the wrapper layer,
not a material gap. APPROVE.

---

## 7. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2d956a5
HEAD_AT_RETURN: 40d5631
TREE_AT_RETURN: 2 modified, 3 untracked
REPORT_PATH: qa_qc/reports/CA-DOC-1_iter1_audit.md
BATTERY:
  pytest:           PASS 116 passed (base 115; +1 test_mechanical_fail_record_fixture_validates; zero removals)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  scope:            CLEAN — 2 modified (docs/HARVEST_HANDOFF.md +5/-2, tests/test_schemas.py +55/-4) + fixture + 2 reports; attempts/ gitignored scratch (base CA-LOOP-1, 0 tracked)
  byte-identity:    CLEAN — git diff 2d956a5 -- corpus_architect schemas empty; wider fenced list empty
  eol:              CLEAN — CR=0 on all three task files (LF-only)
CRITERIA:
  D1 MET — §4.1:250-254 = accepted == (confidence >= 0.75 AND mechanical-pass) + veto-at-gate (accepted:false, outcome pass-to-architect, rule d routes on confidence alone); definition 242-248 intact; matches loop.py:201-202,209 + evaluate.py:172-199
  D2 MET — pin asserts accepted is (gate and mechanical_pass) over per-record pairs (mechanical_pass test-side, :142-146); MY OWN conjunct-drop mutation FAILS at :728 (AssertionError REQ-2026-12-12-003, assert False is True); old sweep + boundary asserts :729-730 preserved; test-ID diff 115->116 zero removals
  D3 MET — fixture 0 schema errors (record + handoff), extra top-level keys []; conf 1.0/accepted False/pass-to-architect/approvals []; criteria re-derived from measured (3/3 -> 1.0, faithful); min_test_pass_rate omitted = rule-c coherent
  D4 MET — 116 passed / pyflakes 0 / schemas compile / fenced diff empty / CR 0-0-0 / my mutation repro / my rule probe 6-of-7 wrong rules detected / worktree removed / 0 orphans / harvester clean @ bce6e46
FINDINGS:
  1. [observation] tests/test_schemas.py:714-739 — pin detects 6/7 wrong rule variants I probed; gate->0.7 survives (no valid fixture in [0.7,0.75); boundary pinned at :570)
  2. [observation] tests/test_schemas.py:739 — is-not divergence witness redundant with :735-736; harmless, rewrite-safe
  3. [observation] tests/fixtures/valid_attempt_record_mechanical_fail.json — record-only; no export-report fixture file; veto semantics pinned at wrapper layer (test_cli_wrapper.py:631)
  4. [observation] qa_qc/reports/CA-DOC-1_iter1_coder.md:141 — coder side-claim "Test-Path attempts -> False" inaccurate (attempts/REQ-2026-12-12-001 exists, gitignored base CA-LOOP-1 scratch, 0 tracked); not a CA-DOC-1 leak
  5. [observation] corpus_architect/loop.py:131,220 — pre-existing dead param / hardcoded MAX_ATTEMPTS; fenced, carried from CA-LOOP-1
REQUIRED-CHANGES: (none — verdict APPROVE)
SUGGESTIONS:
  - Add a valid fixture (or constructed record) at confidence in [0.7, 0.75) to close the threshold-drift gap in the canonical pin, OR note the separate-boundary coverage in a test comment — owner: architect/v2 (non-blocking; :570/:576 currently cover the floor)
  - Correct the coder report's "Test-Path attempts -> False" side-claim in the cycle log if it will be cited — owner: bookkeeping
  - If v2 wants a record-level export-report witness (BLOCKED contributor file) beside the record fixture, pair one with the fixture — owner: v2
UNVERIFIED:
  - The fixture's record-level BLOCKED export-report provenance (no export-report fixture file) — ASSERTED faithful to evaluate.mechanical_pass; verified at schema/protocol + wrapper-test layer only
  - A live run against the REAL harvester with network/model — ASSERTED (doc+test task; no code path touched)
VERDICT: APPROVE
=== END RETURN ===
```