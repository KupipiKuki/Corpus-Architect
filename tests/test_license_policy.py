"""DBF-G1-POLICY tests (handoff P8): the license-policy snapshot loader/
validator, the pre-export application phase, the receipt/lessons block, the
block-finalization semantics, the CLI flag, and the reference-gated real
Harvester --decide-license contract test.

OFFLINE throughout — the existing fake-harvester stub (test_cli_wrapper
FAKE_SRC/_Harness) is invoked via subprocess exactly like the real CLI; its
extended --decide-license lever records decisions to fake_decisions.jsonl
(state rides the file like the real state DB) and the export-check overlay
replays them with the gate's exact (dataset_id, category, sha) lookup. The
real Harvester is used ONLY as the read-only reference for the argv/decision
contract test (skipped when the reference tree is absent, e.g. in CI).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

import test_cli_wrapper as cw  # the shared offline harness + builders
from corpus_architect import __version__, cli, license_policy, loop, runner
from corpus_architect.configgen import generate_configs
from corpus_architect.errors import LicensePolicyError

REPO_ROOT = cw.REPO_ROOT
HARVESTER_REFERENCE = cw.HARVESTER_REFERENCE
RECORD_VALIDATOR = cw.RECORD_VALIDATOR
CATEGORY = cw.CATEGORY
REQUEST_ID = cw.REQUEST_ID

DS = "MatrixStudio/Codeforces-Python-Submissions"
DS2 = "nvidia/python-instruct"
REV_A = "5e8f3f770e93aecd82fd7149dfe98fbb64e5395f"
REV_B = "eb555dd6" * 5  # a different concrete 40-hex revision
SNAPSHOT_ID = "F6-private-internal-2026-12-16"
EVIDENCE = "qa_qc/cycle_log.md#F6"

RECEIPT_KEYS = {
    "schema_version",
    "snapshot_id",
    "snapshot_path",
    "snapshot_sha256",
    "scope",
    "approved_by",
    "approved_at",
    "approval_reference",
    "frozen_snapshot_path",
    "generated_config_path",
    "state_db",
    "discovery_report_path",
    "discovery_report_sha256",
    "final_report_path",
    "final_report_sha256",
    "ca_version",
    "generated_at",
    "status",
    "entries",
    "contributors",
    "counts",
}


# ------------------------------------------------------------ snapshot builders

def _entry(**overrides):
    entry = {
        "dataset_id": DS,
        "category": CATEGORY,
        "revision": REV_A,
        "decision": "allow",
        "reviewer": "owner",
        "rationale": "F6 private/internal acceptance",
        "evidence_reference": EVIDENCE,
    }
    entry.update(overrides)
    return entry


def _snapshot(entries=None, **overrides):
    snapshot = {
        "snapshot_id": SNAPSHOT_ID,
        "scope": "private-internal",
        "approved_by": "owner",
        "approved_at": "2026-12-16",
        "approval_reference": EVIDENCE,
        "entries": [_entry()] if entries is None else entries,
    }
    snapshot.update(overrides)
    return snapshot


def _write_snapshot(root: Path, snapshot, name="policy.yaml") -> Path:
    path = root / name
    if name.endswith(".json"):
        path.write_text(json.dumps(snapshot), encoding="utf-8")
    else:
        path.write_text(yaml.safe_dump(snapshot, sort_keys=False), encoding="utf-8")
    return path


def _contributor(dataset_id=DS, revision=REV_A, verdict="REVIEW", reason="LICENSE_MISSING"):
    return {
        "dataset_id": dataset_id,
        "category": CATEGORY,
        "revision": revision,
        "rows": 10,
        "views": ["train.jsonl"],
        "verdict": verdict,
        "reason": reason,
        "state_license": None,
        "state_status": "HARVESTED",
    }


def _policy_spec(contributors, datasets=None, **overrides):
    spec = {
        "harvest_exits": [0],
        "manifest": cw._manifest(datasets=datasets if datasets is not None else [cw._dataset(DS)]),
        "export_report": cw._export_report(contributors),
    }
    spec.update(overrides)
    return spec


def _run_policy(harness: cw._Harness, snapshot, request=None, attempt=None):
    path = _write_snapshot(harness.root, snapshot)
    policy = license_policy.load_policy_snapshot(path)
    return loop.run_attempt(
        request if request is not None else cw._criteria_request(),
        harness.stub,
        cw._llm(),
        attempt=attempt,
        backoff_s=0.0,
        license_policy=policy,
    )


def _receipt(attempt_dir: Path) -> dict:
    return json.loads(
        (attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8")
    )


def _last_lesson(request_dir: Path) -> dict:
    lines = (request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()
    return json.loads(lines[-1])


# ------------------------------------------------- P1: snapshot loader/validator

def test_snapshot_loader_accepts_valid_yaml(tmp_path: Path) -> None:
    path = _write_snapshot(tmp_path, _snapshot())
    policy = license_policy.load_policy_snapshot(path)
    assert policy.snapshot == _snapshot()
    assert policy.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert policy.raw == path.read_bytes()
    assert policy.path == str(path)


def test_snapshot_loader_accepts_valid_json(tmp_path: Path) -> None:
    # JSON is a YAML subset: the same strict validation applies (P1).
    path = _write_snapshot(tmp_path, _snapshot(), name="policy.json")
    policy = license_policy.load_policy_snapshot(path)
    assert policy.snapshot["entries"][0]["decision"] == "allow"


def test_snapshot_loader_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(LicensePolicyError, match="could not be read"):
        license_policy.load_policy_snapshot(tmp_path / "nope.yaml")


def test_snapshot_loader_rejects_unparseable_yaml(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text("entries: [1, 2", encoding="utf-8")  # unclosed flow sequence
    with pytest.raises(LicensePolicyError, match="could not be parsed"):
        license_policy.load_policy_snapshot(path)


def test_snapshot_loader_rejects_non_utf8(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(LicensePolicyError, match="UTF-8"):
        license_policy.load_policy_snapshot(path)


def test_snapshot_loader_rejects_non_mapping_document(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(LicensePolicyError, match="must be a mapping"):
        license_policy.load_policy_snapshot(path)


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda s: s.update(extra=1), "unknown top-level key"),
        (lambda s: s.pop("scope"), "missing key"),
        (lambda s: s.update(scope="public"), "scope"),
        (lambda s: s.update(snapshot_id=""), "non-empty string"),
        (lambda s: s.update(approved_by=3), "non-empty string"),
        (lambda s: s.update(approved_at="16/12/2026"), "approved_at"),
        (lambda s: s.update(approval_reference="x" * 301), "exceeds 300"),
        (lambda s: s.update(entries={}), "non-empty list"),
        (lambda s: s.update(entries=[]), "non-empty list"),
        (lambda s: s.update(entries=["flat"]), "must be a mapping"),
        (lambda s: s["entries"][0].update(extra=1), "unknown key"),
        (lambda s: s["entries"][0].pop("reviewer"), "missing key"),
        (lambda s: s["entries"][0].update(dataset_id=""), "non-empty string"),
        (lambda s: s["entries"][0].update(category=7), "non-empty string"),
        (lambda s: s["entries"][0].update(rationale="x" * 501), "exceeds 500"),
        (lambda s: s["entries"][0].update(reviewer="x" * 121), "exceeds 120"),
        (lambda s: s["entries"][0].update(decision="maybe"), "decision"),
        (lambda s: s["entries"][0].update(revision="UNKNOWN"), "revision"),
        (lambda s: s["entries"][0].update(revision="*"), "revision"),
        (lambda s: s["entries"][0].update(revision=REV_A[:-1]), "revision"),  # 39-hex prefix
        (lambda s: s["entries"][0].update(revision=REV_A.upper()), "revision"),  # uppercase hex
        (lambda s: s["entries"].append(_entry(decision="block")), "duplicate"),
    ],
)
def test_snapshot_validation_rejects_violations(tmp_path: Path, mutate, match) -> None:
    snapshot = _snapshot()
    mutate(snapshot)
    path = _write_snapshot(tmp_path, snapshot)
    with pytest.raises(LicensePolicyError, match=match) as excinfo:
        license_policy.load_policy_snapshot(path)
    assert "\n" not in str(excinfo.value)  # bounded single-line operator message


@pytest.mark.parametrize(
    "decision",
    [[], {}, 7, True, None],
    ids=["list", "mapping", "int", "bool", "null"],
)
def test_snapshot_rejects_non_string_decision_types(
    tmp_path: Path, decision
) -> None:
    # QAQC iter1 FAILURE 1: a malformed non-string decision (including the
    # unhashable YAML list/mapping) must raise the bounded LicensePolicyError
    # naming entries[i].decision — never a raw TypeError/traceback.
    path = _write_snapshot(tmp_path, _snapshot([_entry(decision=decision)]))
    with pytest.raises(LicensePolicyError, match=r"decision") as excinfo:
        license_policy.load_policy_snapshot(path)
    message = str(excinfo.value)
    assert "\n" not in message
    assert "TypeError" not in message
    assert "allow" in message  # the allowed values are named


def test_snapshot_rejects_mixed_type_unknown_keys_top_level(tmp_path: Path) -> None:
    # Mixed non-string YAML mapping keys must never crash the unknown-key
    # sort; the bounded error still names the unknown keys.
    snapshot = _snapshot()
    snapshot[1] = "int key"
    snapshot["zzz"] = "str key"
    path = _write_snapshot(tmp_path, snapshot)
    with pytest.raises(LicensePolicyError, match="unknown top-level key") as excinfo:
        license_policy.load_policy_snapshot(path)
    message = str(excinfo.value)
    assert "\n" not in message and "TypeError" not in message
    assert "zzz" in message


def test_snapshot_rejects_mixed_type_unknown_keys_in_entry(tmp_path: Path) -> None:
    snapshot = _snapshot([_entry()])
    snapshot["entries"][0][1] = "int key"
    snapshot["entries"][0]["zzz"] = "str key"
    path = _write_snapshot(tmp_path, snapshot)
    with pytest.raises(LicensePolicyError, match="unknown key") as excinfo:
        license_policy.load_policy_snapshot(path)
    message = str(excinfo.value)
    assert "\n" not in message and "TypeError" not in message
    assert "entries[0]" in message and "zzz" in message


def test_decision_note_is_deterministic_and_bounded() -> None:
    note = license_policy.decision_note(_entry(), SNAPSHOT_ID)
    assert note == (
        "scope=private-internal; policy=F6-private-internal-2026-12-16; "
        f"evidence={EVIDENCE}; rationale=F6 private/internal acceptance"
    )
    assert len(note) <= license_policy.NOTE_MAX_LEN == 1000


# ------------------------------------------- P3: the runner one-action lever

def test_runner_decide_license_builds_the_supported_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    (harness.root / "cfg.yaml").write_text(
        "harvester:\n  output_dir: out\n  state_db: db.sqlite\n", encoding="utf-8"
    )
    invocation = runner.decide_license(
        harness.stub, str(harness.root / "cfg.yaml"), CATEGORY, DS,
        "allow", REV_A, "owner", "scope=private-internal; policy=s",
    )
    assert invocation["phase"] == "decide-license"
    assert invocation["argv"] == [
        sys.executable, str(harness.stub),
        "--config", str(harness.root / "cfg.yaml"),
        "--category", CATEGORY,
        "--decide-license", DS,
        "--decision", "allow",
        "--decision-sha", REV_A,
        "--decided-by", "owner",
        "--decision-note", "scope=private-internal; policy=s",
    ]
    levers = [flag for flag in invocation["argv"] if flag in runner.ACTION_LEVERS]
    assert levers == ["--decide-license"]  # one action lever only


# ---------------------------------------------------- P2-P5: the run flow

def test_policy_flow_applies_decision_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = _run_policy(harness, _snapshot())
    # P2: the with-snapshot rail order — discovery, decide-license, final.
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == [
        "open-request", "harvest", "export-check", "decide-license",
        "export-check", "clear-request",
    ]
    rail = json.loads((result.attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert [entry["phase"] for entry in rail] == phases
    decide = rail[3]
    assert decide["exit_code"] == 0
    note = license_policy.decision_note(_entry(), SNAPSHOT_ID)
    assert decide["argv"][2:] == [
        "--config", result.record["generated"]["config"],
        "--category", CATEGORY,
        "--decide-license", DS,
        "--decision", "allow",
        "--decision-sha", REV_A,
        "--decided-by", "owner",
        "--decision-note", note,
    ]
    # P2: the discovery report is preserved pre-decision (evidence).
    output_dir = result.attempt_dir / "harvested_datasets"
    discovery = json.loads(
        (output_dir / "export_gate_report.discovery.json").read_text(encoding="utf-8")
    )
    assert discovery["categories"][CATEGORY]["contributors"][0]["verdict"] == "REVIEW"
    # P4: the final report the loop evaluated carries the decision verdict.
    final = json.loads((output_dir / "export_gate_report.json").read_text(encoding="utf-8"))
    contributor = final["categories"][CATEGORY]["contributors"][0]
    assert (contributor["verdict"], contributor["reason"]) == ("ALLOWED", "DECISION_ALLOW")
    # The existing gate semantics: ALLOWED contributor -> approved.
    record = result.record
    assert record["outcome"] == "pass-to-architect"
    assert record["verdict"]["accepted"] is True
    assert record["verdict"]["approved_datasets"] == [DS]
    RECORD_VALIDATOR.validate(record)  # no attempt-record schema change
    # P5: the receipt.
    receipt = _receipt(result.attempt_dir)
    assert receipt["status"] == "applied"
    assert receipt["counts"] == {
        "applied": 1, "already_applied": 0, "unmatched": 0, "unlisted": 0,
        "conflict": 0, "apply_failed": 0, "verify_failed": 0,
    }
    entry = receipt["entries"][0]
    assert entry["outcome"] == "applied"
    assert entry["cli_exit_code"] == 0
    assert (entry["final_verdict"], entry["final_reason"]) == ("ALLOWED", "DECISION_ALLOW")
    # P5: the additive lessons block (success path).
    lesson = _last_lesson(result.request_dir)
    assert lesson["license_policy"] == {
        "snapshot_id": SNAPSHOT_ID,
        "scope": "private-internal",
        "applied": 1,
        "already_applied": 0,
        "unmatched": 0,
        "unlisted": 0,
        "receipt": "attempt-1/license_policy_receipt.json",
    }


def test_receipt_pins_snapshot_reports_and_target_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = _run_policy(harness, _snapshot())
    receipt = _receipt(result.attempt_dir)
    output_dir = result.attempt_dir / "harvested_datasets"
    policy_bytes = (harness.root / "policy.yaml").read_bytes()
    assert set(receipt) == RECEIPT_KEYS
    assert receipt["schema_version"] == 1
    assert receipt["ca_version"] == __version__
    assert receipt["generated_at"].endswith("Z")
    assert receipt["snapshot_id"] == SNAPSHOT_ID
    assert receipt["snapshot_path"] == str(harness.root / "policy.yaml")
    assert receipt["snapshot_sha256"] == hashlib.sha256(policy_bytes).hexdigest()
    assert receipt["frozen_snapshot_path"] == "license_policy.snapshot.yaml"
    frozen = result.attempt_dir / "license_policy.snapshot.yaml"
    assert frozen.read_bytes() == policy_bytes  # exact bytes frozen
    assert receipt["state_db"] == (
        result.attempt_dir / "harvester_state.db"
    ).as_posix()  # the generated config's state_db value
    assert receipt["generated_config_path"] == result.record["generated"]["config"]
    assert receipt["discovery_report_path"] == (
        output_dir / "export_gate_report.discovery.json"
    ).as_posix()
    assert receipt["discovery_report_sha256"] == hashlib.sha256(
        (output_dir / "export_gate_report.discovery.json").read_bytes()
    ).hexdigest()
    assert receipt["final_report_path"] == (output_dir / "export_gate_report.json").as_posix()
    assert receipt["final_report_sha256"] == hashlib.sha256(
        (output_dir / "export_gate_report.json").read_bytes()
    ).hexdigest()
    assert set(receipt["entries"][0]) == {
        "dataset_id", "category", "revision", "decision", "outcome",
        "cli_exit_code", "final_verdict", "final_reason",
    }
    assert set(receipt["contributors"][0]) == {
        "dataset_id", "category", "revision", "verdict", "reason",
    }
    assert receipt["contributors"][0]["verdict"] == "REVIEW"  # discovery inventory


def test_discovery_decision_derived_same_decision_is_already_applied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(
        tmp_path,
        monkeypatch,
        _policy_spec([_contributor(verdict="ALLOWED", reason="DECISION_ALLOW")]),
    )
    result = _run_policy(harness, _snapshot())
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == ["open-request", "harvest", "export-check", "export-check", "clear-request"]
    receipt = _receipt(result.attempt_dir)
    assert receipt["status"] == "applied"
    assert receipt["counts"]["already_applied"] == 1
    assert receipt["entries"][0]["outcome"] == "already_applied"
    assert receipt["entries"][0]["cli_exit_code"] is None  # no CLI call
    assert receipt["entries"][0]["final_verdict"] == "ALLOWED"


def test_conflicting_decision_blocks_finalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Discovery already carries a decision-derived BLOCK; the snapshot says
    # allow -> conflict, and finalization is blocked (no record, no seal).
    harness = cw._Harness(
        tmp_path,
        monkeypatch,
        _policy_spec([_contributor(verdict="BLOCKED", reason="DECISION_BLOCK")]),
    )
    with pytest.raises(LicensePolicyError) as excinfo:
        _run_policy(harness, _snapshot())
    message = str(excinfo.value)
    assert "\n" not in message  # one bounded error line
    assert "blocked finalization" in message and "conflict=1" in message
    assert "receipt:" in message
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == ["open-request", "harvest", "export-check", "export-check"]
    assert "decide-license" not in phases  # conflict never invokes the CLI
    assert "clear-request" not in phases  # the attempt is NOT finalized
    receipt = _receipt(attempt_dir)
    assert receipt["status"] == "blocked"
    assert receipt["counts"]["conflict"] == 1
    assert receipt["entries"][0]["outcome"] == "conflict"
    assert (attempt_dir / "license_policy.snapshot.yaml").exists()
    rail = json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert [entry["phase"] for entry in rail] == phases  # rail persisted
    assert not (attempt_dir / "attempt_record.json").exists()  # no record
    assert not (harness.root / "attempts" / REQUEST_ID / "lessons_learned.jsonl").exists()


def test_unmatched_entry_is_never_applied_and_stays_a_non_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The snapshot entry names a revision the attempt does not carry: the
    # entry is unmatched (no CLI call, NOT a failure), and the actual
    # contributor is unlisted (untouched, never auto-allowed).
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = _run_policy(harness, _snapshot([_entry(revision=REV_B, decision="block")]))
    phases = [entry["phase"] for entry in harness.phases()]
    assert "decide-license" not in phases
    assert phases == ["open-request", "harvest", "export-check", "export-check", "clear-request"]
    receipt = _receipt(result.attempt_dir)
    assert receipt["status"] == "applied"  # unmatched is not a block condition
    assert receipt["counts"]["unmatched"] == 1
    assert receipt["counts"]["unlisted"] == 1
    assert receipt["entries"][0]["outcome"] == "unmatched"
    assert receipt["entries"][0]["cli_exit_code"] is None
    # The unlisted contributor stays REVIEW/LICENSE_MISSING: never allowed.
    final = json.loads(
        (result.attempt_dir / "harvested_datasets" / "export_gate_report.json")
        .read_text(encoding="utf-8")
    )
    contributor = final["categories"][CATEGORY]["contributors"][0]
    assert (contributor["verdict"], contributor["reason"]) == ("REVIEW", "LICENSE_MISSING")
    # REVIEW is owner-resolved (D6): mechanical-pass holds, but the dataset
    # is never approved — the gate never auto-allows an unlisted contributor.
    assert result.record["verdict"]["approved_datasets"] == []
    RECORD_VALIDATOR.validate(result.record)


def test_unknown_revision_entry_is_unmatched_exact_key_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # P6: an entry for another revision (same dataset/category) is unmatched
    # — no wildcard/prefix/family matching.
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = _run_policy(harness, _snapshot([_entry(revision=REV_B)]))
    receipt = _receipt(result.attempt_dir)
    assert receipt["entries"][0]["outcome"] == "unmatched"
    assert "decide-license" not in [entry["phase"] for entry in harness.phases()]


def test_unlisted_contributor_is_never_auto_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(
        tmp_path,
        monkeypatch,
        _policy_spec(
            [_contributor(), _contributor(dataset_id=DS2)],
            datasets=[cw._dataset(DS), cw._dataset(DS2)],
        ),
    )
    result = _run_policy(harness, _snapshot())
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases.count("decide-license") == 1  # only the listed entry
    decide = [entry for entry in harness.phases() if entry["phase"] == "decide-license"][0]
    assert DS in decide["argv"] and DS2 not in decide["argv"]
    receipt = _receipt(result.attempt_dir)
    assert receipt["counts"] == {
        "applied": 1, "already_applied": 0, "unmatched": 0, "unlisted": 1,
        "conflict": 0, "apply_failed": 0, "verify_failed": 0,
    }
    # The unlisted contributor stays REVIEW: excluded, never approved.
    assert result.record["verdict"]["approved_datasets"] == [DS]
    excluded = _last_lesson(result.request_dir)["excluded_datasets"]
    assert any(
        entry["dataset_id"] == DS2 and "REVIEW" in entry["reason"] for entry in excluded
    )
    RECORD_VALIDATOR.validate(result.record)


def test_block_decision_yields_blocked_contributor_without_blocking_finalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = _run_policy(harness, _snapshot([_entry(decision="block")]))
    receipt = _receipt(result.attempt_dir)
    assert receipt["status"] == "applied"  # a block decision is NOT a failure
    assert receipt["counts"]["applied"] == 1
    entry = receipt["entries"][0]
    assert (entry["final_verdict"], entry["final_reason"]) == ("BLOCKED", "DECISION_BLOCK")
    # Existing gate semantics: a BLOCKED contributor fails mechanical-pass.
    assert result.record["verdict"]["accepted"] is False
    assert result.record["verdict"]["approved_datasets"] == []
    excluded = _last_lesson(result.request_dir)["excluded_datasets"]
    assert any(
        entry["dataset_id"] == DS and entry["reason"] == "export verdict BLOCKED"
        for entry in excluded
    )
    RECORD_VALIDATOR.validate(result.record)


def test_decide_license_failure_blocks_finalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(
        tmp_path, monkeypatch, _policy_spec([_contributor()], decide_exit=1)
    )
    with pytest.raises(LicensePolicyError, match="apply_failed=1"):
        _run_policy(harness, _snapshot())
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == [
        "open-request", "harvest", "export-check", "decide-license", "export-check",
    ]
    assert "clear-request" not in phases
    receipt = _receipt(attempt_dir)
    assert receipt["status"] == "blocked"
    assert receipt["counts"]["apply_failed"] == 1
    assert receipt["entries"][0]["outcome"] == "apply_failed"
    assert receipt["entries"][0]["cli_exit_code"] == 1
    rail = json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert rail[3]["phase"] == "decide-license" and rail[3]["exit_code"] == 1
    assert not (attempt_dir / "attempt_record.json").exists()


def test_final_verification_mismatch_blocks_finalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # decide-license exits 0 but the final report still shows the policy
    # verdict (decisions_apply=False sabotages the fake overlay): the
    # verification step must catch it and block finalization.
    harness = cw._Harness(
        tmp_path, monkeypatch, _policy_spec([_contributor()], decisions_apply=False)
    )
    with pytest.raises(LicensePolicyError, match="verify_failed=1"):
        _run_policy(harness, _snapshot())
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    receipt = _receipt(attempt_dir)
    assert receipt["status"] == "blocked"
    assert receipt["counts"]["verify_failed"] == 1
    entry = receipt["entries"][0]
    assert entry["outcome"] == "verify_failed"
    assert (entry["final_verdict"], entry["final_reason"]) == ("REVIEW", "LICENSE_MISSING")
    assert not (attempt_dir / "attempt_record.json").exists()
    assert not (harness.root / "attempts" / REQUEST_ID / "lessons_learned.jsonl").exists()


def test_policy_phase_skipped_when_harvest_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The with-snapshot flow runs only after harvest exit 0: a failed
    # harvest routes blocked with no discovery split, no receipt, no
    # lessons license_policy block (the record rides as today).
    harness = cw._Harness(
        tmp_path, monkeypatch, _policy_spec([_contributor()], harvest_exits=[1])
    )
    result = _run_policy(harness, _snapshot())
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == ["open-request", "harvest", "clear-request"]
    assert result.record["outcome"] == "blocked"
    assert not (result.attempt_dir / "license_policy_receipt.json").exists()
    assert not (result.attempt_dir / "license_policy.snapshot.yaml").exists()
    assert "license_policy" not in _last_lesson(result.request_dir)
    RECORD_VALIDATOR.validate(result.record)


# ------------------------------------------------- P6: absence changes nothing

def test_no_policy_path_is_unchanged_single_export_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    result = cw._run(harness, cw._criteria_request())
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == ["open-request", "harvest", "export-check", "clear-request"]
    assert not (result.attempt_dir / "license_policy_receipt.json").exists()
    assert not (result.attempt_dir / "license_policy.snapshot.yaml").exists()
    output_dir = result.attempt_dir / "harvested_datasets"
    assert not (output_dir / "export_gate_report.discovery.json").exists()
    assert "license_policy" not in _last_lesson(result.request_dir)


# ------------------------------------------------------ P2/P6: the CLI flag

def test_cli_run_validates_snapshot_before_any_invocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    bad = _write_snapshot(harness.root, _snapshot(scope="public"))
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
        "--license-policy", str(bad),
    ]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error:") and "scope" in err
    assert "Traceback" not in err and err.count("\n") == 1
    assert harness.phases() == []  # no Harvester invocation
    assert not (harness.root / "attempts").exists()  # no workspace


@pytest.mark.parametrize("decision", [[], {}], ids=["list", "mapping"])
def test_cli_run_rejects_malformed_decision_before_any_invocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys, decision
) -> None:
    # QAQC iter1 FAILURE 1 at the CLI level: an unhashable list/dict
    # decision snapshot must exit 1 with ONE bounded error line (never a
    # raw TypeError traceback), before any Harvester invocation, and must
    # not create a workspace/attempt dir.
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    bad = _write_snapshot(harness.root, _snapshot([_entry(decision=decision)]))
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
        "--license-policy", str(bad),
    ]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error:") and "decision" in err
    assert "Traceback" not in err and "TypeError" not in err
    assert err.count("\n") == 1 and len(err) <= 400
    assert harness.phases() == []  # no Harvester invocation
    assert not (harness.root / "attempts").exists()  # no workspace/attempt dir


def test_cli_run_missing_policy_file_is_a_bounded_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
        "--license-policy", str(harness.root / "absent.yaml"),
    ]) == 1
    err = capsys.readouterr().err
    assert "could not be read" in err
    assert harness.phases() == [] and not (harness.root / "attempts").exists()


def test_cli_run_threads_the_policy_through(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _policy_spec([_contributor()]))
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(cw._criteria_request()), encoding="utf-8")
    policy_path = _write_snapshot(harness.root, _snapshot())
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
        "--license-policy", str(policy_path),
    ]) == 0
    out = capsys.readouterr().out
    assert "attempt_record:" in out and "pass-to-architect" in out
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    assert (attempt_dir / "license_policy_receipt.json").exists()
    assert (attempt_dir / "attempt_record.json").exists()


# ------------------------------- P7: reference-gated real Harvester contract

@pytest.mark.skipif(
    not HARVESTER_REFERENCE.is_file(),
    reason="no harvester reference file at the CA_HARVESTER_REFERENCE path (env-overridable)",
)
def test_real_harvester_accepts_the_decide_license_argv_and_records_the_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The produced argv shape is accepted by the REAL harvester on a
    # disposable temp config/state DB (no network, no corpus): exit 0, the
    # decision row recorded, idempotent on re-issue. The follow-up read uses
    # the Harvester's own API (tests only import it; the wrapper never does).
    monkeypatch.chdir(tmp_path)
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    generated = generate_configs(cw._criteria_request(), attempt_dir, cw._llm())
    config_path = generated["config"]
    note = license_policy.decision_note(_entry(), SNAPSHOT_ID)
    first = runner.decide_license(
        HARVESTER_REFERENCE, config_path, CATEGORY, DS, "allow", REV_A, "owner", note
    )
    assert first["exit_code"] == 0, first
    second = runner.decide_license(
        HARVESTER_REFERENCE, config_path, CATEGORY, DS, "allow", REV_A, "owner", note
    )
    assert second["exit_code"] == 0  # idempotent (lock-guarded upsert)
    spec = importlib.util.spec_from_file_location("_hv_g1_ref", HARVESTER_REFERENCE)
    assert spec is not None and spec.loader is not None
    hv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hv)
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    db = hv.HarvesterStateDB(cfg["harvester"]["state_db"])
    try:
        row = db.get_license_decision(DS, CATEGORY, REV_A)
    finally:
        db.close()
    assert row is not None
    assert row["decision"] == "allow"
    assert row["decided_by"] == "owner"
    assert row["note"] == note
