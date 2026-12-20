# Database finalization — G3 (disposition) + G4 (whole-view release gate) + G5 (evidence/locking/rollback)

**Status:** SIGNED OFF — owner approval 2026-12-19 (question answers):
G3 caller/transport/correlation as proposed; G4 Harvester release gate + subset
builder; G5 full (redaction + frozen evidence + backup/restore + operating rule).
**Basis:** `C:\Git\Dataset Harvester\CA_DATABASE_FINALIZATION_HANDOFF.md` rows
G3–G5; `docs/DESIGN_DATABASE_FINALIZATION.md` (G1/G2 baseline); CA v0.9.0 /
Harvester v0.10.0-exec1c.

---

## 1. G3 — `DBF-G3-DISPOSITION` (CA, v0.10.0)

**Caller / owner.** The *Project Architect* agent/operator is the caller; the
*Corpus Architect* owns final decision persistence. The canonical attempt record
is immutable once sealed (G2 `record_sha256`); the disposition is an immutable,
CA-owned sidecar that is correlated to the sealed record and the frozen package.

**CLI.** `corpus-architect decide --request-dir DIR --attempt N
--decision submit|return-for-archival --actor ACTOR [--reason TEXT]
[--outbox DIR] [--format md|json]` (dispatched before `load_request`; exit 0,
one bounded `error:` line + exit 1 on failure).

**Validation (existing decision semantics).**
- Request dir + attempt dir exist; `request_lock(request_dir)` serializes.
- Attempt is sealed (`attempt_seal.json` valid; key matches the request/attempt);
  `attempt_record.json` exists, validates against the attempt record schema, and
  its exact bytes hash to `seal.record_sha256`; `payload_sha256(record.handoff)`
  equals `seal.payload_sha256`. No sealed-record mutation ever.
- `record.outcome == "pass-to-architect"` (rule (f) precondition).
- `decision` ∈ `submit | return-for-archival`; `actor` non-empty bounded string;
  optional `reason` is a non-empty bounded string when present.
- Rule (f): `submit` requires non-empty `verdict.approved_datasets`;
  `return-for-archival` accepts empty or non-empty approvals.
- The `architect_decision` object is `{decision, decided_at, reason?}` (CA sets
  `decided_at` UTC); validate the composed record `{**record,
  "architect_decision": decision}` against `schemas/attempt_record.schema.json`
  (no schema change).

**Artifacts (all atomic, UTF-8/LF, `allow_nan=False`).**
1. `<attempt_dir>/architect_decision.json` — immutable, exclusive creation
   (never overwritten): `schema_version: 1`, `disposition_id`
   (`DISP-<request_id>-attempt-<n>`), `request_id`, `attempt`, `actor`,
   `decision` (exact schema shape), `outcome`, `destination`
   (`corpus/approved` for submit, `archive` for return-for-archival),
   `record_sha256`, `payload_sha256`, `seal_sha256`, `approved_datasets`,
   `contributors` (from the final export report for the request category:
   dataset_id/category/revision/verdict/reason/rows), `package` pins
   (`manifest`, `export_report`, `protocol`, optional `license_policy_receipt`
   and `license_policy_snapshot`, each `{path, sha256}`), `recorded_at`.
   Missing required package artifacts (`manifest`, `export_report`, `protocol`)
   refuse the decision (cannot tie to the frozen package).
2. Outbox transport envelope `<outbox>/<disposition_id>.json` (default outbox
   `<request_dir>/dispositions/`): byte-identical to the disposition document,
   exclusive creation.
3. Acknowledgement receipt `<attempt_dir>/architect_decision.ack.json`:
   `schema_version: 1`, `disposition_id`, `request_id`, `attempt`, `decision`,
   `destination`, `actor`, `record_sha256`, `payload_sha256`, `seal_sha256`,
   `disposition_path`, `disposition_sha256`, `envelope_path`, `envelope_sha256`,
   `acknowledged_at` (= `recorded_at`; deterministic), `status: "acknowledged"`.

**Idempotency / conflict / recovery.** An existing disposition is compared
semantically `(decision, reason, actor)` and against the correlation hashes:
identical → **replay** (return the existing ack; `replayed: true`; zero writes to
existing files; no duplicate envelope/delivery); missing envelope or ack →
self-heal by writing the missing artifact(s) identically (crash recovery);
different decision/reason/actor → bounded `DispositionError` "conflicting
disposition" (exit 1, no mutation); corrupt disposition/envelope/ack → bounded
integrity error, never overwritten.

**Errors / version.** New `DispositionError(CorpusArchitectError)`; version
0.10.0 (both literals + drift pin); docs: `docs/HARVEST_HANDOFF.md` (§4.1f + §6
disposition note); no schema change.

**Acceptance (coder handoff D1–D8).** Strict validation matrix; sidecar/outbox/
ack exact fields/hashes; sealed record/seal bytes never change; submit/archival
semantics + rule (f); idempotent replay zero-write + self-heal; conflict
refusal; CLI md/json + trace (submit on a sealed pass-to-architect attempt with
approvals; return-for-archival on a second sealed attempt); five copy-based
mutants; battery/fences/version/CR=0.

---

## 2. G4 — `DBF-G4-RELEASE-GATE` (Harvester repo)

**Owner:** Harvester + release operator. **No CA change.**

- **Release gate (`--release-check <spec.json>` / `--release-gate`):** read-only,
  lock-guarded verification of a **frozen package** (consistent copy of the
  Harvester state DB + its `output_dir` views/staging/provenance) against a
  release spec: intended categories/views (must be the full intended views; no
  partial check), approved/reviewed contributor ledger with exact
  `(dataset_id, category, revision)` and expected rows/hashes, and destination
  scope `private-internal`. Verifies: export gate resolves every contributor
  ALLOWED with exit 0 semantics (zero unresolved contributors, zero view
  failures), nonempty view/contributor counts, exact set reconciliation to the
  approved ledger (no extra/missing contributor or revision, rows equal),
  view/manifest SHA-256 hash pins, split integrity across the exact package
  (content-hash disjointness between train/eval and agreement with the state
  DB split ownership), destination scope `private-internal`, and writes a
  deterministic `release_gate_report.json` + exit 0 / bounded blocked exit.
- **Subset builder:** Harvester builds a frozen subset package (selected
  categories/contributors on an existing candidate state DB + views) into a new
  isolated directory (consistent SQLite backup + filtered views + matching
  staging/provenance sidecars + rebuilt manifest + hashes) and checks it with
  the release gate; empty subset or unresolved/UNKNOWN contributors refuse.
- **Operator handoff** documents freeze → subset build → release gate → receipt;
  tests + copy-based mutants; docs updated; Harvester fences (its schemas/tests
  per its task handoff).

---

## 3. G5 — `DBF-G5-EVIDENCE` (CA, v0.11.0)

**Owner:** Operator + CA. Extends the G2 durable completion/recovery model.

- **Secret redaction.** The live LLM `api_key` is needed only while the
  Harvester LLM invocations run. Corpus Architect redacts
  `harvester.local_llm.api_key` to `""` (keeping model/base_url/other keys
  intact, LF) in the attempt's generated `categories.yaml` in a `finally` after
  the attempt's Harvester interactions finish (normal completion, G1 policy
  block, or exception; G2 recovery/replay paths included), so the durable
  attempt config and frozen evidence never retain the configured key. Harvester
  accepts the empty placeholder for the non-LLM levers (`--list-requests`,
  `--clear-request`, `--export-check`, ...). `evidence` freeze additionally
  redacts an unredacted `categories.yaml` (crash-left) before hashing and
  refuses to proceed if redaction cannot be verified; QAQC runs with a known
  key and asserts the secret is absent from the attempt dir, manifest, bundle
  and restored target. Existing rail/record/receipt config paths stay the
  durable `<attempt_dir>/categories.yaml` (no transient-path argv churn).
- **Frozen evidence.** `corpus-architect evidence --request-dir DIR [--attempt N]
  [--verify] [--format md|json]` writes/verifies
  `<attempt_dir>/evidence_manifest.json` (deterministic SHA-256/bytes of the
  frozen attempt artifacts: request.json, qaqc_protocol.md, redacted config,
  manifest, export report, invocations rail, attempt_record.json,
  attempt_seal.json, lessons? request-level files listed by path, architect
  decision/ack when present, license receipt/frozen snapshot when present;
  pins record/seal/payload hashes). `--verify` recomputes and fails bounded on
  missing/tampered files; sealed record/seal are never mutated.
- **Backup/restore.** `corpus-architect backup --request-dir DIR --attempt N
  --out DIR` copies, under the request lock and with quiescent checks (Harvester
  run lock `<state_db>.lock` must be absent; source is never modified), the
  attempt's Harvester state DB (`attempt-<n>/harvester_state.db`) + its paired
  output/provenance generation (`attempt-<n>/harvested_datasets/**`) + the
  frozen evidence artifacts + `evidence_manifest.json` (requires frozen evidence
  first) into a manifest-verified bundle (`backup_manifest.json` with every
  bundle file's SHA-256/bytes, `state_db_sha256`, `output_tree_sha256` over
  sorted `harvested_datasets` entries, `evidence_manifest_sha256`, record/seal/
  payload pins). `corpus-architect restore --backup DIR --target DIR` verifies
  every bundle hash, file set (no extra/missing), and the DB/output/evidence
  pins before writing anything, then restores the DB and output generation
  together into the target via atomic staging (refuses partial/mismatched
  bundles or a non-empty target; a failure leaves the target untouched). No
  SQLite access/writes; byte-copy only.
- **Operating rule doc** (`docs/OPERATING_EVIDENCE_ROLLBACK.md`): serialization
  (G2 `.request.lock`, Harvester's own run lock; never snapshot mid-run),
  durable completion point (the seal), recovery checkpoints (record → lessons →
  rail/clear → seal → status), redaction, frozen evidence, backup/restore,
  destination scope and rollback reference.
- Tests + QAQC disposable-workspace round-trip witness (secret absent, hashes
  match, backup→restore byte-identical, tamper refused); version 0.11.0.
