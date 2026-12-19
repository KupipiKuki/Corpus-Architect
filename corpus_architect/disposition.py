"""DBF-G3-DISPOSITION: the Project Architect's disposition, persisted by the CA.

The canonical attempt record is immutable once sealed (G2 ``attempt_seal.json``
pins ``record_sha256``); the architect's ruling on a pass-to-architect verdict
therefore rides as a CA-owned, immutable, correlated sidecar and is delivered
through a deterministic outbox (docs/DESIGN_G3_G5_FINALIZATION.md §1):

    <attempt_dir>/architect_decision.json      — the disposition (exclusive
                                                 creation, never overwritten),
                                                 correlated to the sealed
                                                 record, the seal and the
                                                 frozen package pins
    <outbox>/<disposition_id>.json             — the transport envelope,
                                                 byte-identical to the
                                                 disposition (default outbox
                                                 <request_dir>/dispositions/)
    <attempt_dir>/architect_decision.ack.json  — the acknowledgement receipt

Every failure is one bounded DispositionError line (the harvester
bounded-error idiom, <=400 chars, single line). The sealed
``attempt_record.json`` and ``attempt_seal.json`` are READ-ONLY here: decide
never writes or mutates them. An identical replay never rewrites or duplicates
existing artifacts; a crash between the writes self-heals the missing
envelope/ack with exactly the bytes the original flow would have produced; a
conflicting ruling (decision, reason or actor) is refused with nothing
mutated.

Decision semantics are the existing contract (docs/HARVEST_HANDOFF.md §4.1f):
``submit`` | ``return-for-archival`` over a sealed ``pass-to-architect``
attempt, and a ``submit`` ruling requires non-empty ``verdict.approved_datasets``
(rule (f)). The composed record ``{**record, "architect_decision": obj}`` is
validated against the existing ``schemas/attempt_record.schema.json`` — the
schema itself is unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Mapping

from . import lifecycle, runner
from .errors import DispositionError, LifecycleError, RecordError
from .evaluate import APPROVED_ID_RE
from .license_policy import FROZEN_SNAPSHOT_FILENAME, RECEIPT_FILENAME
from .request import validate_attempt_record

DISPOSITION_FILENAME = "architect_decision.json"
ACK_FILENAME = "architect_decision.ack.json"
OUTBOX_DIRNAME = "dispositions"
SCHEMA_VERSION = 1
OUTCOME_PASS_TO_ARCHITECT = "pass-to-architect"
DECISION_SUBMIT = "submit"
DECISION_RETURN_FOR_ARCHIVAL = "return-for-archival"
DECISIONS = (DECISION_SUBMIT, DECISION_RETURN_FOR_ARCHIVAL)
DESTINATIONS = {DECISION_SUBMIT: "corpus/approved", DECISION_RETURN_FOR_ARCHIVAL: "archive"}
ACTOR_MAX_CHARS = 200
REASON_MAX_CHARS = 1000
_ERROR_MAX_CHARS = 400

# Exact deterministic key order of the persisted documents (D3/D4).
DISPOSITION_KEYS = (
    "schema_version",
    "disposition_id",
    "request_id",
    "attempt",
    "actor",
    "decision",
    "outcome",
    "destination",
    "record_sha256",
    "payload_sha256",
    "seal_sha256",
    "approved_datasets",
    "contributors",
    "package",
    "recorded_at",
)
ACK_KEYS = (
    "schema_version",
    "disposition_id",
    "request_id",
    "attempt",
    "decision",
    "destination",
    "actor",
    "record_sha256",
    "payload_sha256",
    "seal_sha256",
    "disposition_path",
    "disposition_sha256",
    "envelope_path",
    "envelope_sha256",
    "acknowledged_at",
    "status",
)
CONTRIBUTOR_KEYS = ("dataset_id", "category", "revision", "verdict", "reason", "rows")
PACKAGE_PIN_KEYS = (
    "manifest",
    "export_report",
    "protocol",
    "license_policy_receipt",
    "license_policy_snapshot",
)
REQUIRED_PACKAGE_KEYS = ("manifest", "export_report", "protocol")
OPTIONAL_PACKAGE_KEYS = ("license_policy_receipt", "license_policy_snapshot")

_HEX64 = frozenset("0123456789abcdef")


# ------------------------------------------------------------- primitives


def _bound(message: Any) -> str:
    """One bounded single-line operator message (never a raw repr)."""
    text = " ".join(str(message).split())
    return text if len(text) <= _ERROR_MAX_CHARS else text[:_ERROR_MAX_CHARS] + "...[truncated]"


def _error(message: str) -> DispositionError:
    return DispositionError(_bound(message))


def _is_exact_int(value: Any) -> bool:
    """An exact int: bool (a subclass of int) and float are NOT ints here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= _HEX64


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _serialize(document: Any) -> bytes:
    """The canonical artifact bytes: indent 2, allow_nan=False, UTF-8/LF."""
    try:
        text = json.dumps(document, indent=2, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise _error(f"disposition document is not serializable: {exc}") from exc
    return (text + "\n").encode("utf-8")


def _read_bytes(path: Path, fault: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise _error(f"{fault}: {path.as_posix()} could not be read: {exc}") from exc


def _read_bytes_or_none(path: Path, fault: str) -> bytes | None:
    """None only when the file is absent; an unreadable present file faults."""
    if not path.exists():
        return None
    return _read_bytes(path, fault)


def _ensure_outbox_dir(outbox_dir: Path) -> None:
    try:
        outbox_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _error(f"outbox dir could not be created: {outbox_dir.as_posix()}: {exc}") from exc


def _exclusive_write(path: Path, payload: bytes, what: str) -> None:
    """O_CREAT|O_EXCL: the artifact is never overwritten (immutable once
    written); an unexpected existing file is a bounded integrity fault."""
    flags = getattr(os, "O_BINARY", 0) | os.O_CREAT | os.O_EXCL | os.O_WRONLY
    try:
        fd = os.open(str(path), flags, 0o644)
    except FileExistsError as exc:
        raise _error(f"{what} already exists and is never overwritten: {path.as_posix()}") from exc
    except OSError as exc:
        raise _error(f"{what} could not be created: {path.as_posix()}: {exc}") from exc
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)


def _as_dir_path(value: Any, label: str) -> Path:
    try:
        return Path(value)
    except TypeError as exc:
        raise _error(f"{label} must be a path or string, got {type(value).__name__}") from exc


# ------------------------------------------------------- input validation


def _check_attempt_int(attempt: Any) -> None:
    if not _is_exact_int(attempt) or attempt < 1:
        raise _error(f"--attempt must be an exact int >= 1, got {attempt!r}")


def _check_inputs(decision: Any, actor: Any, reason: Any) -> None:
    if decision not in DECISIONS:
        raise _error(
            f"decision must be one of {'|'.join(DECISIONS)}, got {decision!r} "
            "(docs/HARVEST_HANDOFF.md section 4.1f)"
        )
    if not isinstance(actor, str) or not actor.strip():
        raise _error("actor must be a non-empty string")
    if len(actor) > ACTOR_MAX_CHARS:
        raise _error(f"actor exceeds {ACTOR_MAX_CHARS} chars")
    if reason is not None:
        if not isinstance(reason, str) or not reason.strip():
            raise _error("reason must be None or a non-empty string")
        if len(reason) > REASON_MAX_CHARS:
            raise _error(f"reason exceeds {REASON_MAX_CHARS} chars")


# ------------------------------------------------ D1: sealed-attempt integrity


def _load_seal(attempt_dir: Path) -> tuple[dict[str, Any], bytes]:
    seal_file = lifecycle.seal_path(attempt_dir)
    try:
        seal = lifecycle.read_seal(attempt_dir)
    except LifecycleError as exc:
        raise _error(f"attempt seal integrity fault: {exc}") from exc
    if seal is None:
        raise _error(
            f"attempt is not sealed: {seal_file.as_posix()} is absent; decide requires a "
            "sealed (G2) attempt"
        )
    return seal, _read_bytes(seal_file, "attempt seal integrity fault")


def _load_sealed_record(
    attempt_dir: Path, attempt: int, seal: Mapping[str, Any]
) -> tuple[dict[str, Any], str, str]:
    record_path = attempt_dir / lifecycle.RECORD_FILENAME
    record_payload = _read_bytes(
        record_path, "sealed-record integrity failure: attempt_record.json is missing"
    )
    try:
        record = json.loads(record_payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _error(
            f"sealed-record integrity failure: attempt_record.json is not valid JSON: {exc}"
        ) from exc
    if not isinstance(record, dict):
        raise _error("sealed-record integrity failure: attempt_record.json must be a JSON object")
    try:
        validate_attempt_record(record)
    except RecordError as exc:
        raise _error(f"sealed-record integrity failure: {exc}") from exc
    record_sha = _sha256_bytes(record_payload)
    if record_sha != seal["record_sha256"]:
        raise _error(
            f"sealed-record integrity failure: attempt_record.json sha256 does not match the "
            f"seal record_sha256 for ({record['request_id']}, {attempt})"
        )
    if record["request_id"] != seal["request_id"] or record["attempt"] != seal["attempt"]:
        raise _error(
            f"attempt seal key mismatch: seal holds ({seal['request_id']}, {seal['attempt']}) "
            f"but the attempt record holds ({record['request_id']}, {record['attempt']})"
        )
    try:
        payload_sha = lifecycle.payload_sha256(record["handoff"])
    except LifecycleError as exc:
        raise _error(f"sealed-record integrity failure: {exc}") from exc
    if payload_sha != seal["payload_sha256"]:
        raise _error(
            f"sealed-record integrity failure: payload_sha256 of record.handoff does not "
            f"match the seal payload_sha256 for ({record['request_id']}, {attempt})"
        )
    return record, record_sha, payload_sha


# --------------------------------------- D2: decision semantics (rule (f))


def _check_outcome_and_rule_f(record: Mapping[str, Any], decision: str) -> list[str]:
    if record["outcome"] != OUTCOME_PASS_TO_ARCHITECT:
        raise _error(
            f"only a pass-to-architect attempt is ruled; this sealed attempt has outcome "
            f"{record['outcome']!r} (rule (f) precondition, docs/HARVEST_HANDOFF.md section 4.1f)"
        )
    approved_datasets = list(record["verdict"]["approved_datasets"])
    if decision == DECISION_SUBMIT and not approved_datasets:
        raise _error(
            "rule (f): a submit ruling must name at least one approved dataset; "
            "verdict.approved_datasets is the empty list — a submission with nothing to "
            "route downstream records an approval of no data (use return-for-archival)"
        )
    return approved_datasets


def _build_decision_obj(decision: str, reason: str | None) -> dict[str, Any]:
    decision_obj: dict[str, Any] = {"decision": decision, "decided_at": runner.utc_now()}
    if reason is not None:
        decision_obj["reason"] = reason
    return decision_obj


def _validate_composed(record: Mapping[str, Any], decision_obj: Mapping[str, Any]) -> None:
    """The composed record must validate against the EXISTING attempt-record
    schema (the architect_decision property) — no schema change (D2)."""
    composed = dict(record)
    composed["architect_decision"] = dict(decision_obj)
    try:
        validate_attempt_record(composed)
    except RecordError as exc:
        raise _error(f"composed attempt record failed schema validation: {exc}") from exc


# ---------------------------------- D3: package correlation and contributors


def _resolve_artifact(raw: Any, label: str, request_dir: Path, attempt_dir: Path) -> Path:
    """Resolve a recorded package path: the string as-is (run-cwd relative or
    absolute), then rebased onto this attempt dir (the attempt-name rule),
    then request/attempt-relative joins."""
    if not isinstance(raw, str) or not raw.strip():
        raise _error(f"package correlation fault: record path for {label} is missing or empty")
    recorded = Path(raw)
    candidates = [recorded]
    parts = recorded.parts
    if attempt_dir.name in parts:
        tail = parts[parts.index(attempt_dir.name) + 1 :]
        if tail:
            candidates.append(attempt_dir.joinpath(*tail))
    candidates.append(request_dir / recorded)
    candidates.append(attempt_dir / recorded)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise _error(
        f"package correlation fault: required package artifact {label} ({raw!r}) is missing "
        f"or unreadable under {attempt_dir.as_posix()}; the disposition cannot be tied to the "
        "frozen package and the decision is refused"
    )


def _artifact_pin(
    raw: Any, label: str, request_dir: Path, attempt_dir: Path
) -> dict[str, str]:
    resolved = _resolve_artifact(raw, label, request_dir, attempt_dir)
    return {"path": raw, "sha256": _sha256_bytes(_read_bytes(resolved, "package correlation fault"))}


def _optional_pin(path: Path, attempt_dir: Path) -> dict[str, str] | None:
    if not path.is_file():
        return None
    return {
        "path": f"{attempt_dir.name}/{path.name}",
        "sha256": _sha256_bytes(_read_bytes(path, "package correlation fault")),
    }


def _contributors_of_category(
    export_payload: bytes, category: str
) -> list[dict[str, Any]]:
    try:
        report = json.loads(export_payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _error(f"package correlation fault: export report is not valid JSON: {exc}") from exc
    fault = (
        f"package correlation fault: the export report does not contain the request category "
        f"{category!r} contributor list"
    )
    if not isinstance(report, dict):
        raise _error(f"{fault} (report is not a JSON object)")
    categories = report.get("categories")
    if not isinstance(categories, dict):
        raise _error(f"{fault} (no categories mapping)")
    cat_report = categories.get(category)
    if not isinstance(cat_report, dict):
        raise _error(f"{fault} (category entry is not a mapping)")
    raw_contributors = cat_report.get("contributors")
    if not isinstance(raw_contributors, list):
        raise _error(f"{fault} (contributors is not a list)")
    contributors: list[dict[str, Any]] = []
    for index, entry in enumerate(raw_contributors):
        if not isinstance(entry, dict):
            raise _error(f"package correlation fault: contributor {index} is not a mapping")
        missing = sorted(set(CONTRIBUTOR_KEYS) - set(entry), key=str)
        if missing:
            raise _error(
                f"package correlation fault: contributor {entry.get('dataset_id', index)} has "
                f"missing keys {missing} (expected {list(CONTRIBUTOR_KEYS)})"
            )
        for field in ("dataset_id", "category", "revision", "verdict", "reason"):
            if not _non_empty_str(entry[field]):
                raise _error(
                    f"package correlation fault: contributor {entry['dataset_id']} field "
                    f"{field!r} must be a non-empty string"
                )
        if not _is_exact_int(entry["rows"]) or entry["rows"] < 0:
            raise _error(
                f"package correlation fault: contributor {entry['dataset_id']} rows must be "
                f"an exact int >= 0, got {entry['rows']!r}"
            )
        contributors.append({key: entry[key] for key in CONTRIBUTOR_KEYS})
    return contributors


def _package_correlation(
    record: Mapping[str, Any], request_dir: Path, attempt_dir: Path
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        category = record["handoff"]["category"]
    except (KeyError, TypeError) as exc:
        raise _error(f"package correlation fault: the sealed record carries no handoff category: {exc}") from exc
    if not _non_empty_str(category):
        raise _error("package correlation fault: handoff.category must be a non-empty string")
    pins: dict[str, Any] = {}
    for key in REQUIRED_PACKAGE_KEYS:
        source = record["verdict"] if key == "protocol" else record["package"]
        pins[key] = _artifact_pin(source.get(key), key, request_dir, attempt_dir)
    pins["license_policy_receipt"] = _optional_pin(attempt_dir / RECEIPT_FILENAME, attempt_dir)
    pins["license_policy_snapshot"] = _optional_pin(attempt_dir / FROZEN_SNAPSHOT_FILENAME, attempt_dir)
    export_path = _resolve_artifact(
        record["package"].get("export_report"), "export_report", request_dir, attempt_dir
    )
    contributors = _contributors_of_category(_read_bytes(export_path, "package correlation fault"), category)
    return pins, contributors


# ------------------------------------- D3/D4: document + ack construction


def _disposition_id(request_id: str, attempt: int) -> str:
    return f"DISP-{request_id}-attempt-{attempt}"


def _build_ack(
    doc: Mapping[str, Any],
    disposition_path: Path,
    disposition_payload: bytes,
    envelope_path: Path,
    envelope_payload: bytes,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "disposition_id": doc["disposition_id"],
        "request_id": doc["request_id"],
        "attempt": doc["attempt"],
        "decision": doc["decision"]["decision"],
        "destination": doc["destination"],
        "actor": doc["actor"],
        "record_sha256": doc["record_sha256"],
        "payload_sha256": doc["payload_sha256"],
        "seal_sha256": doc["seal_sha256"],
        "disposition_path": disposition_path.as_posix(),
        "disposition_sha256": _sha256_bytes(disposition_payload),
        "envelope_path": envelope_path.as_posix(),
        "envelope_sha256": _sha256_bytes(envelope_payload),
        "acknowledged_at": doc["recorded_at"],
        "status": "acknowledged",
    }


# --------------------------- D5: strict re-validation of an existing sidecar


def _disposition_fault(detail: str) -> "DispositionError":
    return _error(f"disposition integrity fault: {detail}; the artifact is never overwritten")


def _fault_keys(path_name: str, where: str, unknown: list[str], missing: list[str]) -> None:
    raise _disposition_fault(
        f"{path_name}: {where} unknown key(s) {unknown} / missing key(s) {missing}"
    )


def _validate_disposition_document(data: Any, *, request_id: str, attempt: int) -> None:
    if not isinstance(data, dict):
        raise _disposition_fault("architect_decision.json must be a JSON object")
    unknown = sorted(set(data) - set(DISPOSITION_KEYS), key=str)
    missing = sorted(set(DISPOSITION_KEYS) - set(data), key=str)
    if unknown or missing:
        _fault_keys(DISPOSITION_FILENAME, "top level", unknown, missing)
    if not _is_exact_int(data["schema_version"]) or data["schema_version"] != SCHEMA_VERSION:
        raise _disposition_fault(f"schema_version must be exactly {SCHEMA_VERSION}")
    expected_id = _disposition_id(request_id, attempt)
    if data["disposition_id"] != expected_id:
        raise _disposition_fault(f"disposition_id must be {expected_id!r}")
    if data["request_id"] != request_id:
        raise _disposition_fault(f"request_id must be {request_id!r}")
    if not _is_exact_int(data["attempt"]) or data["attempt"] != attempt:
        raise _disposition_fault(f"attempt must be exactly {attempt}")
    if not _non_empty_str(data["actor"]) or len(data["actor"]) > ACTOR_MAX_CHARS:
        raise _disposition_fault("actor must be a non-empty string bounded by 200 chars")
    _validate_decision_subdocument(data["decision"])
    if data["outcome"] != OUTCOME_PASS_TO_ARCHITECT:
        raise _disposition_fault(f"outcome must be {OUTCOME_PASS_TO_ARCHITECT!r}")
    if data["destination"] != DESTINATIONS[data["decision"]["decision"]]:
        raise _disposition_fault("destination does not match the recorded decision")
    for field in ("record_sha256", "payload_sha256", "seal_sha256"):
        if not _is_hex64(data[field]):
            raise _disposition_fault(f"{field} must be a 64-char lowercase sha256 hex digest")
    approvals = data["approved_datasets"]
    if not isinstance(approvals, list) or any(
        not isinstance(item, str) or APPROVED_ID_RE.fullmatch(item) is None for item in approvals
    ):
        raise _disposition_fault("approved_datasets must be a list of qualified_dataset_key strings")
    _validate_contributors(data["contributors"])
    _validate_package(data["package"])
    if not _non_empty_str(data["recorded_at"]):
        raise _disposition_fault("recorded_at must be a non-empty string")


def _validate_decision_subdocument(decision_obj: Any) -> None:
    if not isinstance(decision_obj, dict):
        raise _disposition_fault("decision must be a JSON object")
    optional = "decision", "decided_at", "reason"
    base = {"decision", "decided_at"}
    if set(decision_obj) not in (set(base), set(optional)):
        _fault_keys(DISPOSITION_FILENAME, "decision", sorted(set(decision_obj) - set(optional)), sorted(base - set(decision_obj)))
    if decision_obj["decision"] not in DECISIONS:
        raise _disposition_fault(f"decision.decision must be one of {'|'.join(DECISIONS)}")
    if not _non_empty_str(decision_obj["decided_at"]):
        raise _disposition_fault("decision.decided_at must be a non-empty string")
    if "reason" in decision_obj and (
        not _non_empty_str(decision_obj["reason"]) or len(decision_obj["reason"]) > REASON_MAX_CHARS
    ):
        raise _disposition_fault("decision.reason must be a non-empty string bounded by 1000 chars")


def _validate_contributors(contributors: Any) -> None:
    if not isinstance(contributors, list):
        raise _disposition_fault("contributors must be a list")
    for index, entry in enumerate(contributors):
        where = f"contributors[{index}]"
        if not isinstance(entry, dict):
            raise _disposition_fault(f"{where} must be a JSON object")
        unknown = sorted(set(entry) - set(CONTRIBUTOR_KEYS), key=str)
        missing = sorted(set(CONTRIBUTOR_KEYS) - set(entry), key=str)
        if unknown or missing:
            _fault_keys(DISPOSITION_FILENAME, where, unknown, missing)
        for field in ("dataset_id", "category", "revision", "verdict", "reason"):
            if not _non_empty_str(entry[field]):
                raise _disposition_fault(f"{where}.{field} must be a non-empty string")
        if not _is_exact_int(entry["rows"]) or entry["rows"] < 0:
            raise _disposition_fault(f"{where}.rows must be an exact int >= 0")


def _validate_package(package: Any) -> None:
    where = "package"
    if not isinstance(package, dict):
        raise _disposition_fault(f"{where} must be a JSON object")
    unknown = sorted(set(package) - set(PACKAGE_PIN_KEYS), key=str)
    missing = sorted(set(PACKAGE_PIN_KEYS) - set(package), key=str)
    if unknown or missing:
        _fault_keys(DISPOSITION_FILENAME, where, unknown, missing)
    for key in PACKAGE_PIN_KEYS:
        pin = package[key]
        if key in REQUIRED_PACKAGE_KEYS and pin is None:
            raise _disposition_fault(f"package.{key} is required and must not be null")
        if pin is None:
            continue
        if not isinstance(pin, dict):
            raise _disposition_fault(f"package.{key} must be a {{path, sha256}} object or null")
        pin_unknown = sorted(set(pin) - {"path", "sha256"}, key=str)
        pin_missing = sorted({"path", "sha256"} - set(pin), key=str)
        if pin_unknown or pin_missing:
            _fault_keys(DISPOSITION_FILENAME, f"package.{key}", pin_unknown, pin_missing)
        if not _non_empty_str(pin["path"]):
            raise _disposition_fault(f"package.{key}.path must be a non-empty string")
        if not _is_hex64(pin["sha256"]):
            raise _disposition_fault(f"package.{key}.sha256 must be a 64-char lowercase hex digest")


def _load_existing_disposition(
    attempt_dir: Path, request_id: str, attempt: int
) -> dict[str, Any] | None:
    path = attempt_dir / DISPOSITION_FILENAME
    if not path.is_file():
        return None
    payload = _read_bytes(path, "disposition integrity fault: architect_decision.json is present but unreadable")
    try:
        doc = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _disposition_fault(f"architect_decision.json is corrupt: {exc}") from exc
    _validate_disposition_document(doc, request_id=request_id, attempt=attempt)
    return doc


def _semantics(doc: Mapping[str, Any]) -> tuple[Any, ...]:
    """The semantic identity tuple compared on replay (D5): decision,
    normalized reason (absent == None), actor and the correlation pins."""
    return (
        doc["decision"]["decision"],
        doc["decision"].get("reason"),
        doc["actor"],
        doc["record_sha256"],
        doc["payload_sha256"],
        doc["seal_sha256"],
        doc["destination"],
    )


def _result(
    replayed: bool,
    disposition_doc: dict[str, Any],
    ack_doc: dict[str, Any],
    disposition_path: Path,
    envelope_path: Path,
    ack_path: Path,
) -> dict[str, Any]:
    return {
        "replayed": replayed,
        "disposition": disposition_doc,
        "ack": ack_doc,
        "disposition_path": disposition_path.as_posix(),
        "envelope_path": envelope_path.as_posix(),
        "ack_path": ack_path.as_posix(),
    }


def _same_dir(a: Path | str, b: Path | str) -> bool:
    """Resolved/normalized directory identity (case/separator tolerant)."""
    try:
        return Path(a).resolve().as_posix().casefold() == Path(b).resolve().as_posix().casefold()
    except OSError as exc:
        raise _error(f"path could not be resolved: {exc}") from exc


def _replay_existing(
    request_dir: Path,
    attempt_dir: Path,
    outbox_dir: Path,
    existing: dict[str, Any],
) -> dict[str, Any]:
    """Identical replay: EVERY existing artifact and the requested outbox are
    validated BEFORE the first write (no outbox creation, no artifact write
    until all checks pass). Zero writes when the sidecar, envelope and ack all
    exist and match; a missing envelope or ack self-heals byte-exactly; a
    divergent/corrupt artifact, an outbox switch against an existing delivery,
    or a re-delivery of an already-delivered disposition to a different outbox
    is a bounded fault with NOTHING written."""
    disposition_path = attempt_dir / DISPOSITION_FILENAME
    disposition_payload = _read_bytes(disposition_path, "disposition integrity fault")
    ack_path = attempt_dir / ACK_FILENAME
    existing_ack = _read_bytes_or_none(ack_path, "disposition integrity fault")
    if existing_ack is not None:
        envelope_path, envelope_payload, envelope_present = _replay_with_existing_ack(
            existing_ack, existing, disposition_path, disposition_payload, outbox_dir
        )
    else:
        envelope_path, envelope_payload, envelope_present = _replay_without_ack(
            request_dir, outbox_dir, existing, disposition_payload
        )
    ack_doc = _build_ack(
        existing, disposition_path, disposition_payload, envelope_path, envelope_payload
    )
    ack_serialized = _serialize(ack_doc)
    if existing_ack is not None and existing_ack != ack_serialized:
        raise _disposition_fault(
            f"the existing acknowledgement receipt {ack_path.as_posix()} differs from the ack "
            "recomputed from the immutable disposition document"
        )
    # All existing artifacts and the outbox are validated: only now the
    # byte-exact writes of the MISSING artifacts (each exclusive).
    if not envelope_present:
        _ensure_outbox_dir(outbox_dir)
        _exclusive_write(envelope_path, disposition_payload, "outbox envelope")
    if existing_ack is None:
        _exclusive_write(ack_path, ack_serialized, "acknowledgement receipt")
    return _result(True, existing, ack_doc, disposition_path, envelope_path, ack_path)


def _replay_with_existing_ack(
    ack_bytes: bytes,
    doc: Mapping[str, Any],
    disposition_path: Path,
    disposition_payload: bytes,
    outbox_dir: Path,
) -> tuple[Path, bytes, bool]:
    """Strict parse + consistency validation of the existing ack (no writes
    here); resolves the envelope it pins and the envelope bytes. An ack whose
    recorded outbox differs from the requested outbox is a bounded conflict:
    the disposition was already delivered elsewhere and is never duplicated."""
    try:
        ack = json.loads(ack_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _disposition_fault(f"the acknowledgement receipt is corrupt: {exc}") from exc
    if not isinstance(ack, dict):
        raise _disposition_fault("the acknowledgement receipt must be a JSON object")
    unknown = sorted(set(ack) - set(ACK_KEYS), key=str)
    missing = sorted(set(ACK_KEYS) - set(ack), key=str)
    if unknown or missing:
        _fault_keys(ACK_FILENAME, "top level", unknown, missing)
    if not _is_exact_int(ack["schema_version"]) or ack["schema_version"] != SCHEMA_VERSION:
        raise _disposition_fault("the acknowledgement receipt schema_version must be exactly 1")
    consistent = {
        "disposition_id": ack["disposition_id"] == doc["disposition_id"],
        "request_id": ack["request_id"] == doc["request_id"],
        "attempt": ack["attempt"] == doc["attempt"],
        "decision": ack["decision"] == doc["decision"]["decision"],
        "destination": ack["destination"] == doc["destination"],
        "actor": ack["actor"] == doc["actor"],
        "record_sha256": ack["record_sha256"] == doc["record_sha256"],
        "payload_sha256": ack["payload_sha256"] == doc["payload_sha256"],
        "seal_sha256": ack["seal_sha256"] == doc["seal_sha256"],
        "acknowledged_at": ack["acknowledged_at"] == doc["recorded_at"],
        "status": ack["status"] == "acknowledged",
        "disposition_sha256": ack["disposition_sha256"] == _sha256_bytes(disposition_payload),
        "disposition_path": ack["disposition_path"] == disposition_path.as_posix(),
    }
    for field, ok in consistent.items():
        if not ok:
            raise _disposition_fault(
                f"the acknowledgement receipt field {field!r} is inconsistent with the "
                "immutable disposition document"
            )
    envelope_raw = ack["envelope_path"]
    if not _non_empty_str(envelope_raw) or Path(
        envelope_raw
    ).name != f"{doc['disposition_id']}.json":
        raise _disposition_fault(
            "the acknowledgement receipt envelope_path does not name the transport envelope "
            "of this disposition"
        )
    envelope_path = Path(envelope_raw)
    if not _same_dir(envelope_path.parent, outbox_dir):
        raise _disposition_fault(
            f"conflicting replay outbox: disposition {doc['disposition_id']} was already "
            f"delivered to {envelope_path.parent.as_posix()}; replay with a different outbox "
            "is refused"
        )
    present = envelope_path.exists()
    if not present:
        return envelope_path, disposition_payload, False
    envelope_payload = _read_bytes(envelope_path, "disposition integrity fault")
    if envelope_payload != disposition_payload:
        raise _disposition_fault(
            f"the existing outbox envelope {envelope_path.as_posix()} differs from the "
            "immutable disposition document"
        )
    return envelope_path, envelope_payload, True


def _replay_without_ack(
    request_dir: Path,
    outbox_dir: Path,
    doc: Mapping[str, Any],
    disposition_payload: bytes,
) -> tuple[Path, bytes, bool]:
    """The ack is absent (crash between the envelope and the ack, or before
    both). A byte-identical envelope in the DEFAULT outbox evidences a
    completed delivery; re-delivering to a different outbox is then refused
    BEFORE any write. Otherwise the target envelope is checked (divergent
    bytes -> bounded fault) and the missing artifacts self-heal into the
    requested outbox."""
    disposition_id = doc["disposition_id"]
    default_outbox = request_dir / OUTBOX_DIRNAME
    if not _same_dir(outbox_dir, default_outbox):
        default_envelope = default_outbox / f"{disposition_id}.json"
        default_bytes = _read_bytes_or_none(default_envelope, "disposition integrity fault")
        if default_bytes is not None:
            if default_bytes == disposition_payload:
                raise _disposition_fault(
                    f"conflicting replay outbox: disposition {disposition_id} was already "
                    f"delivered to the default outbox {default_envelope.as_posix()}; replay "
                    "with a different outbox is refused"
                )
            raise _disposition_fault(
                f"the existing default-outbox envelope "
                f"{default_envelope.as_posix()} diverges from the immutable disposition "
                "document; re-delivery to a different outbox is refused"
            )
    envelope_path = outbox_dir / f"{disposition_id}.json"
    existing_envelope = _read_bytes_or_none(envelope_path, "disposition integrity fault")
    if existing_envelope is None:
        return envelope_path, disposition_payload, False
    if existing_envelope != disposition_payload:
        raise _disposition_fault(
            f"the existing outbox envelope {envelope_path.as_posix()} differs from the "
            "immutable disposition document"
        )
    return envelope_path, existing_envelope, True


# ------------------------------------------------------------- the entry point


def decide(
    request_dir: Path | str,
    attempt: int,
    decision: str,
    *,
    actor: str,
    reason: str | None = None,
    outbox_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Rule the sealed attempt and persist the disposition (D1-D6).

    Returns ``{"replayed": bool, "disposition": <doc>, "ack": <ack doc>,
    "disposition_path": ..., "envelope_path": ..., "ack_path": ...}``.
    Raises a bounded DispositionError for every refused case; the sealed
    attempt_record.json / attempt_seal.json are never written or mutated, and
    a refusal never creates or changes any disposition artifact.
    """
    request_dir = _as_dir_path(request_dir, "request_dir")
    if not request_dir.is_dir():
        raise _error(f"request dir not found: {request_dir.as_posix()}")
    _check_attempt_int(attempt)
    attempt_dir = request_dir / f"attempt-{attempt}"
    if not attempt_dir.is_dir():
        raise _error(f"attempt dir not found: {attempt_dir.as_posix()}")
    _check_inputs(decision, actor, reason)
    outbox_dir = (
        _as_dir_path(outbox_dir, "outbox_dir") if outbox_dir is not None else request_dir / OUTBOX_DIRNAME
    )
    with lifecycle.request_lock(request_dir):
        return _decide_locked(
            request_dir, attempt_dir, int(attempt), decision, actor, reason, outbox_dir
        )


def _decide_locked(
    request_dir: Path,
    attempt_dir: Path,
    attempt: int,
    decision: str,
    actor: str,
    reason: str | None,
    outbox_dir: Path,
) -> dict[str, Any]:
    seal, seal_payload = _load_seal(attempt_dir)
    seal_sha = _sha256_bytes(seal_payload)
    record, record_sha, payload_sha = _load_sealed_record(attempt_dir, attempt, seal)
    request_id = record["request_id"]
    approved_datasets = _check_outcome_and_rule_f(record, decision)
    decision_obj = _build_decision_obj(decision, reason)
    existing = _load_existing_disposition(attempt_dir, request_id, attempt)
    if existing is not None:
        expected_semantics = (
            decision,
            reason,
            actor,
            record_sha,
            payload_sha,
            seal_sha,
            DESTINATIONS[decision],
        )
        if _semantics(existing) != expected_semantics:
            raise _error(
                f"conflicting disposition for ({request_id}, {attempt}): the sealed attempt "
                f"already carries an immutable disposition (decision="
                f"{existing['decision']['decision']!r}, actor={existing['actor']!r}); the "
                "existing artifacts were left untouched"
            )
        return _replay_existing(request_dir, attempt_dir, outbox_dir, existing)
    _validate_composed(record, decision_obj)
    pins, contributors = _package_correlation(record, request_dir, attempt_dir)
    disposition_doc: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "disposition_id": _disposition_id(request_id, attempt),
        "request_id": request_id,
        "attempt": attempt,
        "actor": actor,
        "decision": decision_obj,
        "outcome": record["outcome"],
        "destination": DESTINATIONS[decision],
        "record_sha256": record_sha,
        "payload_sha256": payload_sha,
        "seal_sha256": seal_sha,
        "approved_datasets": approved_datasets,
        "contributors": contributors,
        "package": pins,
        "recorded_at": decision_obj["decided_at"],
    }
    disposition_path = attempt_dir / DISPOSITION_FILENAME
    disposition_payload = _serialize(disposition_doc)
    _exclusive_write(disposition_path, disposition_payload, "architect disposition")
    disposition_id = disposition_doc["disposition_id"]
    envelope_path = outbox_dir / f"{disposition_id}.json"
    _ensure_outbox_dir(outbox_dir)
    _exclusive_write(envelope_path, disposition_payload, "outbox envelope")
    ack_path = attempt_dir / ACK_FILENAME
    ack_doc = _build_ack(
        disposition_doc, disposition_path, disposition_payload, envelope_path, disposition_payload
    )
    _exclusive_write(ack_path, _serialize(ack_doc), "acknowledgement receipt")
    return _result(False, disposition_doc, ack_doc, disposition_path, envelope_path, ack_path)


# ----------------------------------------------------------------- rendering


def render(result: Mapping[str, Any], fmt: str = "md") -> str:
    """Render a decide() result as md (concise summary) or deterministic
    json ({"replayed", "disposition", "ack"}, indent 2, allow_nan=False, LF)."""
    if fmt not in ("md", "json"):
        raise _error(f"format must be md|json, got {fmt!r}")
    doc = result["disposition"]
    ack = result["ack"]
    if fmt == "json":
        view = {"replayed": result["replayed"], "disposition": doc, "ack": ack}
        return _serialize(view).decode("utf-8")
    lines = [
        f"disposition: {doc['disposition_id']}",
        f"decision: {doc['decision']['decision']}",
        f"destination: {doc['destination']}",
        f"actor: {doc['actor']}",
        f"recorded_at: {doc['recorded_at']}",
        f"record_sha256: {doc['record_sha256']}",
        f"disposition_path: {ack['disposition_path']}",
        f"envelope_path: {ack['envelope_path']}",
        f"ack_path: {result['ack_path']}",
    ]
    if result["replayed"]:
        lines.append(
            f"replay: disposition {doc['disposition_id']} was already recorded; the existing "
            "sidecar, envelope and ack were returned unchanged"
        )
    return "\n".join(lines) + "\n"


__all__ = ["decide", "render", "DispositionError"]
