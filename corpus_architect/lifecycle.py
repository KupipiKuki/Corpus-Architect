"""DBF-G2-LIFECYCLE: the CA-owned request lifecycle layer (design
DATABASE_FINALIZATION §4).

The Harvester's request tombstone is an ATTEMPT-LOCAL marker in each
attempt's own state DB; the authoritative request-level lifecycle lives
here, in the Corpus Architect:

    <request_dir>/request_status.json   — the request-level status store
                                           (open/closed, attempts, seals,
                                           authorizations, history)
    <attempt_dir>/attempt_seal.json     — the durable completion point of
                                           one attempt (exclusive creation,
                                           never overwritten)
    <request_dir>/.request.lock         — a per-request advisory lock
                                           (msvcrt/fcntl; the OS releases it
                                           on crash)

Run flow (L4): under the lock, a sealed attempt with an identical payload
REPLAYS (the existing record returns unchanged); a conflicting payload is
REFUSED; a valid unsealed record is RECOVERED through the idempotent
finalization tail (L5) without re-harvest; an incomplete attempt re-runs
after the caller authorization check (--actor + --authorize-attempt for
any attempt beyond the first, and for any run on a closed request, which
reopens it). The tail is idempotent: record write (only without a seal),
lessons append once, final rail, terminal clear-request via the supported
runner path, exclusive seal, atomic status update — a crash between the
seal and the status self-heals on the next replay.

reconcile (L7) walks the attempt dirs and probes each local Harvester
tombstone ONLY through the supported CLI (--list-requests / --clear-request
subprocess calls); the Harvester's SQLite file is never opened directly.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Mapping, NamedTuple

from . import __version__, runner
from .errors import LifecycleError, RecordError
from .request import validate_attempt_record

STATUS_FILENAME = "request_status.json"
SEAL_FILENAME = "attempt_seal.json"
LOCK_FILENAME = ".request.lock"
RECONCILIATION_FILENAME = "tombstone_reconciliation.json"
RECORD_FILENAME = "attempt_record.json"
REQUEST_FILENAME = "request.json"
RAIL_FILENAME = "invocations.json"
LESSONS_FILENAME = "lessons_learned.jsonl"
CONFIG_FILENAME = "categories.yaml"
RECEIPT_FILENAME = "license_policy_receipt.json"

# P10 semantics (the authoritative definition; loop.py re-exports this).
TERMINAL_OUTCOMES = frozenset({"pass-to-architect", "exhausted", "blocked"})

STATUS_OPEN = "open"
STATUS_CLOSED = "closed"
CLOSE_ABANDONED = "abandoned"
STATE_SEALED = "sealed"
STATE_LEGACY_UNSEALED = "legacy_unsealed"

LOCK_TIMEOUT_S = 60.0
_LOCK_POLL_S = 0.05
_ERROR_MAX_CHARS = 400

_ATTEMPT_DIR_RE = re.compile(r"^attempt-([0-9]+)$")
_REQUEST_LINE_RE = re.compile(r"^REQUEST (\S+) opened_at=(\S+)\s*$", re.MULTILINE)
_NO_OPEN_LINE = "No open request tombstones"

STATUS_TOP_KEYS = (
    "schema_version",
    "request_id",
    "category",
    "status",
    "opened_at",
    "updated_at",
    "closed_at",
    "close_reason",
    "closed_by_attempt",
    "closed_by_actor",
    "close_note",
    "attempts",
    "authorizations",
    "history",
)
ATTEMPT_ENTRY_KEYS = (
    "attempt",
    "state",
    "legacy",
    "sealed_at",
    "outcome",
    "terminal",
    "record_sha256",
    "payload_sha256",
    "record_path",
)
AUTHORIZATION_KEYS = ("attempt", "actor", "reason", "authorized_at")
SEAL_KEYS = (
    "schema_version",
    "request_id",
    "attempt",
    "sealed_at",
    "outcome",
    "terminal",
    "record_sha256",
    "payload_sha256",
    "record_path",
)


class LifecycleDecision(NamedTuple):
    """What pre_run_check decided: replay (sealed identical payload) or
    recovery (valid unsealed record finalized without re-harvest)."""

    record: dict[str, Any]
    rail: list[dict[str, Any]]
    replayed: bool
    recovered: bool


def _bound(message: Any) -> str:
    """One bounded single-line operator message (never a raw repr)."""
    text = " ".join(str(message).split())
    return text if len(text) <= _ERROR_MAX_CHARS else text[:_ERROR_MAX_CHARS] + "...[truncated]"


def _require_str(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LifecycleError(_bound(f"request status: {where} must be a non-empty string"))
    return value


def _require_opt_str(value: Any, where: str) -> str | None:
    if value is None:
        return None
    return _require_str(value, where)


def _is_exact_int(value: Any) -> bool:
    """An exact int: bool (a subclass of int) and float are NOT ints here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(payload)
    os.replace(temp, path)


def _atomic_write_json(path: Path, document: Any) -> None:
    try:
        payload = (json.dumps(document, indent=2, allow_nan=False) + "\n").encode("utf-8")
    except ValueError as exc:
        raise LifecycleError(_bound(f"{path.name} contains a non-finite value: {exc}")) from exc
    _atomic_write_bytes(path, payload)


# ------------------------------------------------- L2: the payload fingerprint


def payload_sha256(payload: Mapping[str, Any]) -> str:
    """sha256 of the CANONICAL JSON encoding of the request mapping as
    issued — key order and whitespace independent (design §4.2)."""
    try:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise LifecycleError(_bound(f"request payload is not canonicalizable: {exc}")) from exc
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _load_json_object(path: Path) -> dict[str, Any] | None:
    """A JSON object, or None on a missing/unreadable/corrupt file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


# ------------------------------------------------------ L1: the status store


def status_path(request_dir: Path | str) -> Path:
    return Path(request_dir) / STATUS_FILENAME


def _validate_status(data: Any) -> dict[str, Any]:
    """Strict validation on read; every violation raises a bounded
    LifecycleError naming the field (never guess)."""
    if not isinstance(data, dict):
        raise LifecycleError(_bound("request_status.json must be a JSON object"))
    unknown = sorted(set(data) - set(STATUS_TOP_KEYS), key=str)
    if unknown:
        raise LifecycleError(_bound(f"request_status.json: unknown key(s): {unknown}"))
    missing = sorted(set(STATUS_TOP_KEYS) - set(data), key=str)
    if missing:
        raise LifecycleError(_bound(f"request_status.json: missing key(s): {missing}"))
    if not _is_exact_int(data["schema_version"]) or data["schema_version"] != 1:
        raise LifecycleError(
            _bound(f"request_status.json: schema_version must be 1, got {data['schema_version']!r}")
        )
    _require_str(data["request_id"], "request_id")
    _require_str(data["category"], "category")
    if data["status"] not in (STATUS_OPEN, STATUS_CLOSED):
        raise LifecycleError(
            _bound(f"request_status.json: status must be open|closed, got {data['status']!r}")
        )
    _require_str(data["opened_at"], "opened_at")
    _require_str(data["updated_at"], "updated_at")
    _require_opt_str(data["closed_at"], "closed_at")
    reason = data["close_reason"]
    if reason is not None and reason != CLOSE_ABANDONED and not str(reason).startswith("terminal:"):
        raise LifecycleError(
            _bound("request_status.json: close_reason must be null, 'abandoned' or 'terminal:<outcome>'")
        )
    if not (data["closed_by_attempt"] is None or _is_exact_int(data["closed_by_attempt"])):
        raise LifecycleError(_bound("request_status.json: closed_by_attempt must be an int or null"))
    _require_opt_str(data["closed_by_actor"], "closed_by_actor")
    _require_opt_str(data["close_note"], "close_note")
    if data["status"] == STATUS_CLOSED and (data["closed_at"] is None or reason is None):
        raise LifecycleError(_bound("request_status.json: a closed request must carry closed_at and close_reason"))
    attempts = data["attempts"]
    if not isinstance(attempts, dict):
        raise LifecycleError(_bound("request_status.json: attempts must be a mapping"))
    for key, entry in attempts.items():
        if not re.fullmatch(r"[0-9]+", str(key)):
            raise LifecycleError(_bound(f"request_status.json: attempts key {key!r} must be an attempt number"))
        where = f"attempts[{key}]"
        if not isinstance(entry, dict):
            raise LifecycleError(_bound(f"request_status.json: {where} must be a mapping"))
        unknown = sorted(set(entry) - set(ATTEMPT_ENTRY_KEYS), key=str)
        if unknown:
            raise LifecycleError(_bound(f"request_status.json: {where} unknown key(s): {unknown}"))
        missing = sorted(set(ATTEMPT_ENTRY_KEYS) - set(entry), key=str)
        if missing:
            raise LifecycleError(_bound(f"request_status.json: {where} missing key(s): {missing}"))
        if not _is_exact_int(entry["attempt"]):
            raise LifecycleError(
                _bound(f"request_status.json: {where}.attempt must be an exact int (no bool/float)")
            )
        if entry["attempt"] != int(key):
            raise LifecycleError(_bound(f"request_status.json: {where}.attempt must equal the key"))
        if entry["state"] not in (STATE_SEALED, STATE_LEGACY_UNSEALED):
            raise LifecycleError(
                _bound(f"request_status.json: {where}.state must be sealed|legacy_unsealed")
            )
        for flag in ("legacy", "terminal"):
            if not isinstance(entry[flag], bool):
                raise LifecycleError(_bound(f"request_status.json: {where}.{flag} must be a boolean"))
        if entry["state"] == STATE_SEALED:
            _require_str(entry["sealed_at"], f"{where}.sealed_at")
            _require_str(entry["outcome"], f"{where}.outcome")
            _require_str(entry["record_sha256"], f"{where}.record_sha256")
            _require_str(entry["payload_sha256"], f"{where}.payload_sha256")
        else:
            if entry["sealed_at"] is not None:
                raise LifecycleError(_bound(f"request_status.json: {where}.sealed_at must be null when unsealed"))
        _require_str(entry["record_path"], f"{where}.record_path")
    authorizations = data["authorizations"]
    if not isinstance(authorizations, list):
        raise LifecycleError(_bound("request_status.json: authorizations must be a list"))
    for index, entry in enumerate(authorizations):
        where = f"authorizations[{index}]"
        if not isinstance(entry, dict):
            raise LifecycleError(_bound(f"request_status.json: {where} must be a mapping"))
        unknown = sorted(set(entry) - set(AUTHORIZATION_KEYS), key=str)
        if unknown:
            raise LifecycleError(_bound(f"request_status.json: {where} unknown key(s): {unknown}"))
        missing = sorted(set(AUTHORIZATION_KEYS) - set(entry), key=str)
        if missing:
            raise LifecycleError(_bound(f"request_status.json: {where} missing key(s): {missing}"))
        if not _is_exact_int(entry["attempt"]):
            raise LifecycleError(_bound(f"request_status.json: {where}.attempt must be an int"))
        _require_str(entry["actor"], f"{where}.actor")
        _require_str(entry["reason"], f"{where}.reason")
        _require_str(entry["authorized_at"], f"{where}.authorized_at")
    history = data["history"]
    if not isinstance(history, list):
        raise LifecycleError(_bound("request_status.json: history must be a list"))
    for index, entry in enumerate(history):
        where = f"history[{index}]"
        if not isinstance(entry, dict):
            raise LifecycleError(_bound(f"request_status.json: {where} must be a mapping"))
        unknown = sorted(set(entry) - {"event", "at", "reason", "attempt", "actor"}, key=str)
        if unknown:
            raise LifecycleError(_bound(f"request_status.json: {where} unknown key(s): {unknown}"))
        if entry.get("event") not in ("closed", "reopened"):
            raise LifecycleError(_bound(f"request_status.json: {where}.event must be closed|reopened"))
        _require_str(entry.get("at"), f"{where}.at")
        _require_str(entry.get("reason"), f"{where}.reason")
        if "attempt" in entry and not (entry["attempt"] is None or _is_exact_int(entry["attempt"])):
            raise LifecycleError(_bound(f"request_status.json: {where}.attempt must be an int or null"))
        if "actor" in entry:
            _require_str(entry["actor"], f"{where}.actor")
    return data


def new_status(request_id: str, category: str, opened_at: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "request_id": request_id,
        "category": category,
        "status": STATUS_OPEN,
        "opened_at": opened_at,
        "updated_at": opened_at,
        "closed_at": None,
        "close_reason": None,
        "closed_by_attempt": None,
        "closed_by_actor": None,
        "close_note": None,
        "attempts": {},
        "authorizations": [],
        "history": [],
    }


def load_status(request_dir: Path | str) -> dict[str, Any]:
    """Load + strictly validate request_status.json (bounded LifecycleError
    on missing/corrupt/invalid; never guessed)."""
    path = status_path(request_dir)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise LifecycleError(_bound(f"request_status.json could not be read: {path}: {exc}")) from exc
    except UnicodeDecodeError as exc:
        raise LifecycleError(_bound(f"request_status.json is not valid UTF-8: {path}")) from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LifecycleError(_bound(f"request_status.json is not valid JSON: {path}: {exc}")) from exc
    return _validate_status(data)


def load_status_if_exists(request_dir: Path | str) -> dict[str, Any] | None:
    """None when the store is absent; a bounded LifecycleError when present
    but invalid (strict on read)."""
    if not status_path(request_dir).is_file():
        return None
    return load_status(request_dir)


def write_status(request_dir: Path | str, status: Mapping[str, Any]) -> Path:
    """Atomically persist the status store (temp + os.replace, UTF-8/LF,
    allow_nan=False)."""
    path = status_path(request_dir)
    _validate_status(dict(status))
    _atomic_write_json(path, status)
    return path


def _check_status_request_id(status: Mapping[str, Any], request_id: str) -> None:
    if status["request_id"] != request_id:
        raise LifecycleError(
            _bound(
                f"conflicting request id for the directory: request_status.json holds "
                f"{status['request_id']!r}, the incoming request is {request_id!r}"
            )
        )


# ------------------------------------------------------------- L3: the seal


def seal_path(attempt_dir: Path | str) -> Path:
    return Path(attempt_dir) / SEAL_FILENAME


def _validate_seal(data: Any, path: Path) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise LifecycleError(_bound(f"{SEAL_FILENAME} must be a JSON object: {path.as_posix()}"))
    unknown = sorted(set(data) - set(SEAL_KEYS), key=str)
    if unknown:
        raise LifecycleError(_bound(f"{SEAL_FILENAME} unknown key(s): {unknown}"))
    missing = sorted(set(SEAL_KEYS) - set(data), key=str)
    if missing:
        raise LifecycleError(_bound(f"{SEAL_FILENAME} missing key(s): {missing}"))
    if not _is_exact_int(data["schema_version"]) or data["schema_version"] != 1:
        raise LifecycleError(_bound(f"{SEAL_FILENAME}: schema_version must be 1"))
    _require_str(data["request_id"], "seal.request_id")
    if not _is_exact_int(data["attempt"]):
        raise LifecycleError(_bound("seal.attempt must be an int"))
    _require_str(data["sealed_at"], "seal.sealed_at")
    _require_str(data["outcome"], "seal.outcome")
    if not isinstance(data["terminal"], bool):
        raise LifecycleError(_bound("seal.terminal must be a boolean"))
    _require_str(data["record_sha256"], "seal.record_sha256")
    _require_str(data["payload_sha256"], "seal.payload_sha256")
    _require_str(data["record_path"], "seal.record_path")
    return data


def read_seal(attempt_dir: Path | str) -> dict[str, Any] | None:
    """The validated seal, or None when absent. A corrupt/partial seal is a
    bounded integrity error (never ignored, never re-created)."""
    path = seal_path(attempt_dir)
    if not path.is_file():
        return None
    data = _load_json_object(path)
    if data is None:
        raise LifecycleError(
            _bound(f"{SEAL_FILENAME} is corrupt (unreadable JSON): {path.as_posix()}")
        )
    return _validate_seal(data, path)


def write_seal(attempt_dir: Path | str, seal: Mapping[str, Any]) -> Path:
    """EXCLUSIVE creation: a seal is never overwritten (O_CREAT|O_EXCL)."""
    path = seal_path(attempt_dir)
    _validate_seal(dict(seal), path)
    try:
        payload = (json.dumps(seal, indent=2, allow_nan=False) + "\n").encode("utf-8")
    except ValueError as exc:
        raise LifecycleError(_bound(f"{SEAL_FILENAME} contains a non-finite value: {exc}")) from exc
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError as exc:
        raise LifecycleError(
            _bound(f"{SEAL_FILENAME} already exists and a seal is never overwritten: {path.as_posix()}")
        ) from exc
    except OSError as exc:
        raise LifecycleError(_bound(f"{SEAL_FILENAME} could not be created: {path}: {exc}")) from exc
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)
    return path


def _check_seal_key(seal: Mapping[str, Any], request_id: str, attempt: int) -> None:
    if seal["request_id"] != request_id or seal["attempt"] != attempt:
        raise LifecycleError(
            _bound(
                f"attempt seal key mismatch: seal holds ({seal['request_id']}, {seal['attempt']}), "
                f"the incoming attempt is ({request_id}, {attempt})"
            )
        )


def _record_path_relative(attempt_dir: Path | str) -> str:
    return f"{Path(attempt_dir).name}/{RECORD_FILENAME}"


def _sealed_attempt_entry(
    attempt: int, seal: Mapping[str, Any], attempt_dir: Path | str
) -> dict[str, Any]:
    return {
        "attempt": attempt,
        "state": STATE_SEALED,
        "legacy": False,
        "sealed_at": seal["sealed_at"],
        "outcome": seal["outcome"],
        "terminal": seal["terminal"],
        "record_sha256": seal["record_sha256"],
        "payload_sha256": seal["payload_sha256"],
        "record_path": seal["record_path"],
    }


def _status_reflects_seal(
    status: Mapping[str, Any],
    request_id: str,
    key: str,
    entry: Mapping[str, Any],
    seal: Mapping[str, Any],
    attempt: int,
) -> bool:
    """True when the store already reflects the sealed attempt exactly —
    the replay no-write condition (L4: an identical replay adds nothing)."""
    if status["request_id"] != request_id:
        return False
    if status["attempts"].get(key) != entry:
        return False
    if seal["terminal"]:
        close_reason = f"terminal:{seal['outcome']}"
        if (
            status["status"] != STATUS_CLOSED
            or status["close_reason"] != close_reason
            or status["closed_by_attempt"] != attempt
        ):
            return False
        closed = [
            item
            for item in status["history"]
            if item["event"] == "closed" and item["reason"] == close_reason and item.get("attempt") == attempt
        ]
        return len(closed) == 1  # exactly one closed event, no duplicate
    return status["status"] == STATUS_OPEN


def _ensure_status_after_seal(
    record: Mapping[str, Any],
    request_dir: Path,
    attempt_dir: Path,
    attempt: int,
    seal: Mapping[str, Any],
) -> None:
    """L5(h) + the replay self-heal: reflect a sealed attempt in the status
    store. A NO-OP (no write, no updated_at bump) when the store already
    reflects the seal; otherwise the self-heal/update behavior is kept."""
    request_id = record["request_id"]
    key = str(attempt)
    entry = _sealed_attempt_entry(attempt, seal, attempt_dir)
    status = load_status_if_exists(request_dir)
    if status is not None and _status_reflects_seal(status, request_id, key, entry, seal, attempt):
        return
    now = runner.utc_now()
    if status is None:
        status = new_status(request_id, record["handoff"]["category"], opened_at=seal["sealed_at"])
    _check_status_request_id(status, request_id)
    status["attempts"][key] = entry
    if seal["terminal"]:
        already = status["status"] == STATUS_CLOSED and status["closed_by_attempt"] == attempt
        if not already:
            status["status"] = STATUS_CLOSED
            status["closed_at"] = now
            status["close_reason"] = f"terminal:{seal['outcome']}"
            status["closed_by_attempt"] = attempt
            status["history"].append(
                {"event": "closed", "at": now, "reason": f"terminal:{seal['outcome']}", "attempt": attempt}
            )
    elif status["status"] != STATUS_CLOSED:
        status["status"] = STATUS_OPEN
    status["updated_at"] = now
    write_status(request_dir, status)


# ------------------------------------------------- L4: the advisory lock


def _lock_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


class request_lock:
    """A per-request advisory lock on <request_dir>/.request.lock (whole
    run scope). Windows msvcrt.locking / POSIX fcntl.flock; bounded wait
    (timeout -> bounded LifecycleError "request busy"); the OS releases it
    on crash."""

    def __init__(self, request_dir: Path | str, timeout_s: float = LOCK_TIMEOUT_S) -> None:
        self.request_dir = Path(request_dir)
        self.timeout_s = timeout_s
        self._fd: int | None = None

    def __enter__(self) -> "request_lock":
        path = self.request_dir / LOCK_FILENAME
        try:
            self.request_dir.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o644)
        except OSError as exc:
            raise LifecycleError(_bound(f"request lock could not be created: {path}: {exc}")) from exc
        deadline = time.monotonic() + self.timeout_s
        while True:
            try:
                _lock_fd(fd)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    os.close(fd)
                    raise LifecycleError(
                        _bound(
                            f"request busy: another invocation holds {LOCK_FILENAME} for "
                            f"{self.request_dir.as_posix()} (waited {self.timeout_s}s)"
                        )
                    )
                time.sleep(_LOCK_POLL_S)
        self._fd = fd
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if self._fd is not None:
            try:
                _unlock_fd(self._fd)
            except OSError:
                pass  # the OS releases the lock on close/crash regardless
            os.close(self._fd)
            self._fd = None
        return False


# ------------------------------------------------------ L4: the rail helpers


def write_rail(attempt_dir: Path | str, rail: list[Mapping[str, Any]]) -> Path:
    """Atomically persist the invocation rail (incremental persistence:
    rewritten after every invocation)."""
    path = Path(attempt_dir) / RAIL_FILENAME
    _atomic_write_json(path, rail)
    return path


def load_rail(attempt_dir: Path | str) -> list[dict[str, Any]]:
    """The persisted rail, or [] when absent (the replay's rail view)."""
    try:
        data = json.loads((Path(attempt_dir) / RAIL_FILENAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return []
    if isinstance(data, list):
        return [entry for entry in data if isinstance(entry, dict)]
    return []


def _load_record(path: Path) -> dict[str, Any]:
    """A sealed record read strictly: missing/corrupt is an integrity
    failure (never silently re-run)."""
    if not path.is_file():
        raise LifecycleError(
            _bound(f"sealed-record integrity failure: {RECORD_FILENAME} is missing: {path.as_posix()}")
        )
    data = _load_json_object(path)
    if data is None:
        raise LifecycleError(
            _bound(f"sealed-record integrity failure: {RECORD_FILENAME} is corrupt: {path.as_posix()}")
        )
    return data


def _valid_record(record: Any) -> bool:
    if not isinstance(record, dict):
        return False
    try:
        validate_attempt_record(record)
    except RecordError:
        return False
    return True


def _append_lessons_once(
    request_dir: Path,
    record: Mapping[str, Any],
    lessons_entry: Mapping[str, Any],
) -> None:
    """L5(d): append the lessons entry ONCE — an existing entry for this
    request/attempt with recorded_at == record.verdict.decided_at (and an
    equal outcome/verdict summary) is never duplicated."""
    path = Path(request_dir) / LESSONS_FILENAME
    decided_at = record["verdict"]["decided_at"]
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                existing = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(existing, dict):
                continue
            same = (
                existing.get("request_id") == record["request_id"]
                and existing.get("attempt") == record["attempt"]
                and existing.get("recorded_at") == decided_at
                and existing.get("outcome") == record["outcome"]
                and isinstance(existing.get("verdict"), dict)
                and existing["verdict"].get("accepted") == record["verdict"]["accepted"]
            )
            if same:
                return
    try:
        line = json.dumps(lessons_entry, allow_nan=False)
    except ValueError as exc:
        raise LifecycleError(_bound(f"lessons entry contains a non-finite value: {exc}")) from exc
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line + "\n")


# --------------------------------------------- L5: the finalization tail


def finalize_attempt(
    record: Mapping[str, Any],
    *,
    request_dir: Path,
    attempt_dir: Path,
    attempt: int,
    payload_sha: str,
    rail: list[dict[str, Any]],
    lessons_entry: Mapping[str, Any] | None,
    harvester: Path | str | None = None,
    config_path: str | None = None,
) -> dict[str, Any]:
    """The idempotent finalization tail (normal completion and recovery).

    (a) validate the record; (b) an existing seal short-circuits
    (replay/conflict is the caller's contract); (c) write
    attempt_record.json atomically only when no seal exists; (d) lessons
    once; (e) the final rail; (f) terminal clear-request via the supported
    runner path when the rail lacks it; (g) the exclusive seal; (h) the
    atomic status update. Returns the seal."""
    record_path = Path(attempt_dir) / RECORD_FILENAME
    try:
        validate_attempt_record(dict(record))
    except RecordError:
        raise  # bounded by the validator; the record is never persisted unvalidated
    seal = read_seal(attempt_dir)
    if seal is not None:
        _check_seal_key(seal, record["request_id"], attempt)
        if seal["payload_sha256"] != payload_sha:
            raise LifecycleError(
                _bound(
                    f"conflicting payload for ({record['request_id']}, {attempt}): "
                    "the attempt is sealed for a different request payload"
                )
            )
        return seal
    if not record_path.is_file():
        try:
            serialized = json.dumps(record, indent=2, allow_nan=False) + "\n"
        except ValueError as exc:
            raise RecordError(
                "attempt record contains a non-finite value; refusing to serialize (allow_nan=False)"
            ) from exc
        _atomic_write_bytes(record_path, serialized.encode("utf-8"))
    record_sha = _sha256_bytes(record_path.read_bytes())
    if lessons_entry is not None:
        _append_lessons_once(Path(request_dir), record, lessons_entry)
    if not (Path(attempt_dir) / RAIL_FILENAME).is_file():
        write_rail(attempt_dir, rail)
    outcome = record["outcome"]
    terminal = outcome in TERMINAL_OUTCOMES
    if terminal and not any(entry.get("phase") == "clear-request" for entry in rail):
        if harvester is None or config_path is None:
            raise LifecycleError(
                _bound(
                    "terminal outcome requires the supported clear-request path but the "
                    "harvester/config path is unavailable"
                )
            )
        rail.append(runner.clear_request(harvester, config_path, record["request_id"]))
        write_rail(attempt_dir, rail)
    seal = {
        "schema_version": 1,
        "request_id": record["request_id"],
        "attempt": attempt,
        "sealed_at": runner.utc_now(),
        "outcome": outcome,
        "terminal": terminal,
        "record_sha256": record_sha,
        "payload_sha256": payload_sha,
        "record_path": _record_path_relative(attempt_dir),
    }
    write_seal(attempt_dir, seal)
    _ensure_status_after_seal(record, Path(request_dir), Path(attempt_dir), attempt, seal)
    return seal


# ------------------------------------- L4: the pre-run decision (under lock)


def pre_run_check(
    request: Mapping[str, Any],
    *,
    request_dir: Path,
    attempt_dir: Path,
    attempt: int,
    harvester: Path | str | None = None,
    actor: str | None = None,
    authorize_attempt: str | None = None,
    lessons_entry_builder: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
) -> LifecycleDecision | None:
    """Seal present -> replay (identical payload) or refuse (conflicting
    payload / integrity failure). No seal -> refuse a conflicting payload,
    RECOVER a valid unsealed record via the finalization tail, else run the
    caller-authorization check. Returns None when the attempt should
    execute; must be called under the per-request lock."""
    request_id = request["request_id"]
    payload_sha = payload_sha256(request)

    seal = read_seal(attempt_dir)  # a corrupt seal is a bounded integrity error
    if seal is not None:
        _check_seal_key(seal, request_id, attempt)
        if seal["payload_sha256"] != payload_sha:
            raise LifecycleError(
                _bound(
                    f"conflicting payload for ({request_id}, {attempt}): the attempt is "
                    "sealed for a different request payload"
                )
            )
        record_path = Path(attempt_dir) / RECORD_FILENAME
        record = _load_record(record_path)
        actual_sha = _sha256_bytes(record_path.read_bytes())
        if actual_sha != seal["record_sha256"]:
            raise LifecycleError(
                _bound(
                    "sealed-record integrity failure: attempt_record.json sha256 does not "
                    f"match the seal for ({request_id}, {attempt}); the attempt is never re-run"
                )
            )
        if not _valid_record(record):
            raise LifecycleError(
                _bound(
                    f"sealed-record integrity failure: attempt_record.json for ({request_id}, "
                    f"{attempt}) failed schema validation; the attempt is never re-run"
                )
            )
        _ensure_status_after_seal(record, request_dir, attempt_dir, attempt, seal)
        return LifecycleDecision(record=record, rail=load_rail(attempt_dir), replayed=True, recovered=False)

    # No seal: a different payload fingerprint for this key is refused.
    existing_request = _load_json_object(Path(attempt_dir) / REQUEST_FILENAME)
    if existing_request is not None and payload_sha256(existing_request) != payload_sha:
        raise LifecycleError(
            _bound(
                f"conflicting payload for ({request_id}, {attempt}): the attempt dir holds "
                "a request.json issued for a different payload"
            )
        )
    record_path = Path(attempt_dir) / RECORD_FILENAME
    candidate = _load_json_object(record_path)
    if candidate is not None and isinstance(candidate.get("handoff"), dict):
        if payload_sha256(candidate["handoff"]) != payload_sha:
            raise LifecycleError(
                _bound(
                    f"conflicting payload for ({request_id}, {attempt}): the attempt dir holds "
                    "a record for a different payload"
                )
            )
        if _valid_record(candidate):
            # Recovery: finalize the valid unsealed record, no re-harvest.
            rail = load_rail(attempt_dir)
            lessons_entry = (
                lessons_entry_builder(candidate) if lessons_entry_builder is not None else None
            )
            finalize_attempt(
                candidate,
                request_dir=request_dir,
                attempt_dir=attempt_dir,
                attempt=attempt,
                payload_sha=payload_sha,
                rail=rail,
                lessons_entry=lessons_entry,
                harvester=harvester,
                config_path=(candidate.get("generated") or {}).get("config"),
            )
            return LifecycleDecision(
                record=candidate, rail=rail, replayed=False, recovered=True
            )

    # Fresh or incomplete attempt: the caller authorization check.
    status = load_status_if_exists(request_dir)
    if status is not None:
        _check_status_request_id(status, request_id)
        needs_authorization = status["status"] == STATUS_CLOSED or (
            str(attempt) not in status["attempts"] and bool(status["attempts"])
        )
        if needs_authorization:
            if not actor or not authorize_attempt:
                raise LifecycleError(
                    _bound(
                        f"caller authorization required for another attempt on {request_id} "
                        f"attempt {attempt}: pass --actor ACTOR and --authorize-attempt REASON"
                    )
                )
            now = runner.utc_now()
            status["authorizations"].append(
                {
                    "attempt": attempt,
                    "actor": actor,
                    "reason": authorize_attempt,
                    "authorized_at": now,
                }
            )
            if status["status"] == STATUS_CLOSED:
                status["status"] = STATUS_OPEN
                status["closed_at"] = None
                status["close_reason"] = None
                status["closed_by_attempt"] = None
                status["closed_by_actor"] = None
                status["close_note"] = None
                status["history"].append(
                    {"event": "reopened", "at": now, "reason": authorize_attempt, "actor": actor}
                )
            status["updated_at"] = now
            write_status(request_dir, status)
    return None


# --------------------------------------------- L6: abandon (explicit close)


def abandon_request(request_dir: Path | str, *, actor: str, reason: str) -> str:
    """Close an existing OPEN request as abandoned (bounded error when the
    store is absent or the request is already closed); atomic; returns the
    operator note. The load/validate/status-check/write runs under the
    per-request advisory lock."""
    request_dir = Path(request_dir)
    if not request_dir.is_dir():
        raise LifecycleError(_bound(f"request dir not found: {request_dir.as_posix()}"))
    if not actor or not reason:
        raise LifecycleError(_bound("abandon requires --actor ACTOR and --reason REASON"))
    with request_lock(request_dir):
        status = load_status_if_exists(request_dir)
        if status is None:
            raise LifecycleError(
                _bound(
                    f"no {STATUS_FILENAME} under {request_dir.as_posix()}: a request must be "
                    "adopted (reconcile --adopt-legacy) or run before it can be abandoned"
                )
            )
        if status["status"] != STATUS_OPEN:
            raise LifecycleError(
                _bound(
                    f"request {status['request_id']} is already closed "
                    f"({status['close_reason']}); only an open request can be abandoned"
                )
            )
        now = runner.utc_now()
        status["status"] = STATUS_CLOSED
        status["closed_at"] = now
        status["close_reason"] = CLOSE_ABANDONED
        status["closed_by_actor"] = actor
        status["close_note"] = reason
        status["history"].append(
            {"event": "closed", "at": now, "reason": CLOSE_ABANDONED, "actor": actor}
        )
        status["updated_at"] = now
        write_status(request_dir, status)
    return f"abandoned: {status['request_id']} closed (abandoned) by {actor}\n"


# ------------------------------------------- L6: status (read-only view)


def _attempt_dirs(request_dir: Path) -> list[tuple[int, Path]]:
    found: list[tuple[int, Path]] = []
    if not request_dir.is_dir():
        return found
    for entry in sorted(request_dir.iterdir()):
        match = _ATTEMPT_DIR_RE.match(entry.name)
        if entry.is_dir() and match:
            found.append((int(match.group(1)), entry))
    found.sort(key=lambda pair: pair[0])
    return found


def status_view(request_dir: Path | str) -> dict[str, Any]:
    """The read-only status view (derived from request_status.json, or from
    the attempt dirs when the store is absent — with the note to run
    reconcile). Never writes."""
    request_dir = Path(request_dir)
    if not request_dir.is_dir():
        raise LifecycleError(_bound(f"request dir not found: {request_dir.as_posix()}"))
    status = load_status_if_exists(request_dir)
    reconciliation_present = (request_dir / RECONCILIATION_FILENAME).is_file()
    if status is not None:
        return {
            "schema_version": 1,
            "request_dir": request_dir.as_posix(),
            "request_status_present": True,
            "request_id": status["request_id"],
            "category": status["category"],
            "status": status["status"],
            "opened_at": status["opened_at"],
            "updated_at": status["updated_at"],
            "closed_at": status["closed_at"],
            "close_reason": status["close_reason"],
            "closed_by_attempt": status["closed_by_attempt"],
            "closed_by_actor": status["closed_by_actor"],
            "close_note": status["close_note"],
            "attempts": [status["attempts"][key] for key in sorted(status["attempts"], key=int)],
            "authorizations": status["authorizations"],
            "history": status["history"],
            "tombstone_reconciliation_present": reconciliation_present,
            "note": None,
        }
    # Derived view: no request_status.json yet.
    attempts: list[dict[str, Any]] = []
    request_id: str | None = None
    category: str | None = None
    for number, attempt_dir in _attempt_dirs(request_dir):
        seal = read_seal(attempt_dir)  # a corrupt seal stays a bounded error
        record = _load_json_object(attempt_dir / RECORD_FILENAME)
        valid = _valid_record(record) if record is not None else False
        outcome = (seal or {}).get("outcome") or (record or {}).get("outcome")
        if request_id is None:
            request_id = (seal or {}).get("request_id") or (record or {}).get("request_id")
        if category is None and isinstance(record, dict):
            handoff_category = (record.get("handoff") or {}).get("category")
            if isinstance(handoff_category, str):
                category = handoff_category
        attempts.append(
            {
                "attempt": number,
                "state": STATE_SEALED if seal is not None else ("unsealed" if valid else "unknown"),
                "legacy": False,
                "sealed_at": (seal or {}).get("sealed_at"),
                "outcome": outcome,
                "terminal": outcome in TERMINAL_OUTCOMES if outcome else None,
                "record_sha256": (seal or {}).get("record_sha256"),
                "payload_sha256": (seal or {}).get("payload_sha256"),
                "record_path": _record_path_relative(attempt_dir),
            }
        )
    return {
        "schema_version": 1,
        "request_dir": request_dir.as_posix(),
        "request_status_present": False,
        "request_id": request_id,
        "category": category,
        "status": None,
        "opened_at": None,
        "updated_at": None,
        "closed_at": None,
        "close_reason": None,
        "closed_by_attempt": None,
        "closed_by_actor": None,
        "close_note": None,
        "attempts": attempts,
        "authorizations": [],
        "history": [],
        "tombstone_reconciliation_present": reconciliation_present,
        "note": (
            "no request_status.json: run 'corpus-architect reconcile --request-dir <dir> "
            "--harvester <path> --adopt-legacy' to adopt legacy attempts"
        ),
    }


def render_status(request_dir: Path | str, fmt: str = "md") -> str:
    view = status_view(request_dir)
    if fmt == "json":
        return json.dumps(view, indent=2, allow_nan=False) + "\n"
    lines = [
        f"# Request status — {view['request_dir']}",
        f"request_id: {view['request_id']}",
        f"category: {view['category']}",
        f"status: {view['status']}",
        f"opened_at: {view['opened_at']}  updated_at: {view['updated_at']}",
    ]
    if view["status"] == STATUS_CLOSED:
        lines.append(
            f"closed_at: {view['closed_at']}  close_reason: {view['close_reason']}  "
            f"closed_by_attempt: {view['closed_by_attempt']}  closed_by_actor: {view['closed_by_actor']}"
        )
        if view["close_note"]:
            lines.append(f"close_note: {view['close_note']}")
    lines.append("attempts:")
    for entry in view["attempts"]:
        lines.append(
            f"  - {entry['attempt']}: {entry['state']} (outcome {entry['outcome']}, "
            f"terminal {entry['terminal']}, legacy {entry['legacy']})"
        )
    lines.append("authorizations:")
    for entry in view["authorizations"]:
        lines.append(
            f"  - attempt {entry['attempt']} by {entry['actor']} at {entry['authorized_at']}: {entry['reason']}"
        )
    lines.append(f"tombstone_reconciliation.json: {'present' if view['tombstone_reconciliation_present'] else 'absent'}")
    if view["note"]:
        lines.append(f"note: {view['note']}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------- L7: reconciliation


def _read_record_validity(attempt_dir: Path) -> tuple[dict[str, Any] | None, bool]:
    record = _load_json_object(attempt_dir / RECORD_FILENAME)
    if record is None:
        return None, False
    return record, _valid_record(record)


def _probe_tombstone(
    harvester: Path, attempt_dir: Path, request_id: str
) -> dict[str, Any]:
    """Probe the attempt's local Harvester tombstone ONLY via the supported
    --list-requests CLI (cwd = the CA process cwd: the generated config
    paths are relative to it). Never opens the Harvester SQLite file."""
    config_path = attempt_dir / CONFIG_FILENAME
    if not config_path.is_file():
        return {
            "local_tombstone": "unknown",
            "opened_at": None,
            "exit_code": None,
            "output": "config missing",
            "listed_via": "config missing",
        }
    argv = [sys.executable, str(harvester), "--config", str(config_path), "--list-requests"]
    try:
        completed = subprocess.run(
            argv, capture_output=True, text=True, check=False, cwd=os.getcwd()
        )
    except OSError as exc:
        return {
            "local_tombstone": "unknown",
            "opened_at": None,
            "exit_code": None,
            "output": _bound(f"cli failed: {exc}"),
            "listed_via": " ".join(argv),
        }
    output = (completed.stdout or "").strip()
    trimmed = output if len(output) <= 400 else output[:400] + "...[truncated]"
    if completed.returncode != 0:
        return {
            "local_tombstone": "unknown",
            "opened_at": None,
            "exit_code": completed.returncode,
            "output": trimmed,
            "listed_via": " ".join(argv),
        }
    if _NO_OPEN_LINE in output:
        return {
            "local_tombstone": "absent",
            "opened_at": None,
            "exit_code": completed.returncode,
            "output": trimmed,
            "listed_via": " ".join(argv),
        }
    for request, opened_at in _REQUEST_LINE_RE.findall(output):
        if request == request_id:
            return {
                "local_tombstone": "open",
                "opened_at": opened_at,
                "exit_code": completed.returncode,
                "output": trimmed,
                "listed_via": " ".join(argv),
            }
    if _REQUEST_LINE_RE.search(output):
        return {
            "local_tombstone": "absent",
            "opened_at": None,
            "exit_code": completed.returncode,
            "output": trimmed,
            "listed_via": " ".join(argv),
        }
    return {
        "local_tombstone": "unknown",
        "opened_at": None,
        "exit_code": completed.returncode,
        "output": trimmed,
        "listed_via": " ".join(argv),
    }


def _adopt_legacy(
    request_dir: Path,
    attempt_dirs: list[tuple[int, Path]],
    harvester: Path,
) -> dict[str, Any]:
    """--adopt-legacy: create request_status.json from the attempt records
    and seal every valid unsealed attempt via the L5 tail (terminal attempts
    close the request with closed_by_attempt = the latest terminal attempt;
    invalid/absent records are recorded but left unsealed)."""
    from . import loop as loop_module  # local import: loop imports this module

    records: dict[int, dict[str, Any] | None] = {}
    raw_records: dict[int, dict[str, Any] | None] = {}
    for number, attempt_dir in attempt_dirs:
        record, valid = _read_record_validity(attempt_dir)
        records[number] = record if valid else None
        raw_records[number] = record
    first_valid = next((record for record in records.values() if record is not None), None)
    if first_valid is None:
        raise LifecycleError(
            _bound(
                f"--adopt-legacy found no valid attempt records under {request_dir.as_posix()}; "
                "refusing to invent a request status"
            )
        )
    opened_at = min(
        (record["verdict"]["decided_at"] for record in records.values() if record is not None),
        default=runner.utc_now(),
    )
    status = new_status(
        first_valid["request_id"], first_valid["handoff"]["category"], opened_at=opened_at
    )
    for number, attempt_dir in attempt_dirs:
        record = records[number]
        record_sha = None
        record_file = attempt_dir / RECORD_FILENAME
        if record_file.is_file():
            record_sha = _sha256_bytes(record_file.read_bytes())
        payload_sha = None
        issued = _load_json_object(attempt_dir / REQUEST_FILENAME)
        if issued is not None:
            payload_sha = payload_sha256(issued)
        if record is None:
            outcome = (raw_records.get(number) or {}).get("outcome")
            status["attempts"][str(number)] = {
                "attempt": number,
                "state": STATE_LEGACY_UNSEALED,
                "legacy": True,
                "sealed_at": None,
                "outcome": outcome,
                "terminal": outcome in TERMINAL_OUTCOMES if outcome else False,
                "record_sha256": record_sha,
                "payload_sha256": payload_sha,
                "record_path": _record_path_relative(attempt_dir),
            }
    write_status(request_dir, status)
    for number, attempt_dir in attempt_dirs:
        record = records[number]
        if record is None:
            continue
        seal = read_seal(attempt_dir)
        if seal is not None:
            _ensure_status_after_seal(record, request_dir, attempt_dir, number, seal)
            continue
        payload_sha = payload_sha256(record["handoff"])
        rail = load_rail(attempt_dir)
        finalize_attempt(
            record,
            request_dir=request_dir,
            attempt_dir=attempt_dir,
            attempt=number,
            payload_sha=payload_sha,
            rail=rail,
            lessons_entry=loop_module.recovery_lessons_entry(record),
            harvester=harvester,
            config_path=(record.get("generated") or {}).get("config"),
        )
    return load_status(request_dir)


def reconcile(
    request_dir: Path | str,
    *,
    harvester: Path | str,
    adopt_legacy: bool = False,
    close_local_markers: bool = False,
    actor: str | None = None,
    reason: str | None = None,
) -> Path:
    """L7: walk the attempt dirs, probe each local tombstone via the
    supported Harvester CLI only, optionally adopt legacy attempts
    (--adopt-legacy) and close open local markers (--close-local-markers,
    closed request only, actor+reason), then write the reconciliation
    receipt atomically. Returns the receipt path."""
    request_dir = Path(request_dir)
    if not request_dir.is_dir():
        raise LifecycleError(_bound(f"request dir not found: {request_dir.as_posix()}"))
    harvester_path = Path(harvester)
    if not harvester_path.is_file():
        raise LifecycleError(_bound(f"harvester script not found: {harvester_path.as_posix()}"))
    if close_local_markers and (not actor or not reason):
        raise LifecycleError(
            _bound("--close-local-markers requires --actor ACTOR and --reason REASON")
        )
    with request_lock(request_dir):
        status = load_status_if_exists(request_dir)
        attempt_dirs = _attempt_dirs(request_dir)
        if adopt_legacy and status is None and attempt_dirs:
            status = _adopt_legacy(request_dir, attempt_dirs, harvester_path)
        request_id = status["request_id"] if status is not None else None
        if request_id is None:
            for _, attempt_dir in attempt_dirs:
                seal = read_seal(attempt_dir)
                record = _load_json_object(attempt_dir / RECORD_FILENAME)
                candidate = (seal or {}).get("request_id") or (record or {}).get("request_id")
                if isinstance(candidate, str):
                    request_id = candidate
                    break
        if request_id is None:
            raise LifecycleError(
                _bound(
                    f"no request identity under {request_dir.as_posix()}: no request_status.json "
                    "and no attempt record/seal names a request id"
                )
            )
        attempts_info: list[dict[str, Any]] = []
        for number, attempt_dir in attempt_dirs:
            record, valid = _read_record_validity(attempt_dir)
            seal = read_seal(attempt_dir)
            probe = _probe_tombstone(harvester_path, attempt_dir, request_id)
            attempts_info.append(
                {
                    "attempt": number,
                    "config_path": (attempt_dir / CONFIG_FILENAME).as_posix(),
                    "record_valid": valid,
                    "record_outcome": (record or {}).get("outcome") if isinstance(record, dict) else None,
                    "terminal": (seal or {}).get("terminal")
                    or ((record or {}).get("outcome") in TERMINAL_OUTCOMES
                        if isinstance(record, dict) and record.get("outcome") else False),
                    "sealed": seal is not None,
                    "local_tombstone": probe["local_tombstone"],
                    "opened_at": probe["opened_at"],
                    "list_requests_exit_code": probe["exit_code"],
                    "listed_via": probe["listed_via"],
                }
            )
        close_actions: list[dict[str, Any]] = []
        if close_local_markers:
            if status is None or status["status"] != STATUS_CLOSED:
                raise LifecycleError(
                    _bound(
                        "--close-local-markers requires a CLOSED request-level status "
                        "(existing or adopted with --adopt-legacy)"
                    )
                )
            for info in attempts_info:
                if info["local_tombstone"] != "open":
                    continue
                attempt_dir = request_dir / f"attempt-{info['attempt']}"
                argv = [
                    sys.executable,
                    str(harvester_path),
                    "--config",
                    info["config_path"],
                    "--clear-request",
                    request_id,
                ]
                started = runner.utc_now()
                t0 = time.monotonic()
                completed = subprocess.run(
                    argv, capture_output=True, text=True, check=False, cwd=os.getcwd()
                )
                post = _probe_tombstone(harvester_path, attempt_dir, request_id)
                close_actions.append(
                    {
                        "attempt": info["attempt"],
                        "argv": argv,
                        "exit_code": completed.returncode,
                        "elapsed_s": round(time.monotonic() - t0, 3),
                        "actor": actor,
                        "reason": reason,
                        "acted_at": started,
                        "post_state": post["local_tombstone"],
                    }
                )
                if completed.returncode != 0:
                    receipt = _reconciliation_receipt(
                        request_id, request_dir, harvester_path, status,
                        attempts_info, close_actions, adopt_legacy, actor, reason,
                    )
                    _atomic_write_json(request_dir / RECONCILIATION_FILENAME, receipt)
                    raise LifecycleError(
                        _bound(
                            f"clear-request failed for attempt {info['attempt']} "
                            f"(exit {completed.returncode}); receipt: "
                            f"{(request_dir / RECONCILIATION_FILENAME).as_posix()}"
                        )
                    )
        receipt = _reconciliation_receipt(
            request_id, request_dir, harvester_path, status,
            attempts_info, close_actions, adopt_legacy, actor, reason,
        )
        _atomic_write_json(request_dir / RECONCILIATION_FILENAME, receipt)
        return request_dir / RECONCILIATION_FILENAME


def _reconciliation_receipt(
    request_id: str,
    request_dir: Path,
    harvester_path: Path,
    status: dict[str, Any] | None,
    attempts_info: list[dict[str, Any]],
    close_actions: list[dict[str, Any]],
    adopt_legacy: bool,
    actor: str | None,
    reason: str | None,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "request_id": request_id,
        "generated_at": runner.utc_now(),
        "harvester_path": str(harvester_path),
        "ca_version": __version__,
        "request_status_after": None
        if status is None
        else {"status": status["status"], "attempts": status["attempts"]},
        "attempts": attempts_info,
        "close_actions": close_actions,
        "adopt_legacy": adopt_legacy,
        "operator": {"actor": actor, "reason": reason},
    }
