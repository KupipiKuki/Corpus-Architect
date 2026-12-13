# CA-V2-SCHEMA — AUDITOR report (iteration 1)

**Auditor:** GLM via `opencode-go/glm-5.4` · **Iteration:** 1 · **Mode:** A · 2026-12-13
**Base:** `a6fd3cb` · **HEAD at return:** `5fd016e` · **Tree:** 4 modified, 5 untracked
**Harvester:** `C:\Git\Dataset Harvester` (read-only; porcelain empty before and after).
**Precondition:** QAQC PASS, re-checked rather than trusted.

> **Persistence note:** the auditor's `write` tool was denied by the harness, so this
> report was persisted by the architect verbatim from the auditor's chat return.

## Battery

`pytest` 167 passed (50.19 s) · pyflakes exit 0 · `corpus-architect 0.3.0` ·
both schemas compile · schema diff `86/0`, `test_schemas.py` `230/0`, two version
literals `1/1` each · fixture blobs hash-equal to `a6fd3cb` (`3c21a48a…`,
`461ebdd1…`, `d49c3d5a…`, `1a43b460…`) · CR=0 in all six files · no stray
worktrees · harvester clean. Every architect-observed item reproduced.

## Criteria

| # | Verdict | Evidence |
|---|---|---|
| S1 | MET | 29 shape checks vs the handoff table (`attempt_record.schema.json:114-157`); six required keys in order; closed; no unnamed constraint; `sampled` pattern string-equal to `verdict.approved_datasets` |
| S2 | MET | `refine_proposal` (`:158-199`) closed; required `[rationale, based_on_criteria]`; `anyOf` exact; `proposed_shape` closed `minProperties: 1`; verifier enum list-equal to `harvest_request.shape.verifier` |
| S3 | MET | pure insertion `+86/-0`; all ten base properties unchanged; three fixtures hash-match base and validate; doc example and v1 records with neither field validate |
| S4 | MET | 33 new tests: 2 positives, 22 anchored negatives (each exactly one error at the expected keyword+path), 4 semantic pins with schema-legal counter-witnesses |
| S5 | MET | both literals `0.3.0` (one line each); `--version` prints `0.3.0`; no other version literal |
| S6 | MET | 167 passed; pyflakes 0; schemas compile; CR=0; harvester clean; no stray worktrees; falsification at base 31 failed / 70 passed, both base-passers load-bearing |
| S7 | MET | all fenced paths identical to base; `corpus_architect/` differs only in the version literal |

**Firsthand:** closures and `anyOf` reject every extra-key/misspelling probe; `proposed_shape: {}` satisfies `anyOf` and is rejected only by `minProperties: 1` (unpinned — finding 1); nulls rejected at `type`; pattern sources read from the harvester (`qualified_dataset_key` `:6509`, `VERIFIER_STRATEGIES` `:3776-3782`); top-level placement outside `verdict` is right (`HARVEST_HANDOFF.md:242-254` — the triple must not be read as one signal; `measured` is counters-only; `outcome` already a top-level sibling). Additivity: the writer (`loop.py:241-275`) builds a literal dict so absent keys stay absent; the validator loads the schema fresh (`request.py:64-74`); lessons copy explicit keys (`loop.py:294-313`); no test asserts the record key set; the harvester holds no copy. No consumer breaks.

**Falsification / mutations:** honest control 101 passed; base overlay 31 failed / 70 passed (both base-passers load-bearing — making either field required fails 15 and 17 tests). **74 mutations** in a disposable copy: systematic keyword walk (58 → 26 killed, 32 survived), targeted 16 → 14 killed, 2 survivors repeating earlier ones. **32 distinct unpinned keywords; 30 live** (`type`×20, `minLength`×7, aspect `required`×2, `minProperties`×1, `minimum`×1, `minItems`×1; two harmless — `aspects.minItems: 0` has no effect, `verifier` guarded by its enum). Pinned: all closures, all eight `required` keys plus aspect `evidence`, the `anyOf` (absence and `anyOf`-vs-`oneOf`), the full `score` set, both patterns and spelling pins, and the verifier enum in both drift directions.

## Findings (all `[observation]`; none material)

1. **Unpinned constraints: 30 live, not five.** `schemas/attempt_record.schema.json:114-199`; tables at `tests/test_schemas.py:938`, `:962`. A systematic walk finds the set above; three are the same class the v1 battery pins (aspect `evidence` length, `assessed` type, the two aspect `required` entries); one is the second half of a stated rule (`minProperties: 1`).
2. **`assessed` is uncoupled.** `schemas/attempt_record.schema.json:118-120` — `assessed: true` with a null judge and score passes every test; no predicate rejects the violation of "an inconclusive review carries null judge_model/score".
3. **A NaN score passes.** `:126-131`; writer at `loop.py:273-275`. NaN fails neither bound and would be written as a bare `NaN` token that strict parsers reject. Reachable when a judge supplies the number.
4. **Trailing newline passes both new patterns.** `:151`, `:174` — `"C-01\n"` and `"org/name\n"` validate; the artifact already documented at `harvest_request.schema.json:13`, inherited because the handoff mandated the patterns verbatim.
5. **One arithmetic slip in the new refine fixture.** `tests/fixtures/valid_attempt_record_refine_proposal.json:111` — evidence says `43 / (43 + 163) = 0.211`; the true value is 0.209. No test depends on it.
6. **"Not schema-expressible" is an idiom, not a fact.** `:118`, `:166` — an `if/then` + `oneOf` overlay expresses both rules, rejects both counter-witnesses, and accepts all six valid records.
7. **"Different source" has no slot in a proposal.** `:158-199` vs `CONTRACT.md:92` — both objects are closed, so a source change can only live in `rationale` prose. Matches the handoff table and design §4: an architect decision for CA-V2-REFINE.
8. **Two stale comments in `loop.py`.** `:13-15` still calls the schema "byte-fenced"; `:88-91` says evaluation is deterministic only.
9. **`docs/HARVEST_HANDOFF.md` §6 is behind the schema.** `:303-310`, `:412-416` — does not mention the two optional fields and lists two of the five fixtures.
10. **Negative anchors match a path prefix.** `tests/test_schemas.py:435-443` (pre-existing; none masked today). A sixth verifier must update two literals (`:350-356`, `:1056`).
11. **`accepted` and `suitability_review` share a word.** `HARVEST_HANDOFF.md:245` calls `accepted` "this layer's suitability judgement" — owner-approved names; wording only.

## Rulings on QAQC flags

| Flag | Ruling |
|---|---|
| 1 — unpinned constraints | **Carry accepted, re-scoped to 30.** The schema rejects every bad record today; the S4 list is complete at 22, so not a criterion failure; no writer exists before CA-V2-JUDGE. Rejecting would penalise matching the contract exactly. |
| 2 — criteria cross-validation deferred | Accepted (out of S1–S7; the refine fixture is coherent) |
| 3 — mirror predicates in `loop.py` | Accepted, and extend to the `assessed` coupling + finite-score check |
| 4 — docstring "26 mutations" | Accepted (accurate) |
| 5 — coder "70 pre-existing" | Accepted (68 pre-existing + 2 guards) |

## Suggestions

- **Architect (CA-V2-JUDGE handoff):** anchored negatives for the 30 live constraints — start with `proposed_shape.minProperties`, aspect `evidence` length, `assessed` type and the two aspect `required` entries. Acceptance: a repeat of the sweep leaves only the two harmless survivors.
- **v2 (CA-V2-JUDGE):** mirror the predicates — `assessed` false iff judge and score null; the score must be finite; ids must full-match; write with `allow_nan=False`.
- **Architect (CA-V2-JUDGE handoff) — decide:** how a configured-but-failed judge is recorded (pin (a) forbids a model name with a null score); whether `judge_model` names the endpoint (separate-judge evidence); whether `sampled` stays a list of strings.
- **Architect (CA-V2-REFINE handoff) — decide:** how a "different source" proposal is recorded (optional `proposed_sources` + a third `anyOf` branch, or out of v2 scope); what is written when proposal generation yields nothing.
- **v2:** correct the refine fixture's C-02 arithmetic; refresh the two stale `loop.py` comments.
- **Architect (doc task):** document the two optional fields and the two cross-field rules in `HARVEST_HANDOFF.md`.

## Unverified

QAQC's probe scripts (not run; independent probes covered the ground) · GitHub Actions (not run) · installed console script (not run) · Dataset Historian tolerance for unknown keys (no implementation) · coder/QAQC session-time claims (present state verified only) · persistence of this report (write denied; persisted by the architect).

## Return

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA — additive suitability_review + refine_proposal schema fields
ROLE: AUDITOR / ITERATION: 1 / MODE: A / BASE_COMMIT: a6fd3cb
REPORT_PATH: NONE (write denied; body persisted by the architect)
BATTERY: pytest 167 PASS; pyflakes PASS; version PASS 0.3.0; schemas PASS;
         harvester-untouched PASS; scope CLEAN; byte-identity CLEAN; eol CLEAN
CRITERIA: S1..S7 MET
REQUIRED-CHANGES: none
VERDICT: APPROVE
=== END RETURN ===
```
