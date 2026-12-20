"""DBF-G5-EVIDENCE tests — secret redaction, the frozen evidence manifest,
the quiescent backup/verify/restore pair, and the operating fences (design
DESIGN_G3_G5_FINALIZATION §3, handoff V1-V8).

OFFLINE throughout: the shared fake-harvester harness from
test_cli_wrapper.py produces genuinely sealed (G2) attempts; the evidence
layer is exercised through the Python API and the CLI. No real Harvester
invocation, no SQLite access (the state DB is a byte fixture).

Pinned here: V1 redaction on every exit path (normal run, G1 policy block,
exception, G2 replay/recovery; the distinct secret is absent from every
file under the request dir; the durable config paths in argv/record/receipt
are unchanged); V2 the exact manifest shape/artifacts/sorted inventory,
crash-left redaction on freeze, idempotent zero-write replay, tamper
refusal with the manifest never overwritten, unsealed/corrupt/missing
refusals; V3 the evidence CLI (freeze under the request lock, read-only
verify, multi-attempt, md/json, bounded one-line errors + exit 1, dispatch
before load_request); V4 the backup bundle layout/manifest/output-tree
formula, quiescent refusal matrix, source untouched; V5 the restore
round-trip and refusal matrix (failure leaves the target untouched); the
iter-3 EOL fence (a CRLF/CR/non-terminated persisted evidence or backup
manifest is refused by verify, freeze, backup and restore, before any write,
with the manifest bytes never normalized);
handoff §6 safe relative manifest paths; the no-sqlite3 AST fence; the
docs/version pins; and six copy-based falsification mutants (a)-(f) with
the pristine control green.
"""

from __future__ import annotations

import ast
import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

import test_cli_wrapper as cw  # the shared offline harness + builders
import test_license_policy as lp  # the G1 snapshot builders
from corpus_architect import __version__, cli, configgen, disposition, evidence, license_policy, lifecycle, loop, runner
from corpus_architect.configgen import redact_config_api_key
from corpus_architect.errors import CorpusArchitectError, EvidenceError, LicensePolicyError

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUEST_ID = cw.REQUEST_ID
CATEGORY = cw.CATEGORY
SECRET = "sk-G5-evidence-distinct-secret-4f7a2c"

MANIFEST_KEYS = [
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
]
BACKUP_MANIFEST_KEYS = [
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
]


# ------------------------------------------------------------------ helpers


def _llm():
    # V1: a DISTINCT secret key, so the absence witness is meaningful.
    return {"model": "env-model", "base_url": "http://127.0.0.1:9/v1", "api_key": SECRET}


def _approvals_spec():
    """A pass-to-architect scenario whose verdict approves one dataset."""
    return cw._success_spec(manifest=cw._manifest(datasets=[cw._dataset("nvidia/python-instruct")]))


def _run(harness, request=None, attempt=None, **kwargs):
    kwargs.setdefault("lifecycle", True)
    kwargs.setdefault("backoff_s", 0.0)
    return loop.run_attempt(
        request if request is not None else cw._criteria_request(),
        harness.stub,
        _llm(),
        attempt=attempt,
        **kwargs,
    )


def _sealed(tmp_path, monkeypatch, spec=None):
    harness = cw._Harness(tmp_path, monkeypatch, spec if spec is not None else _approvals_spec())
    result = _run(harness)
    return harness, result


def _make_db(attempt_dir: Path) -> bytes:
    """The Harvester state DB as a byte fixture (the fake stub has no DB)."""
    payload = b"SQLite-format-3\x00 fake harvester state db for G5 backup tests\n"
    (attempt_dir / "harvester_state.db").write_bytes(payload)
    return payload


def _config(attempt_dir: Path) -> dict:
    return yaml.safe_load((attempt_dir / "categories.yaml").read_text(encoding="utf-8"))


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha_file(path) -> str:
    return _sha(Path(path).read_bytes())


def _files(root: Path) -> dict[str, bytes]:
    return {
        file.relative_to(root).as_posix(): file.read_bytes()
        for file in sorted(Path(root).rglob("*"))
        if file.is_file()
    }


def _secret_absent(root: Path) -> bool:
    return all(SECRET.encode("utf-8") not in raw for raw in _files(root).values())


def _manifest_path(attempt_dir: Path) -> Path:
    return attempt_dir / evidence.MANIFEST_FILENAME


def _manifest(attempt_dir: Path) -> dict:
    return json.loads(_manifest_path(attempt_dir).read_text(encoding="utf-8"))


def _write_manifest(attempt_dir: Path, doc) -> None:
    # newline="\n": the persisted manifest is LF-only, and the writers here
    # must produce canonical bytes so a tamper is refused for its CONTENT,
    # never incidentally for the platform line separator (iter-3 EOL fence).
    _manifest_path(attempt_dir).write_text(
        json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def _paths(manifest: dict) -> list[str]:
    return [artifact["path"] for artifact in manifest["artifacts"]]


def _no_staging_leftovers(root: Path) -> bool:
    return not any(entry.name.startswith(".ca-") for entry in Path(root).iterdir())


def _crlf(path) -> bytes:
    """Convert an LF-only persisted manifest to CRLF IN PLACE and return the
    new bytes (the iteration-1 QAQC witness: a persisted manifest can only
    get here through a non-canonical writer, so the fence is the EOL itself).
    """
    path = Path(path)
    raw = path.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")  # the pristine fixture
    tampered = raw.replace(b"\n", b"\r\n")
    path.write_bytes(tampered)
    return tampered


def _repin_bundle_evidence(bundle: Path) -> None:
    """Rewrite ``backup_manifest.json`` so its ``files`` entry for the
    embedded evidence manifest and its ``evidence_manifest_sha256`` pin match
    the CURRENT (CRLF) bundle bytes — the exact QAQC repro: the outer pins
    are recomputed consistently, so only the manifest EOL fence can refuse."""
    path = bundle / "backup_manifest.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    rel = f"attempt-{doc['attempt']}/{evidence.MANIFEST_FILENAME}"
    raw = (bundle / rel).read_bytes()
    for entry in doc["files"]:
        if entry["path"] == rel:
            entry["sha256"] = _sha(raw)
            entry["bytes"] = len(raw)
    doc["evidence_manifest_sha256"] = _sha(raw)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def _bundle_pins_are_consistent(bundle: Path) -> None:
    """Witness: every per-file sha256/bytes and the evidence manifest pin
    still recompute from the bundle bytes (a tamper the hashes cannot see)."""
    doc = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8"))
    for entry in doc["files"]:
        raw = (bundle / entry["path"]).read_bytes()
        assert _sha(raw) == entry["sha256"], entry["path"]
        assert len(raw) == entry["bytes"], entry["path"]
    rel = f"attempt-{doc['attempt']}/{evidence.MANIFEST_FILENAME}"
    assert doc["evidence_manifest_sha256"] == _sha((bundle / rel).read_bytes())


def _prepared(tmp_path, monkeypatch, decide=False):
    """A sealed, redacted, frozen and backed-up attempt: the restore fixture."""
    harness, result = _sealed(tmp_path, monkeypatch)
    db_bytes = _make_db(result.attempt_dir)
    if decide:
        disposition.decide(result.request_dir, 1, "submit", actor="architect-agent")
    evidence.freeze_evidence(result.request_dir, 1)
    bundle = tmp_path / "bundle"
    evidence.backup_command(result.request_dir, 1, bundle)
    return harness, result, bundle, db_bytes


# ====================================================== V1: redaction (loop)


def test_redact_config_api_key_helper(tmp_path: Path) -> None:
    # missing file: no-op False; nothing created
    assert redact_config_api_key(tmp_path / "missing.yaml") is False
    assert not (tmp_path / "missing.yaml").exists()
    # a live key is redacted atomically, LF, other keys intact
    path = tmp_path / "categories.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "harvester": {
                    "state_db": "x/y/harvester_state.db",
                    "output_dir": "x/y/harvested_datasets",
                    "local_llm": {"model": "m", "base_url": "http://u", "api_key": SECRET},
                },
                "categories": {"c": {"search_query": "q"}},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    assert redact_config_api_key(path) is True
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["harvester"]["local_llm"] == {"model": "m", "base_url": "http://u", "api_key": ""}
    assert data["harvester"]["state_db"] == "x/y/harvester_state.db"
    assert data["categories"] == {"c": {"search_query": "q"}}
    assert b"\r" not in path.read_bytes()  # LF rewrite
    # already redacted: no-op False (zero write)
    before = path.read_bytes()
    assert redact_config_api_key(path) is False
    assert path.read_bytes() == before
    # unparseable: bounded refusal, never a silent pass
    path.write_text("harvester: [unclosed\n", encoding="utf-8")
    with pytest.raises(CorpusArchitectError, match="not parseable"):
        redact_config_api_key(path)


def test_redaction_normal_run_leaves_durable_config_redacted(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    cfg = _config(result.attempt_dir)
    assert cfg["harvester"]["local_llm"]["api_key"] == ""
    assert cfg["harvester"]["local_llm"]["model"] == "env-model"
    assert cfg["harvester"]["local_llm"]["base_url"] == "http://127.0.0.1:9/v1"
    assert cfg["harvester"]["state_db"].endswith("attempt-1/harvester_state.db")
    assert cfg["harvester"]["output_dir"].endswith("attempt-1/harvested_datasets")
    # the distinct secret is absent from EVERY file under the request dir
    assert _secret_absent(result.request_dir)
    # the durable config path is unchanged in the rail argv and the record
    durable = (result.attempt_dir / "categories.yaml").as_posix()
    assert result.record["generated"]["config"] == durable
    assert durable in result.record["invocation"]["argv"]
    assert any(durable in entry["argv"] for entry in result.rail)


def test_redaction_g1_policy_block_path(tmp_path, monkeypatch) -> None:
    # G1 conflict -> LicensePolicyError BEFORE any record; the finally still
    # redacts the durable config (no seal, no record).
    harness = cw._Harness(
        tmp_path,
        monkeypatch,
        lp._policy_spec([lp._contributor(verdict="BLOCKED", reason="DECISION_BLOCK")]),
    )
    snapshot_path = lp._write_snapshot(harness.root, lp._snapshot())

    policy = license_policy.load_policy_snapshot(snapshot_path)
    with pytest.raises(LicensePolicyError, match="blocked finalization"):
        loop.run_attempt(
            cw._criteria_request(), harness.stub, _llm(), backoff_s=0.0, license_policy=policy
        )
    request_dir = harness.root / "attempts" / REQUEST_ID
    attempt_dir = request_dir / "attempt-1"
    assert _config(attempt_dir)["harvester"]["local_llm"]["api_key"] == ""
    assert _secret_absent(request_dir)
    assert (attempt_dir / "license_policy_receipt.json").is_file()  # the block receipt


def test_redaction_exception_path_never_masks_original(tmp_path, monkeypatch) -> None:
    harness = cw._Harness(tmp_path, monkeypatch, _approvals_spec())
    boom = RuntimeError("boom-after-config-generation")

    def _explode(*_args, **_kwargs):
        raise boom

    monkeypatch.setattr(runner, "export_check", _explode)
    with pytest.raises(RuntimeError, match="boom-after-config-generation") as excinfo:
        _run(harness)
    assert excinfo.value is boom  # the original exception, never masked
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    assert _config(attempt_dir)["harvester"]["local_llm"]["api_key"] == ""
    assert _secret_absent(attempt_dir.parent)


def test_redaction_covers_g2_replay_and_recovery(tmp_path, monkeypatch) -> None:
    harness, first = _sealed(tmp_path, monkeypatch)
    request_dir = first.request_dir
    attempt_dir = first.attempt_dir
    # simulate a crash-left live key (a pre-G5 crash between the config
    # write and the redaction finally)
    _inject_secret(attempt_dir)
    # G2 replay: the sealed identical payload returns unchanged; the
    # finally redacts the crash-left key
    second = _run(harness)
    assert second.replayed is True
    assert _config(attempt_dir)["harvester"]["local_llm"]["api_key"] == ""
    # G2 recovery: delete the seal, crash-left the key again, re-run
    (attempt_dir / "attempt_seal.json").unlink()
    _inject_secret(attempt_dir)
    record_before = (attempt_dir / "attempt_record.json").read_bytes()
    phases_before = len(harness.phases())
    third = _run(harness)
    assert third.replayed is False
    assert (attempt_dir / "attempt_seal.json").is_file()  # re-sealed via recovery
    assert (attempt_dir / "attempt_record.json").read_bytes() == record_before
    assert len(harness.phases()) == phases_before  # no re-harvest
    assert _config(attempt_dir)["harvester"]["local_llm"]["api_key"] == ""
    assert _secret_absent(request_dir)


def _inject_secret(attempt_dir: Path) -> None:
    cfg = _config(attempt_dir)
    cfg["harvester"]["local_llm"]["api_key"] = SECRET
    (attempt_dir / "categories.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False, default_flow_style=False, allow_unicode=True),
        encoding="utf-8",
    )


# ============================================== V2: the frozen evidence manifest


def test_freeze_manifest_exact_shape_and_inventory(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    db_bytes = _make_db(result.attempt_dir)
    view = evidence.freeze_evidence(result.request_dir, 1)
    assert view["status"] == "frozen" and view["replayed"] is False
    assert view["attempt"] == 1 and view["request_id"] == REQUEST_ID
    manifest = _manifest(result.attempt_dir)
    assert list(manifest) == MANIFEST_KEYS  # exact deterministic key order
    assert manifest["schema_version"] == 1
    assert manifest["request_id"] == REQUEST_ID
    assert manifest["attempt"] == 1
    assert manifest["frozen_at"].endswith("Z")
    assert manifest["ca_version"] == __version__
    assert manifest["config_redacted"] is True
    # pins: the seal's own bytes, the record bytes, the canonical payload
    assert manifest["record_sha256"] == _sha_file(result.attempt_dir / "attempt_record.json")
    assert manifest["seal_sha256"] == _sha_file(result.attempt_dir / "attempt_seal.json")
    seal = json.loads((result.attempt_dir / "attempt_seal.json").read_text(encoding="utf-8"))
    assert manifest["payload_sha256"] == seal["payload_sha256"]
    # the exact expected inventory, sorted request-dir-relative posix paths;
    # the mutable request-level records ride ONLY as attempt-scoped snapshots
    assert _paths(manifest) == sorted(
        [
            "attempt-1/attempt_record.json",
            "attempt-1/attempt_seal.json",
            "attempt-1/categories.yaml",
            "attempt-1/invocations.json",
            "attempt-1/request.json",
            "attempt-1/qaqc_protocol.md",
            "attempt-1/harvested_datasets/harvest_manifest.json",
            "attempt-1/harvested_datasets/export_gate_report.json",
            "attempt-1/evidence_snapshot/request_status.json",
            "attempt-1/evidence_snapshot/lessons_learned.jsonl",
        ]
    )
    assert "request_status.json" not in _paths(manifest)
    assert "lessons_learned.jsonl" not in _paths(manifest)
    # the snapshots are byte-exact copies of the live records at the freeze
    assert (result.attempt_dir / "evidence_snapshot" / "request_status.json").read_bytes() == (
        result.request_dir / "request_status.json"
    ).read_bytes()
    assert (result.attempt_dir / "evidence_snapshot" / "lessons_learned.jsonl").read_bytes() == (
        result.request_dir / "lessons_learned.jsonl"
    ).read_bytes()
    for artifact in manifest["artifacts"]:
        raw = (result.request_dir / artifact["path"]).read_bytes()
        assert artifact["bytes"] == len(raw)
        assert artifact["sha256"] == _sha(raw)
    # the manifest never hashes itself; LF only
    assert f"attempt-1/{evidence.MANIFEST_FILENAME}" not in _paths(manifest)
    assert b"\r" not in _manifest_path(result.attempt_dir).read_bytes()
    assert db_bytes  # the DB fixture is NOT an evidence artifact (backup-only)


def test_freeze_includes_license_policy_and_disposition_artifacts(
    tmp_path, monkeypatch
) -> None:

    # G1 applied: receipt + frozen snapshot ride the manifest
    harness = cw._Harness(
        tmp_path, monkeypatch, lp._policy_spec([lp._contributor()])
    )
    snapshot_path = lp._write_snapshot(harness.root, lp._snapshot())
    policy = license_policy.load_policy_snapshot(snapshot_path)
    first = loop.run_attempt(
        cw._criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        license_policy=policy, lifecycle=True,
    )
    evidence.freeze_evidence(first.request_dir, 1)
    paths = set(_paths(_manifest(first.attempt_dir)))
    assert "attempt-1/license_policy_receipt.json" in paths
    assert "attempt-1/license_policy.snapshot.yaml" in paths
    # G3 disposition: decision + ack + the outbox envelope ride the manifest
    disposition.decide(first.request_dir, 1, "submit", actor="architect-agent")
    evidence.freeze_evidence(first.request_dir, 1)  # refresh: the set grew
    paths = set(_paths(_manifest(first.attempt_dir)))
    assert "attempt-1/architect_decision.json" in paths
    assert "attempt-1/architect_decision.ack.json" in paths
    assert f"dispositions/DISP-{REQUEST_ID}-attempt-1.json" in paths


def test_freeze_redacts_crash_left_live_key(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _inject_secret(result.attempt_dir)  # the crash-left live key
    view = evidence.freeze_evidence(result.request_dir, 1)
    assert view["status"] == "frozen"
    cfg = _config(result.attempt_dir)
    assert cfg["harvester"]["local_llm"]["api_key"] == ""
    assert cfg["harvester"]["local_llm"]["model"] == "env-model"
    # the manifest records the REDACTED config's hash
    manifest = _manifest(result.attempt_dir)
    config_entry = next(
        a for a in manifest["artifacts"] if a["path"] == "attempt-1/categories.yaml"
    )
    assert config_entry["sha256"] == _sha_file(result.attempt_dir / "categories.yaml")
    assert _secret_absent(result.request_dir)


def test_freeze_unparseable_config_refused(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    (result.attempt_dir / "categories.yaml").write_text("harvester: [unclosed\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="redact"):
        evidence.freeze_evidence(result.request_dir, 1)
    assert not _manifest_path(result.attempt_dir).exists()  # nothing frozen


def test_freeze_unsealed_attempt_refused(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    (result.attempt_dir / "attempt_seal.json").unlink()
    with pytest.raises(EvidenceError, match="not sealed"):
        evidence.freeze_evidence(result.request_dir, 1)
    assert not _manifest_path(result.attempt_dir).exists()


def test_freeze_refuses_missing_dirs_and_bad_attempt(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    with pytest.raises(EvidenceError, match="not found"):
        evidence.freeze_evidence(tmp_path / "missing", 1)
    with pytest.raises(EvidenceError, match="attempt dir not found"):
        evidence.freeze_evidence(result.request_dir, 9)
    with pytest.raises(EvidenceError, match="exact int"):
        evidence.freeze_evidence(result.request_dir, 0)


@pytest.mark.parametrize(
    "victim",
    ["attempt_record.json", "attempt_seal.json", "categories.yaml"],
)
def test_freeze_refuses_corrupt_and_missing_sealed_material(
    tmp_path, monkeypatch, victim
) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    path = result.attempt_dir / victim
    if victim == "attempt_seal.json":
        path.write_text("{corrupt\n", encoding="utf-8")  # corrupt seal
    elif victim == "attempt_record.json":
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")  # tampered record (seal pin mismatch)
    else:
        path.unlink()  # missing required/optional-but-listed artifact
    with pytest.raises(EvidenceError):
        evidence.freeze_evidence(result.request_dir, 1)
    assert not _manifest_path(result.attempt_dir).exists()


def test_freeze_idempotent_zero_write_replay(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    first = evidence.freeze_evidence(result.request_dir, 1)
    assert first["replayed"] is False
    before = _manifest_path(result.attempt_dir).read_bytes()
    second = evidence.freeze_evidence(result.request_dir, 1)
    assert second["replayed"] is True
    assert second["record_sha256"] == first["record_sha256"]
    assert _manifest_path(result.attempt_dir).read_bytes() == before  # zero write
    assert not _manifest_path(result.attempt_dir).with_name(
        evidence.MANIFEST_FILENAME + ".tmp"
    ).exists()


def test_freeze_tampered_artifact_never_overwrites_manifest(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    before = _manifest_path(result.attempt_dir).read_bytes()
    (result.attempt_dir / "request.json").write_bytes(b'{"tampered": true}\n')
    with pytest.raises(EvidenceError, match="changed since the freeze"):
        evidence.freeze_evidence(result.request_dir, 1)
    assert _manifest_path(result.attempt_dir).read_bytes() == before  # never overwritten


def test_freeze_corrupt_manifest_never_overwritten(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    _manifest_path(result.attempt_dir).write_bytes(b"not json\n")
    with pytest.raises(EvidenceError, match="not valid"):
        evidence.freeze_evidence(result.request_dir, 1)
    assert _manifest_path(result.attempt_dir).read_bytes() == b"not json\n"


def test_freeze_pin_mismatch_never_overwritten(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest = _manifest(result.attempt_dir)
    manifest["record_sha256"] = "0" * 64  # a forged pin
    _write_manifest(result.attempt_dir, manifest)
    before = _manifest_path(result.attempt_dir).read_bytes()
    with pytest.raises(EvidenceError, match="record_sha256"):
        evidence.freeze_evidence(result.request_dir, 1)
    assert _manifest_path(result.attempt_dir).read_bytes() == before


# ---------------------------------------------------------- verify (read-only)


def test_verify_passes_read_only_and_lock_free(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    before = _files(result.request_dir)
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
    out = evidence.evidence_command(result.request_dir, 1, verify=True, fmt="json")
    view = json.loads(out)["results"][0]
    assert view["status"] == "verified" and view["replayed"] is False
    assert view["artifact_count"] == len(_manifest(result.attempt_dir)["artifacts"])
    assert acquired == []  # verify takes NO lock
    assert _files(result.request_dir) == before  # writes nothing


def test_verify_rejects_a_tampered_artifact(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    (result.attempt_dir / "request.json").write_bytes(b'{"tampered": true}\n')
    with pytest.raises(EvidenceError, match="changed since the freeze"):
        evidence.verify_evidence(result.request_dir, 1)


def test_verify_rejects_a_missing_artifact(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    (result.attempt_dir / "request.json").unlink()
    with pytest.raises(EvidenceError, match="missing"):
        evidence.verify_evidence(result.request_dir, 1)


def test_verify_requires_an_existing_manifest(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    with pytest.raises(EvidenceError, match="evidence"):
        evidence.verify_evidence(result.request_dir, 1)


def test_verify_rejects_stale_corrupt_and_malformed_manifests(
    tmp_path, monkeypatch
) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    request_dir, attempt_dir = result.request_dir, result.attempt_dir
    # stale: a disposition appeared after the freeze -> verify refuses
    evidence.freeze_evidence(request_dir, 1)
    disposition.decide(request_dir, 1, "submit", actor="architect-agent")
    with pytest.raises(EvidenceError, match="stale"):
        evidence.verify_evidence(request_dir, 1)
    evidence.freeze_evidence(request_dir, 1)  # refresh, then it verifies
    assert evidence.verify_evidence(request_dir, 1)["status"] == "verified"
    pristine = json.loads(_manifest_path(attempt_dir).read_text(encoding="utf-8"))

    def _tamper(**overrides):
        doc = json.loads(json.dumps(pristine))
        doc.update(overrides)
        _write_manifest(attempt_dir, doc)

    # malformed: an unknown manifest key
    _tamper(extra_key=True)
    with pytest.raises(EvidenceError, match="unknown key"):
        evidence.verify_evidence(request_dir, 1)
    # malformed: a bad type on config_redacted
    _tamper(config_redacted="yes")
    with pytest.raises(EvidenceError, match="config_redacted"):
        evidence.verify_evidence(request_dir, 1)
    # malformed: a bad type on a pin
    _tamper(record_sha256=True)
    with pytest.raises(EvidenceError, match="record_sha256"):
        evidence.verify_evidence(request_dir, 1)
    # tampered pin: a forged record_sha256
    _tamper(record_sha256="0" * 64)
    with pytest.raises(EvidenceError, match="record_sha256"):
        evidence.verify_evidence(request_dir, 1)


# ============================ EOL fence: persisted manifests are LF-only (iter 3)


def test_verify_rejects_a_crlf_evidence_manifest(tmp_path, monkeypatch, capsys) -> None:
    """The iteration-1 QAQC finding, fixed: a CRLF evidence manifest is a
    bounded refusal for ``--verify``, the manifest bytes stay untouched (the
    verify path is read-only) and the CLI exits 1 on one bounded error line."""
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest_path = _manifest_path(result.attempt_dir)
    tampered = _crlf(manifest_path)
    assert b"\r\n" in tampered  # a genuine CRLF witness
    before = _files(result.request_dir)
    with pytest.raises(EvidenceError, match="LF line endings") as excinfo:
        evidence.verify_evidence(result.request_dir, 1)
    message = str(excinfo.value)
    assert "CR" in message and "\n" not in message and len(message) <= 400
    assert manifest_path.read_bytes() == tampered  # never rewritten
    assert _files(result.request_dir) == before  # read-only: nothing written
    # the CLI surface: exit 1, a single bounded "error:" line
    assert (
        cli.main(
            [
                "evidence",
                "--request-dir",
                str(result.request_dir),
                "--attempt",
                "1",
                "--verify",
            ]
        )
        == 1
    )
    line = capsys.readouterr().err.strip()
    assert line.startswith("error: ") and "\n" not in line and len(line) <= 410
    assert "LF line endings" in line
    assert _files(result.request_dir) == before  # the CLI refused too, unwritten
    # the LF bytes verify again (the fence is the EOL, not the content)
    manifest_path.write_bytes(tampered.replace(b"\r\n", b"\n"))
    assert evidence.verify_evidence(result.request_dir, 1)["status"] == "verified"


@pytest.mark.parametrize(
    "mutate, match",
    [
        # every newline becomes CRLF
        (lambda p: p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n")), "LF line endings"),
        # a single mixed CRLF terminator inside an otherwise LF document
        (lambda p: p.write_bytes(p.read_bytes().replace(b"{\n", b"{\r\n", 1)), "LF line endings"),
        # a lone CR (no LF at all)
        (lambda p: p.write_bytes(p.read_bytes().replace(b"\n", b"\r")), "LF line endings"),
        # LF content, but no final LF terminator
        (lambda p: p.write_bytes(p.read_bytes()[:-1]), "final LF"),
    ],
)
def test_verify_refuses_every_non_lf_manifest_shape(tmp_path, monkeypatch, mutate, match) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest_path = _manifest_path(result.attempt_dir)
    pristine = manifest_path.read_bytes()
    mutate(manifest_path)
    tampered = manifest_path.read_bytes()
    with pytest.raises(EvidenceError, match=match):
        evidence.verify_evidence(result.request_dir, 1)
    with pytest.raises(EvidenceError, match=match):
        evidence.freeze_evidence(result.request_dir, 1)
    assert manifest_path.read_bytes() == tampered  # never normalized/overwritten
    # an intact LF manifest of the same document still verifies
    manifest_path.write_bytes(pristine)
    assert evidence.verify_evidence(result.request_dir, 1)["status"] == "verified"


def test_freeze_refuses_to_replay_a_crlf_manifest(tmp_path, monkeypatch) -> None:
    """A CRLF manifest is not an idempotent replay: freeze refuses it as a
    bounded error and NEVER overwrites (or normalizes) the persisted bytes."""
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest_path = _manifest_path(result.attempt_dir)
    tampered = _crlf(manifest_path)
    before = _files(result.request_dir)
    with pytest.raises(EvidenceError, match="LF line endings") as excinfo:
        evidence.freeze_evidence(result.request_dir, 1)
    message = str(excinfo.value)
    assert "CR" in message and "\n" not in message and len(message) <= 400
    assert manifest_path.read_bytes() == tampered
    assert _files(result.request_dir) == before  # zero writes anywhere
    assert not manifest_path.with_name(evidence.MANIFEST_FILENAME + ".tmp").exists()


def test_backup_refuses_a_crlf_evidence_manifest(tmp_path, monkeypatch) -> None:
    """Backup verifies the frozen evidence manifest through the same fence,
    before any bundle staging."""
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest_path = _manifest_path(result.attempt_dir)
    tampered = _crlf(manifest_path)
    bundle = tmp_path / "bundle"
    with pytest.raises(EvidenceError, match="LF line endings"):
        evidence.backup_command(result.request_dir, 1, bundle)
    assert not bundle.exists()
    assert manifest_path.read_bytes() == tampered
    assert _no_staging_leftovers(tmp_path)


# --------------------------------------------- multi-attempt + the CLI surface


def test_evidence_all_sealed_attempts_and_none(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    second = _run(
        harness,
        attempt=2,
        actor="qa-operator",
        authorize_attempt="second attempt for the G5 evidence tests",
    )
    assert second.record["attempt"] == 2
    out = evidence.evidence_command(result.request_dir, fmt="json")
    views = json.loads(out)["results"]
    assert [view["attempt"] for view in views] == [1, 2]  # sorted
    assert all(view["status"] == "frozen" for view in views)
    for number in (1, 2):
        assert (result.request_dir / f"attempt-{number}" / evidence.MANIFEST_FILENAME).is_file()
    # no sealed attempts under a fresh dir: bounded error
    empty = tmp_path / "attempts-empty"
    empty.mkdir()
    with pytest.raises(EvidenceError, match="no sealed attempts"):
        evidence.evidence_command(empty)


def test_evidence_cli_surface_before_load_request(tmp_path, monkeypatch, capsys) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    request_dir = result.request_dir
    # md
    assert cli.main(["evidence", "--request-dir", str(request_dir), "--attempt", "1"]) == 0
    md = capsys.readouterr().out
    assert "evidence: attempt 1 frozen" in md
    assert "config_redacted: true" in md
    # json (the exact result shape)
    assert (
        cli.main(["evidence", "--request-dir", str(request_dir), "--attempt", "1", "--verify", "--format", "json"])
        == 0
    )
    view = json.loads(capsys.readouterr().out)["results"][0]
    assert list(view) == [
        "attempt", "status", "replayed", "request_id", "manifest_path",
        "record_sha256", "seal_sha256", "artifact_count", "config_redacted",
    ]
    assert view["status"] == "verified"
    # freeze runs under the request lock (the spy sees the request dir)
    # every failure: ONE bounded error line + exit 1
    assert cli.main(["evidence", "--request-dir", str(request_dir), "--attempt", "9"]) == 1
    err = capsys.readouterr().err
    line = err.strip()
    assert line.startswith("error: ")
    assert "\n" not in line
    assert len(line) <= 410  # "error: " + the 400-char bounded message


def test_evidence_freeze_takes_the_request_lock(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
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
    evidence.evidence_command(result.request_dir, 1)  # freeze
    assert acquired == [result.request_dir]


# ================================================================ V4: backup


def test_backup_full_flow_bundle_and_manifest(tmp_path, monkeypatch, capsys) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    db_bytes = _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    request_files = _files(result.request_dir)
    bundle = tmp_path / "bundle"
    assert cli.main(
        ["backup", "--request-dir", str(result.request_dir), "--attempt", "1", "--out", str(bundle), "--format", "json"]
    ) == 0
    view = json.loads(capsys.readouterr().out)
    assert set(view) == {
        "bundle", "request_id", "attempt", "files_copied", "state_db_sha256",
        "output_tree_sha256", "record_sha256", "seal_sha256", "payload_sha256",
        "evidence_manifest_sha256",
    }
    assert view["attempt"] == 1 and view["request_id"] == REQUEST_ID
    # the source attempt/request dirs are byte-unchanged
    assert _files(result.request_dir) == request_files
    # bundle layout: byte-identical copies of everything pinned
    files = _files(bundle)
    assert files["attempt-1/harvester_state.db"] == db_bytes
    for rel, raw in _files(result.attempt_dir / "harvested_datasets").items():
        assert files[f"attempt-1/harvested_datasets/{rel}"] == raw
    assert files["attempt-1/evidence_manifest.json"] == (
        result.attempt_dir / evidence.MANIFEST_FILENAME
    ).read_bytes()
    for artifact in _manifest(result.attempt_dir)["artifacts"]:
        assert files[artifact["path"]] == (result.request_dir / artifact["path"]).read_bytes()
    # the backup manifest: exact fields, sorted files, every pin recomputable
    doc = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8"))
    assert list(doc) == BACKUP_MANIFEST_KEYS
    assert doc["schema_version"] == 1
    assert doc["kind"] == "corpus-architect-backup"
    assert doc["request_id"] == REQUEST_ID and doc["attempt"] == 1
    assert doc["harvester_lock_absent"] is True
    assert doc["created_at"].endswith("Z") and doc["ca_version"] == __version__
    assert [entry["path"] for entry in doc["files"]] == sorted(
        entry["path"] for entry in doc["files"]
    )
    assert set(entry["path"] for entry in doc["files"]) == set(files) - {"backup_manifest.json"}
    for entry in doc["files"]:
        raw = (bundle / entry["path"]).read_bytes()
        assert entry["bytes"] == len(raw) and entry["sha256"] == _sha(raw)
    assert doc["state_db_sha256"] == _sha(db_bytes)
    assert doc["evidence_manifest_sha256"] == _sha_file(bundle / "attempt-1/evidence_manifest.json")
    # the output_tree formula: sha256 over sorted "<rel>\t<sha>\n" lines
    lines = sorted(
        f"{entry['path']}\t{entry['sha256']}\n"
        for entry in doc["files"]
        if entry["path"].startswith("attempt-1/harvested_datasets/")
    )
    assert doc["output_tree_sha256"] == _sha("".join(lines).encode("utf-8"))
    assert view["state_db_sha256"] == doc["state_db_sha256"]
    assert view["output_tree_sha256"] == doc["output_tree_sha256"]
    assert view["files_copied"] == len(doc["files"])
    assert _no_staging_leftovers(tmp_path)


def test_backup_accepts_an_existing_empty_out_dir(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    out = tmp_path / "bundle"
    out.mkdir()
    evidence.backup_command(result.request_dir, 1, out)
    assert (out / "backup_manifest.json").is_file()


@pytest.mark.parametrize(
    "setup, match",
    [
        (lambda rd, ad: None, "run 'corpus-architect evidence"),  # no manifest
        (
            lambda rd, ad: (ad / "request.json").write_bytes(b"{}\n"),
            "changed since the freeze",
        ),  # tampered artifact
        (
            lambda rd, ad: (ad / "attempt_seal.json").unlink(),
            "not sealed",
        ),  # unsealed
    ],
)
def test_backup_refuses_without_valid_current_evidence(
    tmp_path, monkeypatch, setup, match
) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    if match != "run 'corpus-architect evidence":
        evidence.freeze_evidence(result.request_dir, 1)
    setup(result.request_dir, result.attempt_dir)
    out = tmp_path / "bundle"
    with pytest.raises(EvidenceError, match=match):
        evidence.backup_command(result.request_dir, 1, out)
    assert not out.exists()
    assert _no_staging_leftovers(tmp_path)


def test_backup_refuses_stale_evidence(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    disposition.decide(result.request_dir, 1, "submit", actor="architect-agent")
    with pytest.raises(EvidenceError, match="stale"):
        evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")


def test_backup_refuses_when_the_harvester_run_lock_is_present(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    state_db = result.attempt_dir / "harvester_state.db"
    lock = Path(str(state_db) + ".lock")
    lock.write_text("held\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="stop the harvester"):
        evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()
    lock.unlink()
    evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")  # now it works
    assert (tmp_path / "bundle" / "backup_manifest.json").is_file()


def test_backup_refuses_missing_db_and_output_generation(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    # no DB fixture: the config state_db does not resolve either
    with pytest.raises(EvidenceError, match="state DB not found"):
        evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")
    _make_db(result.attempt_dir)
    # DB present but the output generation was deleted
    shutil.rmtree(result.attempt_dir / "harvested_datasets")
    with pytest.raises(EvidenceError):
        evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()


@pytest.mark.parametrize("occupant", ["file", "non-empty-dir"])
def test_backup_refuses_a_non_empty_or_file_out(tmp_path, monkeypatch, occupant) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    out = tmp_path / "bundle"
    if occupant == "file":
        out.write_text("occupied\n", encoding="utf-8")
    else:
        out.mkdir()
        (out / "keep.txt").write_text("occupied\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="--out"):
        evidence.backup_command(result.request_dir, 1, out)
    assert out.is_file() or any(out.iterdir())  # untouched


def test_backup_refused_while_request_lock_held(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    with lifecycle.request_lock(result.request_dir):
        with pytest.raises(CorpusArchitectError, match="request busy"):
            evidence.backup_command(
                result.request_dir, 1, tmp_path / "bundle", lock_timeout_s=0.3
            )
    assert not (tmp_path / "bundle").exists()


def test_backup_runs_under_the_request_lock(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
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
    evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")
    assert acquired == [result.request_dir]


def test_backup_cli_bounded_error(tmp_path, monkeypatch, capsys) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    lock = Path(str(result.attempt_dir / "harvester_state.db") + ".lock")
    lock.write_text("held\n", encoding="utf-8")
    code = cli.main(
        ["backup", "--request-dir", str(result.request_dir), "--attempt", "1", "--out", str(tmp_path / "b")]
    )
    assert code == 1
    line = capsys.readouterr().err.strip()
    assert line.startswith("error: ") and "\n" not in line and len(line) <= 410


# ================================================================ V5: restore


def test_restore_round_trip_byte_identical(tmp_path, monkeypatch, capsys) -> None:
    harness, result, bundle, db_bytes = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    assert (
        cli.main(["restore", "--backup", str(bundle), "--target", str(target), "--format", "json"])
        == 0
    )
    view = json.loads(capsys.readouterr().out)
    assert view["restored"] is True
    assert view["files_restored"] == len(_files(bundle)) - 1  # minus the backup manifest
    assert view["target"] == target.as_posix()
    # every restored file is byte-identical to the bundle; the restored
    # target additionally carries the generated operational config
    bundle_files = _files(bundle)
    restored = _files(target)
    assert set(restored) == (set(bundle_files) - {"backup_manifest.json"}) | {
        "attempt-1/restored_operational_config.yaml"
    }
    for rel, raw in bundle_files.items():
        if rel == "backup_manifest.json":
            continue
        assert restored[rel] == raw
    # the DB and the output generation equal the ORIGINAL attempt's
    assert restored["attempt-1/harvester_state.db"] == db_bytes
    for rel, raw in _files(result.attempt_dir / "harvested_datasets").items():
        assert restored[f"attempt-1/harvested_datasets/{rel}"] == raw
    # the restored frozen evidence verifies in place
    assert evidence.verify_evidence(target, 1)["status"] == "verified"
    assert evidence.evidence_command(target, 1, verify=True, fmt="md")
    assert _no_staging_leftovers(tmp_path)


def test_restore_accepts_an_existing_empty_target(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    target.mkdir()
    evidence.restore_command(bundle, target)
    assert (target / "backup_manifest.json").exists() is False
    assert (target / "attempt-1" / "attempt_seal.json").is_file()
    # the operational config is generated for an existing empty target too
    assert (target / "attempt-1" / "restored_operational_config.yaml").is_file()


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda b: (b / "backup_manifest.json").unlink(), "backup manifest not found"),
        (lambda b: (b / "backup_manifest.json").write_bytes(b"nope\n"), "not valid"),
        (lambda b: _patch_backup_manifest(b, {"kind": "other"}), "kind"),
        (lambda b: _patch_backup_manifest(b, {"state_db_sha256": "0" * 64}), "state_db_sha256"),
        (lambda b: _patch_backup_manifest(b, {"output_tree_sha256": "0" * 64}), "output_tree_sha256"),
        (lambda b: _patch_backup_manifest(b, {"evidence_manifest_sha256": "0" * 64}), "evidence_manifest_sha256"),
        (lambda b: _patch_backup_manifest(b, {"record_sha256": "0" * 64}), "record_sha256"),
        (lambda b: _patch_backup_manifest(b, {"payload_sha256": "0" * 64}), "payload_sha256"),
        (lambda b: _patch_backup_manifest(b, {"seal_sha256": "0" * 64}), "seal_sha256"),
    ],
)
def test_restore_refuses_bad_manifests_and_pins(tmp_path, monkeypatch, mutate, match) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    mutate(bundle)
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError, match=match):
        evidence.restore_command(bundle, target)
    assert not target.exists()  # untouched
    assert _no_staging_leftovers(tmp_path)


def _patch_backup_manifest(bundle: Path, overrides: dict) -> None:
    path = bundle / "backup_manifest.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc.update(overrides)
    # newline="\n": a pinned-manifest tamper must be refused for its CONTENT
    # (the pin), never incidentally for the platform line separator.
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def test_restore_refuses_a_tampered_bundle_file(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    # a NON-pinned output-generation file: the per-file sha256/bytes check
    # is the only line of defense (the mutant (e) pin).
    victim = bundle / "attempt-1" / "harvested_datasets" / CATEGORY / "staging" / "sample.jsonl"
    assert victim.is_file()
    victim.write_bytes(b'{"tampered": true}\n')
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError, match="recorded sha256/bytes"):
        evidence.restore_command(bundle, target)
    assert not target.exists()
    assert _no_staging_leftovers(tmp_path)


def test_restore_refuses_missing_and_extra_bundle_files(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    victim = bundle / "attempt-1" / "qaqc_protocol.md"
    victim_raw = victim.read_bytes()
    victim.unlink()
    with pytest.raises(EvidenceError, match="missing file"):
        evidence.restore_command(bundle, tmp_path / "t1")
    victim.write_bytes(victim_raw)  # restore the bundle, then add an extra file
    (bundle / "extra.txt").write_text("extra\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="extra file"):
        evidence.restore_command(bundle, tmp_path / "t2")
    assert not (tmp_path / "t1").exists() and not (tmp_path / "t2").exists()


def test_restore_refuses_a_non_empty_or_file_target(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "keep.txt").write_text("keep\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="not empty"):
        evidence.restore_command(bundle, occupied)
    assert (occupied / "keep.txt").read_text(encoding="utf-8") == "keep\n"
    as_file = tmp_path / "as-file"
    as_file.write_text("x\n", encoding="utf-8")
    with pytest.raises(EvidenceError, match="not a directory"):
        evidence.restore_command(bundle, as_file)
    assert as_file.read_text(encoding="utf-8") == "x\n"


def test_restore_cli_bounded_error_and_md(tmp_path, monkeypatch, capsys) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    (bundle / "backup_manifest.json").write_bytes(b"nope\n")
    assert cli.main(["restore", "--backup", str(bundle), "--target", str(tmp_path / "t")]) == 1
    line = capsys.readouterr().err.strip()
    assert line.startswith("error: ") and "\n" not in line and len(line) <= 410
    # md summary on the healthy bundle
    harness2, result2, bundle2, _ = _prepared(tmp_path / "second", monkeypatch)
    out = evidence.restore_command(bundle2, tmp_path / "second" / "restored", fmt="md")
    assert "restored: true" in out
    assert f"attempt: {1}" in out


# -------------------------------- EOL fence: restore refuses CRLF manifests (iter 3)


def test_restore_rejects_a_crlf_backup_manifest(tmp_path, monkeypatch, capsys) -> None:
    """The iteration-1 QAQC finding, fixed: a CRLF ``backup_manifest.json``
    is refused before any write; the bundle stays byte-identical, the target
    stays absent and no staging temp is left behind."""
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    manifest_path = bundle / "backup_manifest.json"
    tampered = _crlf(manifest_path)
    before = _files(bundle)
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError, match="LF line endings") as excinfo:
        evidence.restore_command(bundle, target)
    message = str(excinfo.value)
    assert "CR" in message and "\n" not in message and len(message) <= 400
    assert not target.exists()
    assert _files(bundle) == before  # read-only pass: the bundle is untouched
    assert _no_staging_leftovers(tmp_path)
    # the CLI surface: exit 1, one bounded error line
    assert cli.main(["restore", "--backup", str(bundle), "--target", str(tmp_path / "t")]) == 1
    line = capsys.readouterr().err.strip()
    assert line.startswith("error: ") and "\n" not in line and len(line) <= 410
    assert "LF line endings" in line
    assert not (tmp_path / "t").exists()
    # the LF bytes restore again (the fence is the EOL, not the content)
    manifest_path.write_bytes(tampered.replace(b"\r\n", b"\n"))
    assert evidence.restore_command(bundle, target)
    assert (target / "attempt-1" / "attempt_seal.json").is_file()
    assert _no_staging_leftovers(tmp_path)


def test_restore_rejects_a_crlf_embedded_manifest_with_consistent_pins(
    tmp_path, monkeypatch
) -> None:
    """The exact QAQC repro: the embedded ``evidence_manifest.json`` is
    converted to CRLF and the OUTER backup manifest per-file sha256/bytes and
    ``evidence_manifest_sha256`` are recomputed consistently, so every hash
    still matches — restore must still refuse on the LF-only fence alone."""
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    victim = bundle / "attempt-1" / evidence.MANIFEST_FILENAME
    tampered = _crlf(victim)
    _repin_bundle_evidence(bundle)
    _bundle_pins_are_consistent(bundle)  # the hashes see nothing wrong
    pristine_backup = _files(bundle)
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError, match="LF line endings") as excinfo:
        evidence.restore_command(bundle, target)
    message = str(excinfo.value)
    assert "CR" in message and "\n" not in message and len(message) <= 400
    assert not target.exists()  # untouched: the refusal happens before any write
    assert _files(bundle) == pristine_backup
    assert _no_staging_leftovers(tmp_path)
    # with the embedded manifest back on LF bytes (and the outer pins back in
    # step with them) the very same bundle restores
    victim.write_bytes(tampered.replace(b"\r\n", b"\n"))
    _repin_bundle_evidence(bundle)
    assert evidence.restore_command(bundle, target)
    assert (target / evidence.BACKUP_MANIFEST_FILENAME).exists() is False
    assert (target / "attempt-1" / evidence.MANIFEST_FILENAME).read_bytes() == (
        tampered.replace(b"\r\n", b"\n")
    )
    assert evidence.verify_evidence(target, 1)["status"] == "verified"
    assert _no_staging_leftovers(tmp_path)


# ================================= handoff §6: safe relative manifest paths


@pytest.mark.parametrize(
    "evil",
    ["../evil.txt", "/abs/evil.txt", "C:/evil.txt", "a\\b.txt", "a/./b.txt", "a/../b.txt", "a//b.txt"],
)
def test_restore_refuses_unsafe_manifest_paths(tmp_path, monkeypatch, evil) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    doc = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8"))
    entry = dict(doc["files"][0])
    entry["path"] = evil
    doc["files"] = [entry]
    (bundle / "backup_manifest.json").write_text(
        json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError):  # bounded, before any write
        evidence.restore_command(bundle, target)
    assert not target.exists()
    assert not (tmp_path / "evil.txt").exists()


def test_evidence_and_backup_refuse_unsafe_artifact_paths(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    manifest = _manifest(result.attempt_dir)
    manifest["artifacts"][0]["path"] = "../evil.txt"
    _write_manifest(result.attempt_dir, manifest)
    with pytest.raises(EvidenceError):
        evidence.verify_evidence(result.request_dir, 1)
    with pytest.raises(EvidenceError):
        evidence.freeze_evidence(result.request_dir, 1)  # never overwritten
    with pytest.raises(EvidenceError):
        evidence.backup_command(result.request_dir, 1, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()
    assert not (tmp_path / "evil.txt").exists()


# ================================================ fences: module/docs/version


def test_evidence_module_never_imports_sqlite3() -> None:
    source = (REPO_ROOT / "corpus_architect" / "evidence.py").read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            assert all(
                alias.name != "sqlite3" and not alias.name.startswith("sqlite3.")
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "sqlite3" and not (node.module or "").startswith("sqlite3.")
    assert "sqlite3" not in source  # no reference at all: byte-copy only


def test_operating_doc_and_version_pins() -> None:
    doc = (REPO_ROOT / "docs" / "OPERATING_EVIDENCE_ROLLBACK.md").read_text(encoding="utf-8")
    for phrase in (
        ".request.lock",
        "state_db>.lock",
        "seal",
        "redact",
        "evidence",
        "backup",
        "restore",
        "private-internal",
        "rollback",
        "evidence_snapshot",
        "restored_operational_config.yaml",
        "preflight_restored_config",
    ):
        assert phrase in doc
    assert "\r" not in doc
    assert __version__ == "0.12.0"
    with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
        assert tomllib.load(fh)["project"]["version"] == "0.12.0" == __version__
    proc = subprocess.run(
        [sys.executable, "-m", "corpus_architect", "--version"],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "corpus-architect 0.12.0" in proc.stdout


# ============ DBF-G5-REMEDIATION: attempt-scoped snapshots (R1/R2)


def _snapshot_dir(attempt_dir: Path) -> Path:
    return attempt_dir / evidence.SNAPSHOT_DIRNAME


def test_first_freeze_snapshot_inventory_is_exact(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    status_before = (result.request_dir / "request_status.json").read_bytes()
    lessons_before = (result.request_dir / "lessons_learned.jsonl").read_bytes()
    evidence.freeze_evidence(result.request_dir, 1)
    snap = _snapshot_dir(result.attempt_dir)
    # the exact snapshot inventory: byte-exact copies of the live records
    assert (snap / "request_status.json").read_bytes() == status_before
    assert (snap / "lessons_learned.jsonl").read_bytes() == lessons_before
    # tombstone_reconciliation.json is optional: snapshotted only when present
    if (result.request_dir / "tombstone_reconciliation.json").is_file():
        assert "attempt-1/evidence_snapshot/tombstone_reconciliation.json" in _paths(
            _manifest(result.attempt_dir)
        )
    else:
        assert not (snap / "tombstone_reconciliation.json").exists()
        assert "attempt-1/evidence_snapshot/tombstone_reconciliation.json" not in _paths(
            _manifest(result.attempt_dir)
        )


def test_refresh_for_disposition_never_adds_or_rewrites_snapshots(
    tmp_path, monkeypatch
) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    evidence.freeze_evidence(result.request_dir, 1)
    snap = _snapshot_dir(result.attempt_dir)
    before = _files(snap)
    mtimes = {p.name: p.stat().st_mtime_ns for p in snap.iterdir()}
    manifest_before = _manifest_path(result.attempt_dir).read_bytes()
    disposition.decide(result.request_dir, 1, "submit", actor="architect-agent")
    view = evidence.freeze_evidence(result.request_dir, 1)  # refresh: the set grew
    assert view["replayed"] is False
    assert _manifest_path(result.attempt_dir).read_bytes() != manifest_before
    assert _files(snap) == before  # no snapshot added or rewritten
    assert {p.name: p.stat().st_mtime_ns for p in snap.iterdir()} == mtimes
    # a newly appeared live request-level record is NOT snapshotted on refresh
    (result.request_dir / "tombstone_reconciliation.json").write_text(
        json.dumps({"note": "appeared after the freeze"}) + "\n", encoding="utf-8"
    )
    assert evidence.verify_evidence(result.request_dir, 1)["status"] == "verified"
    assert not (snap / "tombstone_reconciliation.json").exists()
    assert evidence.freeze_evidence(result.request_dir, 1)["replayed"] is True


def test_attempt1_evidence_survives_authorized_attempt2(tmp_path, monkeypatch) -> None:
    """The G5 finding, closed: a later authorized attempt mutating the live
    request-level records never invalidates attempt 1's frozen evidence."""
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    attempt1_snapshot = _files(_snapshot_dir(result.attempt_dir))
    assert set(attempt1_snapshot) == {"request_status.json", "lessons_learned.jsonl"}
    status_before = (result.request_dir / "request_status.json").read_bytes()
    lessons_before = (result.request_dir / "lessons_learned.jsonl").read_bytes()
    manifest_before = _manifest_path(result.attempt_dir).read_bytes()
    snap_state = {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in _snapshot_dir(result.attempt_dir).iterdir()
    }
    # an AUTHORIZED attempt 2 seals and mutates the live request-level records
    second = _run(
        harness,
        attempt=2,
        actor="qa-operator",
        authorize_attempt="second attempt for the G5 remediation tests",
    )
    assert second.record["attempt"] == 2
    assert (result.request_dir / "request_status.json").read_bytes() != status_before
    assert (result.request_dir / "lessons_learned.jsonl").read_bytes() != lessons_before
    # attempt 1: verify passes, freeze replay is zero-write (manifest and
    # snapshots byte/mtime unchanged)
    assert evidence.verify_evidence(result.request_dir, 1)["status"] == "verified"
    replay = evidence.freeze_evidence(result.request_dir, 1)
    assert replay["replayed"] is True
    assert _manifest_path(result.attempt_dir).read_bytes() == manifest_before
    assert {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in _snapshot_dir(result.attempt_dir).iterdir()
    } == snap_state
    # attempt 1 backup: the bundle carries the attempt-1-era snapshot bytes,
    # never the mutated live records, and no root request-level paths at all
    bundle = tmp_path / "bundle"
    evidence.backup_command(result.request_dir, 1, bundle)
    bundle_files = _files(bundle)
    assert (
        bundle_files["attempt-1/evidence_snapshot/request_status.json"]
        == attempt1_snapshot["request_status.json"]
        != (result.request_dir / "request_status.json").read_bytes()
    )
    assert (
        bundle_files["attempt-1/evidence_snapshot/lessons_learned.jsonl"]
        == attempt1_snapshot["lessons_learned.jsonl"]
        != (result.request_dir / "lessons_learned.jsonl").read_bytes()
    )
    doc = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8"))
    listed = {entry["path"] for entry in doc["files"]}
    assert "request_status.json" not in listed
    assert "lessons_learned.jsonl" not in listed
    assert "attempt-1/evidence_snapshot/request_status.json" in listed
    # attempt 1 restore: the restored evidence verifies with the snapshot
    target = tmp_path / "restored"
    evidence.restore_command(bundle, target)
    assert evidence.verify_evidence(target, 1)["status"] == "verified"
    assert (
        target / "attempt-1" / "evidence_snapshot" / "request_status.json"
    ).read_bytes() == attempt1_snapshot["request_status.json"]
    # attempt 2 has its OWN snapshot from its own first freeze
    evidence.freeze_evidence(result.request_dir, 2)
    assert (
        result.request_dir / "attempt-2" / "evidence_snapshot" / "request_status.json"
    ).is_file()
    assert (
        result.request_dir / "attempt-2" / "evidence_snapshot" / "lessons_learned.jsonl"
    ).is_file()
    assert evidence.verify_evidence(result.request_dir, 2)["status"] == "verified"


def test_tampered_or_missing_snapshot_refused(tmp_path, monkeypatch) -> None:
    harness, result = _sealed(tmp_path, monkeypatch)
    _make_db(result.attempt_dir)
    evidence.freeze_evidence(result.request_dir, 1)
    snap = _snapshot_dir(result.attempt_dir) / "request_status.json"
    raw = snap.read_bytes()
    snap.write_bytes(raw + b"\n")
    for action in (
        lambda: evidence.verify_evidence(result.request_dir, 1),
        lambda: evidence.freeze_evidence(result.request_dir, 1),
        lambda: evidence.backup_command(result.request_dir, 1, tmp_path / "b1"),
    ):
        with pytest.raises(EvidenceError, match="changed since the freeze"):
            action()
    assert not (tmp_path / "b1").exists()
    snap.write_bytes(raw)  # restore the snapshot bytes
    assert evidence.verify_evidence(result.request_dir, 1)["status"] == "verified"
    snap.unlink()  # a recorded snapshot gone missing
    for action in (
        lambda: evidence.verify_evidence(result.request_dir, 1),
        lambda: evidence.freeze_evidence(result.request_dir, 1),
        lambda: evidence.backup_command(result.request_dir, 1, tmp_path / "b2"),
    ):
        with pytest.raises(EvidenceError, match="missing"):
            action()
    assert not (tmp_path / "b2").exists()
    assert _no_staging_leftovers(tmp_path)


# ============ DBF-G5-REMEDIATION: the restored operational config (R3)


def test_write_restored_operational_config_helper(tmp_path: Path) -> None:
    frozen = tmp_path / "categories.yaml"
    frozen.write_text(
        yaml.safe_dump(
            {
                "harvester": {
                    "top_k": 5,
                    "state_db": "original/attempt-1/harvester_state.db",
                    "output_dir": "original/attempt-1/harvested_datasets",
                    "local_llm": {"model": "m", "base_url": "http://u", "api_key": ""},
                },
                "categories": {"c": {"search_query": "q"}},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    frozen_bytes = frozen.read_bytes()
    dest = tmp_path / "restored_operational_config.yaml"
    out = configgen.write_restored_operational_config(
        frozen,
        tmp_path / "target" / "attempt-1" / "harvester_state.db",
        tmp_path / "target" / "attempt-1" / "harvested_datasets",
        dest,
    )
    assert out == dest and dest.is_file()
    assert frozen.read_bytes() == frozen_bytes  # the frozen config is untouched
    data = yaml.safe_load(dest.read_text(encoding="utf-8"))
    assert data["harvester"]["state_db"] == (tmp_path / "target" / "attempt-1" / "harvester_state.db").as_posix()
    assert data["harvester"]["output_dir"] == (tmp_path / "target" / "attempt-1" / "harvested_datasets").as_posix()
    assert data["harvester"]["local_llm"] == {"model": "m", "base_url": "http://u", "api_key": ""}
    assert data["harvester"]["top_k"] == 5
    assert data["categories"] == {"c": {"search_query": "q"}}
    assert b"\r" not in dest.read_bytes()  # UTF-8/LF
    assert not dest.with_name(dest.name + ".tmp").exists()
    dest.unlink()  # the refusal cases below must never (re)create it
    # a non-redacted frozen config is a bounded refusal; nothing is written
    frozen.write_text(
        yaml.safe_dump(
            {
                "harvester": {
                    "state_db": "x",
                    "output_dir": "y",
                    "local_llm": {"model": "m", "base_url": "http://u", "api_key": SECRET},
                },
                "categories": {},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    with pytest.raises(CorpusArchitectError, match="api_key"):
        configgen.write_restored_operational_config(frozen, "a", "b", dest)
    assert not dest.exists()
    # missing harvester/local_llm mappings and unparseable YAML: bounded
    frozen.write_text("categories: {}\n", encoding="utf-8")
    with pytest.raises(CorpusArchitectError, match="harvester mapping"):
        configgen.write_restored_operational_config(frozen, "a", "b", dest)
    frozen.write_text("harvester: [unclosed\n", encoding="utf-8")
    with pytest.raises(CorpusArchitectError, match="parseable"):
        configgen.write_restored_operational_config(frozen, "a", "b", dest)
    assert not dest.exists()


def test_restore_generates_the_operational_config(tmp_path, monkeypatch, capsys) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    assert (
        cli.main(["restore", "--backup", str(bundle), "--target", str(target), "--format", "json"])
        == 0
    )
    view = json.loads(capsys.readouterr().out)
    resolved = target.resolve()
    op_config = resolved / "attempt-1" / "restored_operational_config.yaml"
    op_state_db = resolved / "attempt-1" / "harvester_state.db"
    op_output_dir = resolved / "attempt-1" / "harvested_datasets"
    # the JSON view carries the three operational keys, absolute posix paths
    assert view["operational_config"] == op_config.as_posix()
    assert view["operational_state_db"] == op_state_db.as_posix()
    assert view["operational_output_dir"] == op_output_dir.as_posix()
    assert view["files_restored"] == len(_files(bundle)) - 1  # bundle files only
    # the file exists under the target attempt dir and parses
    assert op_config.is_file()
    cfg = yaml.safe_load(op_config.read_text(encoding="utf-8"))
    frozen = _config(bundle / "attempt-1")
    assert cfg["harvester"]["state_db"] == op_state_db.as_posix()
    assert cfg["harvester"]["output_dir"] == op_output_dir.as_posix()
    # NOT the original attempt paths
    assert cfg["harvester"]["state_db"] != frozen["harvester"]["state_db"]
    assert cfg["harvester"]["output_dir"] != frozen["harvester"]["output_dir"]
    # redaction, model/base_url, every other key and the categories preserved
    assert cfg["harvester"]["local_llm"]["api_key"] == ""
    for key, value in frozen["harvester"].items():
        if key not in ("state_db", "output_dir"):
            assert cfg["harvester"][key] == value
    assert cfg["categories"] == frozen["categories"]
    assert b"\r" not in op_config.read_bytes()  # LF
    # the frozen categories.yaml stays byte-identical, untouched evidence
    assert (target / "attempt-1" / "categories.yaml").read_bytes() == (
        bundle / "attempt-1" / "categories.yaml"
    ).read_bytes()
    # the operational config is in NO bundle/manifest inventory
    assert not (bundle / "attempt-1" / "restored_operational_config.yaml").exists()
    bdoc = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8"))
    assert all(
        entry["path"] != "attempt-1/restored_operational_config.yaml"
        for entry in bdoc["files"]
    )
    assert all(
        artifact["path"] != "attempt-1/restored_operational_config.yaml"
        for artifact in _manifest(bundle / "attempt-1")["artifacts"]
    )
    # the restored frozen evidence verifies (the extra file is ignored)
    assert evidence.verify_evidence(target, 1)["status"] == "verified"
    # the md view lists the operational fields
    md = evidence.restore_command(bundle, tmp_path / "restored-md", fmt="md")
    assert "operational_config:" in md
    assert "operational_state_db:" in md
    assert "operational_output_dir:" in md
    assert _no_staging_leftovers(tmp_path)


def test_restore_operational_config_failure_leaves_target_untouched(
    tmp_path, monkeypatch
) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)

    def _boom(*_args, **_kwargs):
        raise CorpusArchitectError("boom-operational-config")

    monkeypatch.setattr(configgen, "write_restored_operational_config", _boom)
    target = tmp_path / "restored"
    with pytest.raises(EvidenceError, match="operational config"):
        evidence.restore_command(bundle, target)
    assert not target.exists()  # untouched
    assert _no_staging_leftovers(tmp_path)


# ============== DBF-G5-REMEDIATION: the read-only restored preflight (R4)


def test_preflight_restored_config_passes(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    evidence.restore_command(bundle, target)
    resolved = target.resolve()
    assert evidence.preflight_restored_config(target, 1) == {
        "attempt": 1,
        "operational_config": (resolved / "attempt-1" / "restored_operational_config.yaml").as_posix(),
        "state_db": (resolved / "attempt-1" / "harvester_state.db").as_posix(),
        "output_dir": (resolved / "attempt-1" / "harvested_datasets").as_posix(),
        "inside_target": True,
        "api_key_redacted": True,
    }


def test_preflight_passes_with_the_original_workspace_removed(
    tmp_path, monkeypatch
) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    evidence.restore_command(bundle, target)
    shutil.rmtree(result.request_dir)  # the original workspace is GONE
    assert evidence.preflight_restored_config(target, 1)["attempt"] == 1


def test_preflight_is_read_only_and_lock_free(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"
    evidence.restore_command(bundle, target)
    before = _files(target)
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
    evidence.preflight_restored_config(target, 1)
    assert acquired == []  # no lock
    assert _files(target) == before  # writes nothing


def test_preflight_refusal_matrix(tmp_path, monkeypatch) -> None:
    harness, result, bundle, _ = _prepared(tmp_path, monkeypatch)
    target = tmp_path / "restored"

    def _op() -> Path:
        return target / "attempt-1" / "restored_operational_config.yaml"

    def _load() -> dict:
        return yaml.safe_load(_op().read_text(encoding="utf-8"))

    def _save(cfg) -> None:
        _op().write_text(
            yaml.safe_dump(cfg, sort_keys=False, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )

    def _set(key: str, value) -> None:
        cfg = _load()
        cfg["harvester"][key] = value
        _save(cfg)

    outside = tmp_path / "original-workspace" / "harvester_state.db"
    outside.parent.mkdir()
    outside.write_bytes(b"outside-db")

    cases = [
        ("missing-config", lambda: _op().unlink(), "missing"),
        ("invalid-yaml", lambda: _op().write_text("harvester: [unclosed\n", encoding="utf-8"), "parse"),
        ("no-harvester-mapping", lambda: _op().write_text("categories: {}\n", encoding="utf-8"), "harvester mapping"),
        ("live-api-key", lambda: _set("local_llm", {**_load()["harvester"]["local_llm"], "api_key": "sk-live"}), "api_key"),
        ("state-db-outside-target", lambda: _set("state_db", outside.as_posix()), "outside the restore"),
        ("state-db-relative", lambda: _set("state_db", "attempt-1/harvester_state.db"), "absolute"),
        ("state-db-missing", lambda: (target / "attempt-1" / "harvester_state.db").unlink(), "state DB"),
        ("output-dir-missing", lambda: shutil.rmtree(target / "attempt-1" / "harvested_datasets"), "output dir"),
        ("evidence-tampered", lambda: (target / "attempt-1" / "request.json").write_bytes(b"{}\n"), "changed since the freeze"),
    ]
    for label, mutate, match in cases:
        if target.exists():
            shutil.rmtree(target)
        evidence.restore_command(bundle, target)
        mutate()
        before = _files(target)
        with pytest.raises(EvidenceError, match=match) as excinfo:
            evidence.preflight_restored_config(target, 1)
        message = str(excinfo.value)
        assert "\n" not in message and len(message) <= 400  # one bounded line
        assert _files(target) == before  # read-only: nothing written


# --------------------------- handoff V7: copy-based falsification mutants


_MUTANT_PATCHES = {
    # (target file, find, replace, pin selector)
    "a": (
        "loop.py",
        "        redact_config_api_key(attempt_dir / CONFIG_FILENAME)\n    except Exception:",
        "        False  # mutant (a): loop redaction skipped\n    except Exception:",
        "test_redaction_normal_run_leaves_durable_config_redacted",
    ),
    "b": (
        "evidence.py",
        "        configgen.redact_config_api_key(config_path)\n    except CorpusArchitectError as exc:",
        "        pass  # mutant (b): freeze skips redaction\n    except CorpusArchitectError as exc:",
        "test_freeze_redacts_crash_left_live_key",
    ),
    "c": (
        "evidence.py",
        '    for artifact in manifest["artifacts"]:\n'
        '        path = request_dir / artifact["path"]\n'
        "        if not path.is_file():\n"
        "            raise _error(f\"evidence artifact is missing: {artifact['path']}\")",
        '    return  # mutant (c): verify trusts the manifest without recomputing hashes\n'
        '    for artifact in manifest["artifacts"]:\n'
        '        path = request_dir / artifact["path"]\n'
        "        if not path.is_file():\n"
        "            raise _error(f\"evidence artifact is missing: {artifact['path']}\")",
        "test_verify_rejects_a_tampered_artifact",
    ),
    "d": (
        "evidence.py",
        '    if seal is None:\n'
        "        raise _error(\n"
        '            f"attempt is not sealed: {lifecycle.seal_path(attempt_dir).as_posix()} is absent; "',
        '    if False:  # mutant (d): sealed-integrity check skipped\n'
        "        raise _error(\n"
        '            f"attempt is not sealed: {lifecycle.seal_path(attempt_dir).as_posix()} is absent; "',
        "test_freeze_unsealed_attempt_refused",
    ),
    "e": (
        "evidence.py",
        '        if len(raw) != entry["bytes"] or _sha256_bytes(raw) != entry["sha256"]:\n'
        "            raise _error(\n"
        '                f"bundle file {entry[\'path\']} does not match its recorded sha256/bytes; "\n'
        '                "restore refused"\n'
        "            )",
        '        if False:  # mutant (e): restore skips bundle hash verification\n'
        '            raise _error("bundle file hash mismatch")',
        "test_restore_refuses_a_tampered_bundle_file",
    ),
    "f": (
        "evidence.py",
        "    if harvester_lock.exists():\n"
        "        raise _error(\n"
        '            f"harvester run lock present; stop the harvester before backup: {harvester_lock.as_posix()}"\n'
        "        )",
        "    if False:  # mutant (f): backup ignores the Harvester run lock\n"
        '        raise _error("harvester run lock present")',
        "test_backup_refuses_when_the_harvester_run_lock_is_present",
    ),
    "g": (
        "evidence.py",
        "    snapshot_dir = attempt_dir / SNAPSHOT_DIRNAME\n"
        "    for name in REQUEST_LEVEL_ARTIFACTS:\n"
        "        source = request_dir / name\n"
        "        if not source.is_file():\n"
        "            continue\n"
        "        target = snapshot_dir / name\n"
        "        if target.exists():\n"
        "            continue\n",
        "    return  # mutant (g): snapshot capture disabled (live request records used)\n"
        "    snapshot_dir = attempt_dir / SNAPSHOT_DIRNAME\n"
        "    for name in REQUEST_LEVEL_ARTIFACTS:\n"
        "        source = request_dir / name\n"
        "        if not source.is_file():\n"
        "            continue\n"
        "        target = snapshot_dir / name\n"
        "        if target.exists():\n"
        "            continue\n",
        "test_attempt1_evidence_survives_authorized_attempt2",
    ),
    "h": (
        "configgen.py",
        '    harvester["state_db"] = Path(state_db).as_posix()\n'
        '    harvester["output_dir"] = Path(output_dir).as_posix()\n',
        '    pass  # mutant (h): restored config paths not rewritten to the restored target\n',
        "test_restore_generates_the_operational_config",
    ),
}

_CONTROL_SELECTOR = " or ".join(selector for _, _, _, selector in _MUTANT_PATCHES.values())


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
        [sys.executable, "-m", "pytest", "tests/test_evidence.py", "-q", "-x", "-k", selector],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    ).returncode


@pytest.mark.parametrize("label", sorted(_MUTANT_PATCHES))
def test_falsification_mutant_killed(label: str, tmp_path: Path) -> None:
    target_file, find, replace, selector = _MUTANT_PATCHES[label]
    root = tmp_path / "copy"
    root.mkdir()
    _copy_tree(root)
    target = root / "corpus_architect" / target_file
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
