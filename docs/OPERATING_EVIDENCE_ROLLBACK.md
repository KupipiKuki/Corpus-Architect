# Operating rule — evidence, locking and rollback (G5)

**Status:** operating rule for `DBF-G5-EVIDENCE` (CA v0.11.0; design
`DESIGN_G3_G5_FINALIZATION.md` §3). This document is the operator
reference for serializing work on a logical attempt, the durable
completion point, secret redaction, frozen evidence, and the
backup/restore of the Harvester state DB together with its output
generation. Nothing here changes the request/record schemas.

---

## 1. Serialization — never two writers, never a mid-run snapshot

Two independent locks guard one logical attempt, and both must be
respected before any evidence, backup or restore operation:

- **The CA request lock** `<request_dir>/.request.lock`
  (`lifecycle.request_lock`) serializes every CA lifecycle mutation:
  runs, the finalization tail, `decide`, `reconcile` and the
  `evidence`/`backup` freeze paths. It is advisory, held for the whole
  operation, and released by the OS on crash. A busy lock surfaces as the
  bounded `request busy` error.
- **The Harvester run lock** `<state_db>.lock` belongs to the Harvester
  itself (one lock per state DB). The CA never takes it; the CA only
  REFUSES to snapshot while it exists: `backup` checks that
  `<state_db>.lock` is absent and errors with
  `harvester run lock present; stop the harvester before backup`.

**Never snapshot mid-run.** A copy of a state DB taken while the
Harvester is writing it is not evidence of anything. The operator
sequence is always: let the attempt finish (the seal is on disk), stop
the harvester, then freeze evidence and back up.

## 2. The durable completion point — the seal

`<attempt_dir>/attempt_seal.json` (G2) is the durable completion point
of one attempt: exclusive creation, never overwritten, pinning the
exact `record_sha256` of `attempt_record.json` and the canonical
`payload_sha256` of the request handoff. Everything in this document
that freezes, verifies, backs up or restores evidence requires a valid
seal and re-verifies these pins from the actual bytes. A corrupt or
mismatched seal/record is a bounded integrity error — the attempt is
never re-run and the evidence is never invented.

## 3. Recovery checkpoints

An interrupted attempt resumes deterministically from the artifacts
already on disk, in this order (each artifact is a checkpoint written
before the next):

    request.json -> config generation -> rail (incremental invocations.json)
    -> attempt_record.json -> lessons_learned.jsonl -> final rail
    -> terminal clear-request -> attempt_seal.json -> request_status.json

A re-invocation of the same request payload, under the request lock,
decides before doing anything: a sealed identical payload REPLAYS (the
existing record returns unchanged, zero writes); a conflicting payload
is refused; a valid unsealed record is RECOVERED through the idempotent
finalization tail (no re-harvest, lessons never duplicated); a crash
between the seal and the status update self-heals on the next replay.

## 4. Secret redaction — the durable config never keeps the key

The live `harvester.local_llm.api_key` is needed only while the
Harvester LLM invocations run. The CA therefore redacts
`local_llm.api_key` to `""` in the attempt's generated
`<attempt_dir>/categories.yaml` (model/base_url and every other key
intact) in a `finally` on EVERY exit path of an attempt: normal
completion, a G1 license-policy block, an exception after config
generation, and the G2 replay/recovery returns. The Harvester accepts
the empty placeholder for its non-LLM levers (`--list-requests`,
`--clear-request`, `--export-check`, ...). The rail argv, the record's
`generated.config` and the receipts keep pointing at the durable
`categories.yaml` — only its `api_key` value is emptied.

`evidence` freeze additionally redacts a crash-left live key BEFORE
hashing the config, and refuses to freeze when the redaction cannot be
verified. QAQC witnesses the rule by running with a known distinct key
and asserting the secret is absent from every file under the request
dir, the manifest, the bundle and a restored target.

## 5. Frozen evidence — `corpus-architect evidence`

    corpus-architect evidence --request-dir DIR [--attempt N] [--verify] [--format md|json]

`evidence` writes (freeze) or checks (`--verify`, read-only) the
attempt's `evidence_manifest.json`: the deterministic SHA-256/bytes
inventory of the sealed attempt artifacts — the attempt record and
seal, the redacted config, the invocation rail, `request.json`,
`qaqc_protocol.md`, the package manifest/export reports (including the
G1 discovery copy), the license-policy receipt and frozen snapshot, the
architect decision/ack when present, the request-level
`request_status.json` / `lessons_learned.jsonl` /
`tombstone_reconciliation.json`, and the disposition outbox envelope —
pinned to the seal's record/seal/payload hashes. `--attempt` omitted
operates on every sealed attempt (sorted). Freeze is idempotent (an
identical replay writes nothing) and a corrupt/tampered manifest is a
bounded integrity error that is never overwritten; run freeze again
only from a clean state. `--verify` recomputes every artifact hash from
disk and writes nothing. Freeze runs under the request lock; verify
does not.

## 6. Backup and restore — the DB and its generation move together

    corpus-architect backup --request-dir DIR --attempt N --out DIR [--format md|json]
    corpus-architect restore --backup DIR --target DIR [--format md|json]

The Harvester state DB and its paired output/provenance generation
(`harvested_datasets/`) are ONE unit: a backup that carries one without
the other is not a rollback point.

- **Backup** requires a sealed attempt and a valid, current frozen
  evidence manifest (run `evidence` first; a missing/stale/tampered
  manifest is refused). Under the request lock and with the Harvester
  run lock absent, it byte-copies `harvester_state.db`, every file under
  `harvested_datasets/`, the evidence manifest and every listed evidence
  artifact into `--out` (absent or empty; built in a staging dir and
  renamed — no partial bundles), and writes `backup_manifest.json`
  pinning every bundle file's SHA-256/bytes plus
  `state_db_sha256`, `output_tree_sha256` (SHA-256 over the sorted
  `path\tsha256\n` lines of the output generation),
  `evidence_manifest_sha256` and the record/seal/payload pins. The
  source is never modified; no SQLite file is ever opened — byte-copy
  only.
- **Restore** verifies BEFORE any write: the exact bundle file set, every
  file's sha256/bytes, every pin, the sealed record/seal correlation and
  the embedded evidence manifest. Only then are all bundle files
  (except `backup_manifest.json`) restored into `--target` (absent or
  empty) via atomic staging; any failure leaves the target untouched.
  Manifest paths are always safe relative paths — absolute, drive-prefixed,
  backslash or `..` traversal paths are refused before any write.

## 7. Rollback reference

To roll a request's attempt back to a known-good frozen state:

1. Stop the Harvester; confirm `<state_db>.lock` is gone.
2. `corpus-architect evidence --request-dir <dir> --attempt <n> --verify`
   — the frozen evidence must verify before it is trusted.
3. `corpus-architect backup --request-dir <dir> --attempt <n> --out <bundle>`
   — the quiescent bundle is the rollback point.
4. On rollback: `corpus-architect restore --backup <bundle> --target <dir>`
   into a fresh target (or a prepared empty dir), then verify the
   restored evidence manifest inside the target.

Restoring over the ORIGINAL attempt dir is refused by design: the
target must be absent or empty, and the sealed record/seal are
immutable. A rollback therefore always produces a new workspace whose
bytes are identical to the frozen bundle, never a mutation of history.

## 8. Destination scope

Every artifact governed by this rule — the frozen package, its
disposition and any restored generation — targets `private-internal`
storage only (the G3 disposition `destination` and the G4 release gate
enforce the same scope). No artifact here is published externally;
promotion is a separate owner decision with its own release-gate
evidence.
