# CA-V2-SCHEMA-HARDEN — AUDITOR report (iteration 1)

**Auditor:** GLM via `opencode-go/glm-5.4` · Iteration 1 · Mode A · 2026-12-13
**Repo:** `C:\Git\Corpus Architect` · base `b65f399` · HEAD at return `3de436e`
**Tree:** 3 modified, 3 untracked · **Harvester:** read-only, porcelain empty (HEAD `90a6c10`).
**Precondition:** QAQC PASS, re-checked.

> **Persistence note:** the auditor's `write` tool was denied; this report was
> persisted by the architect verbatim from the auditor's chat return.

## Battery (run twice, arrival and return)

`pytest` 199 passed (17.39 s / 19.96 s) · pyflakes exit 0 · `--version` 0.3.0 ·
both schemas compile · `git diff b65f399 --numstat -- schemas` empty · schema
blobs `5f240cbc…` / `f5b41ee9…` identical base/HEAD/worktree · 3 modified + 3
untracked (expected set) · harvester porcelain empty.

## The sweep (acceptance test)

The original script was never persisted, so the walk was rebuilt and **calibrated
on the base module** before use.

| Run | Mutations | Killed | Survived |
|---|---|---|---|
| base, systematic S | 58 | 26 | 32 |
| base, targeted T | 16 | 14 | 2 |
| **current, acceptance S+T** | **74** | **72** | **2** |
| current, extended E (outside acceptance) | 157 | 38 | 119 |

The two survivors are exactly the harmless pair: `minItems` on
`suitability_review.aspects` (no effect across 10 probe values) and `type` on
`refine_proposal.proposed_shape.verifier` (enum-guarded; five spellings still
validate). Every one of the 30 live constraints is killed by its named negative.
The extended walk's survivors are drift-detection limits, not wrong schema (see
finding 1). One self-correction: an initially malformed T06 mutant was fixed to an
in-place score-type widening and the walk re-run; all verdicts are from the
corrected run.

## Criteria

| # | Verdict | Evidence |
|---|---|---|
| H1 | MET | 72/74 killed; two harmless survivors; 30/30 negatives one error at the exact keyword and full path on 30 distinct constraints |
| H2 | MET | counter-witness schema-legal + predicate-rejected; converse pinned; independent re-implementation 16/16; J1 failed-judge shape accepted; pin (a) AST-identical |
| H3 | MET | NaN schema-legal + predicate-rejected; ±inf rejected at bounds; `allow_nan=False` guidance at `:35` and `:1176` |
| H4 | MET | only parsed change is the evidence string; 43/206 = 0.208738 → 0.209 true; numbers unchanged; fixture validates |
| H5 | MET | two docstrings only (AST identical without docstrings; all 155 non-docstring constants identical); emitted `qaqc_protocol.md` byte-identical base vs current (1478 B, sha256 `5b659cc7…`) |
| H6 | MET | 199 = 167 + 32, 0 base ids missing; 116/118 top-level statements AST-identical (2 = grown tables); schemas byte-identical; 0.3.0; base falsification exit 5 right-reason; CR=0; harvester clean |

## Findings (all `[observation]`; none material)

1. `tests/test_schemas.py:977-987`, `:1021-1028` — type pins are single-witness:
   adding `null` to any of the 19 non-nullable typed fields goes undetected
   (84/103 primitive widenings survive). Outside the acceptance walk; matches the
   suite's convention elsewhere.
2. `tests/test_schemas.py:901-911`, `:1036` — no positive for a single-sided
   proposal (schema allows it); `anyOf` single-branch drops and extra-`required`
   mutants survive. Pre-existing.
3. `tests/test_schemas.py:1121-1132`, `:1170-1181` — some wrong predicates survive:
   under pin (a) `and`/`or` and the single-term variants are indistinguishable
   because (e) never sees a pair that breaks pin (a); (f) never sees an infinity,
   so a NaN-only check passes.
4. `schemas/attempt_record.schema.json:118` — the description says an inconclusive
   review carries empty `aspects`/`sampled`, but **J1 writes one `judge_error`
   aspect**. The predicate correctly omits emptiness.
5. `corpus_architect/loop.py:135`, `:284`; `request.py:91` — `json.loads` accepts
   bare `NaN`; no `allow_nan=False` on write. Harmless in v1; the judge writer
   and reader must handle it.
6. `tests/test_schemas.py:1121`, `:1170` — predicate names slightly misleading
   (`..._is_conclusive` returns True for a coherent inconclusive review;
   `_score_is_finite` returns True for a null score).
7. `tests/test_schemas.py:1129`, `:973` — time-bound wording ("the architect has
   not ruled"; "probe-recorded" cites a deleted probe).
8. `tests/test_schemas.py:6` — stale "26 mutations" sentence (carried, ruling 2).

## Rulings on QAQC flags

1. `dup_ratio` 0.211 vs 0.209 — **sound**: H4 forbids changing fixture numbers,
   no test reads the value, the fix direction is confirmed by
   `evaluate.py:76-77`.
2. "26 mutations" — **sound** (base file, outside H5).
3. Prefix match in `_assert_rejected` — **sound** (78/78 negatives already match
   exactly; the prefix is not load-bearing).
4. Emitted protocol line — **sound** (byte-identity confirmed); must be an
   explicit CA-V2-JUDGE acceptance item.

## Overlay ruling

"No if/then overlay" was right **for this task** (schema fenced; pin (a) is
test-only by design; an overlay would move anchors and needs a version bump).
**But**: the (a)+(e) coupling family should become structural **before the
CA-V2-JUDGE writer lands** — the last cheap moment, since an incoherent record
once persisted would fail a later overlay. The finite-score rule cannot be
structural in JSON Schema; enforce at the JSON boundary (`allow_nan=False` on
write; a reader that rejects bare tokens).

## Scope / byte-identity / EOL

Scope clean (loop.py 13/3, fixture 1/1, test_schemas 152/5 + three handoffs);
every other tracked path identical to base including both schemas; CR=0, no BOM,
LF-terminated, no trailing whitespace; `git diff --check` clean; only the main
worktree; no stray untracked files.

## Suggestions

- **Architect (CA-V2-JUDGE handoff):** make the emitted protocol-line update an
  explicit acceptance item; decide the overlay for the (a)+(e) family before the
  writer lands and correct the "not schema-expressible" idiom + the line-118
  wording at the same schema touch.
- **Coder (CA-V2-JUDGE):** `json.dumps(..., allow_nan=False)`; a reader that
  rejects bare `NaN`/`Infinity` or applies predicates (a), (e), (f) after load;
  mirror the predicates in production.
- **Coder (next test touch):** two single-sided proposal positives; a golden-types
  shape pin (path → type for the 21 typed fields) or null witnesses; run a
  pin-(a)-breaking pair through (e); assert (f) rejects infinity; tighten
  `_assert_rejected` to exact equality; fix `dup_ratio` 0.211 → 0.2087; fix the
  "26 mutations" sentence; rename the predicates; replace time-bound wording.

## Unverified

GitHub Actions (not run) · installed console script (not on PATH) · the four
non-atom mutations of the original 58 (script never persisted; walk rebuilt and
calibrated) · coder/QAQC session-time claims (ground covered independently) ·
persistence of this report (write denied; persisted by the architect).

## Return

```
=== HANDOFF RETURN ===
TASK: CA-V2-SCHEMA-HARDEN / ROLE: AUDITOR / ITERATION: 1 / MODE: A
BASE_COMMIT: b65f399
REPORT_PATH: NONE (write denied; body in chat, persisted by the architect)
BATTERY: pytest 199 PASS; pyflakes PASS; version PASS 0.3.0; schemas PASS;
         schemas-unchanged PASS; harvester-untouched PASS; scope CLEAN;
         byte-identity CLEAN; eol CLEAN
CRITERIA: H1..H6 MET
SWEEP: killed 72/74; survivors: minItems @ suitability_review.aspects (no effect),
       type @ refine_proposal.proposed_shape.verifier (enum-guarded)
REQUIRED-CHANGES: none
VERDICT: APPROVE
=== END RETURN ===
```
