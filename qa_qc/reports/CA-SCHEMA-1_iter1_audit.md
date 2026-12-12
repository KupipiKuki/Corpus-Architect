# Audit Report — CA-SCHEMA-1 (iterations 1–2, AUDITOR)

> **Role:** AUDITOR — final judgment gate, read-only (wrote only this report and
> evidence under `qa_qc/reports/CA-SCHEMA-1_audit_evidence/`; no task file touched,
> no commit). **Model:** DeepSeek V4.1 Flash (mistral) — third family, disjoint from
> coder (Qwen3.8 Flash) and QAQC (MiniMax M3.1 Flash); the architect (Qwen4 Max)
> shares a family with the coder, hence this gate. **Mode:** A (repo access).
> **Issued:** 2026-12-11. **Repo:** `C:\Git\Corpus Architect`.
> **BASE_COMMIT:** `b8f8474`. **HEAD at audit:** `6205227` (handoff issue commits only).
> **Precondition met:** QAQC iteration 2 verdict PASS (`..._iter2_qa.md`).

Audit task summary: schemas now carry the owner-decided confidence gate — `criteria`
(four closed check shapes incl. reserved `min_test_pass_rate`) required in
`harvest_request`; `confidence`/`criteria_results`/`approved_datasets` required in the
`attempt_record` verdict, `outcome` gains `pass-to-architect`, optional
`architect_decision` (`submit` | `return-for-archival`); dated owner-decision records in
`CONTRACT.md` §9/§9b/§9c/§9d; protocol rules (a)–(f) in `HARVEST_HANDOFF.md` §4.1;
47 tests; minimal pyproject + CI + .gitignore.

---

## 1. Firsthand battery (observed values, run by me)

```text
$ python -m pytest tests -q
...............................................                          [100%]
47 passed in 0.36s                                         (exit 0)

$ python -m pyflakes tests                                 (silent, exit 0)

$ python -c "...check_schema both schemas...; print('schemas compile')"
schemas compile                                            (exit 0)
```

- **Scope (task tree):** 4 modified (`docs/CONTRACT.md`, `docs/HARVEST_HANDOFF.md`,
  both schemas) + the declared new set. All `?? qa_qc/reports/**` noise is prior
  evidence sandboxes, not task files. No scope drift from S9/iter-2 §4.
- **Byte-identity:** `git diff --stat b8f8474 -- README.md LICENSE .gitattributes`
  -> empty (CLEAN).
- **EOL:** CR=0 in all 9 new/modified text files (UTF-8).
- **Harvester repo:** `git -C "C:\Git\Dataset Harvester" status --porcelain` -> 0 dirty
  lines; HEAD `4342841`. Owner-decision provenance (`## OWNER DECISION - the two 8.1
  blockers resolved... - 2026-12-11`, Decision 1) re-read read-only and matches
  `CONTRACT.md` §9d verbatim in substance — not an invented decision. Decision 1
  explicitly says *"Criteria are supplied with the requirement and recorded in the
  request"*, corroborating S1's required `criteria`.

---

## 2. Verdict logic applied

Per handoff §4, REJECT only for material problems: a semantically wrong gate rule; a
false canonical sentence; an assessment presented as an owner decision; an invariant
weakened; a load-bearing test gap; scope/fence violations. Taste-only items go under
SUGGESTIONS.

The task's centerpiece is the confidence gate (owner decision 1): *≥ 0.75 → pass to
the primary architect → submit | return-for-archival; below → refine or request more.*
The delivery implements exactly this for the routes it names. **However**, the
`outcome` enum retains a sixth value, `accept` (the legacy "met"/downstream terminal),
which decision 1 does **not** mention and which the delivery routes **nowhere**:
neither schema nor doc nor test says what confidence may accompany `accept`. I
verified the consequence firsthand (§4, Finding 1): a record with `confidence: 1.0`
and `outcome: "accept"` is schema-legal and passes the entire 47-test suite, and no
doc sentence forbids it — so an implementer can accept data **at or above the gate
without ever involving the primary architect**, defeating the owner rule the task
exists to encode. This is a load-bearing semantic gap and a test gap on a
load-bearing rule → **REJECT**.

---

## 3. Per-criterion (S1–S10) and prior-item status

| Item | Status | Evidence |
|---|---|---|
| **S1** request `criteria` required, 4 closed shapes | **MET** | schema diff: `criteria` in top `required`; `minItems:1`; item `additionalProperties:false`, `required ["id","description","check"]`; `id ^C-[0-9]{2,}$`; 4-branch `oneOf` (min_new_rows int≥0, max_dup_ratio 0..1, require_providers minItems 1, min_test_pass_rate 0..1), each closed+required. Falsified: dropping the `min_test_pass_rate` shape -> suite errors (fixture uses it). Diff purely additive. |
| **S2** verdict trio / outcome / architect_decision | **MET** | `verdict.required` += confidence, criteria_results, approved_datasets; confidence 0..1; criteria_results minItems 1 closed items; approved_datasets pattern verbatim S2, empty allowed; outcome enum += `pass-to-architect`; architect_decision closed, enum `submit|return-for-archival`. Negatives reject range ends, missing required, extra keys. |
| **S3** CONTRACT.md dated records, history preserved | **MET** | §9 item 3 RESOLVED 2026-12-11; §9b marker + dated decision; §9c option 2 adopted (EXEC-1 queued); new §9d. Base "still open" prose retained; §9b marker extended over the now-false sentence + table (iter-2 RC4b), history preserved. Owner provenance verified read-only. |
| **S4** HARVEST_HANDOFF.md updated | **MET** | §2 example carries `criteria`, one query; §4 acceptance-vs-criteria stated; §4.1 evaluation/confidence/gate/per-dataset; §6 example concrete and machine-validated (doc-pin tests extract the real fences — verified: `//` inside strings survive my replication of `_strip_jsonc`; both blocks parse). |
| **S5** rules (a)–(f) documented | **MET** | §4.1 lists (a)–(f) + accurate sentence that (a),(b),(d),(e) and the (f) precondition are protocol, only (f)'s vocabulary schema-expressed (schema has zero `if/then/allOf/oneOf/anyOf/dependentSchemas` keys — verified). |
| **S6** tests + fixtures, ≥10 negatives, semantics | **MET (structure); gap on rule-(d) exhaustiveness** | 47 tests = 8 positive + 2 doc + 24 keyword/path-anchored negatives + 13 semantic. 24 negatives non-vacuous (spot-checked; QAQC re-verified all). Below-gate fixture wired through `_all_valid_records()`. **Gap:** `accept` ungoverned (Finding 1); rule-(d) prose unpinned (Finding 2, carried). |
| **S7** pyproject | **MET** | name corpus-architect, `requires-python>=3.11`, `dependencies=[]`, dev extra pytest/jsonschema/pyflakes, setuptools, `packages=[]`. |
| **S8** CI | **MET (GHA execution ASSERTED)** | single `validate` job, ubuntu-latest, Python 3.14, install -> pyflakes -> pytest. Not run on a GitHub runner (no push). |
| **S9** scope + EOL | **MET** | declared set only; README/LICENSE/.gitattributes byte-identical; CR=0 x9; harvester 0 dirty. |
| **S10** battery | **MET** | 47 passed / pyflakes 0 / compile OK (my run). |
| **FAILURE 1** (iter-1 rule-d conflict) | **CLOSED** | "regardless of confidence" = 0 hits; §4.1 block/prose/bullet state one rule; pin body byte-identical to iter-1 (now exercises both branches). |
| **FAILURE 2** (iter-1 below-gate dead branch) | **CLOSED** | below-gate fixture (conf 0.5=2/4, outcome refine) in `_all_valid_records`; my M6-class copy mutation CAUGHT (1 failed). |
| **RC3** (return-for-archival) | **CLOSED** | enum pin reads schema enum; variant validates through schema; my M8-class copy mutation CAUGHT (2 failed). |
| **RC4** (three wording fixes) | **CLOSED** | §6 companion wording true; §9b marker covers sentence+table; §4.1 enumeration includes (d)+(f)-precondition. Verified accurate vs schema. |
| **RC5** (.gitignore) | **CLOSED** | four patterns; post-run status shows no .pyc noise. |

---

## 4. Findings

### [material] F1 — `outcome: "accept"` is an ungoverned escape from the gate

- `schemas/attempt_record.schema.json` (outcome enum `["accept","refine","request-more","exhausted","blocked","pass-to-architect"]`): `accept` is legal at **any** confidence.
- `docs/HARVEST_HANDOFF.md:198-203,226-228` (rule (d)) routes **only** `pass-to-architect` at ≥0.75 and `refine`/`request-more` + terminal routes below; `accept` is not mentioned.
- `docs/CONTRACT.md:92-95` (§4.5) still defines `accept` as the "met" outcome ("Repeat until met"), and the legacy enum annotation at `HARVEST_HANDOFF.md:350` lists `accept` first.
- `tests/test_schemas.py:270-276` (`test_gate_routes_records`) would reject `accept` **if** a record with outcome `accept` were in `_all_valid_records()` — but none is, and no negative test pins accept-at-gate. My probes: `confidence 1.0 + outcome "accept"` -> schema-valid, suite green; `confidence 0.5 + outcome "accept"` -> schema-valid (below-branch of the pin is the only place it would fail, and it never sees it). Mutating the pin's below-set to add `"accept"` was NOT CAUGHT.
- **Consequence:** an implementer may record `accept` at confidence 1.0 and route data downstream without the primary architect ever ruling — exactly the bypass the owner's gate prevents. The delivery's prose ("the route *to* `pass-to-architect` is unconditional", `HARVEST_HANDOFF.md:205`) is scope-true but leaves `accept` as an undocumented legal alternative; it is *silence*, not a false sentence, so it is a semantic/test gap rather than a contradicted canonical line — but on the load-bearing rule.
- **REQUIRED CHANGE 1** (below).

### [material] F2 — rule (d)'s normative prose is unpinned (carried QAQC flag 2 now bites)

- `docs/HARVEST_HANDOFF.md:205-209` and `:226-228` are the normative rule-(d) statements; the only enforcement (`test_gate_routes_records`) reads the fenced §6 example and the fixtures, **never** the prose. My mutation restoring `**below the gate** ...` -> `**regardless of confidence** ...` was **NOT CAUGHT** (47 passed). The iter-1 FAILURE 1 was precisely this class (doc vs pin divergence); iter-2 closed the *current* text but not the *drift vector*. QAQC accepted it as a carry; I rule it material **because it re-arms the exact defect that failed iteration 1** on a doc-only edit.
- **REQUIRED CHANGE 2** (below): pin the rule-(d) normative prose (assert the canonical sentence set in §4.1 matches the enum/pin, or a token check that the inverse phrase is absent), so a doc-only edit that reintroduces a contradictory route fails the suite.

### [observation] F3 — `approved_datasets: []` at ≥0.75 + `submit` is schema-legal but incoherent
- `schemas/attempt_record.schema.json` approved_datasets has no `minItems`; `docs/HARVEST_HANDOFF.md:229-232` rule (e) governs *membership*, not non-emptiness on a `submit` ruling. `>=0.75 & submit & []` passes schema+suite. `[]` is coherent only for `return-for-archival`. Not a false sentence; a protocol coupling EXEC-1/implementers should state. Suggest documenting "a `submit` ruling names ≥1 approved dataset; `[]` is meaningful only with `return-for-archival`". Owner: future task (or a one-line doc note).

### [observation] F4 — `accepted` vs `confidence` vs `outcome` triple is undocumented
- Both valid fixtures happen to satisfy `accepted == (confidence >= gate)`, but nothing states the relationship. `accepted` historically means the LLM schema verdict (`CONTRACT.md:232`), not the gate. An implementer could set `accepted` independently. Suggest one sentence in §4.1 defining the triple (e.g. "`accepted` reflects the protocol/LLM verdict; `outcome` reflects gate routing; `confidence` is the measure"). Owner: architect (clarity) / future task.

### [observation] F5 — QAQC flag 1: test-comment provenance is loose
- `tests/test_schemas.py:295` "option B, owner ruling 2026-12-11": the option-B *scoping* is the architect's adjudication of the owner rule, not a fresh owner decision. Defensible; prefer "architect adjudication of the owner rule". No canonical sentence affected. Owner: architect (taste).

### [observation] F6 — minor: below-gate fixture `acceptance` duplicates `criteria` exactly
- `tests/fixtures/valid_attempt_record_below_gate.json:38-42` vs `:43-64`: identical thresholds (250/0.5/huggingface+kaggle). Carried QAQC flag 4; "criteria authoritative" by design, so coherent, but the example invites the reader to assume they must match. Owner: future task.

### [observation] F7 — CI on ubuntu-latest ASSERTED, not executed
- No push; steps replayed locally (iter-1 clean venv). Unchanged this iteration. Not blocking.

---

## 5. Dispositions on QAQC iteration-2 flags

1. (test comment provenance) — upheld as observation F5, non-blocking.
2. (rule (d) triple-stated, doc unpinned) — **upgraded to material F2 / RC2** on the ground that it re-arms the iter-1 failure class.
3. (rule (e) membership not machine-checkable) — accepted carry; the record carries no package dataset list (design constraint), spelling half pinned. Not this task's defect.
4. (acceptance/criteria duplication) — observation F6, accepted carry.
5. (approved_datasets pattern limits) — S2-verbatim, correct as specified; future schema-version call. Accepted.
6. (GHA ASSERTED) — observation F7.
7. (iter-1 probe literals stale) — evidence frozen correctly; no task-file consequence. Accepted.
8. (diff-stat chronology) — not an overclaim; confirmed. Accepted.

---

## 6. Things the delivery gets right (for the record)

- Option-B fidelity is exact **for the routes it names**: unconditional `pass-to-architect`
  at ≥0.75, terminal only below; the pin enforces both branches (M6/M7 covered).
- Purely additive schema change; old-style documents rejected (falsification both ways
  re-verified by QAQC and implied by my negative sweep).
- Doc examples are genuinely extracted and validated (not fixture copies) — `_strip_jsonc`
  is sound on `//`-in-string; both fences parse.
- Reserved `min_test_pass_rate` can never silently pass (rule (c)): schema description +
  §4.1 + test (fixtures AND doc example) all agree; my C-04-satisfied mutations CAUGHT.
- Decision records are dated/attributed/history-preserving and match the harvester's
  owner entry verbatim in substance.
- The battery is robust: 12 of 14 of my independent mutations CAUGHT; the 2 uncaught are
  exactly F1 (untested outcome value) and F2 (doc-only rule-(d) edit).

---

## 7. Scope/fence result

CLEAN. No out-of-scope task-file edits; README/LICENSE/.gitattributes byte-identical;
CR=0 everywhere; harvester repo 0 dirty lines. The only blemish is the content gaps F1/F2,
not fence/scope.

---

## 8. Required changes

1. **F1 — govern `accept` under the gate.** Decide and enforce whether `accept` remains
   legal under option B. Preferred per owner decision 1: at confidence ≥ 0.75 the
   **only** legal outcomes are `pass-to-architect` (route to the primary architect);
   `accept` is either retired/aliased to `pass-to-architect` or explicitly documented as
   the post-`submit` terminal (only reachable via `architect_decision.decision == "submit"`
   + non-empty `approved_datasets`). Minimum bar regardless of choice: **document the
   rule and pin it.**
   *Acceptance test:* a valid record with `verdict.confidence >= 0.75` and
   `verdict.outcome = "accept"` must be **rejected** by a test (schema/semantic) **or**
   the doc must state `accept`'s exact legal conditions and a test must enforce them;
   mutating `test_gate_routes_records` to permit `accept` at ≥0.75 (or removing the new
   check) must fail the suite.

2. **F2 — pin rule (d)'s normative prose.** Add a test that reads
   `docs/HARVEST_HANDOFF.md` §4.1 and asserts the canonical rule-(d) statement is present
   **and** that no inverse phrase (e.g. "regardless of confidence") exists, so a doc-only
   edit that reintroduces a conflicting route fails the suite.
   *Acceptance test:* mutating §4.1 to restore "regardless of confidence" (or otherwise
   contradict the gate) makes the suite **fail**; the honest suite stays green.

---

## 9. Suggestions (owner)

- S-a: Define the `accepted` / `confidence` / `outcome` triple in §4.1 (F4) — owner: architect.
- S-b: State that a `submit` ruling names ≥1 dataset and `[]` is meaningful only with
  `return-for-archival` (F3) — owner: architect / future task.
- S-c: Re-word the `tests/test_schemas.py:295` comment to "architect adjudication of the
  owner rule" (F5) — owner: architect (taste).
- S-d: Consider making the below-gate fixture's `acceptance`/`criteria` thresholds differ
  to exercise genuine duality (F6) — owner: future task.

---

## 10. Handoff return

=== HANDOFF RETURN ===
TASK: CA-SCHEMA-1 — criteria/confidence/per-dataset-approval schemas + decision records
ROLE: AUDITOR
ITERATION: 2 (gate over iterations 1-2)
MODE: A (repo access)
BASE_COMMIT: b8f8474
HEAD_AT_RETURN: 6205227
TREE_AT_RETURN: 4 modified, 302 untracked (task tree is 4 modified + declared new set; the remainder are prior qa_qc evidence sandboxes, not task files)
REPORT_PATH: qa_qc/reports/CA-SCHEMA-1_iter1_audit.md
BATTERY:
  pytest:           PASS 47 passed (exit 0)
  pyflakes:         PASS exit 0
  schemas-compile:  PASS "schemas compile" exit 0
  scope:            CLEAN — declared set only; README/LICENSE/.gitattributes diff-empty
  byte-identity:    CLEAN — README.md, LICENSE, .gitattributes byte-identical to b8f8474
  eol:              CLEAN — CR=0 in 9/9 new/modified text files
CRITERIA:
  S1  MET — request criteria required, 4 closed oneOf shapes; drop-shape mutation caught
  S2  MET — verdict trio required, enum +pass-to-architect, optional architect_decision (submit|return-for-archival); negatives reject boundaries
  S3  MET — CONTRACT §9/§9b/§9c/§9d dated+attributed; history preserved; owner entry verified read-only in harvester cycle_log
  S4  MET — §2 criteria (one query), §4 acceptance-vs-criteria, §4.1 protocol, §6 example machine-validated (real fences extracted)
  S5  MET — rules (a)-(f) at §4.1 + accurate schema-expressibility note (schema has no conditional keywords)
  S6  MET (structure) — 47 tests, 24 keyword/path negatives, both gate branches, doc+fixture semantics; GAP: accept ungoverned (F1) + rule-(d) prose unpinned (F2)
  S7  MET — pyproject: packages=[], dependencies=[], dev extra pytest/jsonschema/pyflakes
  S8  MET (GHA ASSERTED) — single job, 3.14, install -> pyflakes -> pytest; no push
  S9  MET — scope/fence/EOL clean; harvester 0 dirty
  S10 MET — 47 passed / pyflakes 0 / compile OK
  FAILURE 1  CLOSED — one rule (d) in doc+pin; "regardless of confidence" 0 hits; pin exercises both branches
  FAILURE 2  CLOSED — below-gate fixture in _all_valid_records; my M6-class copy mutation CAUGHT (1 failed)
  RC3        CLOSED — schema-enum pin + return-for-archival variant; my M8-class copy mutation CAUGHT (2 failed)
  RC4        CLOSED — §6 companion wording true; §9b marker covers sentence+table; §4.1 enumeration accurate
  RC5        CLOSED — .gitignore four patterns; no .pyc noise post-run
FINDINGS:
  1. [material] schemas/attempt_record.schema.json (outcome enum) + docs/HARVEST_HANDOFF.md:198-228 — outcome "accept" is schema-legal at ANY confidence and routed by no rule; ≥0.75 + accept passes the whole suite -> bypasses the primary architect (owner rule)
  2. [material] docs/HARVEST_HANDOFF.md:205-209,226-228 — rule-(d) normative prose unpinned; restoring "regardless of confidence" is NOT CAUGHT (my mutation) -> re-arms the iter-1 FAILURE-1 class
  3. [observation] schema approved_datasets (no minItems) — >=0.75 & submit & [] schema-legal but only coherent for return-for-archival; rule (e) silent on non-emptiness
  4. [observation] tests/fixtures/* + docs — accepted/confidence/outcome triple undocumented (coincide in fixtures, not stated)
  5. [observation] tests/test_schemas.py:295 — "owner ruling" wording is architect adjudication, not owner decision
  6. [observation] tests/fixtures/valid_attempt_record_below_gate.json:38-64 — acceptance duplicates criteria thresholds exactly
  7. [observation] .github/workflows/ci.yml — GHA execution ASSERTED (no push)
REQUIRED-CHANGES:
  1. Govern outcome "accept" under the gate: at confidence >= 0.75 the only legal outcome must be pass-to-architect (retire/alias accept, or document+pin accept as post-submit only with non-empty approved_datasets) — acceptance: a >=0.75 + outcome "accept" record is rejected by a test OR accept's exact legal conditions are documented and enforced; mutating the permission back must fail the suite
  2. Pin rule (d)'s normative prose in docs/HARVEST_HANDOFF.md §4.1 — acceptance: restoring "regardless of confidence" (or any contradicting route) makes the suite fail; honest suite stays green
SUGGESTIONS:
  - Define the accepted/confidence/outcome triple in §4.1 — owner: architect
  - State submit implies >=1 approved dataset; [] is meaningful only with return-for-archival — owner: architect / future task
  - Reword tests/test_schemas.py:295 "owner ruling" -> "architect adjudication of the owner rule" — owner: architect
  - Vary acceptance vs criteria thresholds in the below-gate fixture — owner: future task
UNVERIFIED:
  - GitHub-hosted runner execution of .github/workflows/ci.yml — ASSERTED (not executed; no push)
  - ubuntu-latest pip install -e ".[dev]" on Python 3.14 — ASSERTED (win32 venv replay only, iter-1)
VERDICT: REJECT
=== END RETURN ===
