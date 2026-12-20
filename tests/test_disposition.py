"""DBF-G3-DISPOSITION tests — the architect disposition sidecar, outbox
envelope and acknowledgement receipt (design DESIGN_G3_G5_FINALIZATION §1,
handoff criteria D1-D8).

OFFLINE throughout: the shared fake-harvester harness from
test_cli_wrapper.py produces genuinely sealed (G2) attempts; the disposition
layer is then exercised through the Python API and the CLI. No real
Harvester invocation.

Pinned here: D1 sealed-attempt integrity (unsealed/corrupt/mismatched/tampered
refusals; the sealed record and seal bytes never change); D2 decision
semantics (pass-to-architect only, rule (f), input bounds, composed-record
schema validation); D3 the exact immutable sidecar (key order, correlation
hashes, contributors, package pins, optional policy pins, UTF-8/LF); D4 the
byte-identical outbox envelope and the exact ack; D5 idempotent zero-write
replay, self-heal of a missing envelope/ack, bounded errors for divergent or
corrupt artifacts, conflict refusal with no mutation; D6 the CLI surface
(md/json, replay note, bounded one-line errors, dispatch without request load);
the end-to-end trace (submit on a sealed pass-to-architect attempt with
approvals, return-for-archival on a second sealed attempt, JSON ack tied to
the package hashes); D7 version + handoff-doc pins; and five copy-based
falsification mutants (a)-(e) on throwaway tmp_path copies with the pristine
control green.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import test_cli_wrapper as cw  # the shared offline harness + builders
from corpus_architect import __version__, cli, disposition, lifecycle, loop
from corpus_architect.errors import DispositionError
from corpus_architect.request import validate_attempt_record

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUEST_ID = cw.REQUEST_ID
CATEGORY = cw.CATEGORY
DISP_ID_1 = f"DISP-{REQUEST_ID}-attempt-1"

# ------------------------------------------------------------------ helpers


def _approvals_spec():
    """A pass-to-architect scenario whose verdict approves one dataset."""
    return cw._success_spec(
        manifest=cw._manifest(datasets=[cw._dataset("nvidia/python-instruct")])
    )


def _run(harness, request, **kwargs):
    kwargs.setdefault("lifecycle", True)
    kwargs.setdefault("backoff_s", 0.0)
    return loop.run_attempt(request, harness.stub, cw._llm(), **kwargs)


def _sealed(tmp_path, monkeypatch, spec=None, **run_kwargs):
    harness = cw._Harness(tmp_path, monkeypatch, spec if spec is not None else _approvals_spec())
    result = _run(harness, cw._criteria_request(), **run_kwargs)
    return harness, result


def _decide(result, attempt=1, decision="submit", **kwargs):
    kwargs.setdefault("actor", "architect-agent")
    return disposition.decide(result.request_dir, attempt, decision, **kwargs)


def _read(path):
    return Path(path).read_bytes()


def _sha(path):
    return hashlib.sha256(_read(path)).hexdigest()


def _json_file(path):
    return json.loads(_read(path).decode("utf-8"))


def _artifact_paths(result, attempt=1, outbox=None):
    attempt_dir = result.request_dir / f"attempt-{attempt}"
    outbox = Path(outbox) if outbox is not None else result.request_dir / "dispositions"
    disp_id = f"DISP-{REQUEST_ID}-attempt-{attempt}"
    return {
        "disposition": attempt_dir / disposition.DISPOSITION_FILENAME,
        "envelope": outbox / f"{disp_id}.json",
        "ack": attempt_dir / disposition.ACK_FILENAME,
        "record": attempt_dir / "attempt_record.json",
        "seal": attempt_dir / "attempt_seal.json",
    }


# ================================================================= D1: integrity


def test_decide_requires_existing_request_and_attempt_dirs(tmp_path, monkeypatch) -> None:
    with pytest.raises(DispositionError, match="request dir not found"):
        disposition.decide(tmp_path / "missing", 1, "submit", actor="architect-agent")
    _harness, result = _sealed(tmp_path, monkeypatch)
    with pytest.raises(DispositionError, match="attempt dir not found"):
        disposition.decide(result.request_dir, 9, "submit", actor="architect-agent")
    # refusals created nothing
    assert not (result.request_dir / "attempt-9").exists()
    assert not (result.request_dir / "dispositions").exists()


def test_decide_unsealed_attempt_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    (result.attempt_dir / "attempt_seal.json").unlink()
    with pytest.raises(DispositionError, match="not sealed") as excinfo:
        _decide(result)
    assert "attempt_seal.json" in str(excinfo.value)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()


def test_decide_corrupt_seal_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    seal_path = result.attempt_dir / "attempt_seal.json"
    seal_path.write_text("{partial", encoding="utf-8")
    with pytest.raises(DispositionError, match="corrupt"):
        _decide(result)


def test_decide_seal_key_mismatch_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    seal_path = result.attempt_dir / "attempt_seal.json"
    seal = _json_file(seal_path)
    seal["attempt"] = 777
    seal_path.write_text(json.dumps(seal, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(DispositionError, match="key mismatch"):
        _decide(result)


def test_decide_missing_attempt_record_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    (result.attempt_dir / "attempt_record.json").unlink()
    with pytest.raises(DispositionError, match="missing"):
        _decide(result)


def test_decide_refuses_tampered_record_sha(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    record_path = result.attempt_dir / "attempt_record.json"
    record_path.write_bytes(_read(record_path) + b" ")  # same JSON, different bytes
    with pytest.raises(DispositionError, match="record_sha256") as excinfo:
        _decide(result)
    assert "integrity" in str(excinfo.value)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()


def test_decide_refuses_schema_invalid_sealed_record(tmp_path, monkeypatch) -> None:
    # the record and seal stay hash-consistent; only the schema catches it
    _harness, result = _sealed(tmp_path, monkeypatch)
    record_path = result.attempt_dir / "attempt_record.json"
    record = _json_file(record_path)
    record["outcome"] = "accept"  # the retired vocabulary — schema-invalid
    payload = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode("utf-8")
    record_path.write_bytes(payload)
    seal_path = result.attempt_dir / "attempt_seal.json"
    seal = _json_file(seal_path)
    seal["record_sha256"] = hashlib.sha256(payload).hexdigest()
    seal_path.write_text(json.dumps(seal, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(DispositionError, match="schema validation"):
        _decide(result)


def test_decide_refuses_payload_mismatch(tmp_path, monkeypatch) -> None:
    # the record changes consistently with the seal hash, but the handoff
    # payload no longer matches the seal's payload_sha256
    _harness, result = _sealed(tmp_path, monkeypatch)
    record_path = result.attempt_dir / "attempt_record.json"
    record = _json_file(record_path)
    record["handoff"] = dict(record["handoff"], search=["a mutated query"])
    payload = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode("utf-8")
    record_path.write_bytes(payload)
    seal_path = result.attempt_dir / "attempt_seal.json"
    seal = _json_file(seal_path)
    seal["record_sha256"] = hashlib.sha256(payload).hexdigest()
    seal_path.write_text(json.dumps(seal, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(DispositionError, match="payload_sha256"):
        _decide(result)


# ======================================================= D2: decision semantics


def test_non_pass_to_architect_outcome_refused(tmp_path, monkeypatch) -> None:
    # a sealed refine attempt is never ruled
    _harness, result = _sealed(tmp_path, monkeypatch, spec=cw._dup_fail_spec())
    assert result.record["outcome"] == "refine"
    with pytest.raises(DispositionError, match="pass-to-architect") as excinfo:
        _decide(result)
    assert "'refine'" in str(excinfo.value)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()


def test_submit_with_empty_approvals_refused_rule_f(tmp_path, monkeypatch) -> None:
    # the plain success spec approves nothing (no manifest dataset entries)
    _harness, result = _sealed(tmp_path, monkeypatch, spec=cw._success_spec())
    assert result.record["outcome"] == "pass-to-architect"
    assert result.record["verdict"]["approved_datasets"] == []
    with pytest.raises(DispositionError, match="rule \\(f\\)") as excinfo:
        _decide(result)
    assert "approved_datasets" in str(excinfo.value)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()
    assert not (result.request_dir / "dispositions").exists()


def test_return_for_archival_accepts_empty_approvals(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch, spec=cw._success_spec())
    assert result.record["verdict"]["approved_datasets"] == []
    out = _decide(result, decision="return-for-archival")
    assert out["disposition"]["approved_datasets"] == []
    assert out["disposition"]["destination"] == "archive"


@pytest.mark.parametrize(
    "decision, actor, reason, match",
    [
        ("accept", "arch", None, "decision must be one of"),
        ("Submit", "arch", None, "decision must be one of"),
        (None, "arch", None, "decision must be one of"),
        ("submit", "", None, "actor must be a non-empty string"),
        ("submit", "   ", None, "actor must be a non-empty string"),
        ("submit", None, None, "actor must be a non-empty string"),
        ("submit", "x" * 201, None, "actor exceeds 200"),
        ("submit", "arch", "   ", "reason must be None or a non-empty string"),
        ("submit", "arch", "", "reason must be None or a non-empty string"),
        ("submit", "arch", 7, "reason must be None or a non-empty string"),
        ("submit", "arch", "r" * 1001, "reason exceeds 1000"),
    ],
)
def test_bad_input_args_refused(tmp_path, monkeypatch, decision, actor, reason, match) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    with pytest.raises(DispositionError, match=match):
        disposition.decide(result.request_dir, 1, decision, actor=actor, reason=reason)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()


@pytest.mark.parametrize("attempt", [0, -1, 1.0, True, "1", None])
def test_bad_attempt_number_refused(tmp_path, monkeypatch, attempt) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    with pytest.raises(DispositionError, match="attempt"):
        disposition.decide(result.request_dir, attempt, "submit", actor="architect-agent")


def test_composed_record_validates_against_existing_schema(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    out = _decide(result, reason="on target")
    record = _json_file(result.attempt_dir / "attempt_record.json")
    composed = dict(record)
    composed["architect_decision"] = dict(out["disposition"]["decision"])
    validate_attempt_record(composed)  # the existing schema accepts the composed record
    # the decision object has exactly the schema shape (reason only when given)
    assert set(out["disposition"]["decision"]) == {"decision", "decided_at", "reason"}


def _cw_root():
    # the harness chdir()s to its root, so recorded relative paths resolve from cwd
    return Path.cwd()


def test_decision_obj_omits_reason_when_none(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    out = _decide(result)
    assert set(out["disposition"]["decision"]) == {"decision", "decided_at"}
    assert out["disposition"]["recorded_at"] == out["disposition"]["decision"]["decided_at"]


# ================================================= D3: the disposition document


def test_disposition_document_exact_fields(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    out = _decide(result, reason="sample review on target")
    doc = out["disposition"]
    assert list(doc) == list(disposition.DISPOSITION_KEYS)
    assert doc["schema_version"] == 1
    assert doc["disposition_id"] == DISP_ID_1
    assert doc["request_id"] == REQUEST_ID
    assert doc["attempt"] == 1
    assert doc["actor"] == "architect-agent"
    assert doc["decision"]["decision"] == "submit"
    assert doc["decision"]["reason"] == "sample review on target"
    assert doc["outcome"] == "pass-to-architect"
    assert doc["destination"] == "corpus/approved"
    assert doc["record_sha256"] == _sha(result.attempt_dir / "attempt_record.json")
    assert doc["seal_sha256"] == _sha(result.attempt_dir / "attempt_seal.json")
    assert doc["payload_sha256"] == lifecycle.payload_sha256(cw._criteria_request())
    assert doc["approved_datasets"] == ["nvidia/python-instruct"]
    assert doc["contributors"] == [
        {
            "dataset_id": "nvidia/python-instruct",
            "category": CATEGORY,
            "revision": "sha-nvidia.python-instruct",
            "verdict": "ALLOWED",
            "reason": "POLICY_RESOLVED",
            "rows": 10,
        }
    ]
    assert doc["recorded_at"] == doc["decision"]["decided_at"]


def test_decide_never_touches_sealed_record_bytes(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    record_bytes = _read(result.attempt_dir / "attempt_record.json")
    seal_bytes = _read(result.attempt_dir / "attempt_seal.json")
    _decide(result, reason="r")
    assert _read(result.attempt_dir / "attempt_record.json") == record_bytes
    assert _read(result.attempt_dir / "attempt_seal.json") == seal_bytes


def test_disposition_package_pins_match_artifact_hashes(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    out = _decide(result)
    pins = out["disposition"]["package"]
    assert list(pins) == list(disposition.PACKAGE_PIN_KEYS)
    record = _json_file(result.attempt_dir / "attempt_record.json")
    for key in disposition.REQUIRED_PACKAGE_KEYS:
        raw = record["verdict"][key] if key == "protocol" else record["package"][key]
        assert pins[key]["path"] == raw, key
        assert pins[key]["sha256"] == _sha(_cw_root() / raw), key
    # the G1 artifacts are absent here -> null pins
    assert pins["license_policy_receipt"] is None
    assert pins["license_policy_snapshot"] is None


def test_optional_license_policy_pins(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    receipt = result.attempt_dir / "license_policy_receipt.json"
    snapshot = result.attempt_dir / "license_policy.snapshot.yaml"
    receipt.write_text(json.dumps({"schema_version": 1, "status": "applied"}) + "\n", encoding="utf-8")
    snapshot.write_text("schema_version: 1\n", encoding="utf-8")
    out = _decide(result)
    pins = out["disposition"]["package"]
    assert pins["license_policy_receipt"] == {
        "path": f"attempt-1/{receipt.name}",
        "sha256": _sha(receipt),
    }
    assert pins["license_policy_snapshot"] == {
        "path": f"attempt-1/{snapshot.name}",
        "sha256": _sha(snapshot),
    }


def test_missing_required_package_artifact_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    record = _json_file(result.attempt_dir / "attempt_record.json")
    (Path.cwd() / record["package"]["export_report"]).unlink()
    with pytest.raises(DispositionError, match="export_report") as excinfo:
        _decide(result)
    assert "frozen package" in str(excinfo.value)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()
    assert not (result.attempt_dir / disposition.ACK_FILENAME).exists()


def test_export_report_without_category_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    record = _json_file(result.attempt_dir / "attempt_record.json")
    report_path = Path.cwd() / record["package"]["export_report"]
    report_path.write_text(json.dumps({"schema": 1}) + "\n", encoding="utf-8")
    with pytest.raises(DispositionError, match=f"category {CATEGORY!r}"):
        _decide(result)
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()


def test_malformed_contributor_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    record = _json_file(result.attempt_dir / "attempt_record.json")
    report_path = Path.cwd() / record["package"]["export_report"]
    report = _json_file(report_path)
    bad = dict(report["categories"][CATEGORY]["contributors"][0])
    bad.pop("rows")
    report["categories"][CATEGORY]["contributors"][0] = bad
    report_path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    with pytest.raises(DispositionError, match="missing keys"):
        _decide(result)


def test_disposition_artifacts_are_utf8_lf(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    for key in ("disposition", "envelope", "ack"):
        raw = _read(paths[key])
        assert b"\r" not in raw, key
        assert raw.endswith(b"\n"), key
        json.loads(raw.decode("utf-8"))  # valid UTF-8 JSON


# ============================================= D4: outbox envelope + ack receipt


def test_default_outbox_envelope_and_ack(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    out = _decide(result, reason="r")
    paths = _artifact_paths(result)
    assert paths["disposition"].is_file() and paths["envelope"].is_file() and paths["ack"].is_file()
    # envelope byte-identical to the disposition sidecar
    assert _read(paths["envelope"]) == _read(paths["disposition"])
    ack = out["ack"]
    assert list(ack) == list(disposition.ACK_KEYS)
    assert ack["schema_version"] == 1
    assert ack["disposition_id"] == DISP_ID_1
    assert ack["request_id"] == REQUEST_ID
    assert ack["attempt"] == 1
    assert ack["decision"] == "submit"  # the decision STRING, not the object
    assert ack["destination"] == "corpus/approved"
    assert ack["actor"] == "architect-agent"
    doc = out["disposition"]
    assert ack["record_sha256"] == doc["record_sha256"]
    assert ack["payload_sha256"] == doc["payload_sha256"]
    assert ack["seal_sha256"] == doc["seal_sha256"]
    assert ack["disposition_path"] == paths["disposition"].as_posix()
    assert ack["envelope_path"] == paths["envelope"].as_posix()
    assert ack["disposition_sha256"] == _sha(paths["disposition"])
    assert ack["envelope_sha256"] == _sha(paths["envelope"])
    assert ack["acknowledged_at"] == doc["recorded_at"]
    assert ack["status"] == "acknowledged"
    # the returned paths ride the result
    assert out["disposition_path"] == paths["disposition"].as_posix()
    assert out["ack_path"] == paths["ack"].as_posix()


def test_custom_outbox_created_and_used(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    outbox = tmp_path / "elsewhere" / "transport"
    out = _decide(result, outbox_dir=outbox)
    assert outbox.is_dir()
    assert (outbox / f"{DISP_ID_1}.json").is_file()
    assert _read(outbox / f"{DISP_ID_1}.json") == _read(result.attempt_dir / disposition.DISPOSITION_FILENAME)
    # the default outbox was not created for this call
    assert not (result.request_dir / "dispositions").exists()
    assert out["ack"]["envelope_path"] == (outbox / f"{DISP_ID_1}.json").as_posix()


# ============================== D5: replay / self-heal / corruption / conflict


def test_replay_is_zero_write(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    first = _decide(result, reason="r")
    paths = _artifact_paths(result)
    tracked = [paths["disposition"], paths["envelope"], paths["ack"], paths["record"], paths["seal"]]
    epoch = (1600000000 * 10**9, 1600000000 * 10**9)
    for path in tracked:
        os.utime(path, ns=epoch)
    before = {path: (_read(path), path.stat().st_mtime_ns) for path in tracked}

    second = _decide(result, reason="r")

    assert second["replayed"] is True
    assert first["replayed"] is False
    assert second["disposition"] == first["disposition"]
    assert second["ack"] == first["ack"]
    for path in tracked:
        assert (_read(path), path.stat().st_mtime_ns) == before[path]
    # no duplicate envelope anywhere in the outbox
    assert len(list((result.request_dir / "dispositions").iterdir())) == 1


def test_self_heal_missing_envelope_and_ack(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    first = _decide(result, reason="r")
    paths = _artifact_paths(result)
    envelope_bytes = _read(paths["envelope"])
    ack_bytes = _read(paths["ack"])
    paths["envelope"].unlink()
    paths["ack"].unlink()

    second = _decide(result, reason="r")

    assert second["replayed"] is True
    assert _read(paths["envelope"]) == envelope_bytes
    assert _read(paths["ack"]) == ack_bytes
    assert second["ack"] == first["ack"]


def test_self_heal_missing_ack_only(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    ack_bytes = _read(paths["ack"])
    envelope_stat = (paths["envelope"]).stat()
    paths["ack"].unlink()

    second = _decide(result, reason="r")

    assert second["replayed"] is True
    assert _read(paths["ack"]) == ack_bytes
    paths["envelope"].stat()  # untouched: same size/mtime class (no rewrite)
    assert (paths["envelope"]).stat().st_mtime_ns == envelope_stat.st_mtime_ns


def test_self_heal_missing_envelope_only(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    envelope_bytes = _read(paths["envelope"])
    ack_stat = paths["ack"].stat()
    paths["envelope"].unlink()

    second = _decide(result, reason="r")

    assert second["replayed"] is True
    assert _read(paths["envelope"]) == envelope_bytes
    assert paths["ack"].stat().st_mtime_ns == ack_stat.st_mtime_ns  # ack not rewritten


def test_divergent_envelope_is_bounded_error(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    ack_bytes = _read(paths["ack"])
    paths["envelope"].write_bytes(b"{tampered}\n")
    with pytest.raises(DispositionError, match="differs") as excinfo:
        _decide(result, reason="r")
    assert "envelope" in str(excinfo.value)
    assert _read(paths["envelope"]) == b"{tampered}\n"  # never overwritten
    assert _read(paths["ack"]) == ack_bytes


def test_divergent_ack_is_bounded_error(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    envelope_bytes = _read(paths["envelope"])
    ack = _json_file(paths["ack"])
    ack["status"] = "maybe"
    paths["ack"].write_text(json.dumps(ack, indent=2) + "\n", encoding="utf-8")
    diverged = _read(paths["ack"])
    with pytest.raises(DispositionError, match="ack"):
        _decide(result, reason="r")
    assert _read(paths["ack"]) == diverged  # never overwritten
    assert _read(paths["envelope"]) == envelope_bytes


@pytest.mark.parametrize(
    "corrupt",
    [
        b"{oops",  # not JSON
        b"[1, 2]\n",  # not an object
        None,  # dict with an unknown key (built below)
        b'{"disposition_id": "WRONG"}\n',  # wrong id / missing keys
    ],
)
def test_corrupt_disposition_is_bounded_error(tmp_path, monkeypatch, corrupt) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    good = _read(paths["disposition"])
    if corrupt is None:
        doc = _json_file(paths["disposition"])
        doc["extra"] = True
        corrupt = (json.dumps(doc, indent=2) + "\n").encode("utf-8")
    paths["disposition"].write_bytes(corrupt)
    envelope_before = _read(paths["envelope"])
    with pytest.raises(DispositionError, match="integrity fault") as excinfo:
        _decide(result, reason="r")
    assert "never overwritten" in str(excinfo.value)
    assert _read(paths["disposition"]) == corrupt  # the corrupt file is left alone
    assert _read(paths["envelope"]) == envelope_before
    assert good.endswith(b"}\n")


def test_conflicting_disposition_decision_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    tracked = [paths["disposition"], paths["envelope"], paths["ack"], paths["record"], paths["seal"]]
    before = {path: _read(path) for path in tracked}
    with pytest.raises(DispositionError) as excinfo:
        _decide(result, decision="return-for-archival", reason="r")
    assert str(excinfo.value).startswith(f"conflicting disposition for ({REQUEST_ID}, 1):")
    for path in tracked:
        assert _read(path) == before[path]
    assert len(list((result.request_dir / "dispositions").iterdir())) == 1


def test_conflicting_disposition_reason_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="original")
    paths = _artifact_paths(result)
    before = _read(paths["disposition"])
    with pytest.raises(DispositionError, match="conflicting disposition"):
        _decide(result, reason="changed")
    # an absent reason on the call also conflicts with a recorded one
    with pytest.raises(DispositionError, match="conflicting disposition"):
        _decide(result)
    assert _read(paths["disposition"]) == before


def test_conflicting_disposition_actor_refused(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    before = {key: _read(path) for key, path in paths.items()}
    with pytest.raises(DispositionError, match="conflicting disposition"):
        _decide(result, reason="r", actor="another-architect")
    assert {key: _read(path) for key, path in paths.items()} == before


def test_replay_matches_when_first_ruling_had_no_reason(tmp_path, monkeypatch) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    first = _decide(result)  # reason=None
    assert first["replayed"] is False
    second = _decide(result)
    assert second["replayed"] is True
    with pytest.raises(DispositionError, match="conflicting disposition"):
        _decide(result, reason="added late")


# ------------------- D5 fix (iteration 2): validate-before-write on replay


def test_replay_with_different_outbox_refused_no_write(tmp_path, monkeypatch) -> None:
    # probe case 2: sidecar/envelope/ack in the DEFAULT outbox; a replay that
    # requests a different outbox faults BEFORE creating/writing anything
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    tracked = [paths["disposition"], paths["envelope"], paths["ack"], paths["record"], paths["seal"]]
    before = {p: (_read(p), p.stat().st_mtime_ns) for p in tracked}
    other = tmp_path / "switched"
    with pytest.raises(DispositionError, match="different outbox") as excinfo:
        _decide(result, reason="r", outbox_dir=other)
    assert "already" in str(excinfo.value)
    assert not other.exists()
    for p in tracked:
        assert (_read(p), p.stat().st_mtime_ns) == before[p]


def test_replay_custom_delivery_with_default_outbox_refused(tmp_path, monkeypatch) -> None:
    # probe case 2 mirrored: delivered to a custom outbox, replay via the
    # default outbox is refused and the default outbox stays absent
    _harness, result = _sealed(tmp_path, monkeypatch)
    custom = tmp_path / "custom-outbox"
    _decide(result, reason="r", outbox_dir=custom)
    with pytest.raises(DispositionError, match="different outbox"):
        _decide(result, reason="r")
    assert not (result.request_dir / "dispositions").exists()
    assert len(list(custom.iterdir())) == 1  # only the original envelope


def test_divergent_ack_missing_envelope_refused_no_write(tmp_path, monkeypatch) -> None:
    # probe case 1: existing sidecar + DIVERGENT ack + MISSING envelope ->
    # bounded error and the envelope is NOT written first
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    paths["envelope"].unlink()
    ack = _json_file(paths["ack"])
    ack["acknowledged_at"] = "2099-01-01T00:00:00Z"  # divergent but well-shaped
    diverged = (json.dumps(ack, indent=2) + "\n").encode("utf-8")
    paths["ack"].write_bytes(diverged)
    with pytest.raises(DispositionError, match="acknowledgement receipt"):
        _decide(result, reason="r")
    assert not paths["envelope"].exists()  # nothing written before the fault
    assert _read(paths["ack"]) == diverged
    assert _read(paths["disposition"]) != b""  # sidecar untouched


def test_corrupt_ack_missing_envelope_refused_no_write(tmp_path, monkeypatch) -> None:
    # probe case 1 with a fully corrupt ack: bounded integrity fault, no write
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    paths["envelope"].unlink()
    paths["ack"].write_bytes(b"{broken\n")
    with pytest.raises(DispositionError, match="corrupt"):
        _decide(result, reason="r")
    assert not paths["envelope"].exists()
    assert _read(paths["ack"]) == b"{broken\n"


def test_missing_ack_other_outbox_delivery_refused(tmp_path, monkeypatch) -> None:
    # probe case 3: sidecar + default-outbox envelope, ACK DELETED; a replay
    # with a different --outbox must not duplicate the delivery
    _harness, result = _sealed(tmp_path, monkeypatch)
    _decide(result, reason="r")
    paths = _artifact_paths(result)
    envelope_bytes = _read(paths["envelope"])
    paths["ack"].unlink()
    second = tmp_path / "second-outbox"
    with pytest.raises(DispositionError, match="default outbox"):
        _decide(result, reason="r", outbox_dir=second)
    assert not second.exists()
    assert _read(paths["envelope"]) == envelope_bytes  # default envelope kept
    assert not paths["ack"].exists()  # ack still absent, not rewritten elsewhere
    assert paths["envelope"].stat().st_mtime_ns  # untouched file


def test_same_custom_outbox_replay_zero_write_and_self_heal(tmp_path, monkeypatch) -> None:
    # a replay through the SAME custom outbox stays zero-write, and a missing
    # ack self-heals into it byte-exactly
    _harness, result = _sealed(tmp_path, monkeypatch)
    custom = tmp_path / "op" / "outbox"
    first = _decide(result, reason="r", outbox_dir=custom)
    disp_path = result.attempt_dir / disposition.DISPOSITION_FILENAME
    env_path = custom / f"{DISP_ID_1}.json"
    ack_path = result.attempt_dir / disposition.ACK_FILENAME
    tracked = [disp_path, env_path, ack_path]
    epoch = (1600000000 * 10**9, 1600000000 * 10**9)
    for path in tracked:
        os.utime(path, ns=epoch)
    before = {p: (_read(p), p.stat().st_mtime_ns) for p in tracked}

    second = _decide(result, reason="r", outbox_dir=custom)
    assert second["replayed"] is True
    for p in tracked:
        assert (_read(p), p.stat().st_mtime_ns) == before[p]

    ack_bytes = _read(ack_path)
    ack_path.unlink()
    third = _decide(result, reason="r", outbox_dir=custom)
    assert third["replayed"] is True
    assert _read(ack_path) == ack_bytes
    assert env_path.stat().st_mtime_ns == before[env_path][1]
    assert third["ack"] == first["ack"]


# ================================================================= D6: the CLI


def _cli_decive_argv(result, *extra, attempt="1"):
    return [
        "decide",
        "--request-dir",
        str(result.request_dir),
        "--attempt",
        attempt,
        *extra,
    ]


def test_cli_decide_md_and_replay_note(tmp_path, monkeypatch, capsys) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    argv = _cli_decive_argv(
        result, "--decision", "submit", "--actor", "architect-agent", "--reason", "on target"
    )
    assert cli.main(argv) == 0
    md = capsys.readouterr().out
    assert f"disposition: {DISP_ID_1}\n" in md
    assert "decision: submit\n" in md
    assert "destination: corpus/approved\n" in md
    assert "actor: architect-agent\n" in md
    assert "recorded_at: " in md
    assert "record_sha256: " in md
    assert f"disposition_path: {(result.attempt_dir / disposition.DISPOSITION_FILENAME).as_posix()}" in md
    assert "envelope_path: " in md
    assert "ack_path: " in md
    assert "replay:" not in md

    assert cli.main(argv) == 0  # identical replay through the CLI
    md2 = capsys.readouterr().out
    assert "replay:" in md2
    assert f"disposition: {DISP_ID_1}" in md2


def test_cli_decide_json_output(tmp_path, monkeypatch, capsys) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    argv = _cli_decive_argv(
        result, "--decision", "submit", "--actor", "architect-agent", "--format", "json"
    )
    assert cli.main(argv) == 0
    raw = capsys.readouterr().out
    assert b"\r" not in raw.encode("utf-8")
    view = json.loads(raw)
    assert list(view) == ["replayed", "disposition", "ack"]
    assert view["replayed"] is False
    assert list(view["disposition"]) == list(disposition.DISPOSITION_KEYS)
    assert list(view["ack"]) == list(disposition.ACK_KEYS)
    paths = _artifact_paths(result)
    assert view["ack"]["record_sha256"] == _sha(paths["record"])
    assert view["ack"]["envelope_sha256"] == _sha(paths["envelope"])

    assert cli.main(argv) == 0  # replay through the CLI, exit 0
    replay = json.loads(capsys.readouterr().out)
    assert replay["replayed"] is True
    assert replay["disposition"] == view["disposition"]
    assert replay["ack"] == view["ack"]


def test_cli_decide_bounded_error_line(tmp_path, monkeypatch, capsys) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    argv = _cli_decive_argv(result, "--decision", "accept", "--actor", "architect-agent")
    assert cli.main(argv) == 1
    err = capsys.readouterr().err
    assert err.startswith("error: ")
    assert err.endswith("\n")
    assert err.count("\n") == 1  # one bounded line, no traceback
    message = err[len("error: "):].rstrip("\n")
    assert len(message) <= 400
    assert "decision must be one of" in message
    assert not (result.attempt_dir / disposition.DISPOSITION_FILENAME).exists()

    # a conflict is also one bounded line + exit 1
    ok = _cli_decive_argv(result, "--decision", "submit", "--actor", "architect-agent")
    assert cli.main(ok) == 0
    capsys.readouterr()
    assert cli.main(argv) == 1  # bad decision on a ruled attempt still bounded
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and err.startswith("error: ")


def test_cli_decide_missing_request_dir_bounded(tmp_path, monkeypatch, capsys) -> None:
    assert (
        cli.main(
            [
                "decide",
                "--request-dir",
                str(tmp_path / "missing"),
                "--attempt",
                "1",
                "--decision",
                "submit",
                "--actor",
                "arch",
            ]
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "error:" in err and "request dir not found" in err and err.count("\n") == 1


def test_cli_decide_dispatched_before_request_load(tmp_path, monkeypatch, capsys) -> None:
    # decide never calls load_request / the harvester: the attempt-local
    # request.json is gone and the rail does not grow
    _harness, result = _sealed(tmp_path, monkeypatch)
    (result.attempt_dir / "request.json").unlink()
    assert (result.attempt_dir / "request.json").exists() is False
    before_phases = len(_harness.phases())
    argv = _cli_decive_argv(result, "--decision", "submit", "--actor", "architect-agent")
    assert cli.main(argv) == 0
    capsys.readouterr()
    assert len(_harness.phases()) == before_phases


def test_cli_decide_custom_outbox(tmp_path, monkeypatch, capsys) -> None:
    _harness, result = _sealed(tmp_path, monkeypatch)
    outbox = tmp_path / "op" / "outbox"
    argv = _cli_decive_argv(
        result, "--decision", "submit", "--actor", "architect-agent", "--outbox", str(outbox)
    )
    assert cli.main(argv) == 0
    view = json.loads(_read(outbox / f"{DISP_ID_1}.json").decode("utf-8"))
    assert view["disposition_id"] == DISP_ID_1
    md = capsys.readouterr().out
    assert f"envelope_path: {(outbox / f'{DISP_ID_1}.json').as_posix()}" in md


# ================================================================ E2E trace


def test_end_to_end_trace_two_attempts(tmp_path, monkeypatch, capsys) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _approvals_spec())
    first = _run(harness, cw._criteria_request())
    second = _run(
        harness,
        cw._criteria_request(),
        attempt=2,
        actor="architect",
        authorize_attempt="second attempt authorized",
    )
    assert first.record["outcome"] == second.record["outcome"] == "pass-to-architect"
    assert first.record["verdict"]["approved_datasets"] == ["nvidia/python-instruct"]

    # attempt 1: submit through the CLI, json format
    argv = _cli_decive_argv(
        first, "--decision", "submit", "--actor", "architect-agent", "--reason", "approved", "--format", "json"
    )
    assert cli.main(argv) == 0
    view1 = json.loads(capsys.readouterr().out)
    assert view1["replayed"] is False
    assert view1["disposition"]["decision"]["decision"] == "submit"
    assert view1["disposition"]["destination"] == "corpus/approved"

    # attempt 2: return-for-archival through the Python API (empty ok too)
    out2 = disposition.decide(
        second.request_dir, 2, "return-for-archival", actor="architect-agent", reason="archive only"
    )
    paths2 = _artifact_paths(second, attempt=2)
    assert out2["disposition"]["disposition_id"] == f"DISP-{REQUEST_ID}-attempt-2"
    assert out2["disposition"]["destination"] == "archive"
    # the ack is tied to the package + sealed-record hashes
    ack = out2["ack"]
    pins = out2["disposition"]["package"]
    assert ack["record_sha256"] == _sha(paths2["record"]) == _json_file(paths2["seal"])["record_sha256"]
    assert ack["envelope_sha256"] == ack["disposition_sha256"] == _sha(paths2["disposition"])
    assert pins["manifest"]["sha256"] == _sha(Path.cwd() / second.record["package"]["manifest"])
    assert pins["export_report"]["sha256"] == _sha(Path.cwd() / second.record["package"]["export_report"])
    assert pins["protocol"]["sha256"] == _sha(Path.cwd() / second.record["verdict"]["protocol"])

    # both envelopes live in the default outbox; sealed material untouched
    outbox_files = sorted(p.name for p in (second.request_dir / "dispositions").iterdir())
    assert outbox_files == [f"DISP-{REQUEST_ID}-attempt-1.json", f"DISP-{REQUEST_ID}-attempt-2.json"]
    for attempt_dir in (first.attempt_dir, second.attempt_dir):
        seal = _json_file(attempt_dir / "attempt_seal.json")
        assert _sha(attempt_dir / "attempt_record.json") == seal["record_sha256"]


# ================================================================ D7 + fences


def test_version_pin() -> None:
    assert __version__ == "0.12.0"
    with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
        declared = tomllib.load(fh)["project"]["version"]
    assert declared == "0.12.0" == __version__


def test_handoff_doc_documents_disposition() -> None:
    text = (REPO_ROOT / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
    assert "corpus-architect decide" in text
    assert "architect_decision.json" in text
    assert "architect_decision.ack.json" in text
    assert "stay immutable" in text  # §4.1f: the sealed record is never rewritten
    assert "byte-identical" in text  # §6: the envelope note
    assert b"\r" not in (REPO_ROOT / "docs" / "HARVEST_HANDOFF.md").read_bytes()


def test_attempt_schema_untouched_shape() -> None:
    schema = json.loads(
        (REPO_ROOT / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8")
    )
    decision = schema["properties"]["architect_decision"]
    assert decision["required"] == ["decision", "decided_at"]
    assert decision["additionalProperties"] is False
    assert decision["properties"]["decision"]["enum"] == ["submit", "return-for-archival"]


def test_disposition_source_files_are_lf() -> None:
    for rel in (
        "corpus_architect/disposition.py",
        "corpus_architect/errors.py",
        "corpus_architect/cli.py",
        "tests/test_disposition.py",
    ):
        assert b"\r" not in (REPO_ROOT / rel).read_bytes(), rel


# ============================ copy-based falsification mutants (a)-(e), D8
#
# Each mutant is ONE source patch on a throwaway COPY of the package (pytest
# tmp_path — never the repo), and the named pin test must go RED on the
# mutated copy (KILLED). The unmutated copy is the control: every pin test
# stays green on it. Same pattern as tests/test_lifecycle.py.

_MUTANT_TARGET = "corpus_architect/disposition.py"

_MUTANT_PATCHES = {
    # (a) mutate/rewrite the sealed record during decide
    "a": (
        "    record_sha = _sha256_bytes(record_payload)",
        "    record_sha = _sha256_bytes(record_payload)\n"
        "    record_path.write_bytes(record_payload + b' ')",
        "test_decide_never_touches_sealed_record_bytes",
    ),
    # (b) allow submit with empty approved_datasets (rule (f) skipped)
    "b": (
        "    if decision == DECISION_SUBMIT and not approved_datasets:",
        "    if False:",
        "test_submit_with_empty_approvals_refused_rule_f",
    ),
    # (c) rewrite/duplicate the envelope on identical replay (crash-style
    #     overwrite instead of exclusive self-heal of the MISSING artifact)
    "c": (
        "    if not envelope_present:\n"
        "        _ensure_outbox_dir(outbox_dir)\n"
        '        _exclusive_write(envelope_path, disposition_payload, "outbox envelope")',
        "    _ensure_outbox_dir(outbox_dir)\n"
        "    temp = envelope_path.with_name(envelope_path.name + '.tmp')\n"
        "    temp.write_bytes(disposition_payload)\n"
        "    os.replace(temp, envelope_path)",
        "test_replay_is_zero_write or test_divergent_envelope_is_bounded_error",
    ),
    # (d) accept/overwrite a conflicting disposition
    "d": (
        "        if _semantics(existing) != expected_semantics:",
        "        if False:",
        "conflicting_disposition",
    ),
    # (e) skip the seal's record_sha256 verification
    "e": (
        '    if record_sha != seal["record_sha256"]:',
        "    if False:",
        "test_decide_refuses_tampered_record_sha",
    ),
}

_CONTROL_SELECTOR = " or ".join(
    selector for _, _, selector in _MUTANT_PATCHES.values()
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
        [sys.executable, "-m", "pytest", "tests/test_disposition.py", "-q", "-x", "-k", selector],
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
    target = root / _MUTANT_TARGET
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
