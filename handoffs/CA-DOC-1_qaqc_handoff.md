# QAQC Handoff — `CA-DOC-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-13 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `2d956a5`)
> **Working tree at issue:** DIRTY — 2 modified (HARVEST_HANDOFF.md, test_schemas.py)
> + 2 new (mechanical-fail fixture, coder report)
> **Task:** the §4.1 verdict-triple doc + canonical-pin reconciliation (code is
> correct and FENCED).

---

## 1. Your role

You are **QAQC** (MiniMax M3.1 Flash; coder: Qwen3.8 Flash). Verify D1–D4 + the
three adjudicated flags. The wrapper code (corpus_architect/) and schemas are
FENCED byte-identical (already correct). Write only under `qa_qc/reports/`; no
commits; never modify task files; harvester read-only.

---

## 2. Binding inputs

- `handoffs/CA-DOC-1_coder_handoff.md` (D1–D4).
- CA-LOOP-1 auditor ruling: `qa_qc/reports/CA-LOOP-1_iter1_audit.md` (flag a —
  verdict-triple split correct, doc+pin the defect).
- Coder report: `qa_qc/reports/CA-DOC-1_iter1_coder.md` (verbatim §3).

**Architect adjudications (apply):** the three flags ACCEPTED — (1) the
mechanical-fail fixture in `_all_valid_records()` is intended strengthening
(coherent with all 9 semantic loops); (2) no prose-pin required (D1 asked reword
+ pin reference; the semantic pin is the substantive guard); (3) the fixture's
deliberate omission of `min_test_pass_rate` is rule-c coherence (3 deterministic
criteria → confidence 1.0, D3's exemplar). Do not fail on these.

---

## 3. Coder's report (verbatim)

Reproduced byte-for-byte from `qa_qc/reports/CA-DOC-1_iter1_coder.md`:

# CA-DOC-1 iteration 1 — CODER report

## 1. Header

| Field | Value |
|---|---|
| Task | CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation |
| Role | CODER |
| Iteration | 1 |
| Mode | A (repo access) |
| Repo | `C:\Git\Corpus Architect` |
| BASE_COMMIT | `2d956a5` (recorded; dispatch base `931c240` = base + handoff file) |
| HEAD at return | `931c240` (no commits made) |
| Tree at return | 2 modified (`docs/HARVEST_HANDOFF.md`, `tests/test_schemas.py`), 2 untracked (new fixture, this report) |
| Platform | Windows / PowerShell, Python 3.14.6, pytest 9.2.0, pyflakes 4.x, jsonschema 4.26.0 |
| Baseline | 115 passed → now **116 passed** (+1 new test) |

## 2. Commands run + trimmed output (verbatim)

```text
$ python -m pytest tests -q
116 passed in 17.26s                                        exit=0   (final run; first run 116 passed in 21.57s)

$ python -m pyflakes corpus_architect tests
(no output)                                                 exit=0

$ python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
schemas compile                                             exit=0

$ git status --porcelain
 M docs/HARVEST_HANDOFF.md
 M tests/test_schemas.py
?? tests/fixtures/valid_attempt_record_mechanical_fail.json          (+ this report after write)

$ git diff --numstat
5   2   docs/HARVEST_HANDOFF.md
55  4   tests/test_schemas.py

$ git diff --stat -- corpus_architect schemas docs/CONTRACT.md docs/DESIGN_CLI_WRAPPER_V1.md README.md LICENSE .gitattributes .gitignore pyproject.toml .github tests/fixtures/valid_attempt_record.json tests/fixtures/valid_attempt_record_below_gate.json tests/fixtures/valid_request.json tests/test_cli_wrapper.py qa_qc/cycle_log.md
(empty)                                                     byte-identical

$ git -C "C:\Git\Dataset Harvester" status --porcelain
(empty — only the untracked-cache warning on stderr)        harvester clean @ its HEAD

$ @(Get-Process python).Count
0                                                           no orphans
```

Mechanical-fail fixture standalone validation (script in approved temp):

```text
mechanical-fail fixture VALIDATES against attempt_record.schema.json
keys: ['attempt', 'generated', 'handoff', 'invocation', 'measured', 'outcome', 'package', 'request_id', 'verdict']
confidence: 1.0 accepted: False outcome: pass-to-architect approvals: []
criteria types: ['min_new_rows', 'max_dup_ratio', 'require_providers']
```

## 3. Per-criterion table

### D1 — MET

`docs/HARVEST_HANDOFF.md` §4.1 "Hence" sentence reworded (diff hunk @@ -248,6 +248,9 @@):

```diff
-`accepted == (confidence >= 0.75)` on every well-formed record, pinned by
-`test_accepted_equals_the_gate_judgement`.
+`accepted == (confidence >= 0.75 AND mechanical-pass)` on every well-formed
+record: a mechanically-failed record at or above the gate has `accepted: false`
+while its `outcome` stays `pass-to-architect` — rule (d) routes on confidence
+alone and the mechanical veto lands on `accepted`. Pinned, with the
+mechanical-fail case exercised, by `test_accepted_equals_the_gate_judgement`.
```

The preceding definition (`docs/HARVEST_HANDOFF.md:242-248`, "true if and only
if confidence >= 0.75 and the harvester's mechanical checks passed") is intact —
the `+5/-2` doc diff touches only the Hence sentence; no other §4.1 change. The
new wording states the mechanical conjunct, the mechanically-failed-at-≥0.75
shape (accepted=false, outcome stays pass-to-architect, rule (d) routes on
confidence alone), and references the pin. It avoids all four
`INVERSE_GATE_PHRASES` and the pinned rule-(d)/gate-block/outcome-enum prose —
all doc-pin tests remain green (included in the 116).

### D2 — MET

`tests/test_schemas.py::test_accepted_equals_the_gate_judgement` (line ~715) now
pins `accepted is (gate and mechanical_pass)` over `_records_with_mechanical_pass()`
— (record, mechanical_pass) pairs; clean fixtures True, the mechanical-fail
fixture False. `mechanical_pass` is modeled test-side (`_records_with_mechanical_pass`,
keyed by `_MECHANICAL_FAIL_ID`), NOT a schema field. The witness asserts make the
conjunct load-bearing: `confidence >= GATE` (True) `is not accepted` (False),
`outcome == "pass-to-architect"`, `approved_datasets == []`.

STRENGTHENING, not weakening — documented in the test's comment block: the old
clean-fixture sweep is preserved in full (all three original records remain in
`_all_valid_records()` and are swept with mechanical_pass=True; the two original
boundary asserts are kept verbatim) and one witness record extends the set.
`git diff` removed exactly 4 lines: the old 1-line `_all_valid_records` body and
the old 3-line loop (`for record in _all_valid_records(): / judgement = … /
assert … is judgement`). No assertion in the file was relaxed, skipped, or
xfail'd; `_all_valid_records()` now also feeds the 9 pre-existing semantic
loops (rules a/b/c/d/e/f, predicate bypass shapes), all green on the new record.

### D3 — MET

New `tests/fixtures/valid_attempt_record_mechanical_fail.json`: `request_id
REQ-2026-12-12-003`, confidence 1.0 (3/3 declared criteria satisfied),
accepted=false, outcome=pass-to-architect, approved_datasets=[], no
architect_decision (optional; a submit ruling with [] would be the incoherent
shape RC3 pins against). Validates against the fenced `attempt_record.schema.json`
(additionalProperties:false — no new fields; verified standalone, §2, and pinned
by the new test `test_mechanical_fail_record_fixture_validates`, which also
validates the embedded handoff against `harvest_request.schema.json`).
Design note: the fixture declares three criteria and deliberately NO
`min_test_pass_rate` — the live rule-(c) pin
(`test_min_test_pass_rate_never_silently_passes`, unmodified) requires
satisfied:false with EXEC-1-unavailable evidence on every such criterion in the
valid set, which would force confidence ≤ 0.75 with the criterion present; three
deterministic criteria all satisfied yields the D3 exemplar confidence 1.0.

### D4 — MET

- pytest: **116 passed** (115 baseline + 1 new `test_mechanical_fail_record_fixture_validates`); canonical pin updated not weakened (§3 D2; falsified below).
- pyflakes `corpus_architect tests`: exit 0, no output.
- schemas compile: PASS ("schemas compile", exit 0).
- scope: `git status --porcelain` = exactly the 2 modified + 1 new fixture (+ this report); every fenced path `git diff` empty → wrapper code + schemas + all other files byte-identical.
- EOL: CR byte-scan of all three touched files → `0 / 0 / 0`.
- falsification at `2d956a5`: §6 (worktree `…\Temp\opencode\ca-doc1-falsify`, detached, **removed** after; never stashed).

## 4. Firsthand checks

- The doc diff is confined to the Hence sentence (`git diff -U2` shows context lines 248-250 unchanged around it).
- Removed-line audit of `tests/test_schemas.py`: only the 4 lines listed in D2 left the suite; the old boundary asserts (`VALID_RECORD accepted is True`, `BELOW_GATE accepted is False`) survive verbatim at lines ~726-727.
- The fixture is INERT at base: base `tests/test_schemas.py` (65 tests) stays green with the fixture file present (§6 F1b) — it changes behavior only where the updated pin adopts it.
- The updated pin is self-contained on the protocol side: with my test file + fixture copied to base, the whole module passes (66) — expected, since the base CODE already implements the split (fenced-correct); the defect was the doc sentence and the pin's scope.

## 5. Scope / byte-identity / EOL / coverage

- Modified: `docs/HARVEST_HANDOFF.md` (5+/2−), `tests/test_schemas.py` (55+/4−).
- New: `tests/fixtures/valid_attempt_record_mechanical_fail.json`, this report.
- Everything else fenced: `git diff --stat -- corpus_architect schemas docs/CONTRACT.md docs/DESIGN_CLI_WRAPPER_V1.md README.md LICENSE .gitattributes .gitignore pyproject.toml .github <existing fixtures> tests/test_cli_wrapper.py qa_qc/cycle_log.md` → empty.
- CR bytes: 0 in all three task files. Harvester repo untouched (clean porcelain). No orphan python processes; no temp dirs left in the repo (`Test-Path attempts` → False); falsification worktree removed (`git worktree list` → main only, `Test-Path` → False).

## 6. Falsification results (base worktree at 2d956a5; task tree never mutated)

```text
F1  base old-pin loop (verbatim @2d956a5) over base _all_valid_records() + new fixture
    → AssertionError REQ-2026-12-12-003  (exit 1)
    = the OLD rule "accepted is (confidence >= gate)" is falsified by the new
      mechanical-fail record → the old pin asserted the wrong rule, right reason.
F1b base tests/test_schemas.py with only the fixture copied in
    → 65 passed                                                   fixture inert at base
F2a updated test file at base WITHOUT the fixture
    → ERROR tests/test_schemas.py - FileNotFoundError             fixture is new, right reason
F2b updated pin + fixture tests at base (files restored)
    → 2 passed; whole module 66 passed                            pin is protocol-side, as intended
F2c MUTATION (worktree copy): drop the conjunct — "is (gate and mechanical_pass)" → "is gate"
    → FAILED test_accepted_equals_the_gate_judgement
      AssertionError: REQ-2026-12-12-003 / assert False is True   (test_schemas.py:728)
    = the updated pin FAILS if the mechanical conjunct is dropped (D2 requirement).
```

Worktree removed (`git worktree remove --force`; `git worktree list` shows the main checkout only).

## 7. Failures

None. Every mandatory check green on first run of the final tree (the only error was a PowerShell `-Encoding utf8LLfF` typo in the disposable worktree mutation step — the mutation was re-applied via Python and no repo file was affected by it).

## 8. Open flags for the next role (QAQC / auditor)

1. The new fixture was added to `_all_valid_records()` (not only to the pin's pair list) — a deliberate strengthening: rules (a)-(f) and the bypass-shape predicate now also sweep the mechanical-fail shape. Verify this sweep is what D2/D3 intend and that no semantic loop needed relaxation (coder evidence: none was; `+55/-4`, removed lines listed in §3 D2).
2. The reworded §4.1 sentence has no dedicated prose-pin test (the file pins other §4.1 phrases but never pinned the old Hence sentence; the handoff's D1 asks only for the reword + pin reference). If the reviewer wants doc-string pinning of the corrected sentence, that is an architect/v2 call — adding one here would exceed D1's "no other §4.1 change" / minimal fileset fence.
3. `assert (fail["verdict"]["confidence"] >= CONFIDENCE_GATE) is not fail["verdict"]["accepted"]` (pin, last line) documents the old-vs-new rule divergence in-place; if pytest rewrite style prefers `!=`, note `is not` is deliberate (bool identity, mirrors the asserts above).
4. The em dash `—` in the doc sentence is UTF-8 (matches the doc's existing usage, e.g. the same paragraph line 248); CR=0 confirmed.

## 9. === HANDOFF RETURN ===

```
=== HANDOFF RETURN ===
TASK: CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2d956a5
HEAD_AT_RETURN: 931c240
TREE_AT_RETURN: 2 modified, 2 untracked
REPORT_PATH: qa_qc/reports/CA-DOC-1_iter1_coder.md
BATTERY:
  pytest:           PASS 116 passed (115 baseline + 1 new; pin strengthened)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS
  scope:            CLEAN — porcelain = 2 M + fixture + report; fenced diff empty; harvester clean
  eol:              CLEAN — CR=0 on docs/HARVEST_HANDOFF.md, tests/test_schemas.py, the fixture, this report
CRITERIA:
  D1 MET — §4.1 Hence sentence now states accepted == (confidence >= 0.75 AND mechanical-pass), veto-at-gate keeps pass-to-architect (rule d); +5/-2 confined to the sentence; definition 242-248 intact
  D2 MET — pin asserts accepted is (gate and mechanical_pass) over per-record pairs; mutation F2c (drop conjunct) FAILS AssertionError REQ-2026-12-12-003; old sweep preserved, +55/-4, strengthening documented
  D3 MET — tests/fixtures/valid_attempt_record_mechanical_fail.json: conf 1.0, accepted false, outcome pass-to-architect, approvals [], validates vs fenced schema (no new fields); pinned by new test_mechanical_fail_record_fixture_validates
  D4 MET — 116 passed / pyflakes 0 / schemas compile / porcelain = 2M+1 fixture+report / fenced diff empty / CR 0-0-0 / falsification at 2d956a5: F1 old rule + F2a fixture-new + F2c mutation, worktree removed
FILES_CHANGED:
  - docs/HARVEST_HANDOFF.md — §4.1 verdict-triple "Hence" sentence reworded (conjunct restored; veto/routing stated; pin referenced)
  - tests/test_schemas.py — canonical pin updated to accepted == (confidence>=gate AND mechanical_pass) with per-record modeling + mechanical-fail witness; fixture loaded into _all_valid_records(); +1 validation test
  - tests/fixtures/valid_attempt_record_mechanical_fail.json — NEW schema-valid mechanical-veto record (REQ-2026-12-12-003)
  - qa_qc/reports/CA-DOC-1_iter1_coder.md — this report
TESTS_ADDED: 1
APPROACH:
  Reworded only the §4.1 "Hence" sentence to the conjunction the preceding definition already carries, per the CA-LOOP-1 ruling (accepted = veto, outcome = rule-d routing). Added a schema-valid mechanical-fail fixture (three deterministic criteria all satisfied -> confidence 1.0, accepted false, outcome pass-to-architect, approved_datasets [], no architect_decision) and loaded it into _all_valid_records() so every semantic rule now sweeps it. Rewrote the canonical pin to iterate (record, mechanical_pass) pairs — clean fixtures True, fixture False — preserving the old clean-fixture sweep and boundary asserts verbatim, adding witness asserts that the confidence-only rule is falsified on the veto record. Falsified in a disposable 2d956a5 worktree: the old pin's loop fails on the new fixture for the right reason, the fixture is inert at base, the updated module errors without the (new) fixture, and dropping the conjunct from the pin fails at test_schemas.py:728; worktree removed, task tree never mutated. No code or schema file touched.
DEVIATIONS: NONE
RISKS_FOR_AUDITOR:
  - Adding the fixture to _all_valid_records() extends 9 pre-existing semantic loops — confirm this is the intended strengthening, not scope drift
  - No prose-pin test guards the reworded sentence (D1 asks for the reword + pin reference only) — decide whether one is wanted
  - Fixture omits min_test_pass_rate deliberately (live rule-(c) pin would force satisfied:false and cap confidence at 0.75); confirm acceptable vs D3's "1.0 all criteria satisfied" exemplar
VERDICT: DONE
=== END RETURN ===
```


---

## 4. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain
git diff 2d956a5 --stat -- corpus_architect schemas   # must be EMPTY (fenced)
```

Expected: **116 passed** (115 + 1; the canonical pin strengthened); pyflakes 0;
schemas compile; scope = 2 modified + fixture + report; corpus_architect + schemas
diff EMPTY; CR=0.

**Architect-observed (compare, do not trust):** 116 passed (17 s); pyflakes 0;
the mechanical-fail fixture schema-valid (conf 1.0, accepted False, outcome
pass-to-architect, approvals []); the §4.1 "Hence" sentence (250-254) states
accepted == (confidence>=0.75 AND mechanical-pass) + the veto-at-gate case +
rule-d routing, definition 242-248 intact; code/schemas diff empty; CR=0.

---

## 5. Firsthand requirements

1. **D1 sentence:** read §4.1 242-254 — the conjunct restored, the mechanically-
   failed-at-gate case stated (accepted=false, outcome=pass-to-architect), rule d
   routes on confidence alone, the pin referenced; the preceding definition
   intact; no other §4.1 change.
2. **D2 pin strengthened:** `test_accepted_equals_the_gate_judgement` asserts
   accepted == (confidence>=0.75 AND mechanical_pass) over per-record pairs; the
   mechanical-fail witness (conf>=0.75, accepted=false) is exercised; YOUR
   mutation (drop the mechanical conjunct) FAILS the pin; the old clean-fixture
   sweep + boundary asserts preserved.
3. **D3 fixture:** the mechanical-fail record validates against the fenced schema
   (no new fields); conf 1.0, accepted false, outcome pass-to-architect,
   approvals []; coherent with all 9 semantic loops now sweeping it (coverage,
   arithmetic, routing, rule-c vacuous, submit coupling, etc.).
4. **D4 battery + falsification:** 116 green; worktree at 2d956a5 — the old pin
   fails on the new fixture (right reason), the fixture is inert at base, the
   conjunct-drop mutation fails; removed.
5. **No regression / scope:** the 9 semantic loops sweep the fixture green; the
   115 prior tests unweakened (the canonical pin UPDATED/strengthened, not
   weakened); corpus_architect + schemas + all other files byte-identical; the
   three flags as adjudicated.
6. **Truthfulness:** the reworded sentence matches the code (evaluate.mechanical_pass
   + loop.py accepted formula); no false clause; CR=0.

---

## 6. Verdict rules

FAIL if any D criterion unmet, the pin not strengthened (the conjunct-drop
mutation survives), the fixture schema-invalid, any regression, code/schemas
touched, scope drift, a false sentence, EOL broken, or overclaim. PASS only when
all clean. Non-blocking → FLAGS_FOR_AUDITOR.

---

## 7. Return contract

Write `qa_qc/reports/CA-DOC-1_iter1_qa.md`; end it and your chat reply with the
identical block:

```
=== HANDOFF RETURN ===
TASK: CA-DOC-1 — §4.1 verdict-triple doc + canonical-pin reconciliation
ROLE: QAQC
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 2d956a5
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-DOC-1_iter1_qa.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  D1 .. D4          MET | UNMET — <one-line evidence each>
FIRSTHAND:
  - <item 1..6>     PASS | FAIL | NOT RUN — <one-line result>
FLAGS_FOR_AUDITOR:
  - <judgment call>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: PASS | FAIL
=== END RETURN ===
```

Observed values only; FAIL requires numbered FAILURES.
