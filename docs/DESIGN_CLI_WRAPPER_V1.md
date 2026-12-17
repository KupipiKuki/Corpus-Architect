# CA CLI-wrapper v1 — design record

**Status:** DESIGN (architect-owned, 2026-12-12). Scopes the first implementation
of the Corpus Architect intelligence layer per `CONTRACT.md` §6–§7 and
`HARVEST_HANDOFF.md`. Owner direction 2026-12-12: scope the CA CLI. The harvester
surface is locked (TOMB-1 tombstone, LEVER-GUARD-1 one-action guard,
ID-LOCKSTEP-1 full-match ids); the schemas are settled (CA-SCHEMA-1).

---

## 1. What v1 is (and is not)

**v1 = the deterministic loop.** Translate a `harvest_request` into harvester CLI
invocations, collect the return package, measure counters, evaluate the declared
**deterministic criteria** → confidence → gate routing, persist the
`attempt_record`, and manage the request tombstone. The verdict's `accepted` is
`confidence >= 0.75 AND the harvester's mechanical checks passed` (the verdict
triple, HARVEST_HANDOFF §4.1).

**v1 is NOT the semantic judgement.** Suitability review beyond the deterministic
criteria (prose/code quality, relevance, the QAQC protocol's judgement half),
refine *planning* (choosing a narrower query), and lessons-learned *feedback* into
category selection are v2+. In v1 the deeper suitability call is the **primary
architect's** `submit | return-for-archival` decision on a `pass-to-architect`
verdict (the owner rule). v1 records; the owner judges.

## 2. Architecture

- First implementation module: a `corpus_architect/` package in the CA repo
  (pyproject `packages` updated; console entry `corpus-architect` / `python -m
  corpus_architect`). Stdlib + `jsonschema` + `PyYAML` (config generation); the
  harvester is invoked as a **subprocess** (CONTRACT §7 CLI-wrap), never imported.
- CLI v1: `run --request <path> --harvester <path-to-gemma_dataset_harvester.py>
  [--attempt N]` (one attempt per invocation) and `validate --request <path>`.
- The harvester path is explicit (no guess); the wrapper does not assume a repo
  layout.

## 3. The loop (one attempt)

1. **Validate + normalize.** Load the request; validate against
   `harvest_request.schema.json`; **full-match/normalize `request_id`** (the
   ID-LOCKSTEP contract — strip/reject trailing whitespace, `re.fullmatch`).
2. **Workspace.** `attempts/<request_id>/attempt-<n>/` (the `workspace.request_dir`
   convention); persist `request.json` (the handoff verbatim) + a declared
   `qaqc_protocol.md` (v1: the criteria ARE the protocol, recorded).
3. **Open tombstone.** Invoke HV `--open-request <id>` (separate invocation —
   one-action guard). Idempotent.
4. **Generate config.** Write `categories.yaml` from the request using EXACTLY
   the harvester's accepted keys (`CONFIG_HARVESTER_KEYS` / `CONFIG_CATEGORY_KEYS`):
   one category, `search_query` = the single `search` element, `shape.modality/
   seq_len/verifier`, `limits.top_k/max_samples_per_dataset`, `license.allowlist/
   missing_policy`, `output_dir`/`state_db` under the attempt dir, `local_llm`
   (from a wrapper config/env — the endpoint is operator-supplied, not in the
   request). Optional `kaggle_pins.yaml` / `discovery.yaml` from `sources`.
5. **Harvest.** Invoke HV `--config <gen> --category <name> --timeout
   <limits.timeout_seconds> --workers <limits.workers> [--kaggle-config …]
   [--discovery-config …]` (harvest mode — knobs allowed, no action lever).
   Exit 0 → proceed; **exit 2 (lock held) → bounded RETRY, not a verdict**;
   exit 1 → category failed → outcome `blocked`.
6. **Export gate.** Invoke HV `--export-check --config <gen>` (separate
   invocation); collect `<output_dir>/export_gate_report.json`.
7. **Collect package.** `package.{manifest, staging_dir, export_report}` paths
   (manifest at `<output_dir>/harvest_manifest.json`).
8. **Measure.** `new_rows = train_rows + eval_rows` (category summary);
   `dup_ratio = duplicates_skipped / (duplicates_skipped + new_rows)`;
   `providers` from `duplicate_sources` nonzero keys / provenance.
9. **Evaluate criteria** (§4 below) → `criteria_results` (covers every
   `criteria.id` exactly once, rule a) + `confidence = satisfied/declared` (rule b).
10. **Verdict + route.** `accepted = confidence >= 0.75 AND mechanical-pass`;
    `approved_datasets` (§5); `outcome`: ≥0.75 → `pass-to-architect`; below →
    `request-more` (or `exhausted` if the manifest reports source exhaustion);
    `blocked` on harvest failure. `architect_decision` is recorded later by the
    owner (not by v1).
11. **Persist** `attempt_record.json` (validate against
    `attempt_record.schema.json`); append a `lessons_learned.jsonl` entry (v1:
    structured facts — ask, measured, verdict, outcome; no feedback loop yet).
12. **Tombstone.** Clear (`--clear-request <id>`, separate invocation) on a
    TERMINAL outcome (`pass-to-architect`/`exhausted`/`blocked`); leave OPEN on
    `request-more`/`refine` (the request continues; the caller re-invokes).
    DBF-G2-LIFECYCLE: the Harvester tombstone is an **attempt-local marker**
    (each attempt has its own state DB, so its own tombstone); the
    request-level lifecycle is the CA-owned `request_status.json` plus the
    per-attempt seals, and request continuation is tracked there, not in the
    Harvester.

**Four separate HV invocations** (open / harvest / export-check / clear) — the
one-action guard forbids combining them. The wrapper orchestrates the sequence.

## 4. Criteria evaluation (the four deterministic checks)

| check | evidence | satisfied |
|---|---|---|
| `min_new_rows` | manifest `train_rows + eval_rows` | `>= value` |
| `max_dup_ratio` | `duplicates_skipped / (duplicates_skipped + new_rows)` | `<= value` |
| `require_providers` | `duplicate_sources` keys / provenance providers | all required present |
| `min_test_pass_rate` | `executed_test_stats` (only when `shape.verifier == python_io_exec`) | package pass rate `sum(records_passed)/sum(records_attempted) >= value`; **no stats → `satisfied: false`, evidence "verifier unavailable" (rule c, never silently passes)** |

## 5. Design decisions (architect)

- **D1 — `approved_datasets` rule (v1):** datasets from the returned package with
  status `HARVESTED`, `records_saved > 0`, AND export-gate contributor verdict
  **allowed** (fully resolved). `REVIEW`/`BLOCKED` datasets are EXCLUDED from
  approvals and surfaced for the owner (e.g. the F6 private/internal acceptance
  is an owner decision recorded in the harvester's license ledger, not auto-applied
  by the wrapper). Conservative + deterministic; submit ⇒ ≥1 approval (rule f).
- **D2 — verifier enum fix:** add `python_io_exec` to the CA
  `shape.verifier` enum (the verified CA↔HV divergence — the executor exists but
  the CA schema can't request it). Additive; the `unknown_verifier` negative test
  still uses a genuinely unknown spelling.
- **D3 — `local_llm` source:** operator-supplied via a wrapper config file / env
  (the endpoint + model are deployment facts, not part of the harvest request).
  The request schema has no `local_llm`; the wrapper injects it into the generated
  config. v1: a `--llm-config <path>` or env (`CA_LLM_MODEL/CA_LLM_BASE_URL/
  CA_LLM_API_KEY`).
- **D4 — single attempt per invocation:** v1 runs ONE attempt and routes; the
  multi-attempt loop (refine/request-more re-invocation) is orchestrated by the
  caller. DBF-G2-LIFECYCLE: the Harvester tombstone is an **attempt-local
  marker** — each attempt has its own state DB and its own tombstone row; the
  request-level lifecycle is the CA-owned `request_status.json` + attempt
  seals, and request continuation across attempts is tracked by the CA's
  request status, not by any Harvester marker.
- **D5 — exit-2 retry:** bounded (e.g. 3 attempts with backoff), then `blocked`;
  never counted as a verdict (HARVEST_HANDOFF §3.2).
- **D6 — mechanical-pass for `accepted`:** the export gate has no `BLOCKED`
  contributor and no view failures (REVIEW is owner-resolved, not a mechanical
  failure). `accepted = confidence >= 0.75 AND mechanical-pass`.

## 6. Task breakdown

- **CA-LOOP-1** (core loop): package skeleton + CLI (`run`/`validate`), request
  validation + id normalization, config generation (exact keys), the 4-invocation
  orchestration + exit-2 retry, package collection, measurement, attempt_record
  persistence + validation, tombstone management, lessons_learned append; the D2
  verifier enum fix. Tests with a **fake harvester** (a stub script producing
  canned manifest/export report) — offline, no network, no real corpus.
- **CA-LOOP-2** (judgement layer): criteria evaluation (four checks) + confidence
  + verdict triple + routing + `approved_datasets` (D1) + the `min_test_pass_rate`
  rule-c semantics. Tests on canned manifests covering all four checks, the gate
  boundary, exhaustion, blocked, rule-c never-silently-passes.

(CA-LOOP-1 and -2 may merge if the cycle estimates fit; split is the safe default.)

## 7. Open questions for the owner

1. **D1 approvals:** exclude REVIEW datasets (conservative) vs auto-accept
   F6-class private/internal REVIEW? (Recommend: exclude; owner approves via the
   license ledger.)
2. **D3 endpoint config:** `--llm-config` file vs env vars? (Recommend: a small
   `--llm-config` YAML, env fallback.)
3. **v1 single-attempt** (D4) acceptable, or must v1 loop internally?
4. **Package name / CLI:** `corpus_architect` package, `corpus-architect` console
   script — confirm.

## 8. Fences / invariants

- The wrapper NEVER imports the harvester; subprocess only. It writes only under
  the attempt workspace + its own state; never to a production harvester tree
  unless the operator points it there.
- It enforces the one-action rail (separate invocations) and full-match ids.
- It records; it does not override mechanical failures (CONTRACT §3) — a BLOCKED
  export cannot be accepted.
- Generated configs use EXACTLY the harvester's accepted keys (unknown keys are
  hard-rejected by `validate_config`).
