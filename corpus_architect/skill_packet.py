"""Read-only intake for skill evidence staged by the NCM Platform."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .errors import CorpusArchitectError


def inspect_skill_packet(packet: Path) -> dict:
    """Validate packet integrity and summarize candidates for human review."""
    try:
        manifest_bytes = (packet / "manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        candidates = (packet / "candidates.jsonl").read_bytes()
        if (
            manifest["schema_version"] != 1
            or manifest["status"] != "pending_corpus_review"
            or hashlib.sha256(candidates).hexdigest() != manifest["candidates_sha256"]
        ):
            raise ValueError("schema, status or candidate digest mismatch")
        inventory = {entry["id"]: entry for entry in manifest["entries"]}
        if len(inventory) != len(manifest["entries"]):
            raise ValueError("duplicate source IDs")
        expected = {key for key, entry in inventory.items() if entry["use"] == "training_candidate"}
        review = {}
        for line in candidates.decode("utf-8").split("\n"):
            if not line:
                continue
            row = json.loads(line)
            evidence = row["skill_evidence"]
            entry_id = evidence["id"]
            if entry_id not in expected or entry_id in review:
                raise ValueError("unexpected or duplicate candidate ID")
            source = inventory[entry_id]
            if (
                any(evidence.get(key) != value for key, value in source.items())
                or row["source_dataset"] != manifest["repository"]
                or row["sha"] != manifest["revision"]
                or row["rights_disposition"] != source["rights_disposition"]
                or hashlib.sha256(row["full_code"].encode("utf-8")).hexdigest() != evidence["code_sha256"]
            ):
                raise ValueError("candidate lineage or code digest mismatch")
            review[entry_id] = {
                "domain": row["domain"],
                "lineage_group": row["lineage_group"],
                "path": source["path"],
                "selector": evidence["selector"],
                "rights_disposition": source["rights_disposition"],
                "execution_status": source["execution_status"],
            }
        if set(review) != expected or len(review) != manifest["candidate_count"]:
            raise ValueError("candidate inventory or count mismatch")
        return {
            "status": "pending_corpus_review",
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "repository": manifest["repository"],
            "revision": manifest["revision"],
            "target_version": manifest["target_version"],
            "reference_count": len(inventory) - len(review),
            "candidates": review,
        }
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        detail = " ".join(str(exc).split())[:350]
        raise CorpusArchitectError(f"invalid skill packet: {detail}") from exc
