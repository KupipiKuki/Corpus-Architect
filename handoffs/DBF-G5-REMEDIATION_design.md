# DBF-G5-REMEDIATION — design (review closure, 2026-12-20)

**Basis:** Sol release review (initial verdict: hold), two G5 findings:
1. Later attempts invalidate earlier frozen evidence — attempt 1 was frozen/verified,
   then an authorized attempt 2 sealed; attempt 1 failed `verify`, `freeze` and
   `backup` because the request-level `lessons_learned.jsonl` changed during normal
   operation.
2. A restored generation can still target the original workspace — restored
   `attempt-<n>/categories.yaml` still resolves `state_db`/`output_dir` to the
   original attempt; reusing it could act on the original database.

**Fix (CA v0.12.0; schemas unchanged):**

## R1 — attempt-scoped snapshots of mutable request records

The mutable request-level records (`request_status.json`, `lessons_learned.jsonl`,
`tombstone_reconciliation.json`) are snapshot at **first freeze** of an attempt into
`<attempt_dir>/evidence_snapshot/<name>` (byte-exact copies, atomic write, never
overwritten). The frozen evidence manifest lists the snapshot paths
(`attempt-<n>/evidence_snapshot/<name>`) instead of the live request-level paths.
`verify`, `freeze` replay and `backup` derive the expected artifact set from the
attempt dir + existing snapshot dir (known names) + disposition envelope when the
attempt decision exists; live request-level records are no longer read or required
by earlier attempts. A later attempt can mutate `request_status.json`/`lessons_learned.jsonl`
without invalidating attempt 1. Snapshot files live under the attempt dir, so
backup bundles them via the manifest inventory and restore restores them; restored
evidence verifies byte-for-byte. Refresh of a manifest for newly appeared attempt-level
artifacts (e.g. disposition) does not create new request-level snapshots; identical
replay remains zero-write. Manifest keys/shape and schema_version 1 are unchanged;
v0.11-era manifests that recorded live request-level paths are not migrated.

## R2 — restored operational config + read-only preflight

`restore` continues to restore every bundle file byte-identical (the frozen
`categories.yaml` remains untouched evidence). It additionally writes a separate
operational config `attempt-<n>/restored_operational_config.yaml` derived from the
frozen config with:
- `harvester.state_db` = absolute posix path of the restored DB in the target
  (`<target>/attempt-<n>/harvester_state.db`),
- `harvester.output_dir` = absolute posix path of the restored paired output tree
  (`<target>/attempt-<n>/harvested_datasets`),
- `harvester.local_llm.api_key == ""` (frozen redaction required/verified),
- every other key/category preserved; UTF-8/LF atomic write.

The operational config is generated into restore staging before the atomic target
rename, is not part of the backup bundle or frozen manifest, and a failure leaves
the target untouched. Restore JSON/md output exposes `operational_config`,
`operational_state_db`, `operational_output_dir`.
A read-only preflight helper (`evidence.preflight_restored_config(target_dir, attempt)`)
validates the operational config: it parses, api_key is empty, `state_db` and
`output_dir` are absolute paths strictly inside the target and exist, and the
restored frozen evidence verifies. Operators must use ONLY the operational config
for Harvester operations on a restored workspace; the frozen evidence config is
never reused as a runtime config.

## R3 — docs / version / tests

- `docs/OPERATING_EVIDENCE_ROLLBACK.md` updated (snapshot rule, bundle/restore
  contents, rollback procedure using restored operational config + preflight/export
  check).
- Version 0.12.0 in both literals + drift pins; `tests/test_disposition.py`
  version-pin literal 0.11.0 -> 0.12.0 (two lines only, mechanical).
- `tests/test_evidence.py` updated for snapshot paths/operational config plus new
  regression tests and two new copy-based mutants (g/h), six existing mutants kept.

**Acceptance:** attempt 1 frozen/verified then attempt 2 sealed -> attempt 1 verify,
freeze replay (zero-write), backup and restore verify all succeed and contain the
attempt-1 snapshot; restored frozen evidence preserves bytes while operational config
points only inside the restored target and preflight passes with the original
workspace unavailable; batteries/QAQC/auditor pass.
