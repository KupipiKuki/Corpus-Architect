# CA CLI-wrapper v2 — design record (the judgement layer)

**Status:** DESIGN (architect-owned, 2026-12-13). Scopes v2 on the v1 deterministic
loop (`DESIGN_CLI_WRAPPER_V1.md`, CA-LOOP-1 landed + live-validated). Grounded by
the v2 reconnaissance (extension points + carry locations, audited). **Pivotal
decisions need owner confirmation before implementation** (CONTRACT §7: don't
design against a guess).

---

## 1. What v2 adds

v1 = the deterministic loop (criteria → confidence → routing → record), live-
validated. v2 adds the three deferred capabilities (DESIGN v1 §1) + the
live-confirmed carries:

1. **Semantic suitability review** — relevance/quality judgement beyond the
   deterministic criteria (CONTRACT §3: "is it relevant / is the quality
   sufficient / is this the right category").
2. **Refine planning** — on a below-gate verdict, propose a narrower query /
   different source / tighter shape (CONTRACT §4.5). The `refine` outcome is
   already schema-legal + test-pinned (the below-gate fixture) but
   code-unimplemented (loop.py only emits pass-to-architect/exhausted/
   request-more/blocked).
3. **Lessons-learned feedback** — turn recorded lessons into category-selection
   guidance (CONTRACT §9 open question 5: reference-only vs active — still open).
4. **Carries (a–g)** — the live-confirmed cleanups (§5).

## 2. Semantic suitability — the pivotal decision

**Options** (owner chooses):
- **A. LLM judge** — the CA invokes a model to score relevance/quality vs the
  intent + criteria. Automated; self-confirmation/calibration risk.
- **B. Structured human review** — the CA assembles a review package (samples +
  evidence + verdict); the owner judges. Highest trust; manual.
- **C. Hybrid (RECOMMENDED)** — deterministic criteria (v1) + an LLM suitability
  *score* as **advisory evidence** + the owner's final submit/return on
  `pass-to-architect`. The LLM informs, never decides. Fits the approved
  verdict-triple (the owner already rules on pass-to-architect).

**Recommendation C, with asymmetric verification:** the judge model is
configurable **separately** from the harvest endpoint (`--judge-config` /
`CA_JUDGE_*`, reusing `configgen.resolve_llm`'s pattern) — the judge should not
be the same mechanism that selected/generated the data (the Dataset Generator
contract's self-confirmation lesson). The suitability score is advisory; it
never overrides a mechanical failure (CONTRACT §3) and never auto-accepts.

**Where it plugs in:** loop.py between the deterministic block (:198) and routing
(:200). The score + review ride the attempt record (§4 schema extension). The
judge consumes `request.intent` + `criteria[].description` (free prose) + sampled
staged records; produces a structured suitability assessment (score + per-aspect
notes + sampled evidence). v2 scope: the judge is **advisory and optional**
(a request without a judge config runs v1 behavior + records "suitability: not
assessed"); the owner's pass-to-architect decision is unchanged.

## 3. Refine planning

On a below-gate verdict (confidence < 0.75, not exhausted), v2 **proposes** a
refinement (narrower search query / different source / tighter shape) derived
from the failed criteria + lessons; records the proposal; emits `outcome=refine`
(the schema-legal route). **The owner approves** the refined request before
re-invocation (D4: the caller re-invokes; the CA proposes, never auto-loops).
v2 scope: proposal generation + recording + the `refine` route; the approval +
re-invocation stays caller/owner-driven. Bounded (attempt cap, CONTRACT §4.5).

## 4. Schema extension (additive only)

The verdict is `additionalProperties:false` — a suitability score needs an
**additive optional** field. Design: a top-level optional `suitability_review`
object on attempt_record (NOT inside verdict, keeping the verdict triple clean):
`{assessed: bool, judge_model: str|null, score: number|null (0..1), aspects:
[{name, assessment, evidence}], sampled: [dataset_id...], reviewed_at: str}`.
Optional → v1 records stay valid; `measured` stays counters-only (its
"evidence not judgement" doc intact). The refine proposal: an optional
`refine_proposal` object `{proposed_search, proposed_shape, rationale,
based_on_criteria}` recorded when outcome=refine. Both additive; the schema
negative-mutation battery extended; existing fixtures unchanged.

## 5. The carries (exact fixes, recon-located)

- **(a) providers from provenance:** `evaluate.measure` providers currently
  `duplicate_sources`-scoped (misses a provider with no skipped duplicates).
  v2: derive providers from the manifest per-dataset entries' dataset-id
  spelling (`provider_of_dataset_id` semantics: `kaggle:` prefix → kaggle, else
  huggingface) UNION duplicate_sources — HF sidecars carry no provider key, so
  dataset-id is the source. Read the per-category staging sidecars for non-HF
  provider confirmation.
- **(b) view-failure double-count:** `evaluate.mechanical_pass` sums
  `view_failures_total` AND the per-category lists (which already compose the
  total) → 2× in the note (boolean unaffected). Fix: use ONE source.
- **(c) exit-0-no-manifest:** loop.py:223 → blocked, untested. Pin the branch.
- **(d) reference path:** tests hard-code the harvester path; the skip reason
  names a non-existent `CA_HARVESTER_REFERENCE` env var. Make it env-overridable
  (actually read the env) + fix the reason.
- **(e) staging_dir path bug:** loop.py:239 records `<out>/staging` (doesn't
  exist); the real staging is per-category `<out>/<category>/staging`. Record
  the true path(s).
- **(f) dead param + hardcoded retry:** `_harvest_failure_outcome(harvest_exit)`
  ignores its param; the exit-2 reason hardcodes `HARVEST_MAX_ATTEMPTS` (a
  caller overriding max_attempts gets a lying reason). Thread the actual count;
  remove/use the dead param.
- **(g) threshold-drift gap:** test_schemas.py re-declares CONFIDENCE_GATE=0.75
  independently of evaluate.CONFIDENCE_GATE; nothing pins them equal; no fixture
  in [0.7,0.75). Pin the equality (import or cross-check) + add a near-gate
  fixture.

## 6. Task breakdown

- **CA-V2-CARRIES** (a–g): the cleanups, small, cycle-run. Do FIRST (firm base).
- **CA-V2-SCHEMA**: the additive `suitability_review` + `refine_proposal` schema
  extensions + tests (no behavior yet).
- **CA-V2-JUDGE**: the advisory suitability judge (option C), separate judge
  config, plugs into the loop, records the review; offline tests (fake judge).
- **CA-V2-REFINE**: refine proposal generation + the `refine` route + recording;
  owner-approved re-invocation.
- **CA-V2-FEEDBACK**: lessons-learned surfaced summary (reference-first); active
  category-selection feedback deferred until history accumulates (§9 q5).

## 7. Open questions for the owner (pivotal)

1. **Suitability approach: A / B / C?** (Recommend C — advisory LLM + owner decides.)
2. **Judge endpoint:** separate `--judge-config` (recommend) vs reuse the harvest
   endpoint? (Asymmetric verification favors separate.)
3. **Refine posture:** CA proposes + owner approves (recommend) vs owner-directed
   only?
4. **Feedback:** reference + surfaced summary first (recommend), active later?
5. **Schema shape:** top-level optional `suitability_review` + `refine_proposal`
   (recommend) vs inside verdict?

## 8. Fences / invariants

- The judge is advisory; never overrides mechanical failure; never auto-accepts;
  the owner's pass-to-architect decision stands (CONTRACT §3, verdict triple).
- Asymmetric verification: judge configurable separately from harvest/selection.
- Schema extensions additive-only; v1 records stay valid; measured stays counters.
- Refine is bounded (attempt cap); the CA proposes, the owner approves; no
  auto-loop.
- The wrapper still never imports the harvester; subprocess only; one-action rail.
