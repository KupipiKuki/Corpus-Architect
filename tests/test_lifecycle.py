"""DBF-G2-LIFECYCLE tests — the request lifecycle layer (design
DATABASE_FINALIZATION §4, handoff L9).

OFFLINE throughout: the shared fake-harvester harness from
test_cli_wrapper.py (extended additively with --list-requests /
--clear-request fixtures) is invoked via subprocess exactly like the real
CLI. Every lifecycle artifact (request_status.json, attempt_seal.json,
.request.lock, tombstone_reconciliation.json) is created under the
harness's tmp workspace.

Pinned here: strict status-store validation; the canonical payload
fingerprint; seal format + exclusive creation; sealed-identical replay
and conflicting-payload refusal; sealed-record corruption refusal;
recovery of a valid unsealed record without re-harvest (lessons never
duplicated); incomplete-attempt re-run; caller authorization for any
attempt beyond the first and for a closed request (reopen recorded);
abandon (open only); incremental rail persistence; lock serialization
(no duplicate publication); the status/abandon/reconcile CLI surface;
reconciliation over the supported Harvester paths only (the module never
touches SQLite); and the terminal-outcome definition shared with loop.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import test_cli_wrapper as cw  # the shared offline harness + builders
from corpus_architect import __version__, cli, lifecycle, loop, runner
from corpus_architect.errors import CorpusArchitectError, LifecycleError

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUEST_ID = cw.REQUEST_ID
CATEGORY = cw.CATEGORY
SEAL_KEYS = {
    "schema_version",
    "request_id",
    "attempt",
    "sealed_at",
    "outcome",
    "terminal",
    "record_sha256",
    "payload_sha256",
    "record_path",
}
STATUS_KEYS = {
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
}
RECEIPT_KEYS = {
    "schema_version",
    "request_id",
    "generated_at",
    "harvester_path",
    "ca_version",
    "request_status_after",
    "attempts",
    "close_actions",
    "adopt_legacy",
    "operator",
}


# ------------------------------------------------------------------ helpers


def _terminal_spec():
    return cw._success_spec()


def _refine_spec():
    return cw._dup_fail_spec()


def _run_lifecycle(harness, request, **kwargs):
    kwargs.setdefault("lifecycle", True)
    kwargs.setdefault("backoff_s", 0.0)
    return loop.run_attempt(request, harness.stub, cw._llm(), **kwargs)


def _run_legacy(harness, request, **kwargs):
    kwargs.setdefault("backoff_s", 0.0)
    return loop.run_attempt(request, harness.stub, cw._llm(), **kwargs)


def _request_dir(harness, request_id=REQUEST_ID):
    return harness.root / "attempts" / request_id


def _attempt_dir(harness, number=1, request_id=REQUEST_ID):
    return _request_dir(harness, request_id) / f"attempt-{number}"


def _status(request_dir):
    return json.loads((request_dir / "request_status.json").read_text(encoding="utf-8"))


def _seal(attempt_dir):
    return json.loads((attempt_dir / "attempt_seal.json").read_text(encoding="utf-8"))


def _lessons(request_dir):
    path = request_dir / "lessons_learned.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _stub_phases(harness, phase=None):
    entries = harness.phases()
    if phase is None:
        return entries
    return [entry for entry in entries if entry["phase"] == phase]


# ------------------------------------------- L2: the payload fingerprint


def test_payload_fingerprint_is_canonical() -> None:
    request = cw._criteria_request()
    reordered = {key: request[key] for key in reversed(list(request))}
    assert lifecycle.payload_sha256(request) == lifecycle.payload_sha256(reordered)
    expected = hashlib.sha256(
        json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    assert lifecycle.payload_sha256(request) == expected
    # whitespace independence: the persisted (indented) request.json hashes equal
    indented = json.loads(json.dumps(request, indent=2))
    assert lifecycle.payload_sha256(indented) == lifecycle.payload_sha256(request)
    # ANY value change — including a nested one — alters the hash
    nested = json.loads(json.dumps(request))
    nested["limits"]["timeout_seconds"] += 1
    assert lifecycle.payload_sha256(nested) != lifecycle.payload_sha256(request)
    nested2 = json.loads(json.dumps(request))
    nested2["criteria"][0]["check"]["value"] = 1
    assert lifecycle.payload_sha256(nested2) != lifecycle.payload_sha256(request)


# --------------------------------------------- L1: the status store


def _valid_status_document():
    status = lifecycle.new_status(REQUEST_ID, CATEGORY, "2026-12-17T00:00:00Z")
    status["attempts"]["1"] = {
        "attempt": 1,
        "state": "sealed",
        "legacy": False,
        "sealed_at": "2026-12-17T00:01:00Z",
        "outcome": "pass-to-architect",
        "terminal": True,
        "record_sha256": "a" * 64,
        "payload_sha256": "b" * 64,
        "record_path": "attempt-1/attempt_record.json",
    }
    return status


def test_status_store_roundtrip(tmp_path: Path) -> None:
    status = _valid_status_document()
    path = lifecycle.write_status(tmp_path, status)
    assert path.name == "request_status.json"
    raw = path.read_bytes()
    assert b"\r" not in raw  # UTF-8/LF
    assert raw.endswith(b"\n")
    assert lifecycle.load_status(tmp_path) == status
    assert lifecycle.load_status_if_exists(tmp_path) == status


def test_status_store_missing_file(tmp_path: Path) -> None:
    assert lifecycle.load_status_if_exists(tmp_path) is None
    with pytest.raises(LifecycleError, match="could not be read"):
        lifecycle.load_status(tmp_path)


def test_status_store_rejects_corrupt_json(tmp_path: Path) -> None:
    (tmp_path / "request_status.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(LifecycleError, match="not valid JSON"):
        lifecycle.load_status(tmp_path)


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda s: s.update(extra=1), "unknown key"),
        (lambda s: s.pop("updated_at"), "missing key"),
        (lambda s: s.update(schema_version=2), "schema_version"),
        (lambda s: s.update(status="paused"), "status must be open"),
        (lambda s: s.update(request_id=""), "non-empty string"),
        (lambda s: s.update(close_reason="because"), "close_reason"),
        (lambda s: s.update(closed_by_attempt="1"), "closed_by_attempt"),
        (lambda s: s.update(status="closed"), "closed request must carry"),
        (lambda s: s["attempts"].update({"x": {}}), "attempt number"),
        (lambda s: s["attempts"]["1"].pop("terminal"), "missing key"),
        (lambda s: s["attempts"]["1"].update(state="sealed-ish"), "state must be"),
        (lambda s: s["attempts"]["1"].update(attempt=2), "must equal the key"),
        (lambda s: s["attempts"]["1"].update(terminal="yes"), "must be a boolean"),
        (lambda s: s["authorizations"].append({"attempt": 2}), "missing key"),
        (lambda s: s["authorizations"].append("flat"), "must be a mapping"),
        (lambda s: s["history"].append({"event": "opened", "at": "t", "reason": "r"}), "event must be"),
        (lambda s: s["history"].append({"event": "closed", "at": "t", "reason": "r", "weird": 1}), "unknown key"),
        (lambda s: s.update(history={}), "history must be a list"),
    ],
)
def test_status_store_strict_validation(tmp_path: Path, mutate, match: str) -> None:
    status = _valid_status_document()
    mutate(status)
    path = tmp_path / "request_status.json"
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(LifecycleError, match=match):
        lifecycle.load_status(tmp_path)


@pytest.mark.parametrize(
    "mutate, match",
    [
        # bool is a subclass of int and float 1.0 == 1: both must be REJECTED
        (lambda s: s.update(schema_version=True), "schema_version must be 1"),
        (lambda s: s.update(schema_version=1.0), "schema_version must be 1"),
        (lambda s: s.update(closed_by_attempt=True), "closed_by_attempt"),
        (lambda s: s["attempts"]["1"].update(attempt=True), "exact int"),
        (lambda s: s["attempts"]["1"].update(attempt=1.0), "exact int"),
        (
            lambda s: s["authorizations"].append(
                {"attempt": True, "actor": "o", "reason": "r", "authorized_at": "t"}
            ),
            "attempt must be an int",
        ),
        (
            lambda s: s["history"].append(
                {"event": "closed", "at": "t", "reason": "r", "attempt": True}
            ),
            "attempt must be an int or null",
        ),
    ],
)
def test_status_store_rejects_bool_and_float_for_int_fields(
    tmp_path: Path, mutate, match: str
) -> None:
    status = _valid_status_document()
    mutate(status)
    path = tmp_path / "request_status.json"
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(LifecycleError, match=match) as excinfo:
        lifecycle.load_status(tmp_path)
    message = str(excinfo.value)
    assert "\n" not in message  # bounded single line
    assert len(message) <= 400


def test_status_store_refuses_nonfinite_on_write(tmp_path: Path) -> None:
    status = _valid_status_document()
    status["close_note"] = float("nan")
    # strict validation refuses the non-finite value BEFORE any write
    with pytest.raises(LifecycleError, match="non-empty string"):
        lifecycle.write_status(tmp_path, status)
    assert not (tmp_path / "request_status.json").exists()


def test_status_request_id_mismatch_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    other = _valid_status_document()
    other["request_id"] = "REQ-2026-12-11-999"
    request_dir = _request_dir(harness)
    request_dir.mkdir(parents=True)
    lifecycle.write_status(request_dir, other)
    with pytest.raises(LifecycleError, match="conflicting request id"):
        _run_lifecycle(harness, cw._criteria_request())


# --------------------------------------------------- L3: the attempt seal


def test_seal_format_and_exclusive_creation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    result = _run_lifecycle(harness, cw._criteria_request())
    attempt_dir = result.attempt_dir
    seal = _seal(attempt_dir)
    assert set(seal) == SEAL_KEYS
    assert seal["schema_version"] == 1
    assert seal["request_id"] == REQUEST_ID
    assert seal["attempt"] == 1
    assert seal["outcome"] == "pass-to-architect"
    assert seal["terminal"] is True
    record_bytes = (attempt_dir / "attempt_record.json").read_bytes()
    assert seal["record_sha256"] == hashlib.sha256(record_bytes).hexdigest()
    assert seal["payload_sha256"] == lifecycle.payload_sha256(cw._criteria_request())
    assert seal["record_path"] == "attempt-1/attempt_record.json"
    assert b"\r" not in (attempt_dir / "attempt_seal.json").read_bytes()
    # exclusive creation: a seal is never overwritten
    with pytest.raises(LifecycleError, match="never overwritten"):
        lifecycle.write_seal(attempt_dir, seal)
    assert _seal(attempt_dir) == seal


def _valid_seal_document():
    return {
        "schema_version": 1,
        "request_id": REQUEST_ID,
        "attempt": 1,
        "sealed_at": "2026-12-17T00:00:00Z",
        "outcome": "pass-to-architect",
        "terminal": True,
        "record_sha256": "a" * 64,
        "payload_sha256": "b" * 64,
        "record_path": "attempt-1/attempt_record.json",
    }


def test_seal_rejects_bool_and_float_for_int_fields(tmp_path: Path) -> None:
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    path = attempt_dir / "attempt_seal.json"
    seal = _valid_seal_document()
    path.write_text(json.dumps(seal, indent=2) + "\n", encoding="utf-8")
    assert lifecycle.read_seal(attempt_dir) == seal  # exact ints still load
    # bool (subclass of int) and float 1.0 must both be REJECTED
    for field, bad in (
        ("schema_version", True),
        ("schema_version", 1.0),
        ("attempt", True),
        ("attempt", 1.0),
    ):
        mutated = dict(seal)
        mutated[field] = bad
        path.write_text(json.dumps(mutated, indent=2) + "\n", encoding="utf-8")
        with pytest.raises(LifecycleError) as excinfo:
            lifecycle.read_seal(attempt_dir)
        message = str(excinfo.value)
        assert field in message
        assert "\n" not in message  # bounded single line
        assert len(message) <= 400


def test_corrupt_seal_is_an_integrity_error(tmp_path: Path) -> None:
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    (attempt_dir / "attempt_seal.json").write_text("{partial", encoding="utf-8")
    with pytest.raises(LifecycleError, match="corrupt"):
        lifecycle.read_seal(attempt_dir)


# -------------------------------------- L4/L5: run, replay, conflict, recovery


def test_first_attempt_needs_no_authorization(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    result = _run_lifecycle(harness, cw._criteria_request())
    assert result.replayed is False
    status = _status(result.request_dir)
    assert status["status"] == "closed"
    assert status["close_reason"] == "terminal:pass-to-architect"
    assert status["closed_by_attempt"] == 1
    assert status["authorizations"] == []
    assert status["attempts"]["1"]["state"] == "sealed"
    assert status["attempts"]["1"]["legacy"] is False
    assert status["opened_at"] == status["attempts"]["1"]["sealed_at"]
    assert [event["event"] for event in status["history"]] == ["closed"]
    assert status["history"][0]["reason"] == "terminal:pass-to-architect"


def test_replay_identical_payload_returns_existing_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    request = cw._criteria_request()
    first = _run_lifecycle(harness, request)
    record_bytes = (first.attempt_dir / "attempt_record.json").read_bytes()
    seal_bytes = (first.attempt_dir / "attempt_seal.json").read_bytes()
    status_bytes = (first.request_dir / "request_status.json").read_bytes()
    rail = json.loads((first.attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    lessons = _lessons(first.request_dir)

    second = _run_lifecycle(harness, request)

    assert second.replayed is True
    assert second.record == first.record
    assert second.rail == rail
    # no new invocations, no new lessons, no writes: everything is byte-identical
    assert len(_stub_phases(harness)) == 4
    assert _lessons(first.request_dir) == lessons
    assert (first.attempt_dir / "attempt_record.json").read_bytes() == record_bytes
    assert (first.attempt_dir / "attempt_seal.json").read_bytes() == seal_bytes
    assert (first.request_dir / "request_status.json").read_bytes() == status_bytes


def test_replay_self_heals_a_missing_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # a crash between (g) the seal and (h) the status write self-heals on replay
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    (first.request_dir / "request_status.json").unlink()
    second = _run_lifecycle(harness, cw._criteria_request())
    assert second.replayed is True
    status = _status(first.request_dir)
    assert status["status"] == "closed"
    assert status["close_reason"] == "terminal:pass-to-architect"
    assert status["attempts"]["1"]["record_sha256"] == _seal(first.attempt_dir)["record_sha256"]


def test_replay_does_not_rewrite_a_current_status_across_a_clock_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # L4: an identical-payload replay must not even touch an already-current
    # request_status.json — no updated_at bump, byte-identical — even when the
    # clock has moved far past the first run. Self-heal still writes.
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    request = cw._criteria_request()
    first = _run_lifecycle(harness, request)
    request_dir = first.request_dir
    attempt_dir = first.attempt_dir
    status_path = request_dir / "request_status.json"
    before = {
        "record": (attempt_dir / "attempt_record.json").read_bytes(),
        "seal": (attempt_dir / "attempt_seal.json").read_bytes(),
        "status": status_path.read_bytes(),
        "lessons": (request_dir / "lessons_learned.jsonl").read_bytes(),
        "rail": (attempt_dir / "invocations.json").read_bytes(),
    }

    # replay with the clock far past the first run
    monkeypatch.setattr(lifecycle.runner, "utc_now", lambda: "2099-01-01T00:00:00Z")
    second = _run_lifecycle(harness, request)

    assert second.replayed is True
    assert second.record == first.record  # still returns the existing record
    assert len(_stub_phases(harness)) == 4  # no new invocations
    assert (attempt_dir / "attempt_record.json").read_bytes() == before["record"]
    assert (attempt_dir / "attempt_seal.json").read_bytes() == before["seal"]
    assert (request_dir / "lessons_learned.jsonl").read_bytes() == before["lessons"]
    assert (attempt_dir / "invocations.json").read_bytes() == before["rail"]
    assert status_path.read_bytes() == before["status"]  # no rewrite, no updated_at bump

    # the self-heal path still writes (with the changed clock)
    status_path.unlink()
    monkeypatch.setattr(lifecycle.runner, "utc_now", lambda: "2099-01-02T00:00:00Z")
    third = _run_lifecycle(harness, request)
    assert third.replayed is True
    status = _status(request_dir)
    assert status["status"] == "closed"
    assert status["close_reason"] == "terminal:pass-to-architect"
    assert status["updated_at"] == "2099-01-02T00:00:00Z"
    assert status["attempts"]["1"]["record_sha256"] == _seal(attempt_dir)["record_sha256"]


def test_conflicting_payload_refused_no_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    seal_bytes = (first.attempt_dir / "attempt_seal.json").read_bytes()
    status_bytes = (first.request_dir / "request_status.json").read_bytes()
    conflicting = cw._criteria_request()
    conflicting["search"] = ["a different search query"]
    with pytest.raises(LifecycleError, match="conflicting payload"):
        _run_lifecycle(harness, conflicting)
    assert len(_stub_phases(harness)) == 4  # no new invocation
    assert (first.attempt_dir / "attempt_seal.json").read_bytes() == seal_bytes
    assert (first.request_dir / "request_status.json").read_bytes() == status_bytes


def test_conflicting_unsealed_payload_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # no seal yet (incomplete attempt), but the dir holds a request.json
    # issued for a different payload -> refused before any invocation
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    attempt_dir = _attempt_dir(harness)
    attempt_dir.mkdir(parents=True)
    (attempt_dir / "request.json").write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    conflicting = cw._criteria_request()
    conflicting["limits"]["timeout_seconds"] = 42
    with pytest.raises(LifecycleError, match="conflicting payload"):
        _run_lifecycle(harness, conflicting)
    assert _stub_phases(harness) == []


def test_sealed_record_corruption_refused_never_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    record_path = first.attempt_dir / "attempt_record.json"
    record_path.write_text(record_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(LifecycleError, match="integrity"):
        _run_lifecycle(harness, cw._criteria_request())
    assert len(_stub_phases(harness)) == 4  # never re-run
    record_path.unlink()
    with pytest.raises(LifecycleError, match="integrity"):
        _run_lifecycle(harness, cw._criteria_request())
    assert len(_stub_phases(harness)) == 4


def test_recovery_from_valid_unsealed_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # crash between the record write and the seal: recovery finalizes the
    # tail on the existing record — no re-harvest, no duplicate lessons,
    # seal + status written
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    record_bytes = (first.attempt_dir / "attempt_record.json").read_bytes()
    lessons_before = _lessons(first.request_dir)
    (first.attempt_dir / "attempt_seal.json").unlink()
    (first.request_dir / "request_status.json").unlink()

    recovered = _run_lifecycle(harness, cw._criteria_request())

    assert recovered.replayed is False
    assert recovered.record == first.record
    assert len(_stub_phases(harness)) == 4  # no re-harvest
    assert _lessons(first.request_dir) == lessons_before  # no duplicate lessons
    assert (first.attempt_dir / "attempt_record.json").read_bytes() == record_bytes
    seal = _seal(first.attempt_dir)
    assert seal["record_sha256"] == hashlib.sha256(record_bytes).hexdigest()
    status = _status(first.request_dir)
    assert status["attempts"]["1"]["state"] == "sealed"
    assert status["status"] == "closed"


def test_recovery_rebuilds_a_missing_lessons_entry_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # the crash happened BEFORE the lessons append: recovery rebuilds the
    # deterministic entry and appends it exactly once
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    original_line = (first.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8")
    (first.attempt_dir / "attempt_seal.json").unlink()
    (first.request_dir / "request_status.json").unlink()
    (first.request_dir / "lessons_learned.jsonl").unlink()

    recovered = _run_lifecycle(harness, cw._criteria_request())

    assert recovered.replayed is False
    lines = (first.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == json.loads(original_line)


def test_recovery_rebuilds_refine_lessons_identically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    assert first.record["outcome"] == "refine"
    original = _lessons(first.request_dir)[0]
    (first.attempt_dir / "attempt_seal.json").unlink()
    (first.request_dir / "request_status.json").unlink()
    (first.request_dir / "lessons_learned.jsonl").unlink()
    _run_lifecycle(harness, cw._criteria_request())
    rebuilt = _lessons(first.request_dir)
    assert len(rebuilt) == 1
    assert rebuilt[0] == original  # the deterministic refine block included


def test_incomplete_attempt_is_rerun(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # an interrupted run (no record) re-runs the attempt from scratch
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    real_export_check = runner.export_check
    calls = {"count": 0}

    def flaky_export_check(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise CorpusArchitectError("simulated crash mid-run")
        return real_export_check(*args, **kwargs)

    monkeypatch.setattr(loop.runner, "export_check", flaky_export_check)
    request = cw._criteria_request()
    with pytest.raises(CorpusArchitectError, match="simulated crash"):
        _run_lifecycle(harness, request)
    attempt_dir = _attempt_dir(harness)
    # the crash left the rail behind: incremental persistence (L4)
    rail = json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert [entry["phase"] for entry in rail] == ["open-request", "harvest"]
    assert not (attempt_dir / "attempt_record.json").exists()
    assert not (attempt_dir / "attempt_seal.json").exists()

    result = _run_lifecycle(harness, request)

    assert result.replayed is False
    assert result.record["outcome"] == "pass-to-architect"
    assert len(_stub_phases(harness, "harvest")) == 2  # the attempt re-ran
    final_rail = json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert [entry["phase"] for entry in final_rail] == [
        "open-request", "harvest", "export-check", "clear-request",
    ]
    assert _seal(attempt_dir)["outcome"] == "pass-to-architect"
    assert len(_lessons(_request_dir(harness))) == 1


# -------------------------------------------- L4: caller authorization


def test_authorization_required_for_attempt_beyond_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    request = cw._criteria_request()
    first = _run_lifecycle(harness, request)
    assert first.record["outcome"] == "refine"
    status_bytes = (first.request_dir / "request_status.json").read_bytes()

    with pytest.raises(LifecycleError, match="authorization required"):
        _run_lifecycle(harness, request, attempt=2)

    # no mutation on the refusal: no attempt-2 dir, no invocation, no rewrite
    assert not (_request_dir(harness) / "attempt-2").exists()
    assert len(_stub_phases(harness)) == 3
    assert (first.request_dir / "request_status.json").read_bytes() == status_bytes

    second = _run_lifecycle(
        harness, request, attempt=2, actor="owner", authorize_attempt="owner-approved refine retry"
    )
    assert second.record["attempt"] == 2
    status = _status(first.request_dir)
    assert status["authorizations"] == [
        {
            "attempt": 2,
            "actor": "owner",
            "reason": "owner-approved refine retry",
            "authorized_at": status["authorizations"][0]["authorized_at"],
        }
    ]
    assert set(status["attempts"]) == {"1", "2"}
    assert status["status"] == "open"  # both attempts non-terminal


def test_authorization_reopens_a_closed_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    request = cw._criteria_request()
    _run_lifecycle(harness, request)
    status = _status(_request_dir(harness))
    assert status["status"] == "closed"

    with pytest.raises(LifecycleError, match="authorization required"):
        _run_lifecycle(harness, request, attempt=2)

    second = _run_lifecycle(
        harness, request, attempt=2, actor="architect", authorize_attempt="second attempt authorized"
    )
    assert second.record["attempt"] == 2
    status = _status(_request_dir(harness))
    # the reopen was recorded BEFORE the terminal close of attempt 2
    assert [event["event"] for event in status["history"]] == ["closed", "reopened", "closed"]
    reopened = status["history"][1]
    assert reopened["actor"] == "architect"
    assert reopened["reason"] == "second attempt authorized"
    assert status["closed_by_attempt"] == 2
    assert status["close_reason"] == "terminal:pass-to-architect"
    assert status["authorizations"][0]["attempt"] == 2


def test_terminal_outcome_definition_shared_with_loop() -> None:
    assert loop.TERMINAL_OUTCOMES == lifecycle.TERMINAL_OUTCOMES
    assert lifecycle.TERMINAL_OUTCOMES == frozenset({"pass-to-architect", "exhausted", "blocked"})


# ------------------------------------------------------ L4: the lock


def test_request_lock_is_exclusive_with_bounded_timeout(tmp_path: Path) -> None:
    request_dir = tmp_path / "attempts" / REQUEST_ID
    with lifecycle.request_lock(request_dir):
        assert (request_dir / ".request.lock").is_file()
        outcome: list[str] = []

        def worker():
            try:
                with lifecycle.request_lock(request_dir, timeout_s=0.3):
                    outcome.append("acquired")
            except LifecycleError as exc:
                outcome.append(str(exc))

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(timeout=10)
        assert len(outcome) == 1
        assert "request busy" in outcome[0]
    # released: a fresh acquisition succeeds immediately
    with lifecycle.request_lock(request_dir, timeout_s=5.0):
        pass


def test_lock_serializes_concurrent_invocations_no_duplicate_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    request = cw._criteria_request()
    results: list = []
    errors: list = []

    def worker():
        try:
            results.append(_run_lifecycle(harness, request))
        except Exception as exc:  # pragma: no cover - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert errors == []
    assert len(results) == 2
    assert sorted(result.replayed for result in results) == [False, True]
    # exactly ONE publication: one harvest, one lessons entry, one seal
    assert len(_stub_phases(harness, "harvest")) == 1
    assert len(_stub_phases(harness, "clear-request")) == 1
    assert len(_lessons(_request_dir(harness))) == 1
    assert results[0].record == results[1].record
    status = _status(_request_dir(harness))
    assert set(status["attempts"]) == {"1"}


# -------------------------------------------------------- L6: abandon


def test_abandon_open_request_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    request_dir = first.request_dir
    assert _status(request_dir)["status"] == "open"

    with pytest.raises(LifecycleError, match="not found"):
        lifecycle.abandon_request(tmp_path / "missing", actor="owner", reason="r")
    with pytest.raises(LifecycleError, match="no request_status.json"):
        lifecycle.abandon_request(tmp_path, actor="owner", reason="r")

    note = lifecycle.abandon_request(request_dir, actor="owner", reason="dup work dropped")
    assert "abandoned" in note
    status = _status(request_dir)
    assert status["status"] == "closed"
    assert status["close_reason"] == "abandoned"
    assert status["closed_at"]
    assert status["closed_by_actor"] == "owner"
    assert status["close_note"] == "dup work dropped"
    assert status["closed_by_attempt"] is None
    assert status["history"][-1] == {
        "event": "closed",
        "at": status["closed_at"],
        "reason": "abandoned",
        "actor": "owner",
    }
    # a closed request (terminal OR abandoned) is never re-abandoned
    with pytest.raises(LifecycleError, match="already closed"):
        lifecycle.abandon_request(request_dir, actor="owner", reason="again")


def test_abandon_refuses_a_terminal_closed_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    with pytest.raises(LifecycleError, match="already closed"):
        lifecycle.abandon_request(first.request_dir, actor="owner", reason="r")


def test_abandon_request_acquires_the_request_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # L4: the abandon load/validate/write runs under request_lock(request_dir);
    # the dir/actor/reason validations still run BEFORE the lock.
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    request_dir = first.request_dir
    assert _status(request_dir)["status"] == "open"

    acquired: list = []
    real_lock = lifecycle.request_lock

    class SpyLock:
        def __init__(self, *args, **kwargs):
            acquired.append(args[0] if args else kwargs["request_dir"])
            self._inner = real_lock(*args, **kwargs)

        def __enter__(self):
            return self._inner.__enter__()

        def __exit__(self, *exc_info):
            return self._inner.__exit__(*exc_info)

    monkeypatch.setattr(lifecycle, "request_lock", SpyLock)
    # pre-lock validations: bounded errors without touching the lock
    with pytest.raises(LifecycleError, match="not found"):
        lifecycle.abandon_request(tmp_path / "missing", actor="owner", reason="r")
    assert acquired == []
    with pytest.raises(LifecycleError, match="actor"):
        lifecycle.abandon_request(request_dir, actor="", reason="r")
    assert acquired == []
    # a valid abandon runs under the lock and is unchanged
    note = lifecycle.abandon_request(request_dir, actor="owner", reason="under lock")
    assert "abandoned" in note
    assert acquired == [request_dir]
    status = _status(request_dir)
    assert status["status"] == "closed"
    assert status["close_reason"] == "abandoned"
    assert status["closed_by_actor"] == "owner"
    assert status["close_note"] == "under lock"
    # the already-closed refusal also runs under the lock, with no mutation
    acquired.clear()
    status_bytes = (request_dir / "request_status.json").read_bytes()
    with pytest.raises(LifecycleError, match="already closed"):
        lifecycle.abandon_request(request_dir, actor="owner", reason="again")
    assert acquired == [request_dir]
    assert (request_dir / "request_status.json").read_bytes() == status_bytes


# ------------------------------------------------------------ L6: CLI


def test_cli_run_replay_note(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    argv = ["run", "--request", str(request_path), "--harvester", str(harness.stub)]
    assert cli.main(argv) == 0
    assert cli.main(argv) == 0  # the sealed identical retry replays, exit 0
    out = capsys.readouterr().out
    assert out.count("attempt_record:") == 2
    assert out.count("outcome: pass-to-architect") == 2
    assert "replay:" in out
    assert len(_lessons(_request_dir(harness))) == 1


def test_cli_run_authorization_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    base = ["run", "--request", str(request_path), "--harvester", str(harness.stub)]
    assert cli.main(base) == 0
    assert cli.main(base + ["--attempt", "2"]) == 1
    assert "authorization required" in capsys.readouterr().err
    assert cli.main(base + ["--attempt", "2", "--actor", "owner", "--authorize-attempt", "retry"]) == 0
    err = capsys.readouterr().err
    assert err == ""
    status = _status(_request_dir(harness))
    assert status["authorizations"][0]["actor"] == "owner"
    assert set(status["attempts"]) == {"1", "2"}


def test_cli_status_md_and_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    request_dir = first.request_dir

    assert cli.main(["status", "--request-dir", str(request_dir), "--format", "json"]) == 0
    view = json.loads(capsys.readouterr().out)
    assert view["request_status_present"] is True
    assert view["request_id"] == REQUEST_ID
    assert view["status"] == "open"
    assert view["attempts"][0]["state"] == "sealed"
    assert view["tombstone_reconciliation_present"] is False

    assert cli.main(["status", "--request-dir", str(request_dir)]) == 0
    md = capsys.readouterr().out
    assert f"request_id: {REQUEST_ID}" in md
    assert "status: open" in md
    assert "refine" in md


def test_cli_status_derived_view_when_store_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    _run_legacy(harness, cw._criteria_request())  # a legacy attempt: no status store
    request_dir = _request_dir(harness)
    assert not (request_dir / "request_status.json").exists()

    assert cli.main(["status", "--request-dir", str(request_dir), "--format", "json"]) == 0
    view = json.loads(capsys.readouterr().out)
    assert view["request_status_present"] is False
    assert view["request_id"] == REQUEST_ID
    assert view["status"] is None
    assert view["attempts"][0]["state"] == "unsealed"
    assert "reconcile" in view["note"]

    assert cli.main(["status", "--request-dir", str(request_dir)]) == 0
    assert "note:" in capsys.readouterr().out

    # bounded error on a bad dir
    assert cli.main(["status", "--request-dir", str(tmp_path / "missing")]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_abandon(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _refine_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    request_dir = first.request_dir
    argv = ["abandon", "--request-dir", str(request_dir), "--actor", "owner", "--reason", "dropped"]
    assert cli.main(argv) == 0
    assert "abandoned" in capsys.readouterr().out
    assert _status(request_dir)["close_reason"] == "abandoned"
    assert cli.main(argv) == 1
    assert "already closed" in capsys.readouterr().err
    assert cli.main(["abandon", "--request-dir", str(tmp_path), "--actor", "o", "--reason", "r"]) == 1
    assert "no request_status.json" in capsys.readouterr().err


# ------------------------------------------- L7: reconciliation (supported paths)


def _open_request_spec(spec=None, **overrides):
    base = spec if spec is not None else cw._success_spec()
    base = json.loads(json.dumps(base))
    base.setdefault("open_requests", [{"id": REQUEST_ID, "opened_at": "2026-12-15T02:29:00Z"}])
    base.update(overrides)
    return base


def _reconcile(harness, tmp_path, monkeypatch, spec=None, **flags):
    if spec is not None:
        monkeypatch.setenv("FAKE_SPEC", str(_write_spec(harness, spec)))
    argv = ["reconcile", "--request-dir", str(_request_dir(harness)), "--harvester", str(harness.stub)]
    for key, value in flags.items():
        argv += [f"--{key.replace('_', '-')}"] + ([] if value is True else [value])
    return argv


def _write_spec(harness, spec):
    spec_path = harness.root / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    return spec_path


def test_reconcile_probes_via_the_supported_cli_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(_refine_spec()))
    _run_legacy(harness, cw._criteria_request())  # legacy refine attempt: marker left open
    request_dir = _request_dir(harness)

    assert cli.main(_reconcile(harness, tmp_path, monkeypatch)) == 0
    receipt_path = request_dir / "tombstone_reconciliation.json"
    assert receipt_path.is_file()
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == RECEIPT_KEYS
    assert receipt["schema_version"] == 1
    assert receipt["request_id"] == REQUEST_ID
    assert receipt["ca_version"] == __version__
    assert receipt["adopt_legacy"] is False
    assert receipt["operator"] == {"actor": None, "reason": None}
    assert receipt["request_status_after"] is None
    assert receipt["close_actions"] == []
    (attempt_info,) = receipt["attempts"]
    assert set(attempt_info) == {
        "attempt", "config_path", "record_valid", "record_outcome", "terminal",
        "sealed", "local_tombstone", "opened_at", "list_requests_exit_code", "listed_via",
    }
    assert attempt_info["record_valid"] is True
    assert attempt_info["sealed"] is False
    assert attempt_info["local_tombstone"] == "open"
    assert attempt_info["opened_at"] == "2026-12-15T02:29:00Z"
    assert attempt_info["list_requests_exit_code"] == 0
    assert "--list-requests" in attempt_info["listed_via"]
    # the probe argv pins the supported path + the exact attempt config
    (probe,) = _stub_phases(harness, "list-requests")
    assert probe["argv"][:2] == ["--config", str(_attempt_dir(harness) / "categories.yaml")]
    assert probe["argv"][2] == "--list-requests"
    # receipt-only mode never clears anything
    assert _stub_phases(harness, "clear-request") == []
    assert b"\r" not in receipt_path.read_bytes()


def test_reconcile_probe_absent_and_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(open_requests=[]))
    _run_legacy(harness, cw._criteria_request())
    assert cli.main(_reconcile(harness, tmp_path, monkeypatch)) == 0
    receipt = _receipt(_request_dir(harness))
    assert receipt["attempts"][0]["local_tombstone"] == "absent"
    assert receipt["attempts"][0]["opened_at"] is None

    # a failing --list-requests probe is unknown, never guessed
    harness2 = cw._Harness(tmp_path / "b", monkeypatch, _open_request_spec(list_requests_exit=3))
    _run_legacy(harness2, cw._criteria_request())
    assert cli.main(_reconcile(harness2, tmp_path, monkeypatch)) == 0
    receipt = _receipt(_request_dir(harness2))
    assert receipt["attempts"][0]["local_tombstone"] == "unknown"
    assert receipt["attempts"][0]["list_requests_exit_code"] == 3

    # a missing generated config is unknown without any CLI invocation
    harness3 = cw._Harness(tmp_path / "c", monkeypatch, _open_request_spec())
    _run_legacy(harness3, cw._criteria_request())
    (_attempt_dir(harness3) / "categories.yaml").unlink()
    assert cli.main(_reconcile(harness3, tmp_path, monkeypatch)) == 0
    receipt = _receipt(_request_dir(harness3))
    assert receipt["attempts"][0]["local_tombstone"] == "unknown"
    assert receipt["attempts"][0]["list_requests_exit_code"] is None
    assert _stub_phases(harness3, "list-requests") == []


def test_reconcile_module_never_touches_sqlite() -> None:
    source = Path(lifecycle.__file__).read_text(encoding="utf-8")
    assert not re.search(r"import\s+sqlite3|sqlite3\.", source)
    assert "harvester_state.db" not in source  # the state DB file is never named
    assert "request_tombstones" not in source  # the tombstone table is never read


def test_reconcile_adopt_legacy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec())
    first = _run_legacy(harness, cw._criteria_request())  # terminal legacy attempt, no seal/status
    request_dir = first.request_dir
    lessons_before = _lessons(request_dir)
    assert not (request_dir / "request_status.json").exists()

    assert cli.main(_reconcile(harness, tmp_path, monkeypatch, spec=_open_request_spec(), adopt_legacy=True)) == 0

    status = _status(request_dir)
    assert status["request_id"] == REQUEST_ID
    assert status["status"] == "closed"
    assert status["close_reason"] == "terminal:pass-to-architect"
    assert status["closed_by_attempt"] == 1
    assert status["attempts"]["1"]["state"] == "sealed"
    assert status["attempts"]["1"]["legacy"] is False
    seal = _seal(_attempt_dir(harness))
    assert seal["terminal"] is True
    # the tail is idempotent: no duplicate lessons, no duplicate clear-request
    assert _lessons(request_dir) == lessons_before
    assert len(_stub_phases(harness, "clear-request")) == 1  # the legacy run already cleared
    receipt = _receipt(request_dir)
    assert receipt["adopt_legacy"] is True
    assert receipt["request_status_after"]["status"] == "closed"
    assert receipt["attempts"][0]["sealed"] is True
    assert receipt["attempts"][0]["record_valid"] is True


def test_reconcile_adopt_legacy_records_invalid_records_unsealed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(open_requests=[]))
    _run_legacy(harness, cw._criteria_request())
    broken_dir = _attempt_dir(harness, 2)
    broken_dir.mkdir()
    (broken_dir / "attempt_record.json").write_text("{corrupt", encoding="utf-8")

    assert cli.main(_reconcile(harness, tmp_path, monkeypatch, spec=_open_request_spec(open_requests=[]), adopt_legacy=True)) == 0
    status = _status(_request_dir(harness))
    assert status["attempts"]["1"]["state"] == "sealed"
    assert status["attempts"]["2"]["state"] == "legacy_unsealed"
    assert status["attempts"]["2"]["legacy"] is True
    assert status["attempts"]["2"]["sealed_at"] is None
    assert not (broken_dir / "attempt_seal.json").exists()
    receipt = _receipt(_request_dir(harness))
    by_attempt = {entry["attempt"]: entry for entry in receipt["attempts"]}
    assert by_attempt[2]["record_valid"] is False
    assert by_attempt[2]["sealed"] is False


def test_reconcile_adopt_legacy_without_valid_records_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(open_requests=[]))
    request_dir = _request_dir(harness)
    request_dir.mkdir(parents=True)
    broken = request_dir / "attempt-1"
    broken.mkdir()
    (broken / "attempt_record.json").write_text("{corrupt", encoding="utf-8")
    assert cli.main(_reconcile(harness, tmp_path, monkeypatch, spec=_open_request_spec(open_requests=[]), adopt_legacy=True)) == 1
    assert "no valid attempt records" in capsys.readouterr().err


def test_reconcile_close_local_markers_requires_closed_request_actor_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec())
    first = _run_lifecycle(harness, cw._criteria_request())  # terminal -> closed
    request_dir = first.request_dir

    # actor + reason are required with --close-local-markers
    assert cli.main(_reconcile(harness, tmp_path, monkeypatch, close_local_markers=True)) == 1
    assert "requires --actor ACTOR and --reason REASON" in capsys.readouterr().err
    assert not (request_dir / "tombstone_reconciliation.json").exists()

    # an OPEN request is refused (non-terminal attempt, marker open)
    harness_open = cw._Harness(tmp_path / "open", monkeypatch, _open_request_spec(_refine_spec()))
    open_first = _run_lifecycle(harness_open, cw._criteria_request())
    assert _status(open_first.request_dir)["status"] == "open"
    assert cli.main(_reconcile(harness_open, tmp_path, monkeypatch, close_local_markers=True, actor="owner", reason="cleanup")) == 1
    assert "requires a CLOSED request-level status" in capsys.readouterr().err
    assert _stub_phases(harness_open, "clear-request") == []


def test_reconcile_close_local_markers_via_supported_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(_refine_spec()))
    first = _run_lifecycle(harness, cw._criteria_request())  # attempt 1: refine — marker stays open
    request_dir = first.request_dir
    lifecycle.abandon_request(request_dir, actor="owner", reason="superseded")  # closed (abandoned)
    config_path = _attempt_dir(harness) / "categories.yaml"

    assert cli.main(
        _reconcile(harness, tmp_path, monkeypatch, close_local_markers=True, actor="owner", reason="retention policy")
    ) == 0

    receipt = _receipt(request_dir)
    (action,) = receipt["close_actions"]
    assert set(action) == {
        "attempt", "argv", "exit_code", "elapsed_s", "actor", "reason", "acted_at", "post_state",
    }
    assert action["attempt"] == 1  # only the attempt whose marker probed open
    assert action["argv"] == [
        sys.executable,
        str(harness.stub),
        "--config",
        config_path.as_posix(),
        "--clear-request",
        REQUEST_ID,
    ]
    assert action["exit_code"] == 0
    assert action["actor"] == "owner"
    assert action["reason"] == "retention policy"
    assert action["post_state"] == "absent"  # the re-probe sees the cleared marker
    assert receipt["operator"] == {"actor": "owner", "reason": "retention policy"}
    (clear_call,) = _stub_phases(harness, "clear-request")
    assert clear_call["argv"][:2] == ["--config", config_path.as_posix()]
    assert clear_call["argv"][2:] == ["--clear-request", REQUEST_ID]


def test_reconcile_close_local_marker_failure_is_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec(_refine_spec(), clear_request_exit=7))
    first = _run_lifecycle(harness, cw._criteria_request())  # attempt 1: refine — marker stays open
    request_dir = first.request_dir
    lifecycle.abandon_request(request_dir, actor="owner", reason="superseded")

    assert cli.main(
        _reconcile(harness, tmp_path, monkeypatch, close_local_markers=True, actor="owner", reason="cleanup")
    ) == 1
    err = capsys.readouterr().err
    assert "clear-request failed for attempt 1" in err
    assert "exit 7" in err
    # the failed action is recorded in the receipt before the bounded error
    receipt = _receipt(request_dir)
    assert receipt["close_actions"][0]["exit_code"] == 7


def test_reconcile_requires_an_existing_request_dir_and_harvester(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _open_request_spec())
    _run_lifecycle(harness, cw._criteria_request())
    assert cli.main(["reconcile", "--request-dir", str(tmp_path / "missing"), "--harvester", str(harness.stub)]) == 1
    assert "request dir not found" in capsys.readouterr().err
    request_dir = _request_dir(harness)
    assert cli.main(["reconcile", "--request-dir", str(request_dir), "--harvester", str(tmp_path / "nope.py")]) == 1
    assert "harvester script not found" in capsys.readouterr().err


# ------------------------------------------------ fences + drift pins


def test_lifecycle_writes_are_utf8_lf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _terminal_spec())
    first = _run_lifecycle(harness, cw._criteria_request())
    for path in [
        first.request_dir / "request_status.json",
        first.attempt_dir / "attempt_seal.json",
        first.attempt_dir / "invocations.json",
        first.attempt_dir / "attempt_record.json",
    ]:
        assert b"\r" not in path.read_bytes(), path


def _receipt(request_dir):
    return json.loads((request_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))


# -------------------------------- L9: copy-based falsification mutants (a)-(g)
#
# Handoff §2 L9: each mutant is ONE source patch on a throwaway COPY of the
# package (pytest tmp_path — never the repo), and the named pin test must go
# RED on the mutated copy (KILLED). The unmutated copy is the control: all
# seven pin tests stay green on it.

_MUTANT_PATCHES = {
    # (a) overwrite a sealed record on replay
    "a": (
        '        _ensure_status_after_seal(record, request_dir, attempt_dir, attempt, seal)\n'
        '        return LifecycleDecision(record=record, rail=load_rail(attempt_dir), replayed=True, recovered=False)',
        '        record["verdict"]["decided_at"] = runner.utc_now()\n'
        '        (Path(attempt_dir) / RECORD_FILENAME).write_text(\n'
        '            json.dumps(record, indent=2) + "\\n", encoding="utf-8"\n'
        '        )\n'
        '        _ensure_status_after_seal(record, request_dir, attempt_dir, attempt, seal)\n'
        '        return LifecycleDecision(record=record, rail=load_rail(attempt_dir), replayed=True, recovered=False)',
        "test_replay_identical_payload_returns_existing_record",
    ),
    # (b) accept a conflicting payload for an existing sealed key
    "b": (
        '        if seal["payload_sha256"] != payload_sha:\n'
        '            raise LifecycleError(\n'
        '                _bound(\n'
        '                    f"conflicting payload for ({request_id}, {attempt}): the attempt is "\n'
        '                    "sealed for a different request payload"\n'
        '                )\n'
        '            )',
        '        if False:\n'
        '            raise LifecycleError("conflicting payload")',
        "test_conflicting_payload_refused_no_mutation",
    ),
    # (c) skip the authorization check on a new attempt / closed request
    "c": (
        '        needs_authorization = status["status"] == STATUS_CLOSED or (\n'
        '            str(attempt) not in status["attempts"] and bool(status["attempts"])\n'
        '        )',
        '        needs_authorization = False',
        "test_authorization_required_for_attempt_beyond_first",
    ),
    # (d) append a duplicate lessons entry on recovery
    "d": (
        '            if same:\n'
        '                return',
        '            if False:\n'
        '                return',
        "test_recovery_from_valid_unsealed_record",
    ),
    # (e) treat a valid unsealed record as fresh (no recovery, re-harvest)
    "e": (
        '        if _valid_record(candidate):',
        '        if False:',
        "test_recovery_from_valid_unsealed_record",
    ),
    # (f) close a local marker via the DB file instead of the Harvester CLI
    "f": (
        '                started = runner.utc_now()\n'
        '                t0 = time.monotonic()\n'
        '                completed = subprocess.run(\n'
        '                    argv, capture_output=True, text=True, check=False, cwd=os.getcwd()\n'
        '                )',
        '                started = runner.utc_now()\n'
        '                t0 = time.monotonic()\n'
        '                db_file = attempt_dir / "harvester_state.db"\n'
        '                if db_file.is_file():\n'
        '                    os.remove(db_file)  # direct DB manipulation instead of the CLI\n'
        '                completed = type("Completed", (), {"returncode": 0})()',
        "test_reconcile_close_local_markers_via_supported_cli",
    ),
    # (g) allow --close-local-markers on an open request
    "g": (
        '            if status is None or status["status"] != STATUS_CLOSED:\n'
        '                raise LifecycleError(\n'
        '                    _bound(\n'
        '                        "--close-local-markers requires a CLOSED request-level status "\n'
        '                        "(existing or adopted with --adopt-legacy)"\n'
        '                    )\n'
        '                )',
        '            pass',
        "test_reconcile_close_local_markers_requires_closed_request_actor_reason",
    ),
}

_CONTROL_SELECTOR = " or ".join(
    f"{selector}" for _, _, selector in _MUTANT_PATCHES.values()
)


def _copy_tree(root: Path) -> None:
    shutil.copytree(
        REPO_ROOT / "corpus_architect",
        root / "corpus_architect",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(
        REPO_ROOT / "tests", root / "tests", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copytree(REPO_ROOT / "schemas", root / "schemas")
    shutil.copy2(REPO_ROOT / "pyproject.toml", root / "pyproject.toml")


def _pytest(root: Path, selector: str) -> int:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_lifecycle.py", "-q", "-x", "-k", selector],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    ).returncode


@pytest.mark.parametrize("label", sorted(_MUTANT_PATCHES))
def test_falsification_mutant_killed(label: str, tmp_path: Path) -> None:
    find, replace, selector = _MUTANT_PATCHES[label]
    root = tmp_path / "copy"
    root.mkdir()
    _copy_tree(root)
    target = root / "corpus_architect" / "lifecycle.py"
    source = target.read_text(encoding="utf-8")
    assert source.count(find) == 1, f"mutant {label}: anchor not unique"
    target.write_text(source.replace(find, replace), encoding="utf-8", newline="\n")
    # the pin test must go RED on the mutated copy — the mutant is killed
    assert _pytest(root, selector) != 0, f"mutant ({label}) SURVIVED: {selector} stayed green"


def test_falsification_control_copy_stays_green(tmp_path: Path) -> None:
    # the unmutated copy passes every pin test — the red above is the patch
    root = tmp_path / "control"
    root.mkdir()
    _copy_tree(root)
    assert _pytest(root, _CONTROL_SELECTOR) == 0
