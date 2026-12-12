"""Request loading + validation + full-match id enforcement (handoff P2).

The harvest request is validated against schemas/harvest_request.schema.json
with Draft202012Validator, then the ID-LOCKSTEP-1 full-string contract is
enforced with Python re.fullmatch: jsonschema evaluates the ECMA-spelled
`$` anchor with Python semantics and ACCEPTS one trailing newline, so a
padded id that passes the schema is rejected HERE, loudly, and is never
issued to the harvester (docs/HARVEST_HANDOFF.md section 2).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .errors import RecordError, RequestError

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUEST_SCHEMA_PATH = REPO_ROOT / "schemas" / "harvest_request.schema.json"
ATTEMPT_SCHEMA_PATH = REPO_ROOT / "schemas" / "attempt_record.schema.json"

# Byte-identical to the harvester's _REQUEST_ID_PATTERN and the schema
# `pattern` (ID-LOCKSTEP-1 lockstep); enforced here with re.fullmatch.
REQUEST_ID_PATTERN = r"^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"
_REQUEST_ID_RE = re.compile(REQUEST_ID_PATTERN)

_ERROR_MAX_CHARS = 600
_MAX_REPORTED_ERRORS = 3


def _bound(text: str) -> str:
    """Bound an error line (the harvester's bounded-error discipline)."""
    text = " ".join(str(text).split())
    if len(text) > _ERROR_MAX_CHARS:
        text = text[:_ERROR_MAX_CHARS] + "...[truncated]"
    return text


def _validator(path: Path) -> Draft202012Validator:
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RequestError(_bound(f"schema {path.name} could not be loaded: {exc}")) from exc
    return Draft202012Validator(schema)


def _describe_errors(validator: Draft202012Validator, doc: Any, label: str) -> None:
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    if not errors:
        return
    parts = []
    for error in errors[:_MAX_REPORTED_ERRORS]:
        location = "/".join(str(p) for p in error.absolute_path) or "(root)"
        parts.append(f"{location}: {_bound(error.message)}")
    if len(errors) > len(parts):
        parts.append(f"(+{len(errors) - len(parts)} more violations)")
    raise RequestError(_bound(f"{label} failed schema validation: " + "; ".join(parts)))


def validate_attempt_record(record: dict[str, Any]) -> None:
    """Raise RecordError unless `record` validates against the attempt schema."""
    validator = _validator(ATTEMPT_SCHEMA_PATH)
    errors = sorted(validator.iter_errors(record), key=lambda e: list(e.absolute_path))
    if not errors:
        return
    parts = []
    for error in errors[:_MAX_REPORTED_ERRORS]:
        location = "/".join(str(p) for p in error.absolute_path) or "(root)"
        parts.append(f"{location}: {_bound(error.message)}")
    raise RecordError(_bound("attempt_record failed schema validation: " + "; ".join(parts)))


def load_request(path: Path | str) -> dict[str, Any]:
    """Load + validate a harvest request, enforcing the full-match id.

    Returns the request document unchanged on success. Raises a bounded
    RequestError for an unreadable file, invalid JSON, a schema violation,
    or a request_id that is not the CA pattern as the FULL string (a
    padded id is rejected loudly, never issued — ID-LOCKSTEP-1).
    """
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RequestError(_bound(f"request file could not be read: {exc}")) from exc
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RequestError(_bound(f"request file is not valid JSON: {exc}")) from exc
    _describe_errors(_validator(REQUEST_SCHEMA_PATH), doc, "harvest_request")
    if not isinstance(doc, dict):  # schema already pins type: object
        raise RequestError("request must be a JSON object")
    request_id = doc.get("request_id")
    if not isinstance(request_id, str) or _REQUEST_ID_RE.fullmatch(request_id) is None:
        raise RequestError(
            _bound(
                f"request_id {request_id!r} is not a full-match CA request id "
                f"(pattern {REQUEST_ID_PATTERN}); padded ids are rejected, never issued "
                "(ID-LOCKSTEP-1)"
            )
        )
    return doc
