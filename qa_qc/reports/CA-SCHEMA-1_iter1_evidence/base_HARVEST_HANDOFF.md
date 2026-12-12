# Harvest handoff — the interface to the Dataset Harvester

**Status:** design, v1 (CLI wrapper). This is the contract the Corpus Architect
issues and the harvester fulfils. It is deliberately grounded in the harvester's
**actual** CLI, not an invented protocol.

Last revised: 2026-12-09. Harvester contract at `1f35436` (`main`).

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
  "search": ["python code", "python functions"],   // hmm -> see §3.2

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

  "acceptance": {                           // -> the QAQC protocol (§4)
    "min_new_rows": 200,
    "max_dup_ratio": 0.5,
    "require_providers": ["huggingface"]
  },

  "workspace": {                            // where the attempt writes
    "request_dir": "attempts/REQ-2026-12-09-001/attempt-1"
  }
}
```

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
why §2 says "see §3.2" — resolve it here: **one request = one query**. Multi-query
planning is this layer's job (issue more requests), not a config field.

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

```jsonc
{
  "request_id": "REQ-2026-12-09-001",
  "attempt": 1,
  "handoff": { /* §2 as issued, verbatim */ },
  "generated": { "config": "…", "kaggle_config": null, "discovery_config": null },
  "invocation": { "argv": [...], "exit_code": 0, "started": "…", "elapsed_s": 41.2 },
  "package": { "manifest": "…", "staging_dir": "…", "export_report": "…" },
  "measured": { "new_rows": 312, "dup_ratio": 0.18, "providers": ["huggingface"] },
  "verdict": {
    "accepted": false,
    "reason": "quality: answers are placeholder text",
    "protocol": "…",                         // the declared QAQC protocol
    "decided_at": "…"
  },
  "outcome": "refine"                        // accept | refine | request-more | exhausted | blocked
}
```

This record is the thing that makes the owner's requirement true: **the decision
on whether data is good is stored against the request that produced it.**

## 7. Open points

1. **State location — RESOLVED (owner, 2026-12-10).** The attempt record lives
   **here**. The harvester holds only a request tombstone (open request ids) and
   forgets it once the Corpus Architect clears the work; it never stores the
   ask, the protocol, the verdict, or the outcome. See `CONTRACT.md` §9a.
2. **Request directory convention** — `attempts/<request>/attempt-<n>/` per
   attempt is assumed above; confirm, since it determines archive layout.
3. **Numeric thresholds** — `acceptance` values are placeholders until the first
   real requirement sets them.
