# Release-delivery trace — G3 disposition + G4 frozen package + downstream consumer receipt

**Purpose (Sol G3/G4 release-review closure):** the CA G3 acknowledgement
(`architect_decision.ack.json`) confirms local persistence only. A release
delivery needs one correlated trace retained together: the disposition ID, the
G4 frozen package manifest hash, the G4 release-gate receipt (exit 0), and a
downstream consumer receipt proving the consumer verified and accepted the
frozen package against that disposition.

**Live executed trace:** `REQ-2026-12-20-002` (`release_trace/REQ-2026-12-20-002/`)

- **Project Architect request:** `live/release_trace_request.json` — private/internal
  Python candidate (`python_io_exec`, `MatrixStudio Codeforces-Python-Submissions`,
  top_k 1, 30 max samples, criteria C-01/C-02/C-03; approved for the trace).
- **F6 policy application:** `live/f6_private_policy.yaml` — snapshot
  `F6-private-internal-2026-12-16` (sha256 `33a5e49a70f8…`) containing the six
  F6 Codeforces sources; applied via CA `run --license-policy` (G1) using the
  supported `--decide-license` CLI. Receipt status `applied`; one matched entry
  `MatrixStudio/Codeforces-Python-Submissions@5e8f3f770e93aecd82fd7149dfe98fbb64e5395f`
  → final export report contributor `ALLOWED / DECISION_ALLOW`; 16 rows
  (train 14 / eval 2); 0 blocked; 0 view failures. `approved_datasets` = that
  single dataset. CA record outcome `pass-to-architect`, accepted true,
  confidence 1.0.
- **G3 disposition (submit):** `corpus-architect decide --decision submit
  --actor project-architect-trace` →
  `disposition_id = DISP-REQ-2026-12-20-002-attempt-1`,
  destination `corpus/approved`; decision sha256
  `2c711c8558e5c115414569467a5482559cd8ab881cf99f11785500ea450aef3f`,
  acknowledgement sha256
  `f6f06b5925cfe5a846823db73c435f76a815b92ef4dcb87923a806d9a0744bd4`,
  outbox envelope byte-identical to the decision.
- **Frozen evidence (CA v0.12.0):** `evidence_manifest.json` sha256
  `999cdbd459a2e298f3c5b742197adf56a053221ab0ba7fe5c8c174ddd3bc036e`
  (16 artifacts including the attempt-scoped `evidence_snapshot/` of mutable
  request records; `--verify` passes; record/seal pins as below).
- **G4 frozen package:** `gemma_dataset_harvester.py --release-build
  release_trace/REQ-2026-12-20-002/release_spec.json` exited 0, gate `status:
  passed`, `exit_code: 0`, `issues: []`; a separate read-only
  `--release-gate` re-check also exited 0 (`release_gate_recheck_report.json`).
  Frozen package manifest `release_package_manifest.json` sha256
  `e893505d69507d5b4e3dd7fd68ad61d66d634fada53649fb21231d4640b38829`;
  package bytes retained at `package/` (one python category, one approved
  contributor, train/eval views nonempty, split integrity ok, destination
  scope `private-internal`).
- **Downstream acceptance:** `consumer_receipt.json` (kind
  `corpus-architect-downstream-consumer-receipt`, consumer
  `private-internal-training-intake`, `accepted: true`, sha256
  `9db82d1f950b3d972437d1fe2c88a43129346c0f111765f28365c58d7211a8c7`)
  verifies the disposition↔package correlation, every package file
  hash/bytes, manifest-vs-gate receipt, nonempty views, split integrity and
  private-internal scope before acceptance.
- **Correlated trace:** `release_delivery_trace.json` (sha256
  `a3f1b8d14a67f08d8d278f72ee0a89d4a7a91342499d7d1bd0744e52e2361632`)
  ties disposition/ack/envelope/evidence, frozen package manifest, gate
  report and consumer receipt with hashes/bytes/checks. Offline verifier:
  `python release_trace/verify_release_trace.py --trace-dir
  release_trace/REQ-2026-12-20-002 --package-dir
  release_trace/REQ-2026-12-20-002/package` → all checks PASS.
- **Restored-generation proof (Sol G5 finding 2):**
  `restored_export_check_proof.json` records a backup→restore of the sealed
  attempt into a disposable target: the restored frozen `categories.yaml`
  remains byte-identical evidence (still naming the original workspace) and
  restore generated `attempt-1/restored_operational_config.yaml` whose
  absolute `state_db`/`output_dir` point inside the restored target. With the
  original request dir moved away, `preflight_restored_config` passed and
  real Harvester `--export-check --config <restored_operational_config.yaml>`
  exited 0 (1 contributor, 0 blocked, 16 rows) writing its report only inside
  the restored output tree; the original workspace and its frozen evidence
  remained untouched.

**Hashes:** record `2acf33831b6bf374310b2ec5f92a5d58d7c1110bfdbd20788c89f60c8c4da428`; seal
`4279851e1f9702e37a33a5c6234e11cf2dab1f7f93dd1747e3771321c2228926`; gate report
`e2da7c831b4b632740ff9af1fcafe164026e9a3caebcdb0c011083273a8e852a`.

**Live-run environment notes (transparent):** the model endpoint at
`192.168.1.138:9931` currently serves `unsloth/Qwen4-35B-A3B-GGUF:Q4_K_XL`
(`live/release_trace_llm_config.yaml`) rather than the earlier Gemma alias.
HuggingFace streaming range reads intermittently stalled on this host, so the
operator run used a local-only range-GET transport shim
(`live/release_trace_hf_range_transport.py`: same revision-pinned HTTP Range
bytes, small chunks + bounded retries, no semantic change); it is not part of
Harvester/CA production code and was used only for this live trace. The
resulting live request, sealed record, exports and package are real.

**Files in this directory:** `write_release_trace.py` (writer for consumer
receipt + trace copies), `verify_release_trace.py` (offline verifier), and
`REQ-2026-12-20-002/` (retained trace: `release_spec.json`,
`release_trace_spec.json`, `release_gate_report.json`,
`release_gate_recheck_report.json`, `release_package_manifest.json`,
`package/`, `architect_decision.json`, `architect_decision.ack.json`,
`disposition_envelope.json`, `evidence_manifest.json`, `consumer_receipt.json`,
`release_delivery_trace.json`, `release_delivery_trace.md`,
`restored_export_check_proof.json`).
