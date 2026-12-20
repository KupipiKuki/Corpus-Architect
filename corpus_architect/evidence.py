"""DBF-G5-EVIDENCE: frozen evidence, quiescent backup and verified restore
(design DESIGN_G3_G5_FINALIZATION §3).

Three operator surfaces, all dispatched BEFORE ``load_request`` (no
harvester, no LLM, no request validation):

``evidence``   freeze or verify ``<attempt_dir>/evidence_manifest.json`` —
               the deterministic SHA-256/bytes inventory of the frozen
               attempt artifacts (attempt record/seal/redacted config, the
               rail, request/protocol, package reports, policy receipt and
               frozen snapshot, architect decision/ack, the attempt-scoped
               snapshot of the request-level status/lessons/reconciliation
               records and the disposition envelope), pinned to the G2 seal (record/seal/payload hashes). Freeze
               redacts a crash-left ``local_llm.api_key`` BEFORE hashing,
               is idempotent (an identical replay writes nothing), and a
               corrupt/tampered manifest is a bounded integrity error that
               is NEVER overwritten. ``--verify`` is read-only.

``backup``     a quiescent, byte-copy bundle of the attempt's Harvester
               state DB + its paired output/provenance generation + the
               frozen evidence, under the G2 request lock, with
               ``backup_manifest.json`` pinning every bundle file
               (sha256/bytes) plus ``state_db_sha256`` /
               ``output_tree_sha256`` / ``evidence_manifest_sha256`` and
               the record/seal/payload pins. The Harvester run lock
               ``<state_db>.lock`` must be absent; the source is never
               modified. No SQLite access — byte-copy only.

``restore``    strict verify-then-restore: the bundle file set, every file
               hash, every pin and the embedded evidence manifest are
               verified BEFORE any write; the DB and the output generation
               are restored TOGETHER via atomic staging beside the target;
               any failure leaves the target untouched.

Every failure is one bounded EvidenceError line (the harvester
bounded-error idiom, <=400 chars, single line). Manifest paths are always
safe relative posix paths (handoff §6): absolute paths, drive-letter
prefixes, backslashes, empty and ``./..`` segments are refused before any
write. Manifest bytes are LF-only: a CR byte in a persisted evidence or
backup manifest is refused before the document is parsed or its pins are
trusted. The sealed attempt_record.json / attempt_seal.json are READ-ONLY
here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping

import yaml

from . import __version__, configgen, lifecycle, runner
from .disposition import ACK_FILENAME, DISPOSITION_FILENAME, OUTBOX_DIRNAME
from .errors import CorpusArchitectError, EvidenceError, LifecycleError, RecordError
from .license_policy import DISCOVERY_REPORT_FILENAME, FROZEN_SNAPSHOT_FILENAME, RECEIPT_FILENAME
from .loop import (
    EXPORT_REPORT_FILENAME,
    MANIFEST_FILENAME as HARVEST_MANIFEST_FILENAME,
    PROTOCOL_FILENAME,
    REQUEST_FILENAME,
    RAIL_FILENAME,
)
from .request import validate_attempt_record

MANIFEST_FILENAME = "evidence_manifest.json"
BACKUP_MANIFEST_FILENAME = "backup_manifest.json"
BACKUP_KIND = "corpus-architect-backup"
SCHEMA_VERSION = 1
SNAPSHOT_DIRNAME = "evidence_snapshot"

STATE_DB_FILENAME = configgen.STATE_DB_FILENAME
OUTPUT_DIRNAME = configgen.OUTPUT_DIRNAME
CONFIG_FILENAME = configgen.CONFIG_FILENAME

_ERROR_MAX_CHARS = 400
_HEX64 = frozenset("0123456789abcdef")

# Exact deterministic key order of the persisted documents.
MANIFEST_KEYS = (
    "schema_version",
    "request_id",
    "attempt",
    "frozen_at",
    "ca_version",
    "record_sha256",
    "seal_sha256",
    "payload_sha256",
    "config_redacted",
    "artifacts",
)
BACKUP_MANIFEST_KEYS = (
    "schema_version",
    "kind",
    "request_id",
    "attempt",
    "created_at",
    "ca_version",
    "record_sha256",
    "seal_sha256",
    "payload_sha256",
    "evidence_manifest_sha256",
    "state_db_sha256",
    "output_tree_sha256",
    "harvester_lock_absent",
    "files",
)
ARTIFACT_KEYS = ("path", "sha256", "bytes")

# The frozen evidence inventory (request-dir-relative posix paths). The
# attempt-level REQUIRED trio is the sealed record, its seal and the
# redacted config; everything else rides when present.
ATTEMPT_REQUIRED_ARTIFACTS = (
    lifecycle.RECORD_FILENAME,
    lifecycle.SEAL_FILENAME,
    CONFIG_FILENAME,
)
ATTEMPT_OPTIONAL_ARTIFACTS = (
    RAIL_FILENAME,
    REQUEST_FILENAME,
    PROTOCOL_FILENAME,
    f"{OUTPUT_DIRNAME}/{HARVEST_MANIFEST_FILENAME}",
    f"{OUTPUT_DIRNAME}/{EXPORT_REPORT_FILENAME}",
    f"{OUTPUT_DIRNAME}/{DISCOVERY_REPORT_FILENAME}",
    RECEIPT_FILENAME,
    FROZEN_SNAPSHOT_FILENAME,
    DISPOSITION_FILENAME,
    ACK_FILENAME,
)
REQUEST_LEVEL_ARTIFACTS = (
    lifecycle.STATUS_FILENAME,
    lifecycle.LESSONS_FILENAME,
    lifecycle.RECONCILIATION_FILENAME,
)

_EVIDENCE_VIEW_KEYS = (
    "attempt",
    "status",
    "replayed",
    "request_id",
    "manifest_path",
    "record_sha256",
    "seal_sha256",
    "artifact_count",
    "config_redacted",
)


# ------------------------------------------------------------- primitives


def _bound(message: Any) -> str:
    """One bounded single-line operator message (never a raw repr)."""
    text = " ".join(str(message).split())
    return text if len(text) <= _ERROR_MAX_CHARS else text[:_ERROR_MAX_CHARS] + "...[truncated]"


def _error(message: str) -> EvidenceError:
    return EvidenceError(_bound(message))


def _integrity_fault(detail: str) -> EvidenceError:
    return _error(f"evidence manifest integrity fault: {detail}; the manifest is never overwritten")


def _is_exact_int(value: Any) -> bool:
    """An exact int: bool (a subclass of int) and float are NOT ints here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= _HEX64


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _read_bytes(path: Path, fault: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise _error(f"{fault}: {path.as_posix()} could not be read: {exc}") from exc


def _atomic_write_json(path: Path, document: Any) -> None:
    """Atomic temp + os.replace, UTF-8/LF, indent 2, allow_nan=False."""
    try:
        payload = (json.dumps(document, indent=2, allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise _error(f"{path.name} contains a non-finite or unserializable value: {exc}") from exc
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_bytes(payload)
        os.replace(temp, path)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise _error(f"{path.name} could not be written: {path.as_posix()}: {exc}") from exc


def _load_json_object(raw: bytes, fault: str) -> dict[str, Any]:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _error(f"{fault}: not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise _error(f"{fault}: must be a JSON object")
    return data


def _load_manifest_json(raw: bytes, fault: str) -> dict[str, Any]:
    """A persisted manifest is LF-only (the module writes UTF-8/LF and pins
    the exact bytes): ANY CR byte in the raw manifest — CRLF or a lone CR —
    is a bounded refusal BEFORE the document is parsed or its pins trusted.
    Only the line-ending fence is enforced; the JSON formatting itself is
    not (an LF manifest with any valid spacing still loads)."""
    if b"\r" in raw:
        raise _error(f"{fault}: manifest must use LF line endings (CR byte found)")
    if raw and not raw.endswith(b"\n"):
        raise _error(f"{fault}: manifest must end with a final LF byte")
    return _load_json_object(raw, fault)


def _check_attempt_int(attempt: Any) -> None:
    if not _is_exact_int(attempt) or attempt < 1:
        raise _error(f"--attempt must be an exact int >= 1, got {attempt!r}")


def _safe_rel_path(value: Any, label: str) -> str:
    """Handoff §6: every manifest path is a SAFE relative posix path —
    absolute paths, drive-letter prefixes, backslashes, empty segments and
    '.'/'..' segments (any traversal/escape) are refused before any write."""
    if not isinstance(value, str) or not value.strip():
        raise _error(f"{label} must be a non-empty relative posix path string")
    if "\\" in value:
        raise _error(f"{label} must not contain backslashes: {value!r}")
    segments = value.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        raise _error(
            f"{label} must be a safe relative path without empty or '.'/'..' segments: {value!r}"
        )
    if any(":" in segment for segment in segments):
        raise _error(f"{label} must not carry a drive-letter prefix: {value!r}")
    return "/".join(segments)


def _render_output(view: Mapping[str, Any], fmt: str, md_lines: list[str]) -> str:
    if fmt not in ("md", "json"):
        raise _error(f"format must be md|json, got {fmt!r}")
    if fmt == "json":
        return json.dumps(view, indent=2, allow_nan=False) + "\n"
    return "\n".join(md_lines) + "\n"


# ------------------------------------------- D1: sealed-attempt integrity


def _load_sealed_integrity(attempt_dir: Path, attempt: int) -> dict[str, Any]:
    """The sealed attempt's correlation pins: the G2 seal is valid, the
    attempt record exists, validates, its exact bytes hash to
    ``seal.record_sha256``, the keys match and
    ``payload_sha256(record.handoff) == seal.payload_sha256``."""
    try:
        seal = lifecycle.read_seal(attempt_dir)
    except LifecycleError as exc:
        raise _error(f"sealed-attempt integrity fault: {exc}") from exc
    if seal is None:
        raise _error(
            f"attempt is not sealed: {lifecycle.seal_path(attempt_dir).as_posix()} is absent; "
            "evidence requires a sealed (G2) attempt"
        )
    seal_payload = _read_bytes(lifecycle.seal_path(attempt_dir), "sealed-attempt integrity fault")
    seal_sha256 = _sha256_bytes(seal_payload)
    record_path = attempt_dir / lifecycle.RECORD_FILENAME
    if not record_path.is_file():
        raise _error(
            f"sealed-attempt integrity failure: {lifecycle.RECORD_FILENAME} is missing: "
            f"{record_path.as_posix()}"
        )
    record_payload = _read_bytes(record_path, "sealed-attempt integrity failure")
    record = _load_json_object(record_payload, "sealed-attempt integrity failure: attempt_record.json")
    try:
        validate_attempt_record(record)
    except RecordError as exc:
        raise _error(f"sealed-attempt integrity failure: attempt_record.json: {exc}") from exc
    record_sha256 = _sha256_bytes(record_payload)
    if record_sha256 != seal["record_sha256"]:
        raise _error(
            "sealed-attempt integrity failure: attempt_record.json sha256 does not match the "
            f"seal record_sha256 for ({record.get('request_id')}, {attempt})"
        )
    if record["request_id"] != seal["request_id"] or record["attempt"] != seal["attempt"]:
        raise _error(
            f"attempt seal key mismatch: seal holds ({seal['request_id']}, {seal['attempt']}), "
            f"the attempt record holds ({record['request_id']}, {record['attempt']})"
        )
    try:
        payload_sha256 = lifecycle.payload_sha256(record["handoff"])
    except LifecycleError as exc:
        raise _error(f"sealed-attempt integrity failure: {exc}") from exc
    if payload_sha256 != seal["payload_sha256"]:
        raise _error(
            "sealed-attempt integrity failure: payload_sha256 of record.handoff does not match "
            f"the seal payload_sha256 for ({record['request_id']}, {attempt})"
        )
    return {
        "record": record,
        "record_sha256": record_sha256,
        "seal": seal,
        "seal_sha256": seal_sha256,
        "payload_sha256": payload_sha256,
    }


# ----------------------------------------- D2: the artifact inventory


def _disposition_envelope_rel(request_id: str, attempt: int) -> str:
    # Mirrors disposition._disposition_id: DISP-<request_id>-attempt-<n>.
    return f"{OUTBOX_DIRNAME}/DISP-{request_id}-attempt-{attempt}.json"


def _expected_artifact_paths(
    request_dir: Path, attempt_dir: Path, attempt: int, request_id: str
) -> list[str]:
    """The request-dir-relative posix paths the manifest must cover: the
    required attempt trio, the optional attempt artifacts that exist, the
    EXISTING attempt-scoped snapshots of the mutable request-level records
    (DBF-G5-REMEDIATION R1 — never the live root request-level files), and
    the disposition envelope when the decision exists."""
    prefix = attempt_dir.name
    paths: list[str] = []
    for name in ATTEMPT_REQUIRED_ARTIFACTS:
        if not (attempt_dir / name).is_file():
            raise _error(
                f"required evidence artifact is missing: {prefix}/{name}; refusing to freeze"
            )
        paths.append(_safe_rel_path(f"{prefix}/{name}", "required artifact path"))
    for name in ATTEMPT_OPTIONAL_ARTIFACTS:
        if (attempt_dir / name).is_file():
            paths.append(_safe_rel_path(f"{prefix}/{name}", "artifact path"))
    for name in REQUEST_LEVEL_ARTIFACTS:
        if (attempt_dir / SNAPSHOT_DIRNAME / name).is_file():
            paths.append(
                _safe_rel_path(f"{prefix}/{SNAPSHOT_DIRNAME}/{name}", "snapshot artifact path")
            )
    if (attempt_dir / DISPOSITION_FILENAME).is_file():
        envelope_rel = _disposition_envelope_rel(request_id, attempt)
        if (request_dir / envelope_rel).is_file():
            paths.append(_safe_rel_path(envelope_rel, "disposition envelope path"))
    return sorted(set(paths))


def _capture_request_snapshots(request_dir: Path, attempt_dir: Path) -> None:
    """DBF-G5-REMEDIATION (R1): byte-copy the live mutable request-level
    records into ``<attempt_dir>/evidence_snapshot/<name>`` — atomic temp +
    ``os.replace``, NEVER overwriting an existing snapshot. Capture happens
    only at the FIRST freeze of an attempt, so a later authorized attempt
    mutating ``request_status.json``/``lessons_learned.jsonl`` cannot
    invalidate this attempt's frozen evidence."""
    snapshot_dir = attempt_dir / SNAPSHOT_DIRNAME
    for name in REQUEST_LEVEL_ARTIFACTS:
        source = request_dir / name
        if not source.is_file():
            continue
        target = snapshot_dir / name
        if target.exists():
            continue
        raw = _read_bytes(source, "request-level record could not be read for the snapshot")
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + ".snapshot.tmp")
        try:
            temp.write_bytes(raw)
            os.replace(temp, target)
        except OSError as exc:
            try:
                temp.unlink()
            except OSError:
                pass
            raise _error(f"evidence snapshot {name} could not be written: {exc}") from exc


def _artifact_entries(request_dir: Path, paths: list[str]) -> list[dict[str, Any]]:
    """The sorted ``{path, sha256, bytes}`` inventory of the frozen files."""
    entries: list[dict[str, Any]] = []
    for rel in sorted(paths):
        raw = _read_bytes(request_dir / rel, "evidence artifact could not be read")
        entries.append({"path": rel, "sha256": _sha256_bytes(raw), "bytes": len(raw)})
    return entries


def _ensure_config_redacted(attempt_dir: Path) -> None:
    """V1/V2: freeze redacts a crash-left live ``local_llm.api_key`` BEFORE
    hashing, and refuses to proceed when the redaction cannot be verified."""
    config_path = attempt_dir / CONFIG_FILENAME
    if not config_path.is_file():
        raise _error(
            f"generated config is missing: {config_path.as_posix()}; refusing to freeze"
        )
    try:
        configgen.redact_config_api_key(config_path)
    except CorpusArchitectError as exc:
        raise _error(f"config redaction failed: {exc}") from exc
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise _error(f"generated config could not be verified after redaction: {exc}") from exc
    api_key = None
    if isinstance(data, dict) and isinstance(data.get("harvester"), dict):
        local_llm = data["harvester"].get("local_llm")
        if isinstance(local_llm, dict):
            api_key = local_llm.get("api_key")
    if api_key != "":
        raise _error(
            "config redaction could not be verified: harvester.local_llm.api_key is not the "
            "empty string; refusing to freeze the evidence"
        )


# ------------------------------------- D3: strict manifest validation


def _validate_manifest_document(data: Any, where: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise _error(f"{where} must be a JSON object")
    unknown = sorted(set(data) - set(MANIFEST_KEYS), key=str)
    missing = sorted(set(MANIFEST_KEYS) - set(data), key=str)
    if unknown or missing:
        raise _error(f"{where} unknown key(s) {unknown} / missing key(s) {missing}")
    if not _is_exact_int(data["schema_version"]) or data["schema_version"] != SCHEMA_VERSION:
        raise _error(f"{where} schema_version must be exactly {SCHEMA_VERSION}")
    if not _non_empty_str(data["request_id"]):
        raise _error(f"{where} request_id must be a non-empty string")
    if not _is_exact_int(data["attempt"]) or data["attempt"] < 1:
        raise _error(f"{where} attempt must be an exact int >= 1")
    if not _non_empty_str(data["frozen_at"]):
        raise _error(f"{where} frozen_at must be a non-empty string")
    if not _non_empty_str(data["ca_version"]):
        raise _error(f"{where} ca_version must be a non-empty string")
    for field in ("record_sha256", "seal_sha256", "payload_sha256"):
        if not _is_hex64(data[field]):
            raise _error(f"{where} {field} must be a 64-char lowercase sha256 hex digest")
    if not isinstance(data["config_redacted"], bool):
        raise _error(f"{where} config_redacted must be a boolean")
    artifacts = data["artifacts"]
    if not isinstance(artifacts, list) or not artifacts:
        raise _error(f"{where} artifacts must be a non-empty list")
    seen: set[str] = set()
    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            raise _error(f"{where} artifacts[{index}] must be a JSON object")
        unknown = sorted(set(artifact) - set(ARTIFACT_KEYS), key=str)
        missing = sorted(set(ARTIFACT_KEYS) - set(artifact), key=str)
        if unknown or missing:
            raise _error(f"{where} artifacts[{index}] unknown key(s) {unknown} / missing key(s) {missing}")
        rel = _safe_rel_path(artifact["path"], f"{where} artifacts[{index}].path")
        if not _is_hex64(artifact["sha256"]):
            raise _error(f"{where} artifacts[{index}].sha256 must be a 64-char lowercase hex digest")
        if not _is_exact_int(artifact["bytes"]) or artifact["bytes"] < 0:
            raise _error(f"{where} artifacts[{index}].bytes must be an exact int >= 0")
        if rel in seen:
            raise _error(f"{where} artifacts list the path {rel!r} more than once")
        seen.add(rel)
    if [a["path"] for a in artifacts] != sorted(seen):
        raise _error(f"{where} artifacts must be sorted by path")
    for name in ATTEMPT_REQUIRED_ARTIFACTS:
        required = f"attempt-{data['attempt']}/{name}"
        if required not in seen:
            raise _error(f"{where} artifacts must list the required {required}")
    if f"attempt-{data['attempt']}/{MANIFEST_FILENAME}" in seen:
        raise _error(f"{where} must never hash itself")
    return data


def _load_manifest_strict(path: Path) -> dict[str, Any]:
    """The frozen evidence manifest, from disk: LF-only bytes, then the
    strict structural validation."""
    if not path.is_file():
        raise _error(f"evidence manifest is missing: {path.as_posix()}")
    data = _load_manifest_json(
        _read_bytes(path, "evidence manifest could not be read"), MANIFEST_FILENAME
    )
    return _validate_manifest_document(data, MANIFEST_FILENAME)


def _check_manifest_pins(manifest: Mapping[str, Any], pins: Mapping[str, Any], attempt: int) -> None:
    if manifest["request_id"] != pins["record"]["request_id"] or manifest["attempt"] != attempt:
        raise _integrity_fault(
            f"the manifest holds ({manifest['request_id']}, {manifest['attempt']}) but the "
            f"sealed attempt is ({pins['record']['request_id']}, {attempt})"
        )
    for field in ("record_sha256", "seal_sha256", "payload_sha256"):
        if manifest[field] != pins[field]:
            raise _integrity_fault(f"{field} no longer matches the current sealed attempt files")
    if manifest["config_redacted"] is not True:
        raise _integrity_fault("config_redacted must be true")


def _verify_recorded_artifacts(manifest: Mapping[str, Any], request_dir: Path) -> None:
    """Recompute every listed artifact's sha256/bytes from the current
    files; a missing or changed file is a bounded integrity failure."""
    for artifact in manifest["artifacts"]:
        path = request_dir / artifact["path"]
        if not path.is_file():
            raise _error(f"evidence artifact is missing: {artifact['path']}")
        raw = _read_bytes(path, "evidence artifact could not be read")
        if len(raw) != artifact["bytes"] or _sha256_bytes(raw) != artifact["sha256"]:
            raise _error(
                f"evidence artifact changed since the freeze: {artifact['path']}"
            )


def _recorded_set_is_current(manifest: Mapping[str, Any], expected: list[str]) -> bool:
    """Unknown recorded paths are a bounded integrity fault; a missing
    expected artifact means the freeze is out of date (stale)."""
    recorded = [artifact["path"] for artifact in manifest["artifacts"]]
    expected_set = set(expected)
    unknown = [path for path in recorded if path not in expected_set]
    if unknown:
        raise _integrity_fault(f"the manifest lists unknown artifact path(s) {unknown}")
    return recorded == expected


# ---------------------------------------------------- freeze / verify (V2/V3)


def freeze_evidence(request_dir: Path | str, attempt: int) -> dict[str, Any]:
    """Freeze the sealed attempt's evidence manifest. Idempotent: an
    identical replay writes NOTHING (``replayed: true``, frozen_at kept);
    a manifest whose recorded hashes/pins no longer match the current files
    is a bounded integrity error and is never overwritten; new optional
    artifacts that appeared since the freeze (e.g. a disposition) refresh
    the manifest once all recorded pins still verify. The request-level
    snapshot capture happens only at the FIRST freeze; a refresh never
    adds or rewrites snapshots."""
    request_dir = Path(request_dir)
    _check_attempt_int(attempt)
    attempt = int(attempt)
    attempt_dir = request_dir / f"attempt-{attempt}"
    if not attempt_dir.is_dir():
        raise _error(f"attempt dir not found: {attempt_dir.as_posix()}")
    pins = _load_sealed_integrity(attempt_dir, attempt)
    _ensure_config_redacted(attempt_dir)
    manifest_path = attempt_dir / MANIFEST_FILENAME
    first_freeze = not manifest_path.is_file()
    if first_freeze:
        _capture_request_snapshots(request_dir, attempt_dir)
    expected = _expected_artifact_paths(request_dir, attempt_dir, attempt, pins["record"]["request_id"])
    artifacts = _artifact_entries(request_dir, expected)
    if not first_freeze:
        existing = _load_manifest_strict(manifest_path)
        _check_manifest_pins(existing, pins, attempt)
        _verify_recorded_artifacts(existing, request_dir)
        if _recorded_set_is_current(existing, expected):
            return _evidence_view("frozen", True, attempt, existing, pins, manifest_path)
        # All recorded pins matched; the artifact SET grew since the freeze
        # (e.g. a disposition sidecar appeared) — refreeze the current set.
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "request_id": pins["record"]["request_id"],
        "attempt": attempt,
        "frozen_at": runner.utc_now(),
        "ca_version": __version__,
        "record_sha256": pins["record_sha256"],
        "seal_sha256": pins["seal_sha256"],
        "payload_sha256": pins["payload_sha256"],
        "config_redacted": True,
        "artifacts": artifacts,
    }
    _atomic_write_json(manifest_path, manifest)
    return _evidence_view("frozen", False, attempt, manifest, pins, manifest_path)


def verify_evidence(request_dir: Path | str, attempt: int) -> dict[str, Any]:
    """The read-only verification: the manifest exists, is structurally
    valid, its pins match the current sealed attempt, every recorded
    artifact recomputes to its sha256/bytes, and the recorded set is
    current. Writes nothing (no lock, no manifest)."""
    request_dir = Path(request_dir)
    _check_attempt_int(attempt)
    attempt = int(attempt)
    attempt_dir = request_dir / f"attempt-{attempt}"
    if not attempt_dir.is_dir():
        raise _error(f"attempt dir not found: {attempt_dir.as_posix()}")
    manifest_path = attempt_dir / MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise _error(
            f"no frozen evidence manifest for attempt {attempt}: run 'corpus-architect "
            f"evidence --request-dir {request_dir.as_posix()} --attempt {attempt}' first"
        )
    manifest = _load_manifest_strict(manifest_path)
    pins = _load_sealed_integrity(attempt_dir, attempt)
    _check_manifest_pins(manifest, pins, attempt)
    _verify_recorded_artifacts(manifest, request_dir)
    expected = _expected_artifact_paths(request_dir, attempt_dir, attempt, pins["record"]["request_id"])
    if not _recorded_set_is_current(manifest, expected):
        raise _error(
            f"the frozen evidence manifest of attempt {attempt} is stale: new artifact(s) "
            f"appeared since the freeze; run 'corpus-architect evidence --request-dir "
            f"{request_dir.as_posix()} --attempt {attempt}' to refreeze before verifying"
        )
    return _evidence_view("verified", False, attempt, manifest, pins, manifest_path)


def _evidence_view(
    status: str,
    replayed: bool,
    attempt: int,
    manifest: Mapping[str, Any],
    pins: Mapping[str, Any],
    manifest_path: Path,
) -> dict[str, Any]:
    return {
        "attempt": attempt,
        "status": status,
        "replayed": replayed,
        "request_id": manifest["request_id"],
        "manifest_path": manifest_path.as_posix(),
        "record_sha256": pins["record_sha256"],
        "seal_sha256": pins["seal_sha256"],
        "artifact_count": len(manifest["artifacts"]),
        "config_redacted": manifest["config_redacted"],
    }


def _sealed_attempt_numbers(request_dir: Path) -> list[int]:
    """Every attempt-<n> dir carrying a seal file, sorted by number (a
    corrupt seal stays a bounded integrity error when it is processed)."""
    found: list[int] = []
    if not request_dir.is_dir():
        return found
    for entry in sorted(request_dir.iterdir()):
        match = re.fullmatch(r"attempt-([0-9]+)", entry.name)
        if entry.is_dir() and match and (entry / lifecycle.SEAL_FILENAME).is_file():
            found.append(int(match.group(1)))
    return sorted(found)


def evidence_command(
    request_dir: Path | str,
    attempt: int | None = None,
    *,
    verify: bool = False,
    fmt: str = "md",
) -> str:
    """The `evidence` CLI surface (V3). ``--attempt`` omitted operates on
    every sealed attempt (sorted; bounded error when there are none).
    Freeze runs under the G2 request lock; ``--verify`` is read-only (no
    lock, no manifest, no writes)."""
    request_dir = Path(request_dir)
    if not request_dir.is_dir():
        raise _error(f"request dir not found: {request_dir.as_posix()}")
    if attempt is not None:
        _check_attempt_int(attempt)
        numbers = [int(attempt)]
        if not (request_dir / f"attempt-{attempt}").is_dir():
            raise _error(f"attempt dir not found: {(request_dir / f'attempt-{attempt}').as_posix()}")
    else:
        numbers = _sealed_attempt_numbers(request_dir)
        if not numbers:
            raise _error(
                f"no sealed attempts under {request_dir.as_posix()}; nothing to freeze or verify"
            )
    if verify:
        results = [verify_evidence(request_dir, number) for number in numbers]
    else:
        with lifecycle.request_lock(request_dir):
            results = [freeze_evidence(request_dir, number) for number in numbers]
    if fmt == "json":
        view = {"results": [{key: result[key] for key in _EVIDENCE_VIEW_KEYS} for result in results]}
        return json.dumps(view, indent=2, allow_nan=False) + "\n"
    if fmt != "md":
        raise _error(f"format must be md|json, got {fmt!r}")
    blocks: list[str] = []
    for result in results:
        blocks.append(
            "\n".join(
                [
                    f"evidence: attempt {result['attempt']} {result['status']} "
                    f"(replayed: {'yes' if result['replayed'] else 'no'})",
                    f"request_id: {result['request_id']}",
                    f"manifest: {result['manifest_path']}",
                    f"artifacts: {result['artifact_count']}",
                    f"record_sha256: {result['record_sha256']}",
                    f"seal_sha256: {result['seal_sha256']}",
                    f"config_redacted: {'true' if result['config_redacted'] else 'false'}",
                ]
            )
        )
    return "\n\n".join(blocks) + "\n"


# ------------------------------------------------------- backup (V4)


def _resolve_state_db(attempt_dir: Path, attempt: int) -> Path:
    """The attempt's Harvester state DB: the durable config's
    ``harvester.state_db`` (cwd-relative like every generated config; an
    absolute value is honored as-is), falling back to
    ``<attempt_dir>/harvester_state.db`` when the config path does not
    resolve."""
    raw: str | None = None
    config_path = attempt_dir / CONFIG_FILENAME
    if config_path.is_file():
        try:
            cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError):
            cfg = None
        if isinstance(cfg, dict) and isinstance(cfg.get("harvester"), dict):
            value = cfg["harvester"].get("state_db")
            if isinstance(value, str) and value.strip():
                raw = value
    if raw is not None:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = Path(os.getcwd()) / candidate
        if candidate.is_file():
            return candidate
    fallback = attempt_dir / STATE_DB_FILENAME
    if fallback.is_file():
        return fallback
    raise _error(
        f"harvester state DB not found for attempt {attempt}: the config state_db does not "
        f"resolve and {attempt_dir.name}/{STATE_DB_FILENAME} is absent"
    )


def _backup_locked(request_dir: Path, attempt_dir: Path, attempt: int, out: Path) -> dict[str, Any]:
    pins = _load_sealed_integrity(attempt_dir, attempt)
    # A valid, CURRENT frozen evidence manifest is required (verify first;
    # missing/stale/tampered -> bounded error; run evidence first).
    manifest_path = attempt_dir / MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise _error(
            f"no frozen evidence manifest for attempt {attempt}: run 'corpus-architect "
            f"evidence --request-dir {request_dir.as_posix()} --attempt {attempt}' first"
        )
    manifest = _load_manifest_strict(manifest_path)
    _check_manifest_pins(manifest, pins, attempt)
    _verify_recorded_artifacts(manifest, request_dir)
    expected = _expected_artifact_paths(request_dir, attempt_dir, attempt, pins["record"]["request_id"])
    if not _recorded_set_is_current(manifest, expected):
        raise _error(
            f"the frozen evidence manifest of attempt {attempt} is stale; run 'corpus-architect "
            f"evidence --request-dir {request_dir.as_posix()} --attempt {attempt}' first"
        )
    # Quiescent checks: the Harvester run lock must be absent and the DB +
    # output generation must exist.
    state_db = _resolve_state_db(attempt_dir, attempt)
    harvester_lock = Path(str(state_db) + ".lock")
    if harvester_lock.exists():
        raise _error(
            f"harvester run lock present; stop the harvester before backup: {harvester_lock.as_posix()}"
        )
    output_dir = attempt_dir / OUTPUT_DIRNAME
    if not output_dir.is_dir():
        raise _error(
            f"harvested_datasets output dir is missing for attempt {attempt}: "
            f"{output_dir.as_posix()}"
        )
    if out.exists():
        if not out.is_dir():
            raise _error(f"--out exists and is not a directory: {out.as_posix()}")
        if any(out.iterdir()):
            raise _error(f"--out exists and is not empty: {out.as_posix()}")
    parent = out.parent
    if not parent.is_dir():
        raise _error(f"--out parent dir not found: {parent.as_posix()}")
    # The bundle mirrors request-dir-relative paths; byte-copy only.
    sources: dict[str, Path] = {}

    def _add(rel: str, src: Path) -> None:
        existing = sources.get(rel)
        if existing is not None:
            if existing.resolve() != src.resolve():
                raise _error(f"conflicting bundle path {rel!r} maps to two different source files")
            return
        sources[rel] = src

    state_db_rel = f"{attempt_dir.name}/{STATE_DB_FILENAME}"
    _add(state_db_rel, state_db)
    for file in sorted(output_dir.rglob("*")):
        if file.is_file():
            rel = f"{attempt_dir.name}/{OUTPUT_DIRNAME}/{file.relative_to(output_dir).as_posix()}"
            _add(_safe_rel_path(rel, "bundle path"), file)
    evidence_manifest_rel = f"{attempt_dir.name}/{MANIFEST_FILENAME}"
    _add(evidence_manifest_rel, attempt_dir / MANIFEST_FILENAME)
    for artifact in manifest["artifacts"]:
        rel = _safe_rel_path(artifact["path"], "evidence artifact path")
        _add(rel, request_dir / rel)
    staging = Path(tempfile.mkdtemp(prefix=".ca-backup-", dir=str(parent)))
    try:
        entries: list[dict[str, Any]] = []
        for rel in sorted(sources):
            dst = staging / Path(rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copyfile(sources[rel], dst)
            except OSError as exc:
                raise _error(f"bundle file {rel} could not be copied: {exc}") from exc
            raw = _read_bytes(dst, "bundle file could not be read back")
            entries.append({"path": rel, "sha256": _sha256_bytes(raw), "bytes": len(raw)})
        entry_map = {entry["path"]: entry for entry in entries}
        state_db_sha256 = entry_map[state_db_rel]["sha256"]
        evidence_manifest_sha256 = entry_map[evidence_manifest_rel]["sha256"]
        output_tree_sha256 = _output_tree_sha256(entries, attempt_dir.name)
        document: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "kind": BACKUP_KIND,
            "request_id": pins["record"]["request_id"],
            "attempt": attempt,
            "created_at": runner.utc_now(),
            "ca_version": __version__,
            "record_sha256": pins["record_sha256"],
            "seal_sha256": pins["seal_sha256"],
            "payload_sha256": pins["payload_sha256"],
            "evidence_manifest_sha256": evidence_manifest_sha256,
            "state_db_sha256": state_db_sha256,
            "output_tree_sha256": output_tree_sha256,
            "harvester_lock_absent": True,
            "files": entries,
        }
        _atomic_write_json(staging / BACKUP_MANIFEST_FILENAME, document)
        if out.exists():
            out.rmdir()  # verified empty above
        try:
            os.replace(staging, out)
        except OSError as exc:
            raise _error(f"bundle could not be finalized at {out.as_posix()}: {exc}") from exc
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {
        "bundle": out.as_posix(),
        "request_id": pins["record"]["request_id"],
        "attempt": attempt,
        "files_copied": len(entries),
        "state_db_sha256": state_db_sha256,
        "output_tree_sha256": output_tree_sha256,
        "record_sha256": pins["record_sha256"],
        "seal_sha256": pins["seal_sha256"],
        "payload_sha256": pins["payload_sha256"],
        "evidence_manifest_sha256": evidence_manifest_sha256,
    }


def backup_command(
    request_dir: Path | str,
    attempt: int,
    out: Path | str,
    *,
    fmt: str = "md",
    lock_timeout_s: float = lifecycle.LOCK_TIMEOUT_S,
) -> str:
    """The `backup` CLI surface (V4): a quiescent, manifest-verified
    byte-copy bundle of the state DB + output generation + frozen evidence,
    under the G2 request lock. The source attempt/request dirs are never
    modified."""
    request_dir = Path(request_dir)
    out = Path(out)
    if not request_dir.is_dir():
        raise _error(f"request dir not found: {request_dir.as_posix()}")
    _check_attempt_int(attempt)
    attempt = int(attempt)
    attempt_dir = request_dir / f"attempt-{attempt}"
    if not attempt_dir.is_dir():
        raise _error(f"attempt dir not found: {attempt_dir.as_posix()}")
    with lifecycle.request_lock(request_dir, timeout_s=lock_timeout_s):
        view = _backup_locked(request_dir, attempt_dir, attempt, out)
    md = [
        f"backup: {view['bundle']}",
        f"request_id: {view['request_id']}",
        f"attempt: {view['attempt']}",
        f"files_copied: {view['files_copied']}",
        f"state_db_sha256: {view['state_db_sha256']}",
        f"output_tree_sha256: {view['output_tree_sha256']}",
        f"record_sha256: {view['record_sha256']}",
        f"seal_sha256: {view['seal_sha256']}",
        f"evidence_manifest_sha256: {view['evidence_manifest_sha256']}",
    ]
    return _render_output(view, fmt, md)


# ------------------------------------------------------ restore (V5)


def _output_tree_sha256(entries: list[Mapping[str, Any]], attempt_name: str) -> str:
    """sha256 over the sorted lines ``relative_path + "\\t" + sha256 + "\\n"``
    of every file under ``attempt-<n>/harvested_datasets/`` (paths relative
    to the bundle root, UTF-8)."""
    prefix = f"{attempt_name}/{OUTPUT_DIRNAME}/"
    lines = sorted(
        f"{entry['path']}\t{entry['sha256']}\n"
        for entry in entries
        if entry["path"].startswith(prefix)
    )
    return _sha256_bytes("".join(lines).encode("utf-8"))


def _validate_backup_document(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise _error(f"{BACKUP_MANIFEST_FILENAME} must be a JSON object")
    unknown = sorted(set(data) - set(BACKUP_MANIFEST_KEYS), key=str)
    missing = sorted(set(BACKUP_MANIFEST_KEYS) - set(data), key=str)
    if unknown or missing:
        raise _error(
            f"{BACKUP_MANIFEST_FILENAME} unknown key(s) {unknown} / missing key(s) {missing}"
        )
    if not _is_exact_int(data["schema_version"]) or data["schema_version"] != SCHEMA_VERSION:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} schema_version must be exactly {SCHEMA_VERSION}")
    if data["kind"] != BACKUP_KIND:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} kind must be {BACKUP_KIND!r}, got {data['kind']!r}")
    if not _non_empty_str(data["request_id"]):
        raise _error(f"{BACKUP_MANIFEST_FILENAME} request_id must be a non-empty string")
    if not _is_exact_int(data["attempt"]) or data["attempt"] < 1:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} attempt must be an exact int >= 1")
    if not _non_empty_str(data["created_at"]):
        raise _error(f"{BACKUP_MANIFEST_FILENAME} created_at must be a non-empty string")
    if not _non_empty_str(data["ca_version"]):
        raise _error(f"{BACKUP_MANIFEST_FILENAME} ca_version must be a non-empty string")
    for field in (
        "record_sha256",
        "seal_sha256",
        "payload_sha256",
        "evidence_manifest_sha256",
        "state_db_sha256",
        "output_tree_sha256",
    ):
        if not _is_hex64(data[field]):
            raise _error(f"{BACKUP_MANIFEST_FILENAME} {field} must be a 64-char lowercase hex digest")
    if data["harvester_lock_absent"] is not True:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} harvester_lock_absent must be true")
    files = data["files"]
    if not isinstance(files, list) or not files:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} files must be a non-empty list")
    seen: set[str] = set()
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            raise _error(f"{BACKUP_MANIFEST_FILENAME} files[{index}] must be a JSON object")
        unknown = sorted(set(entry) - set(ARTIFACT_KEYS), key=str)
        missing = sorted(set(ARTIFACT_KEYS) - set(entry), key=str)
        if unknown or missing:
            raise _error(
                f"{BACKUP_MANIFEST_FILENAME} files[{index}] unknown key(s) {unknown} / "
                f"missing key(s) {missing}"
            )
        rel = _safe_rel_path(entry["path"], f"{BACKUP_MANIFEST_FILENAME} files[{index}].path")
        if not _is_hex64(entry["sha256"]):
            raise _error(
                f"{BACKUP_MANIFEST_FILENAME} files[{index}].sha256 must be a 64-char lowercase hex digest"
            )
        if not _is_exact_int(entry["bytes"]) or entry["bytes"] < 0:
            raise _error(f"{BACKUP_MANIFEST_FILENAME} files[{index}].bytes must be an exact int >= 0")
        if rel in seen:
            raise _error(f"{BACKUP_MANIFEST_FILENAME} lists the path {rel!r} more than once")
        seen.add(rel)
    if [entry["path"] for entry in files] != sorted(seen):
        raise _error(f"{BACKUP_MANIFEST_FILENAME} files must be sorted by path")
    if BACKUP_MANIFEST_FILENAME in seen:
        raise _error(f"{BACKUP_MANIFEST_FILENAME} must not list itself")
    return data


def _bundle_files(backup_dir: Path) -> set[str]:
    found: set[str] = set()
    for file in backup_dir.rglob("*"):
        if file.is_file():
            found.add(file.relative_to(backup_dir).as_posix())
    return found


def _verify_bundle_files(backup_dir: Path, doc: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Recompute every listed bundle file's sha256/bytes from the actual
    bytes — the verification point every later pin check reads from."""
    verified: dict[str, dict[str, Any]] = {}
    for entry in doc["files"]:
        path = backup_dir / entry["path"]
        if not path.is_file():
            raise _error(f"bundle file is missing: {entry['path']}")
        raw = _read_bytes(path, "bundle file could not be read")
        if len(raw) != entry["bytes"] or _sha256_bytes(raw) != entry["sha256"]:
            raise _error(
                f"bundle file {entry['path']} does not match its recorded sha256/bytes; "
                "restore refused"
            )
        verified[entry["path"]] = {"sha256": _sha256_bytes(raw), "bytes": len(raw)}
    return verified


def _restore_verified(backup_dir: Path) -> dict[str, Any]:
    """The full verify-before-write pass (V5): strict LF-only manifest
    validation, the exact bundle file set, every file's sha256/bytes, the
    state DB / output tree / evidence / record / seal / payload pins, and the
    embedded evidence manifest. No writes."""
    manifest_path = backup_dir / BACKUP_MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise _error(f"backup manifest not found: {manifest_path.as_posix()}")
    doc = _validate_backup_document(
        _load_manifest_json(
            _read_bytes(manifest_path, "backup manifest could not be read"),
            BACKUP_MANIFEST_FILENAME,
        )
    )
    attempt_name = f"attempt-{doc['attempt']}"
    listed = {entry["path"] for entry in doc["files"]}
    actual = _bundle_files(backup_dir)
    missing = sorted(listed - actual)
    if missing:
        raise _error(f"bundle file set mismatch: missing file(s) {missing}; restore refused")
    extra = sorted(actual - listed - {BACKUP_MANIFEST_FILENAME})
    if extra:
        raise _error(f"bundle file set mismatch: unexpected extra file(s) {extra}; restore refused")
    verified = _verify_bundle_files(backup_dir, doc)
    entry_map = {entry["path"]: entry for entry in doc["files"]}
    state_db_rel = f"{attempt_name}/{STATE_DB_FILENAME}"
    if state_db_rel not in entry_map:
        raise _error(f"bundle does not carry the Harvester state DB at {state_db_rel}")
    if verified[state_db_rel]["sha256"] != doc["state_db_sha256"]:
        raise _error("recomputed state_db_sha256 does not match the backup manifest pin")
    output_tree_sha256 = _output_tree_sha256(doc["files"], attempt_name)
    if output_tree_sha256 != doc["output_tree_sha256"]:
        raise _error("recomputed output_tree_sha256 does not match the backup manifest pin")
    evidence_rel = f"{attempt_name}/{MANIFEST_FILENAME}"
    if evidence_rel not in entry_map:
        raise _error(f"bundle does not carry the frozen evidence manifest at {evidence_rel}")
    if verified[evidence_rel]["sha256"] != doc["evidence_manifest_sha256"]:
        raise _error("recomputed evidence_manifest_sha256 does not match the backup manifest pin")
    record_rel = f"{attempt_name}/{lifecycle.RECORD_FILENAME}"
    seal_rel = f"{attempt_name}/{lifecycle.SEAL_FILENAME}"
    if record_rel not in entry_map or seal_rel not in entry_map:
        raise _error("bundle does not carry the sealed attempt record and seal")
    if verified[record_rel]["sha256"] != doc["record_sha256"]:
        raise _error("the attempt record bytes do not hash to the manifest record_sha256 pin")
    if verified[seal_rel]["sha256"] != doc["seal_sha256"]:
        raise _error("the attempt seal bytes do not hash to the manifest seal_sha256 pin")
    record = _load_json_object(
        _read_bytes(backup_dir / record_rel, "bundle record could not be read"),
        "bundle attempt_record.json",
    )
    try:
        validate_attempt_record(record)
    except RecordError as exc:
        raise _error(f"bundle attempt_record.json failed schema validation: {exc}") from exc
    if record["request_id"] != doc["request_id"] or record["attempt"] != doc["attempt"]:
        raise _error(
            "bundle attempt record identity does not match the backup manifest "
            f"({record.get('request_id')}, {record.get('attempt')}) vs ({doc['request_id']}, {doc['attempt']})"
        )
    try:
        payload_sha256 = lifecycle.payload_sha256(record["handoff"])
    except LifecycleError as exc:
        raise _error(f"bundle attempt record handoff is not canonicalizable: {exc}") from exc
    if payload_sha256 != doc["payload_sha256"]:
        raise _error("payload_sha256 of the bundle record.handoff does not match the manifest pin")
    try:
        seal = lifecycle.read_seal(backup_dir / attempt_name)
    except LifecycleError as exc:
        raise _error(f"bundle attempt seal is invalid: {exc}") from exc
    if seal is None:
        raise _error(f"bundle attempt seal is missing: {seal_rel}")
    if seal["record_sha256"] != doc["record_sha256"] or seal["payload_sha256"] != doc["payload_sha256"]:
        raise _error("the bundle seal's record/payload pins do not match the backup manifest pins")
    # The embedded frozen evidence manifest validates and its artifacts
    # match the bundle bytes.
    evidence = _validate_manifest_document(
        _load_manifest_json(
            _read_bytes(backup_dir / evidence_rel, "bundle evidence manifest could not be read"),
            MANIFEST_FILENAME,
        ),
        MANIFEST_FILENAME,
    )
    if (
        evidence["request_id"] != doc["request_id"]
        or evidence["attempt"] != doc["attempt"]
        or evidence["record_sha256"] != doc["record_sha256"]
        or evidence["seal_sha256"] != doc["seal_sha256"]
        or evidence["payload_sha256"] != doc["payload_sha256"]
        or evidence["config_redacted"] is not True
    ):
        raise _error("the embedded evidence manifest does not match the backup manifest pins")
    for artifact in evidence["artifacts"]:
        if artifact["path"] not in verified:
            raise _error(
                f"the bundle is missing the evidence artifact {artifact['path']}; restore refused"
            )
        if verified[artifact["path"]]["sha256"] != artifact["sha256"] or (
            verified[artifact["path"]]["bytes"] != artifact["bytes"]
        ):
            raise _error(
                f"the bundle copy of the evidence artifact {artifact['path']} does not match "
                "the embedded evidence manifest; restore refused"
            )
    return {
        "request_id": doc["request_id"],
        "attempt": doc["attempt"],
        "files": doc["files"],
        "state_db_sha256": doc["state_db_sha256"],
        "output_tree_sha256": doc["output_tree_sha256"],
        "evidence_manifest_sha256": doc["evidence_manifest_sha256"],
        "record_sha256": doc["record_sha256"],
        "seal_sha256": doc["seal_sha256"],
        "payload_sha256": doc["payload_sha256"],
    }


def restore_command(backup_dir: Path | str, target: Path | str, *, fmt: str = "md") -> str:
    """The `restore` CLI surface (V5): verify every bundle hash, file set
    and pin BEFORE any write, then restore the DB and the output generation
    together into the target via atomic staging beside it. Any failure
    leaves the target untouched (absent/empty) and the staged temp cleaned."""
    backup_dir = Path(backup_dir)
    target = Path(target)
    if not backup_dir.is_dir():
        raise _error(f"backup dir not found: {backup_dir.as_posix()}")
    verified = _restore_verified(backup_dir)
    if target.exists():
        if not target.is_dir():
            raise _error(f"--target exists and is not a directory: {target.as_posix()}")
        if any(target.iterdir()):
            raise _error(f"--target exists and is not empty: {target.as_posix()}")
    parent = target.parent
    if not parent.is_dir():
        raise _error(f"--target parent dir not found: {parent.as_posix()}")
    staging = Path(tempfile.mkdtemp(prefix=".ca-restore-", dir=str(parent)))
    try:
        for entry in verified["files"]:
            src = backup_dir / entry["path"]
            dst = staging / entry["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copyfile(src, dst)
            except OSError as exc:
                raise _error(f"restore of {entry['path']} failed: {exc}") from exc
            raw = _read_bytes(dst, "restored file could not be read back")
            if _sha256_bytes(raw) != entry["sha256"] or len(raw) != entry["bytes"]:
                raise _error(
                    f"the staged copy of {entry['path']} does not match its recorded sha256; "
                    "restore aborted"
                )
        # DBF-G5-REMEDIATION (R3): the restored generation gets its own
        # operational config, retargeted at the RESTORED target only (the
        # frozen categories.yaml stays untouched evidence). Generated in
        # staging BEFORE the atomic rename; a failure leaves the target
        # untouched and the staging temp cleaned.
        attempt_name = f"attempt-{verified['attempt']}"
        resolved_target = target.resolve()
        operational_state_db = resolved_target / attempt_name / STATE_DB_FILENAME
        operational_output_dir = resolved_target / attempt_name / OUTPUT_DIRNAME
        operational_config = resolved_target / attempt_name / configgen.RESTORED_CONFIG_FILENAME
        try:
            configgen.write_restored_operational_config(
                staging / attempt_name / CONFIG_FILENAME,
                operational_state_db,
                operational_output_dir,
                staging / attempt_name / configgen.RESTORED_CONFIG_FILENAME,
            )
        except CorpusArchitectError as exc:
            raise _error(f"restored operational config could not be generated: {exc}") from exc
        if target.exists():
            target.rmdir()  # verified empty above
        try:
            os.replace(staging, target)
        except OSError as exc:
            raise _error(f"restore could not be finalized at {target.as_posix()}: {exc}") from exc
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    view = {
        "restored": True,
        "target": target.as_posix(),
        "request_id": verified["request_id"],
        "attempt": verified["attempt"],
        "files_restored": len(verified["files"]),
        "state_db_sha256": verified["state_db_sha256"],
        "output_tree_sha256": verified["output_tree_sha256"],
        "evidence_manifest_sha256": verified["evidence_manifest_sha256"],
        "record_sha256": verified["record_sha256"],
        "seal_sha256": verified["seal_sha256"],
        "operational_config": operational_config.as_posix(),
        "operational_state_db": operational_state_db.as_posix(),
        "operational_output_dir": operational_output_dir.as_posix(),
    }
    md = [
        f"restore: {view['target']}",
        "restored: true",
        f"request_id: {view['request_id']}",
        f"attempt: {view['attempt']}",
        f"files_restored: {view['files_restored']}",
        f"state_db_sha256: {view['state_db_sha256']}",
        f"output_tree_sha256: {view['output_tree_sha256']}",
        f"evidence_manifest_sha256: {view['evidence_manifest_sha256']}",
        f"record_sha256: {view['record_sha256']}",
        f"seal_sha256: {view['seal_sha256']}",
        f"operational_config: {view['operational_config']}",
        f"operational_state_db: {view['operational_state_db']}",
        f"operational_output_dir: {view['operational_output_dir']}",
    ]
    return _render_output(view, fmt, md)


# ------------------- DBF-G5-REMEDIATION (R4): read-only restored preflight


def preflight_restored_config(target_dir: Path | str, attempt: int) -> dict[str, Any]:
    """Read-only preflight of a restored generation's operational config:
    it parses, ``harvester.local_llm.api_key`` is the empty string,
    ``state_db``/``output_dir`` are absolute paths STRICTLY inside the
    restore target and exist, and the restored frozen evidence verifies.
    Writes nothing and takes no lock; every failure is one bounded
    EvidenceError line. Passing with the original workspace removed proves
    the operational config targets only the restored generation."""
    target = Path(target_dir)
    _check_attempt_int(attempt)
    attempt = int(attempt)
    attempt_dir = target / f"attempt-{attempt}"
    config_path = attempt_dir / configgen.RESTORED_CONFIG_FILENAME
    if not config_path.is_file():
        raise _error(f"restored operational config is missing: {config_path.as_posix()}")
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise _error(f"restored operational config could not be parsed: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("harvester"), dict):
        raise _error("restored operational config must be a mapping with a harvester mapping")
    harvester = data["harvester"]
    local_llm = harvester.get("local_llm")
    if not isinstance(local_llm, dict):
        raise _error("restored operational config harvester.local_llm mapping is missing")
    if local_llm.get("api_key") != "":
        raise _error(
            "restored operational config harvester.local_llm.api_key must be the empty string"
        )
    for field in ("state_db", "output_dir"):
        value = harvester.get(field)
        if not isinstance(value, str) or not value.strip():
            raise _error(
                f"restored operational config harvester.{field} must be a non-empty string"
            )
    resolved_target = target.resolve()
    state_db = Path(harvester["state_db"])
    output_dir = Path(harvester["output_dir"])
    for label, value in (("state_db", state_db), ("output_dir", output_dir)):
        if not value.is_absolute():
            raise _error(
                f"restored operational config harvester.{label} must be an absolute path: {value}"
            )
        if resolved_target not in value.resolve().parents:
            raise _error(
                f"restored operational config harvester.{label} is outside the restore "
                f"target: {value}"
            )
    if not state_db.is_file():
        raise _error(f"restored state DB is missing: {state_db.as_posix()}")
    if not output_dir.is_dir():
        raise _error(f"restored output dir is missing: {output_dir.as_posix()}")
    verify_evidence(target, attempt)
    return {
        "attempt": attempt,
        "operational_config": config_path.resolve().as_posix(),
        "state_db": state_db.resolve().as_posix(),
        "output_dir": output_dir.resolve().as_posix(),
        "inside_target": True,
        "api_key_redacted": True,
    }


__all__ = [
    "EvidenceError",
    "SNAPSHOT_DIRNAME",
    "backup_command",
    "evidence_command",
    "freeze_evidence",
    "preflight_restored_config",
    "restore_command",
    "verify_evidence",
]
