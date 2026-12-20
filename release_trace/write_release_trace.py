#!/usr/bin/env python
"""Build a downstream consumer receipt + correlated release-delivery trace.

Offline/read-only over the CA request attempt + G4 frozen package; writes only
inside --trace-dir (consumer_receipt.json, release_delivery_trace.json,
copies of decision/ack/envelope/evidence-manifest/package-manifest/gate-report,
and release_delivery_trace.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha_file(path: Path) -> str:
    return sha(path.read_bytes())


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(doc, indent=2, allow_nan=False) + "\n").encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--request-dir", required=True)
    ap.add_argument("--attempt", type=int, required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--package-dir", required=True)
    ap.add_argument("--gate-report", required=True)
    ap.add_argument("--trace-dir", required=True)
    ap.add_argument("--consumer", default="private-internal-training-intake")
    args = ap.parse_args()

    rd = Path(args.request_dir).resolve()
    ad = rd / f"attempt-{args.attempt}"
    pkg = Path(args.package_dir).resolve()
    gate_path = Path(args.gate_report).resolve()
    trace = Path(args.trace_dir).resolve()
    trace.mkdir(parents=True, exist_ok=True)

    record_path = ad / "attempt_record.json"
    seal_path = ad / "attempt_seal.json"
    decision_path = ad / "architect_decision.json"
    ack_path = ad / "architect_decision.ack.json"
    envelope_path = rd / "dispositions" / f"DISP-{rd.name}-attempt-{args.attempt}.json"
    evidence_path = ad / "evidence_manifest.json"
    manifest_path = pkg / "release_package_manifest.json"

    record_raw = record_path.read_bytes()
    seal_raw = seal_path.read_bytes()
    record = json.loads(record_raw)
    seal = json.loads(seal_raw)
    decision_raw = decision_path.read_bytes()
    decision = json.loads(decision_raw)
    ack_raw = ack_path.read_bytes()
    ack = json.loads(ack_raw)
    envelope_raw = envelope_path.read_bytes()
    evidence_raw = evidence_path.read_bytes()
    evidence = json.loads(evidence_raw)
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    manifest_sha = sha(manifest_raw)
    gate_raw = gate_path.read_bytes()
    gate = json.loads(gate_raw)
    gate_sha = sha(gate_raw)
    spec_raw = Path(args.spec).read_bytes()
    spec = json.loads(spec_raw)

    checks: dict[str, bool] = {}
    checks["seal_record_sha256_matches"] = seal["record_sha256"] == sha(record_raw)
    checks["decision_record_sha256_matches"] = decision["record_sha256"] == sha(record_raw)
    checks["decision_payload_sha256_matches"] = decision["payload_sha256"] == seal["payload_sha256"]
    checks["decision_seal_sha256_matches"] = decision["seal_sha256"] == sha(seal_raw)
    checks["decision_is_submit"] = decision["decision"]["decision"] == "submit"
    checks["ack_status_acknowledged"] = ack.get("status") == "acknowledged"
    checks["ack_disposition_id_matches"] = ack["disposition_id"] == decision["disposition_id"]
    checks["ack_envelope_sha256_matches"] = ack["envelope_sha256"] == sha(envelope_raw)
    checks["ack_envelope_bytes_match_decision"] = envelope_raw == decision_raw
    checks["evidence_manifest_pins_attempt"] = (
        evidence["request_id"] == record["request_id"] and evidence["attempt"] == args.attempt
        and evidence["record_sha256"] == sha(record_raw)
        and evidence["seal_sha256"] == sha(seal_raw)
        and evidence["payload_sha256"] == seal["payload_sha256"]
    )
    checks["evidence_lists_decision_ack"] = {
        f"attempt-{args.attempt}/architect_decision.json",
        f"attempt-{args.attempt}/architect_decision.ack.json",
    } <= {a["path"] for a in evidence["artifacts"]}
    checks["gate_status_passed"] = gate.get("status") == "passed" and gate.get("exit_code") == 0
    checks["gate_issues_empty"] = gate.get("issues") == []
    checks["gate_manifest_sha_matches"] = gate.get("manifest", {}).get("sha256") == manifest_sha
    checks["gate_manifest_verified"] = gate.get("manifest", {}).get("verified") is True
    checks["gate_scope_private_internal"] = (
        gate.get("destination_scope") == "private-internal"
        and manifest.get("destination_scope") == "private-internal"
        and spec.get("destination_scope") == "private-internal"
    )
    checks["gate_split_integrity_ok"] = gate.get("split_integrity", {}).get("ok") is True
    checks["manifest_schema_1"] = manifest.get("schema_version") == 1
    # Every package file matches the manifest, and no extra files exist.
    listed = {e["path"]: e for e in manifest["files"]}
    actual = {
        p.relative_to(pkg).as_posix()
        for p in pkg.rglob("*")
        if p.is_file() and p.relative_to(pkg).as_posix() != "release_package_manifest.json"
    }
    checks["manifest_file_set_exact"] = set(listed) == actual
    checks["manifest_file_hashes_match"] = all(
        (pkg / rel).is_file() and sha_file(pkg / rel) == e["sha256"]
        and (pkg / rel).stat().st_size == e["bytes"]
        for rel, e in listed.items()
    )
    # Views contents match manifest views (rows/sha/bytes).
    view_ok = True
    for cat, views in manifest["views"].items():
        for name, info in views.items():
            vp = pkg / "harvested_datasets" / cat / name
            if not info["exists"]:
                view_ok = view_ok and not vp.exists()
                continue
            if not vp.is_file():
                view_ok = False
                continue
            raw = vp.read_bytes()
            rows = sum(1 for ln in raw.decode("utf-8").splitlines() if ln.strip())
            view_ok = view_ok and rows == info["rows"] and sha(raw) == info["sha256"] and len(raw) == info["bytes"]
    checks["manifest_views_match_files"] = view_ok
    checks["manifest_views_nonempty"] = all(
        info["exists"] and info["rows"] > 0
        for cat in manifest["categories"]
        for info in manifest["views"][cat].values()
    )
    # Approved contributors reconcile disposition decision/approved_datasets to package.
    manifest_contribs = {
        (c["dataset_id"], c["category"], c["revision"])
        for c in manifest["contributors"]
    }
    decision_contribs = {
        (c["dataset_id"], c["category"], c["revision"])
        for c in decision.get("contributors", [])
        if c.get("verdict") == "ALLOWED"
    }
    checks["disposition_contributors_match_manifest"] = bool(manifest_contribs) and manifest_contribs == decision_contribs
    checks["disposition_approved_datasets_match"] = sorted(decision.get("approved_datasets", [])) == sorted(
        {c["dataset_id"] for c in manifest["contributors"]}
    )
    checks["all_checks_true"] = all(checks.values())

    accepted = checks["all_checks_true"]
    receipt = {
        "schema_version": 1,
        "kind": "corpus-architect-downstream-consumer-receipt",
        "disposition_id": decision["disposition_id"],
        "request_id": record["request_id"],
        "attempt": args.attempt,
        "record_sha256": sha(record_raw),
        "seal_sha256": sha(seal_raw),
        "architect_decision_sha256": sha(decision_raw),
        "ack_sha256": sha(ack_raw),
        "disposition_envelope_sha256": sha(envelope_raw),
        "evidence_manifest_sha256": sha(evidence_raw),
        "release_package_manifest_sha256": manifest_sha,
        "release_gate_report_sha256": gate_sha,
        "destination_scope": "private-internal",
        "consumer": args.consumer,
        "accepted": accepted,
        "accepted_at": utc_now(),
        "package_dir": pkg.as_posix(),
        "package_categories": manifest["categories"],
        "package_contributors": len(manifest["contributors"]),
        "checks": checks,
    }
    receipt_path = trace / "consumer_receipt.json"
    atomic_write_json(receipt_path, receipt)

    copies = {
        "architect_decision.json": decision_raw,
        "architect_decision.ack.json": ack_raw,
        "disposition_envelope.json": envelope_raw,
        "evidence_manifest.json": evidence_raw,
        "release_package_manifest.json": manifest_raw,
        "release_gate_report.json": gate_raw,
        "release_trace_spec.json": spec_raw,
    }
    for name, raw in copies.items():
        (trace / name).write_bytes(raw)

    trace_doc = {
        "schema_version": 1,
        "kind": "corpus-architect-release-delivery-trace",
        "request_id": record["request_id"],
        "attempt": args.attempt,
        "disposition_id": decision["disposition_id"],
        "destination_scope": "private-internal",
        "record_sha256": sha(record_raw),
        "seal_sha256": sha(seal_raw),
        "architect_decision_sha256": sha(decision_raw),
        "ack_sha256": sha(ack_raw),
        "disposition_envelope_sha256": sha(envelope_raw),
        "evidence_manifest_sha256": sha(evidence_raw),
        "release_package_manifest_sha256": manifest_sha,
        "release_gate_report_sha256": gate_sha,
        "consumer_receipt_sha256": sha_file(receipt_path),
        "consumer": args.consumer,
        "accepted": accepted,
        "created_at": utc_now(),
        "files": {
            name: {"sha256": sha(raw), "bytes": len(raw)}
            for name, raw in sorted(copies.items())
        },
        "checks": checks,
    }
    trace_path = trace / "release_delivery_trace.json"
    atomic_write_json(trace_path, trace_doc)

    md = [
        f"# Release-delivery trace - {record['request_id']} attempt {args.attempt}",
        "",
        f"- disposition_id: `{decision['disposition_id']}`",
        f"- release_package_manifest_sha256: `{manifest_sha}`",
        f"- release_gate_report_sha256: `{gate_sha}` (status passed, exit 0)",
        f"- consumer_receipt_sha256: `{trace_doc['consumer_receipt_sha256']}` (accepted={accepted})",
        f"- architect_decision_sha256: `{sha(decision_raw)}`",
        f"- ack_sha256: `{sha(ack_raw)}`",
        f"- evidence_manifest_sha256: `{sha(evidence_raw)}`",
        f"- destination_scope: `private-internal`",
        f"- record_sha256: `{sha(record_raw)}`",
        f"- seal_sha256: `{sha(seal_raw)}`",
        "",
        "All correlation checks: " + ("PASS" if accepted else "FAIL"),
    ]
    (trace / "release_delivery_trace.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "trace_dir": trace.as_posix(),
        "disposition_id": decision["disposition_id"],
        "release_package_manifest_sha256": manifest_sha,
        "consumer_receipt_sha256": trace_doc["consumer_receipt_sha256"],
        "accepted": accepted,
        "failed_checks": [k for k, v in checks.items() if not v],
    }, indent=2))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
