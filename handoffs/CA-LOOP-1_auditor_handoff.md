# Auditor Handoff — `CA-LOOP-1` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-12 by the Architect (session model, alibaba-token-plan/qwen4-max)
> **Repo:** `C:\Git\Corpus Architect` (base `6a39d8c`)
> **Reference (READ-ONLY):** `C:\Git\Dataset Harvester` @ `aa8ba9a` — untouched.
> **Precondition:** QAQC verdict is **PASS** (`qa_qc/reports/CA-LOOP-1_iter1_qa.md`).
> **Task:** the CA CLI-wrapper v1 — the intelligence layer's first implementation.

---

## 1. Your role

You are the **AUDITOR** — the final judgment gate, read-only. QAQC verified
P1–P12 firsthand (100 independent checks, an independent fake harvester, 7/7
mutations caught, the on-disk attempt record schema-valid, the four-invocation
rail, the real-harvester config/tombstone checks). Your job: the judgment layer —
architecture coherence, v1 scope fidelity, the ten flags, and the design nuances
that shape v2.

- No edits to any task file. Write only `qa_qc/reports/CA-LOOP-1_iter1_audit.md`
  + evidence scripts under `qa_qc/reports/`.
- Harvester repo READ-ONLY (verify untouched); tests offline.

**Roster:** coder Qwen3.8 Flash / QAQC MiniMax M3.1 Flash / auditor you,
DeepSeek V4.1 Flash — three families; the architect (Qwen4 Max) shares the
coder's family, so this gate is not absorbed.

---

## 2. Inputs

**Task:** CA CLI-wrapper v1 (the deterministic loop). Contract:
`handoffs/CA-LOOP-1_coder_handoff.md` (P1–P12, D1–D6). Design:
`docs/DESIGN_CLI_WRAPPER_V1.md` (owner-confirmed). Reports: coder
`qa_qc/reports/CA-LOOP-1_iter1_coder.md`; QAQC `..._iter1_qa.md` (PASS, 10 flags).

**Changed files:** `git diff 6a39d8c` — new `corpus_architect/` (9 modules),
`tests/test_cli_wrapper.py` (52 tests); modified `pyproject.toml`, `ci.yml`,
`schemas/harvest_request.schema.json` (python_io_exec enum), `tests/test_schemas.py`
(+2). Handoff diffs = issue commits.

**Architect adjudications on record (do not re-litigate; flag with evidence if
you disagree):** the three deviations ACCEPTED — (1) open/clear carry --config
(verified rc 0 against the real guard; tombstone in the attempt state DB);
(2) single invocation object (decisive harvest call, matches §6 example) +
invocations.json rail sidecar (schema NOT bent); (3) confidence ≥0.75 + mechanical
BLOCKED → outcome pass-to-architect, accepted=false (faithful to rule d
unconditional + the verdict triple). run exit 0 when the record persists (incl.
blocked), exit 1 only operator errors.

---

## 3. Review dimensions

1. **Architecture coherence.** The package split (request/configgen/runner/
   evaluate/loop/cli) maps to the design §3 steps; the wrapper NEVER imports the
   harvester (subprocess only); the four-invocation rail respects the one-action
   guard; full-match ids; generated configs use exactly the accepted keys
   (verified against the real validate_config). State ownership (§9a): request
   state in CA, tombstone in HV. Is the v1 surface firm for v2 to build on?
2. **v1 scope fidelity.** The deterministic loop only (criteria → confidence →
   routing → record); semantic judgement/refine planning/feedback deferred to v2
   (the owner's submit|return-for-archival is the deeper call). D1 conservative
   approvals, D3 llm config, D4 single attempt, D5 retry, D6 mechanical-pass —
   all as owner-confirmed.
3. **The ten QAQC flags — rule on each, especially:**
   (a) **deviation-3 nuance + §4.1 doc tension:** "accepted == (confidence >=
       0.75) on every well-formed record" is literally false for a mechanically-
       failed record (accepted=false at ≥0.75). Should mechanical BLOCKED force
       outcome=blocked (contradicting rule d), or is the verdict-triple split
       (accepted carries the mechanical veto, outcome the confidence routing)
       correct? A v2 doc/rule reconciliation — rule on the intended semantics.
   (b) verdict.reason double-counts view failures (top-level total + per-category
       lists) — cosmetic, the verdict unaffected.
   (c) **providers derived only from duplicate_sources** (skipped-duplicate
       providers) — semantically narrow for require_providers (a provider with
       no skipped duplicates wouldn't appear). Handoff P6/P7 prescribed this;
       judge whether it's a v1 limitation to carry or a defect.
   (d) "harvest exit 0 with no manifest" → blocked (terminal, tombstone cleared),
       contract silent, untested — v2 pin.
   (e) hard-coded harvester reference path in the test (silently skips off-box) —
       env-overridable suggested.
   (f) package.staging_dir convention path (no existence probe); argv[0] absolute
       sys.executable; workspace paths CWD-relative.
   (g) LICENSE 201 PRE-EXISTING CR bytes (not this task; task files CR=0).
   (h) console-script UNVERIFIED now CLOSED (isolated venv).
4. **Security/operational posture.** Subprocess-only invocation; the wrapper
   writes only under the attempt workspace + CA state; no network in tests; the
   tombstone lifecycle correct (clear terminal, open request-more); exit-2 never
   a verdict.
5. **Test adequacy.** 52 offline tests + QAQC's 100 checks + 7 mutations; the
   reference-tree test executes locally (CI-only skipif). Any load-bearing v1
   surface unpinned (the exit-0-no-manifest branch)?
6. **Coherence for v2 / EXEC-1C.** The recorded attempt + lessons_learned +
   invocations rail give v2 (semantic judgement, refine planning, feedback) a
   firm base. The min_test_pass_rate io_exec path ties to EXEC-1B; EXEC-1C
   (strong isolation) downstream.

---

## 4. Verdict rules

REJECT only for material problems: a guard bypass, a schema-invalid record, a
false canonical sentence in CODE (the §4.1 doc tension is a design-record matter,
not a code defect), a weakened test, a behavior change beyond scope, a
load-bearing v1 test gap. Numbered REQUIRED-CHANGES. Taste/doc-reconciliation/
v2-carries → SUGGESTIONS with an owner. APPROVE means done to audit standard.

---

## 5. Return contract

Write `qa_qc/reports/CA-LOOP-1_iter1_audit.md`; end it and your chat reply with
the identical block:

```
=== HANDOFF RETURN ===
TASK: CA-LOOP-1 — CA CLI-wrapper v1 (the deterministic loop)
ROLE: AUDITOR
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 6a39d8c
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-LOOP-1_iter1_audit.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  schemas-compile:  PASS | FAIL
  cli-help:         PASS exit 0 | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  byte-identity:    CLEAN | VIOLATION <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  P1 .. P12         MET | UNMET — <one-line evidence each>
FINDINGS:
  1. [material|observation] <file:line> — <finding>
REQUIRED-CHANGES:   # only when VERDICT is REJECT
  1. <change> — <acceptance test>
SUGGESTIONS:
  - <suggestion> — <owner: architect | v2 | owner>
UNVERIFIED:
  - <claim> — ASSERTED (not executed)
VERDICT: APPROVE | REJECT
=== END RETURN ===
```

Observed values only; REJECT requires ≥1 REQUIRED-CHANGES.
