# Harvest handoff — the interface to the Dataset Harvester

**Status:** design, v1 (CLI wrapper). This is the contract the Corpus Architect
issues and the harvester fulfils. It is deliberately grounded in the harvester's
**actual** CLI, not an invented protocol.

Last revised: 2026-12-11. Harvester contract at `1f35436` (`main`).

---

## 1. Why it is a CLI contract

The harvester has no request entry point. Rather than assume one exists, v1
translates a handoff into the files the harvester already accepts and invokes
it. Every field below maps onto a real, tested surface, which means the contract
cannot drift from the implementation without the invocation failing loudly.

When the harvester grows a first-class `--request` path, this document becomes
its schema — the field set is designed to survive that transition.

## 2. The request

```jsonc
{
  "request_id": "REQ-2026-12-09-001",      // stable, minted by this layer
  "category": "python",                     // one category per invocation
  "intent": "more Python code, functions 20-60 lines, exercise-style",

  "shape": {                                // -> generated categories.yaml entry
    "modality": "code",                     //   modality
    "seq_len": 300,                          //   seq_len (-> max_chars = seq_len*4)
    "verifier": "python_ast_exec"           //   verifier
  },
  "search": ["python code"],                // one query per request (resolved in §3.1)

  "sources": {
    "huggingface": true,
    "kaggle_pins": null,                    // -> --kaggle-config, or null
    "discovery": null                       // -> --discovery-config, or null
  },

  "limits": {
    "top_k": 20,
    "max_samples_per_dataset": 500,
    "timeout_seconds": 600,                 // -> --timeout (see §5)
    "workers": 1                            // -> --workers
  },

  "license": {
    "allowlist": ["mit", "apache-2.0", "bsd-*", "cc-by-*", "cc0-*"],
    "missing_policy": "allow"                // "allow" | "block"
  },

  "acceptance": {                           // -> attempt-level counter assertions (§4)
    "min_new_rows": 200,
    "max_dup_ratio": 0.5,
    "require_providers": ["huggingface"]
  },

  "criteria": [                             // -> the requirement-level acceptance definition; drives confidence (§4.1)
    {
      "id": "C-01",                         // ^C-[0-9]{2,}$, referenced by the verdict
      "description": "the package adds at least 200 new rows",
      "check": { "type": "min_new_rows", "value": 200 }
    },
    {
      "id": "C-02",
      "description": "duplicate ratio stays at or below 0.5",
      "check": { "type": "max_dup_ratio", "value": 0.5 }
    },
    {
      "id": "C-03",
      "description": "Hugging Face must be among the providers",
      "check": { "type": "require_providers", "providers": ["huggingface"] }
    },
    {
      "id": "C-04",
      "description": "at least 90% of carried unit tests pass when executed",
      "check": { "type": "min_test_pass_rate", "value": 0.9 }   // verifier queued as EXEC-1; unsatisfied until it lands (§4.1)
    }
  ],

  "workspace": {                            // where the attempt writes
    "request_dir": "attempts/REQ-2026-12-09-001/attempt-1"
  }
}
```

**`request_id` full-match contract (ID-LOCKSTEP-1, 2026-12-12).** The id must
match `^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$` as the **full string** — no
leading/trailing whitespace, no trailing newline. The schema keeps the
ECMA-portable `$` anchors (ECMA `$` is end-of-input). Known artifact: the
Python `jsonschema` library evaluates the pattern with Python `re`, whose `$`
accepts one trailing newline, so schema validation alone does not enforce the
contract (pinned by `tests/test_schemas.py`). The harvester enforces
`re.fullmatch` as the safety net — a newline-carrying id is refused loudly
before any state is written and can never strand a request tombstone row
(TOMB-1 finding 1). The CA implementation MUST enforce full-match or normalize
ids before issuing; the two repos keep this pattern byte-identical in
lockstep.

## 3. Mapping to the harvester

### 3.1 Category config (generated `categories.yaml`)

The harvester validates its config strictly and **rejects unknown keys**, and
its shipped key surface is pinned by tests. So the generated file must use
exactly the existing keys:

```yaml
harvester:
  top_k: 20
  max_samples_per_dataset: 500
  eval_holdout_ratio: 0.10
  output_dir: "attempts/REQ-…/attempt-1/harvested_datasets"
  state_db: "attempts/REQ-…/attempt-1/harvester_state.db"
  license_allowlist: [...]
  license_missing_policy: "allow"
  local_llm: { model: "...", base_url: "...", api_key: "..." }

categories:
  python:
    search_query: "python code"
    modality: "code"
    seq_len: 300
    verifier: "python_ast_exec"
```

**Consequence for §2:** a category carries exactly **one** `search_query`.
Multiple queries are either multiple attempts, or separate categories. This is
why §2 carries a single-element `search` array — resolved here: **one request =
one query**. Multi-query planning is this layer's job (issue more requests), not
a config field.

### 3.2 Invocation

```powershell
python gemma_dataset_harvester.py `
  --config <generated categories.yaml> `
  [--kaggle-config <pins.yaml>] `
  [--discovery-config <filter.yaml>] `
  --timeout 600 `
  --workers 1
```

The harvester runs **all categories in the config** when `--category` is
omitted. Since a generated config holds exactly one category, that is correct —
but passing `--category <name>` explicitly is safer and makes the intent plain.

Exit codes: `0` every category completed; `1` at least one category failed;
`2` run lock held (another run active). **`2` must be retried, not counted as a
verdict.**

### 3.3 The return package

The harvester writes everything under `output_dir`. What comes back:

| Artifact | Path | Use |
|---|---|---|
| Run manifest | `harvest_manifest.json` | per-category counters, per-dataset entries, discovery errors |
| Staging | `staging/*.jsonl` | the actual records, with `.provenance.json` sidecars |
| Provenance | `staging/*.provenance.json` | provider, revision, split, checksums, pin evidence, licence |
| Views | `<category>/train.jsonl`, `eval.jsonl`, `quarantine.jsonl` | materialised corpus |
| Export gate | `--export-check` report | licence/split/provenance verdicts |
| State DB | `harvester_state.db` | attempt history, statuses, ledgers |

The **manifest plus provenance sidecars are the QAQC input.** A verdict should
be derivable from them plus the staged records, without re-reading the source.

### Companion skill evidence

Run `corpus-architect inspect-skill --packet <directory>` to inspect an NCM
skill candidate packet alongside an acquisition request. The command verifies
the candidate file and compares each row with its manifest evidence. Its
`pending_corpus_review` report carries the example's source and validation
status for the reviewer. The harvest request and its export evidence remain
the acquisition path for upstream datasets.

## 4. Acceptance → QAQC protocol

`acceptance` in the request is a *machine-checkable* assertion set. The harvester
reports the numbers; this layer evaluates them. Examples that map directly onto
manifest fields:

- `min_new_rows` ← `train_rows + eval_rows`
- `max_dup_ratio` ← `duplicates_skipped / (duplicates_skipped + harvested rows)`
- `require_providers` ← `duplicate_sources` / provenance `provider` fields
- **suitability** — not machine-checkable from counters; this is the semantic
  review the QAQC protocol defines separately.

The distinction matters: counters are *evidence*, not *judgement*. Passing a
counter threshold never by itself means "good".

**`acceptance` vs `criteria` (owner decision 2026-12-11).** `acceptance` stays
for compatibility with the drafted handoff: it holds the *attempt-level counter
assertions* re-checked against this attempt's manifest. `criteria` is the
*requirement-level acceptance definition* the project architect declares, and it
is what drives confidence. Where the two overlap, `criteria` is authoritative;
one evaluation mechanism, documented here, not duplicated logic.

### 4.1 Criteria, confidence, and the 0.75 gate (owner rule, 2026-12-11)

**Evaluation.** Each criterion's `check` is a closed deterministic shape,
evaluated against the returned package:

| Check shape | Evidence source |
|---|---|
| `min_new_rows` | manifest: `train_rows + eval_rows` |
| `max_dup_ratio` | manifest: `duplicates_skipped / (duplicates_skipped + harvested rows)` |
| `require_providers` | provenance `provider` fields / manifest `duplicate_sources` |
| `min_test_pass_rate` | executed-test pass rate — **no verifier produces this yet**, see rule (c) |

**Confidence.** `confidence = satisfied_count / declared_count` over *every*
criterion declared in the handoff. Deterministic (manifest-derived) criteria are
evaluated first. Criteria selection is this layer's job.

**Gate routing.** The owner's **≥ 0.75** gate is a rule, not a request field —
deliberately no per-request threshold exists:

```
confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:
                                                          submit | return-for-archival
confidence <  0.75  ->  refine or request-more, with exhausted/blocked
                        as terminal routes when neither is viable
```

At confidence ≥ 0.75 the route to `pass-to-architect` is **unconditional** (owner
rule, `CONTRACT.md` §9b/§9d). `exhausted` and `blocked` are terminal routes
**below the gate** — when confidence < 0.75 and neither refine nor request-more
is viable. This is the one rule (d), stated here and pinned by
`test_gate_routes_records` (the valid records) and
`test_gate_routing_predicate_rejects_the_bypass_shapes` (constructed variants: no
outcome other than `pass-to-architect` is legal at or above the gate) in
`tests/test_schemas.py`.

**Outcome vocabulary.** The `outcome` enum is exactly
`refine | request-more | exhausted | blocked | pass-to-architect`
(`schemas/attempt_record.schema.json`). *(Retired 2026-12-11, CA-SCHEMA-1
iteration 3: the legacy `accept` value is removed. This layer has no CA-level
final acceptance — at or above the gate the only legal outcome is
`pass-to-architect`, and final acceptance is the primary architect's
`architect_decision.decision: "submit"` (rule (f) below). The schema carries a
flat enum with no cross-field conditionals, so a retained `accept` would be legal
at any confidence: an ungoverned escape from the owner's gate. The enum is pinned
by `test_outcome_enum_has_retired_accept`, this line by
`test_handoff_doc_documents_the_outcome_enum`, and the auditor's probe shape by
the rejected negatives `outcome_accept_retired` / `outcome_accept_at_full_confidence`.
Generic English "accept" in responsibility prose — `CONTRACT.md` §1 item 5 and
§4.5 — is not this value.)*

**The verdict triple.** `confidence`, `accepted` and `outcome` answer three
different questions and must not be read as one signal. `confidence` is the
**measure**: the satisfied fraction of the declared criteria (rule (b)).
`accepted` is this layer's **suitability judgement**: `true` if and only if
`confidence >= 0.75` and the harvester's mechanical checks passed on the returned
package — this layer cannot accept what the harvester refused to export
(`CONTRACT.md` §3). `outcome` is the **routing** the gate produces (rule (d)):
who decides next, not whether the data was judged good. Hence
`accepted == (confidence >= 0.75 AND mechanical-pass)` on every well-formed
record: a mechanically-failed record at or above the gate has `accepted: false`
while its `outcome` stays `pass-to-architect` — rule (d) routes on confidence
alone and the mechanical veto lands on `accepted`. Pinned, with the
mechanical-fail case exercised, by `test_accepted_equals_the_gate_judgement`.

**Protocol rules.** JSON Schema cannot express the cross-field rules (a), (b),
(d), (e) — nor the (f) precondition that `architect_decision` follows a
pass-to-architect verdict, nor (f)'s coupling of a `submit` ruling to a non-empty
`approved_datasets`; only (f)'s `submit` | `return-for-archival` vocabulary is
schema-expressed, via the `architect_decision.decision` enum.
The rest are protocol, pinned by the semantic tests in `tests/test_schemas.py`
where testable:

- **(a)** `verdict.criteria_results` covers **every** `criteria.id` of the
  handoff **exactly once** — no gaps, no duplicates;
- **(b)** `verdict.confidence` **equals** the satisfied fraction computed from
  `criteria_results`: satisfied / declared;
- **(c)** until **EXEC-1** lands (the harvester's sandboxed test-execution
  verifier — `CONTRACT.md` §9c/§9d), a `min_test_pass_rate` criterion is
  reported `satisfied: false` with evidence naming the unavailable verifier.
  It must **never silently pass**;
- **(d)** confidence ≥ 0.75 routes the outcome to `pass-to-architect`
  unconditionally; below the gate, refine or request-more — with
  exhausted/blocked terminal only there, when neither is viable;
- **(e)** `verdict.approved_datasets` may only name datasets **from the returned
  package** that the verdict approves, spelled exactly as the harvester's
  `qualified_dataset_key` produces them: HF ids raw `org/name`, other providers
  `<provider>:org/name` (lowercase provider slug);
- **(f)** `architect_decision` (`submit` | `return-for-archival`) is recorded
  when the primary architect rules on a pass-to-architect verdict; a **`submit`**
  ruling names **at least one** approved dataset — `approved_datasets: []` is
  coherent only with `return-for-archival`, since a submission with nothing to
  route downstream records an approval of no data. Pinned by
  `test_submit_rules_name_at_least_one_approved_dataset`.
  DBF-G3-DISPOSITION (CA v0.10.0): the ruling is recorded by
  `corpus-architect decide` under the per-request lock. The sealed
  `attempt_record.json` and `attempt_seal.json` **stay immutable** — the CA
  never rewrites them — and the ruling persists as the CA-owned sidecar
  `<attempt_dir>/architect_decision.json`, the byte-identical outbox transport
  envelope `<outbox>/<disposition_id>.json` (default outbox
  `<request_dir>/dispositions/`) and the acknowledgement receipt
  `<attempt_dir>/architect_decision.ack.json`. Before anything is written the
  composed record `{**record, "architect_decision": ...}` is validated against
  this schema (the `architect_decision` property) and rule (f); an identical
  replay is zero-write and a conflicting ruling is refused with nothing
  mutated.

## 5. Operational constraints (measured, not assumed)

- **`--timeout 600`.** The model needs ~35–60 s per schema call; the default 60 s
  fails it. (Harvester `LIVE_RUN_NOTES.md`, 2026-12-08.)
- **Kaggle downloads whole files.** A pinned 200 MB dataset costs 200 MB per
  attempt. Prefer small pins; Zenodo allows files up to 50 GB.
- **Discovery filtering is opt-in** and drops candidates on modality/size/
  variants. It never drops a candidate for missing metadata.
- **Schema verdicts are not reproducible on borderline content** and are biased
  by the dataset name (measured 2026-12-08). A borderline verdict is provisional;
  the QAQC protocol should tolerate re-runs, and this layer should not treat a
  single reject as final on borderline data.

## 6. What this layer records per attempt

The example below is complete (no placeholders) so it can be machine-checked:
`tests/test_schemas.py` extracts both fenced examples and validates them against
`schemas/*.schema.json`. Machine-readable companion fixtures live in
`tests/fixtures/valid_attempt_record.json` — a sibling variant of this example
(different request, package and timestamps, not a byte-for-byte mirror) — and
`tests/fixtures/valid_attempt_record_below_gate.json` (the below-gate case:
confidence 0.5, outcome `refine`, §4.1d; its `acceptance` floors are deliberately
looser than its `criteria` bars — the attempt clears `acceptance` at 150 rows but
misses criterion C-01 at 200, so "where the two overlap, `criteria` is
authoritative" (§4) is exercised on data, not assumed).

```jsonc
{
  "request_id": "REQ-2026-12-09-001",
  "attempt": 1,
  "handoff": {                                // §2 as issued, verbatim
    "request_id": "REQ-2026-12-09-001",
    "category": "python",
    "intent": "more Python code, functions 20-60 lines, exercise-style",
    "shape": {
      "modality": "code",
      "seq_len": 300,
      "verifier": "python_ast_exec"
    },
    "search": ["python code"],
    "sources": {
      "huggingface": true,
      "kaggle_pins": null,
      "discovery": null
    },
    "limits": {
      "top_k": 20,
      "max_samples_per_dataset": 500,
      "timeout_seconds": 600,
      "workers": 1
    },
    "license": {
      "allowlist": ["mit", "apache-2.0", "bsd-*", "cc-by-*", "cc0-*"],
      "missing_policy": "allow"
    },
    "acceptance": {
      "min_new_rows": 200,
      "max_dup_ratio": 0.5,
      "require_providers": ["huggingface"]
    },
    "criteria": [
      {
        "id": "C-01",
        "description": "the package adds at least 200 new rows",
        "check": { "type": "min_new_rows", "value": 200 }
      },
      {
        "id": "C-02",
        "description": "duplicate ratio stays at or below 0.5",
        "check": { "type": "max_dup_ratio", "value": 0.5 }
      },
      {
        "id": "C-03",
        "description": "Hugging Face must be among the providers",
        "check": { "type": "require_providers", "providers": ["huggingface"] }
      },
      {
        "id": "C-04",
        "description": "at least 90% of carried unit tests pass when executed",
        "check": { "type": "min_test_pass_rate", "value": 0.9 }
      }
    ],
    "workspace": {
      "request_dir": "attempts/REQ-2026-12-09-001/attempt-1"
    }
  },
  "generated": {
    "config": "attempts/REQ-2026-12-09-001/attempt-1/categories.yaml",
    "kaggle_config": null,
    "discovery_config": null
  },
  "invocation": {
    "argv": ["python", "gemma_dataset_harvester.py", "--config", "attempts/REQ-2026-12-09-001/attempt-1/categories.yaml", "--category", "python", "--timeout", "600", "--workers", "1"],
    "exit_code": 0,
    "started": "2026-12-09T14:02:11Z",
    "elapsed_s": 41.2
  },
  "package": {
    "manifest": "attempts/REQ-2026-12-09-001/attempt-1/harvested_datasets/harvest_manifest.json",
    "staging_dir": "attempts/REQ-2026-12-09-001/attempt-1/harvested_datasets/staging",
    "export_report": null
  },
  "measured": { "new_rows": 312, "dup_ratio": 0.18, "providers": ["huggingface"] },
  "verdict": {
    "accepted": true,
    "reason": "3 of 4 criteria satisfied; C-04 unsatisfied only because the test-execution verifier does not exist yet (EXEC-1)",
    "protocol": "attempts/REQ-2026-12-09-001/attempt-1/qaqc_protocol.md",   // the declared QAQC protocol
    "decided_at": "2026-12-09T14:44:02Z",
    "confidence": 0.75,                                 // satisfied / declared (§4.1)
    "criteria_results": [                               // covers every criteria.id exactly once
      { "criterion_id": "C-01", "satisfied": true,  "evidence": "manifest: train_rows 241 + eval_rows 71 = 312 >= 200" },
      { "criterion_id": "C-02", "satisfied": true,  "evidence": "manifest: duplicates_skipped 68 / (68 + 312) = 0.179 <= 0.5" },
      { "criterion_id": "C-03", "satisfied": true,  "evidence": "provenance sidecars: provider huggingface present" },
      { "criterion_id": "C-04", "satisfied": false, "evidence": "test-execution verifier unavailable (EXEC-1 not built); never silently passes (§4.1c)" }
    ],
    "approved_datasets": ["nvidia/python-instruct"]     // qualified_dataset_key spelling, from this package only (§4.1e)
  },
  "outcome": "pass-to-architect",          // refine | request-more | exhausted | blocked | pass-to-architect  (accept retired 2026-12-11, §4.1)
  "architect_decision": {                  // optional - recorded when the primary architect rules (§4.1f)
    "decision": "submit",                  // submit | return-for-archival
    "decided_at": "2026-12-09T16:10:47Z",
    "reason": "confidence 0.75 at the gate; sample review found exercise-style rows on target"
  }
}
```

This record is the thing that makes the owner's requirement true: **the decision
on whether data is good is stored against the request that produced it.** Since
2026-12-11 it additionally stores the confidence measure, the per-criterion
results, and the per-dataset approvals (`CONTRACT.md` §9d) — the Dataset
Historian reads approvals from here instead of re-deriving them.

**Disposition note (DBF-G3-DISPOSITION).** Once the attempt is sealed (G2) the
record above is immutable: the architect's ruling shown in the example is
**never written back into `attempt_record.json`**. `corpus-architect decide
--request-dir DIR --attempt N --decision submit|return-for-archival --actor
ACTOR [--reason TEXT] [--outbox DIR] [--format md|json]` validates the sealed
attempt (the record bytes hash to the seal's `record_sha256`,
`payload_sha256(record.handoff)` matches the seal, `outcome ==
"pass-to-architect"`, rule (f)) and validates the composed record against the
existing schema, then records the ruling as the immutable sidecar
`<attempt_dir>/architect_decision.json` — correlated to the sealed record, the
seal and the frozen package (`manifest` / `export_report` / `protocol` pins,
plus optional license receipt/snapshot pins) — together with the outbox
transport envelope `<outbox>/<disposition_id>.json` (byte-identical) and the
acknowledgement receipt `<attempt_dir>/architect_decision.ack.json`. The
sidecar, envelope and ack are the authoritative disposition artifacts; replays
are idempotent and conflicts are refused, never overwritten.

## 7. Open points

1. **State location — RESOLVED (owner, 2026-12-10).** The attempt record lives
   **here**. The harvester holds only a request tombstone (open request ids) and
   forgets it once the Corpus Architect clears the work; it never stores the
   ask, the protocol, the verdict, or the outcome. See `CONTRACT.md` §9a.
   DBF-G2-LIFECYCLE: the harvester's tombstone is a **per-attempt local
   marker** (each attempt has its own state DB); the authoritative
   request-level lifecycle is the Corpus Architect's `request_status.json`
   plus the per-attempt seals.
2. **Request directory convention** — `attempts/<request>/attempt-<n>/` per
   attempt is assumed above; confirm, since it determines archive layout.
3. **Numeric thresholds** — `acceptance` values are placeholders until the first
   real requirement sets them. *(Note 2026-12-11: `criteria` values come from the
   project architect's declared requirement; the 0.75 confidence gate is an owner
   rule (`CONTRACT.md` §9b/§9d), not a tunable request field.)*
