"""G1 license-policy application (design DATABASE_FINALIZATION §3).

The owner-approved license-policy snapshot is an explicit operator path
only (`--license-policy PATH`; no default, no env fallback). It is loaded
and strictly validated BEFORE any Harvester invocation, then applied to
the attempt's Harvester state DB between contributor discovery and the
final export gate report:

    harvest -> discovery export-check (preserved at
    export_gate_report.discovery.json) -> exact-key
    (dataset_id, category, revision) match -> --decide-license per
    entry via the supported one-action CLI -> final export-check ->
    verify ALLOWED/DECISION_ALLOW (or BLOCKED/DECISION_BLOCK) -> receipt.

Any `conflict`, `apply_failed` or `verify_failed` BLOCKS finalization: the
receipt (partial outcomes) + frozen snapshot + rail are written, then a
bounded LicensePolicyError is raised before the attempt record is built.
Without a snapshot the loop is unchanged (one export-check, no receipt).

The Harvester is never imported here; the decision rides the same
subprocess rail as every other action (runner.decide_license).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping, NamedTuple

import yaml

from . import __version__, runner
from .errors import LicensePolicyError

ACCEPTED_SCOPE = "private-internal"
DECISIONS = frozenset({"allow", "block"})
# Concrete lowercase 40-hex git revision ONLY — wildcards, prefixes and
# the "unknown" sentinel are rejected by shape (never a hex40 string).
REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
NOTE_MAX_LEN = 1000
SCOPE_NOTE = "scope=private-internal"

SNAPSHOT_TOP_KEYS = (
    "snapshot_id",
    "scope",
    "approved_by",
    "approved_at",
    "approval_reference",
    "entries",
)
ENTRY_KEYS = (
    "dataset_id",
    "category",
    "revision",
    "decision",
    "reviewer",
    "rationale",
    "evidence_reference",
)
# Bounded field lengths (handoff P1); every value is a non-empty string.
FIELD_LIMITS = {
    "snapshot_id": 120,
    "approved_by": 120,
    "approval_reference": 300,
    "dataset_id": 300,
    "category": 120,
    "reviewer": 120,
    "rationale": 500,
    "evidence_reference": 300,
}

RECEIPT_FILENAME = "license_policy_receipt.json"
FROZEN_SNAPSHOT_FILENAME = "license_policy.snapshot.yaml"
DISCOVERY_REPORT_FILENAME = "export_gate_report.discovery.json"

# Block-finalization outcomes (design §3.2 step 5).
BLOCK_OUTCOMES = frozenset({"conflict", "apply_failed", "verify_failed"})
OUTCOMES = frozenset(
    {"applied", "already_applied", "unmatched", "unlisted"} | BLOCK_OUTCOMES
)

# The decision-derived verdict/reason pairs the gate shows for a decision.
EXPECTED_FINAL = {
    "allow": ("ALLOWED", "DECISION_ALLOW"),
    "block": ("BLOCKED", "DECISION_BLOCK"),
}


class PolicySnapshot(NamedTuple):
    """A validated snapshot + the exact source bytes it was read from."""

    path: str
    sha256: str
    snapshot: Mapping[str, Any]
    raw: bytes


def _bound(message: Any) -> str:
    """One bounded single-line operator message (never a raw repr)."""
    text = " ".join(str(message).split())
    return text if len(text) <= 400 else text[:400] + "...[truncated]"


def _require_str(value: Any, where: str, limit: int | None = None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LicensePolicyError(
            _bound(f"license policy snapshot: {where} must be a non-empty string")
        )
    if limit is not None and len(value) > limit:
        raise LicensePolicyError(
            _bound(
                f"license policy snapshot: {where} exceeds {limit} characters "
                f"(got {len(value)})"
            )
        )
    return value


def _valid_iso_date(value: str) -> bool:
    """ISO-8601 date or datetime (e.g. 2026-12-16 / 2026-12-16T02:29:00Z)."""
    for parser in (date.fromisoformat, datetime.fromisoformat):
        try:
            parser(value)
            return True
        except ValueError:
            continue
    return False


def _validate_snapshot(data: Any) -> dict[str, Any]:
    """Strict validation; every violation raises a bounded LicensePolicyError
    naming the field/entry (unknown keys rejected at every level)."""
    if not isinstance(data, dict):
        raise LicensePolicyError(
            _bound(
                "license policy snapshot must be a mapping with keys exactly "
                f"{', '.join(SNAPSHOT_TOP_KEYS)}"
            )
        )
    unknown = sorted(set(data) - set(SNAPSHOT_TOP_KEYS), key=str)
    if unknown:
        raise LicensePolicyError(
            _bound(f"license policy snapshot: unknown top-level key(s): {unknown}")
        )
    missing = sorted(set(SNAPSHOT_TOP_KEYS) - set(data))
    if missing:
        raise LicensePolicyError(
            _bound(f"license policy snapshot: missing key(s): {missing}")
        )
    for key in ("snapshot_id", "approved_by", "approval_reference"):
        _require_str(data[key], key, FIELD_LIMITS[key])
    if data["scope"] != ACCEPTED_SCOPE:
        raise LicensePolicyError(
            _bound(
                f"license policy snapshot: scope must be {ACCEPTED_SCOPE!r} "
                f"this rollout, got {data['scope']!r}"
            )
        )
    if not isinstance(data["approved_at"], str) or not _valid_iso_date(data["approved_at"]):
        raise LicensePolicyError(
            _bound(
                "license policy snapshot: approved_at must be an ISO-8601 date "
                f"or datetime, got {data['approved_at']!r}"
            )
        )
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        raise LicensePolicyError(
            _bound("license policy snapshot: entries must be a non-empty list")
        )
    seen_keys: set[tuple[str, str, str]] = set()
    for index, entry in enumerate(entries):
        where = f"entries[{index}]"
        if not isinstance(entry, dict):
            raise LicensePolicyError(
                _bound(f"license policy snapshot: {where} must be a mapping")
            )
        unknown = sorted(set(entry) - set(ENTRY_KEYS), key=str)
        if unknown:
            raise LicensePolicyError(
                _bound(f"license policy snapshot: {where} unknown key(s): {unknown}")
            )
        missing = sorted(set(ENTRY_KEYS) - set(entry))
        if missing:
            raise LicensePolicyError(
                _bound(f"license policy snapshot: {where} missing key(s): {missing}")
            )
        for key in ("dataset_id", "category", "reviewer", "rationale", "evidence_reference"):
            _require_str(entry[key], f"{where}.{key}", FIELD_LIMITS[key])
        revision = _require_str(entry["revision"], f"{where}.revision")
        if REVISION_RE.fullmatch(revision) is None:
            raise LicensePolicyError(
                _bound(
                    f"license policy snapshot: {where}.revision must be a "
                    "concrete lowercase 40-hex git revision (^[0-9a-f]{40}$; no "
                    f"wildcard/prefix/sentinel), got {revision!r}"
                )
            )
        # Type first: an unhashable YAML list/dict decision would otherwise
        # raise a raw TypeError on the DECISIONS membership test.
        if not isinstance(entry["decision"], str) or entry["decision"] not in DECISIONS:
            raise LicensePolicyError(
                _bound(
                    f"license policy snapshot: {where}.decision must be one of "
                    f"{sorted(DECISIONS)}, got {entry['decision']!r}"
                )
            )
        key = (entry["dataset_id"], entry["category"], revision)
        if key in seen_keys:
            raise LicensePolicyError(
                _bound(
                    f"license policy snapshot: duplicate entry key "
                    f"(dataset_id, category, revision)={key}"
                )
            )
        seen_keys.add(key)
    return data


def load_policy_snapshot(path: Path | str) -> PolicySnapshot:
    """Load + strictly validate a snapshot; return it with its source sha256
    and exact bytes. Missing/unreadable/invalid -> bounded LicensePolicyError."""
    source = Path(path)
    try:
        raw = source.read_bytes()
    except OSError as exc:
        raise LicensePolicyError(
            _bound(f"--license-policy snapshot could not be read: {path}: {exc}")
        ) from exc
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise LicensePolicyError(
            _bound(f"--license-policy snapshot is not valid UTF-8: {path}")
        ) from exc
    try:
        data = yaml.safe_load(text)  # JSON is a YAML subset: both formats load
    except yaml.YAMLError as exc:
        raise LicensePolicyError(
            _bound(f"--license-policy snapshot could not be parsed: {path}: {exc}")
        ) from exc
    return PolicySnapshot(
        path=str(path), sha256=sha256, snapshot=_validate_snapshot(data), raw=raw
    )


def decision_note(entry: Mapping[str, Any], snapshot_id: str) -> str:
    """The deterministic bounded --decision-note (design §3.2 step 2)."""
    note = (
        f"{SCOPE_NOTE}; policy={snapshot_id}; "
        f"evidence={entry['evidence_reference']}; rationale={entry['rationale']}"
    )
    if len(note) > NOTE_MAX_LEN:
        raise LicensePolicyError(
            _bound(f"decision note exceeds {NOTE_MAX_LEN} characters ({len(note)})")
        )
    return note


def contributors_of(report: Mapping[str, Any] | None, category: str) -> list[dict[str, Any]]:
    """The report's contributors for the request category (empty on a
    missing/unreadable report — fail-closed, never guessed)."""
    if not isinstance(report, Mapping):
        return []
    categories = report.get("categories")
    if not isinstance(categories, Mapping):
        return []
    cat_report = categories.get(category)
    if not isinstance(cat_report, Mapping):
        return []
    contributors = cat_report.get("contributors")
    if not isinstance(contributors, list):
        return []
    return [c for c in contributors if isinstance(c, Mapping)]


def _key(dataset_id: Any, category: Any, revision: Any) -> tuple[str, str, str]:
    return (str(dataset_id), str(category), str(revision))


def _existing_decision(contributor: Mapping[str, Any]) -> str | None:
    """The decision a discovery verdict/reason pair is derived from, if any."""
    verdict = str(contributor.get("verdict", ""))
    reason = str(contributor.get("reason", ""))
    if verdict == "ALLOWED" and reason == "DECISION_ALLOW":
        return "allow"
    if verdict == "BLOCKED" and reason == "DECISION_BLOCK":
        return "block"
    return None


def match_and_apply(
    harvester: Path | str,
    config_path: str,
    policy: PolicySnapshot,
    contributors: list[Mapping[str, Any]],
    rail: list[dict[str, Any]],
    note=None,
) -> list[dict[str, Any]]:
    """Phase 2 (design §3.2 step 2): exact-key match + application.

    Mutates `rail` with one decide-license invocation per applied entry.
    Returns the per-entry result rows (receipt `entries`). Unmatched
    entries and unlisted contributors NEVER touch the CLI.
    DBF-G2-LIFECYCLE: `note` is the incremental-rail callback (each
    invocation is persisted as it happens); None keeps the legacy rail.
    """
    by_key: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    for contributor in contributors:
        by_key.setdefault(
            _key(contributor.get("dataset_id"), contributor.get("category"), contributor.get("revision")),
            contributor,
        )
    results: list[dict[str, Any]] = []
    snapshot_id = policy.snapshot["snapshot_id"]
    for entry in policy.snapshot["entries"]:
        result: dict[str, Any] = {
            "dataset_id": entry["dataset_id"],
            "category": entry["category"],
            "revision": entry["revision"],
            "decision": entry["decision"],
            "outcome": None,
            "cli_exit_code": None,
            "final_verdict": None,
            "final_reason": None,
        }
        key = _key(entry["dataset_id"], entry["category"], entry["revision"])
        contributor = by_key.get(key)
        if contributor is None:
            # exact-key match only: no contributor with this
            # (dataset_id, category, revision) — never applied, NOT a failure
            result["outcome"] = "unmatched"
            results.append(result)
            continue
        existing = _existing_decision(contributor)
        if existing is not None:
            result["outcome"] = "already_applied" if existing == entry["decision"] else "conflict"
            results.append(result)
            continue
        invocation = runner.decide_license(
            harvester,
            config_path,
            entry["category"],
            entry["dataset_id"],
            entry["decision"],
            entry["revision"],
            entry["reviewer"],
            decision_note(entry, snapshot_id),
        )
        rail.append(invocation)
        if note is not None:
            note(invocation)
        result["cli_exit_code"] = invocation["exit_code"]
        result["outcome"] = "applied" if invocation["exit_code"] == 0 else "apply_failed"
        results.append(result)
    return results


def verify_final(
    final_report: Mapping[str, Any] | None,
    category: str,
    results: list[dict[str, Any]],
) -> None:
    """Phase 3 (design §3.2 step 3): every applied/already_applied key must
    show its decision-derived verdict/reason in the final report. A mismatch
    (or a missing contributor) flips the entry to verify_failed."""
    by_key = {
        _key(c.get("dataset_id"), c.get("category"), c.get("revision")): c
        for c in contributors_of(final_report, category)
    }
    for result in results:
        key = _key(result["dataset_id"], result["category"], result["revision"])
        contributor = by_key.get(key)
        if contributor is not None:
            result["final_verdict"] = str(contributor.get("verdict", "")) or None
            result["final_reason"] = str(contributor.get("reason", "")) or None
        if result["outcome"] in ("applied", "already_applied"):
            expected = EXPECTED_FINAL[result["decision"]]
            if contributor is None or (result["final_verdict"], result["final_reason"]) != expected:
                result["outcome"] = "verify_failed"


def freeze_snapshot(policy: PolicySnapshot, attempt_dir: Path | str) -> Path:
    """Freeze the exact snapshot bytes into the attempt dir (evidence)."""
    path = Path(attempt_dir) / FROZEN_SNAPSHOT_FILENAME
    _atomic_write_bytes(path, policy.raw)
    return path


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(payload)
    os.replace(temp, path)


def _sha256_file(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    return hashlib.sha256(raw).hexdigest()


def config_state_db(config_path: str) -> str | None:
    """The generated config's own state_db value — the exact target DB."""
    try:
        cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    if not isinstance(cfg, Mapping):
        return None
    harvester = cfg.get("harvester")
    if isinstance(harvester, Mapping):
        state_db = harvester.get("state_db")
        if isinstance(state_db, str) and state_db:
            return state_db
    return None


def build_receipt(
    policy: PolicySnapshot,
    *,
    config_path: str,
    state_db: str | None,
    contributors: list[Mapping[str, Any]],
    results: list[dict[str, Any]],
    discovery_report_path: Path,
    final_report_path: Path | None,
) -> dict[str, Any]:
    """The receipt per handoff P5 (counts include unlisted contributors)."""
    counts = {outcome: 0 for outcome in OUTCOMES if outcome != "unlisted"}
    for result in results:
        counts[result["outcome"]] += 1
    snapshot_keys = {
        _key(e["dataset_id"], e["category"], e["revision"])
        for e in policy.snapshot["entries"]
    }
    contributor_keys = {
        _key(c.get("dataset_id"), c.get("category"), c.get("revision"))
        for c in contributors
    }
    counts["unlisted"] = len(contributor_keys - snapshot_keys)
    blocked = any(result["outcome"] in BLOCK_OUTCOMES for result in results)
    return {
        "schema_version": 1,
        "snapshot_id": policy.snapshot["snapshot_id"],
        "snapshot_path": policy.path,
        "snapshot_sha256": policy.sha256,
        "scope": policy.snapshot["scope"],
        "approved_by": policy.snapshot["approved_by"],
        "approved_at": policy.snapshot["approved_at"],
        "approval_reference": policy.snapshot["approval_reference"],
        "frozen_snapshot_path": FROZEN_SNAPSHOT_FILENAME,
        "generated_config_path": config_path,
        "state_db": state_db,
        "discovery_report_path": discovery_report_path.as_posix(),
        "discovery_report_sha256": _sha256_file(discovery_report_path),
        "final_report_path": final_report_path.as_posix() if final_report_path else None,
        "final_report_sha256": _sha256_file(final_report_path) if final_report_path else None,
        "ca_version": __version__,
        "generated_at": runner.utc_now(),
        "status": "blocked" if blocked else "applied",
        "entries": results,
        "contributors": [
            {
                "dataset_id": str(c.get("dataset_id", "")),
                "category": str(c.get("category", "")),
                "revision": str(c.get("revision", "")),
                "verdict": str(c.get("verdict", "")),
                "reason": str(c.get("reason", "")),
            }
            for c in contributors
        ],
        "counts": counts,
    }


def write_receipt(attempt_dir: Path | str, receipt: Mapping[str, Any]) -> Path:
    """Atomically persist the receipt (UTF-8/LF, allow_nan=False)."""
    path = Path(attempt_dir) / RECEIPT_FILENAME
    try:
        payload = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    except ValueError as exc:
        raise LicensePolicyError(
            _bound(f"license policy receipt contains a non-finite value: {exc}")
        ) from exc
    _atomic_write_bytes(path, payload.encode("utf-8"))
    return path


def lessons_block(
    receipt: Mapping[str, Any],
    attempt_dir: Path | str,
) -> dict[str, Any]:
    """The additive success-path lessons `license_policy` block; `receipt` is
    posix-relative to the REQUEST dir (attempt-<n>/license_policy_receipt.json)."""
    counts = receipt["counts"]
    relative = Path(attempt_dir).name + "/" + RECEIPT_FILENAME
    return {
        "snapshot_id": receipt["snapshot_id"],
        "scope": receipt["scope"],
        "applied": counts["applied"],
        "already_applied": counts["already_applied"],
        "unmatched": counts["unmatched"],
        "unlisted": counts["unlisted"],
        "receipt": relative,
    }
