#!/usr/bin/env python
"""Offline verifier for a retained release_trace directory (read-only)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace-dir", required=True)
    ap.add_argument("--package-dir", default=None)
    args = ap.parse_args()
    td = Path(args.trace_dir)
    failures: list[str] = []

    def ck(name: str, ok: bool) -> None:
        print(("PASS  " if ok else "FAIL  ") + name)
        if not ok:
            failures.append(name)

    trace = load(td / "release_delivery_trace.json")
    receipt = load(td / "consumer_receipt.json")
    decision = load(td / "architect_decision.json")
    ack = load(td / "architect_decision.ack.json")
    envelope = (td / "disposition_envelope.json").read_bytes()
    evidence = load(td / "evidence_manifest.json")
    manifest = load(td / "release_package_manifest.json")
    gate = load(td / "release_gate_report.json")
    manifest_sha = hashlib.sha256((td / "release_package_manifest.json").read_bytes()).hexdigest()

    ck("trace kind/schema", trace.get("kind") == "corpus-architect-release-delivery-trace"
       and trace.get("schema_version") == 1)
    ck("receipt kind/schema", receipt.get("kind") == "corpus-architect-downstream-consumer-receipt"
       and receipt.get("schema_version") == 1)
    ck("disposition_id consistent (decision/ack/receipt/trace)",
       decision["disposition_id"] == ack["disposition_id"] == receipt["disposition_id"] == trace["disposition_id"])
    ck("manifest sha256 consistent (file/gate/receipt/trace pins)",
       manifest_sha == gate["manifest"]["sha256"] == receipt["release_package_manifest_sha256"]
       == trace["release_package_manifest_sha256"])
    ck("CA disposition package pins are the sealed-attempt harvest manifest/export report",
       decision["package"]["manifest"]["sha256"] != manifest_sha
       and decision["package"]["export_report"]["sha256"] != manifest_sha)
    ck("gate passed exit 0 issues empty", gate["status"] == "passed" and gate["exit_code"] == 0
       and gate["issues"] == [])
    ck("destination_scope private-internal (spec/manifest/gate/receipt/trace)",
       manifest["destination_scope"] == gate["destination_scope"] == receipt["destination_scope"]
       == trace["destination_scope"] == "private-internal")
    ck("consumer accepted and all checks true", receipt["accepted"] is True and trace["accepted"] is True
       and all(receipt["checks"].values()))
    ck("ack correlates envelope bytes (byte-identical decision envelope + sha256)",
       envelope == (td / "architect_decision.json").read_bytes()
       and ack["envelope_sha256"] == sha(envelope)
       and ack["disposition_sha256"] == sha((td / "architect_decision.json").read_bytes())
       and ack["status"] == "acknowledged")
    ck("decision/ack/evidence sha256 pins match",
       trace["architect_decision_sha256"] == sha((td / "architect_decision.json").read_bytes())
       and trace["ack_sha256"] == sha((td / "architect_decision.ack.json").read_bytes())
       and trace["evidence_manifest_sha256"] == sha((td / "evidence_manifest.json").read_bytes())
       and receipt["architect_decision_sha256"] == trace["architect_decision_sha256"]
       and receipt["ack_sha256"] == trace["ack_sha256"]
       and receipt["evidence_manifest_sha256"] == trace["evidence_manifest_sha256"])
    ck("evidence manifest artifact hashes match the copies in trace dir",
       all((td / Path(a["path"]).name).is_file() and sha((td / Path(a["path"]).name).read_bytes()) == a["sha256"]
           for a in evidence["artifacts"]
           if Path(a["path"]).name in {"architect_decision.json", "architect_decision.ack.json"}))
    ck("trace files hashes/bytes match",
       all((td / name).is_file() and sha((td / name).read_bytes()) == info["sha256"]
           and (td / name).stat().st_size == info["bytes"]
           for name, info in trace["files"].items()))
    ck("consumer_receipt_sha256 pin matches file",
       trace["consumer_receipt_sha256"] == sha((td / "consumer_receipt.json").read_bytes()))
    ck("decision approved_datasets match manifest contributors",
       sorted(decision["approved_datasets"]) == sorted({c["dataset_id"] for c in manifest["contributors"]}))
    ck("receipt contributors/categories match manifest",
       receipt["package_contributors"] == len(manifest["contributors"])
       and receipt["package_categories"] == manifest["categories"])
    if args.package_dir:
        pkg = Path(args.package_dir)
        listed = {e["path"]: e for e in manifest["files"]}
        actual = {p.relative_to(pkg).as_posix() for p in pkg.rglob("*")
                  if p.is_file() and p.relative_to(pkg).as_posix() != "release_package_manifest.json"}
        ck("package dir file set/hashes match manifest",
           set(listed) == actual
           and all((pkg / rel).is_file() and sha((pkg / rel).read_bytes()) == e["sha256"]
                   and (pkg / rel).stat().st_size == e["bytes"] for rel, e in listed.items()))
        ck("package manifest bytes match trace copy", (pkg / "release_package_manifest.json").read_bytes()
           == (td / "release_package_manifest.json").read_bytes())
    print()
    if failures:
        print("FAILED: " + "; ".join(failures))
        return 1
    print("SUMMARY: all release-trace checks PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
