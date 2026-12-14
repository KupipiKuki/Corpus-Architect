# Coder Handoff — `CA-V2-REFINE` (iteration 1)

> **Execution mode:** MODE_A_REPO_ACCESS
> **Issued:** 2026-12-14 by the Architect (session model, `opencode-go/deepseek-v4.1-flash`)
> **Repo:** `C:\Git\Corpus Architect` (base `86e00d2`, baseline **281 passed**, version 0.5.0)
> **Working tree at issue:** CLEAN
> **Authority:** owner decisions confirmed 2026-12-14 — **deterministic rule table**;
> **tightening-only** triggers (refine only where a schema-expressible tightening
> exists; too-few-rows and missing-provider route `request-more` because source
> changes are R1-deferred); **CA-side attempt cap 3**. Plus the earlier D4
> (CA proposes, owner approves, caller re-invokes — never auto-loops) and R1/R2.

---

## 1. Your role

You are the **CODER**. Implement the refine route: a deterministic, schema-legal
`refine_proposal` on a below-gate verdict when a tightening-only rule applies,
`request-more` otherwise, and a terminal cap at 3 refine attempts. Add unit and
loop-integration tests. Do not change the schema, the judge, or the harness. An
independent QAQC pass follows.

Rules: schema FENCED (`schemas/` byte-identical); no docs/fixtures/README/LICENSE
change; no new dependency; no commits; UTF-8/LF (CR=0); tests offline; harvester
READ-ONLY.

---

## 2. Owner decisions (binding)

- **Generator:** deterministic rule table — no LLM, no egress, no cost.
- **Tightening-only:** refine only when the rule table yields a schema-expressible
  tightening. `min_new_rows` (too few rows) → `request-more` (deeper), NO proposal.
  `require_providers` (missing provider) → `request-more`, NO proposal (a source
  change is R1-deferred). `max_dup_ratio` and `min_test_pass_rate` are the two
  refine triggers.
- **Cap:** `REFINE_MAX_ATTEMPTS = 3` refine proposals maximum. A below-gate verdict
  on an attempt **greater than 3** is terminal (`exhausted`, reason names the cap),
  with no proposal.
- **D4:** the CA emits the proposal and stops; the owner approves the refined
  request and the caller re-invokes. Never auto-loop.

---

## 3. Acceptance criteria (verbatim)

> **R1 — deterministic proposal rule table.** New `corpus_architect/refine.py` with
> `REFINE_MAX_ATTEMPTS = 3` and
> `propose_refinement(request, criteria_results) -> dict | None`. It returns a
> schema-legal `refine_proposal` or `None`. Rules, in this fixed priority order:
> 1. **max_dup_ratio** failed (any) AND `request["shape"]["seq_len"] >= 2` →
>    `proposed_shape = {"seq_len": max(1, seq_len // 2)}`; `based_on_criteria` =
>    the failed `max_dup_ratio` criterion ids; rationale non-empty, naming the
>    failure evidence and the old→new seq_len.
> 2. Else **min_test_pass_rate** failed (any) AND the current verifier is in
>    `{"python_io_exec" → "python_ast_exec", "python_ast_exec" → "python_io_exec"}`
>    → `proposed_shape = {"verifier": <swap>}`; `based_on_criteria` = the failed
>    `min_test_pass_rate` ids; rationale non-empty naming the evidence and the swap.
> 3. Else → `None` (covers `min_new_rows`, `require_providers`, a dup failure when
>    `seq_len == 1`, and any non-swappable verifier).
> The returned object has exactly `rationale`, `based_on_criteria`, and one of
> `proposed_shape`; never `proposed_search` (no query invention). It must validate
> as the `refine_proposal` of `schemas/attempt_record.schema.json`.
>
> **R2 — routing.** In `loop.py`, below the gate and not source-exhausted:
> - `dirs.attempt > REFINE_MAX_ATTEMPTS` → `outcome = "exhausted"`, reason clearly
>   names the attempt cap (not source exhaustion), no `refine_proposal`;
> - else `propose_refinement(...)` returns a proposal → `outcome = "refine"`, the
>   record carries top-level `refine_proposal`, reason names the tightening;
> - else → `outcome = "request-more"`, no `refine_proposal`, reason says no
>   expressible tightening (tightening-only).
> The `pass-to-architect` (≥ gate) and source-`exhausted` branches are unchanged
> and keep precedence. `refine` and `request-more` stay NON-terminal (tombstone
> left open); the cap `exhausted` is terminal (tombstone cleared). The judge still
> never influences routing: a judge score must not change the refine decision.
>
> **R3 — lessons.** `lessons_learned.jsonl` keeps every existing key. On a
> below-gate outcome add a `"refine"` block:
> `{"proposed": bool, "rationale": <str|null>, "reason": <str|null>}` where
> `reason` names why no proposal was made (cap / no expressible tightening /
> source exhausted) and is `null` when a proposal was made. The record is the
> authoritative carrier; lessons is the summary (R2: the skip reason is recorded).
>
> **R4 — tests.** New `tests/test_refine.py` (pure): the five rule outcomes above;
> `based_on_criteria` ids and order; the proposal validates under the attempt
> schema; the cap constant; a multi-failure priority case. Add loop tests in
> `tests/test_cli_wrapper.py`: below-gate dup → `refine` + a persisted, schema-valid
> `refine_proposal` + tombstone open; below-gate too-few-rows → `request-more`, no
> proposal, lessons reason; attempt 4 below gate → terminal `exhausted` + tombstone
> cleared; a judge score 0.0/1.0 does not change the refine/request-more/cap
> decision. Falsification on copies: (a) make the rule table always propose → the
> `None` cases go red; (b) remove the cap → the cap test goes red; (c) attach
> `refine_proposal` with a non-refine outcome → the protocol-rule pin goes red.
>
> **R5 — protocol + fences.** The emitted `qaqc_protocol.md` gains a truthful
> below-gate line: deterministic tightening-only refine (attempt cap 3) or
> request-more; the owner approves before re-invocation (D4). `schemas/`, `docs/`,
> fixtures, README, LICENSE, `evaluate.py`, `runner.py`, `configgen.py`,
> `request.py`, `judge.py` byte-identical; harvester UNTOUCHED; no new dependency;
> **281 prior tests green**; pyflakes 0; both schemas compile; CR=0; version
> **`0.6.0`** in both literals with the drift pin green.

---

## 4. Binding context

- `loop.py` routing (~:240-261): the gate, `source_exhaustion`, then request-more.
  Insert the cap and the proposal between source-exhaustion and request-more.
- `TERMINAL_OUTCOMES` (`loop.py:41`) already includes `exhausted`; `refine` stays
  non-terminal.
- The record is built at ~:288; add `refine_proposal` conditionally (only when
  `outcome == "refine"`) after `suitability_review`, before `outcome`. The schema's
  protocol rule (proposal ⇒ outcome refine) is test/reader-side, so a mistake here
  is a schema-valid but protocol-illegal record — pin it.
- `criteria_results` entries carry `criterion_id`, `satisfied`, `evidence`; the
  check type is `request["criteria"][i]["check"]["type"]`. Build a map id→check
  type; do not trust `evidence` parsing.
- Criterion ids are `^C-[0-9]{2,}$` (request schema), so `based_on_criteria` is
  schema-legal by construction.
- `proposed_shape` is `additionalProperties:false` with `modality`/`seq_len`/
  `verifier` and `minProperties:1`; emit only the changed field(s).
- The judge (`judge.review_attempt`) runs before routing; it is advisory and must
  not be consulted by `propose_refinement`.
- Existing refine fixtures: `tests/fixtures/valid_attempt_record_refine_proposal.json`
  and the schema's `refine_proposal` (:158-199). Do not edit them.

---

## 5. Expected file set

- New: `corpus_architect/refine.py`, `tests/test_refine.py`,
  `qa_qc/reports/CA-V2-REFINE_iter1_coder.md`.
- Modified: `corpus_architect/loop.py` (routing + record + protocol + lessons),
  `tests/test_cli_wrapper.py`, `pyproject.toml` and `corpus_architect/__init__.py`
  (0.6.0).
- Fenced byte-identical: `schemas/`, `docs/`, `tests/fixtures/`, README, LICENSE,
  dotfiles, `.github/`, `qa_qc/cycle_log.md`, `evaluate.py`, `runner.py`,
  `configgen.py`, `request.py`, `judge.py`, and the harvester repo.

---

## 6. Mandatory battery

```powershell
python -m pytest tests -q
python -m pyflakes corpus_architect tests
python -m corpus_architect --version
python -c "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8'))) for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']]; print('schemas compile')"
git status --porcelain -uall
git -C "C:\Git\Dataset Harvester" status --porcelain
git diff 86e00d2 -- schemas docs tests/fixtures README.md LICENSE corpus_architect/evaluate.py corpus_architect/runner.py corpus_architect/configgen.py corpus_architect/request.py corpus_architect/judge.py
```

Plus the three R4 mutants on copies, the CR byte scan, and a schema validation of the
proposed `refine_proposal` inside a real persisted record.

---

## 7. Return contract

Leave the tree dirty. Write `qa_qc/reports/CA-V2-REFINE_iter1_coder.md` and end it
and your chat reply with:

```
=== HANDOFF RETURN ===
TASK: CA-V2-REFINE — deterministic tightening-only refine route
ROLE: CODER
ITERATION: 1
MODE: A (repo access)
BASE_COMMIT: 86e00d2
HEAD_AT_RETURN: <git rev-parse --short HEAD>
TREE_AT_RETURN: <n> modified, <n> untracked
REPORT_PATH: qa_qc/reports/CA-V2-REFINE_iter1_coder.md
BATTERY:
  pytest:           PASS <n> passed | FAIL
  pyflakes:         PASS exit 0 | FAIL
  version:          PASS corpus-architect 0.6.0 | FAIL
  schemas-compile:  PASS | FAIL
  schema-fenced:    PASS byte-identical | FAIL
  harvester-untouched: PASS clean | FAIL
  scope:            CLEAN | DRIFT <paths>
  eol:              CLEAN | VIOLATION <paths>
CRITERIA:
  R1 .. R5          MET | UNMET — <one-line evidence each>
NEW_TESTS:
  - <test id> — <what it pins>
FILES_CHANGED:
  - <path> — <what changed>
MUTANTS:
  - (a) always-propose — KILLED by <test> | SURVIVED
  - (b) no cap — KILLED by <test> | SURVIVED
  - (c) proposal on non-refine outcome — KILLED by <test> | SURVIVED
DEVIATIONS: NONE | <one line each>
VERDICT: DONE | BLOCKED | NEEDS-DECISION
=== END RETURN ===
```
