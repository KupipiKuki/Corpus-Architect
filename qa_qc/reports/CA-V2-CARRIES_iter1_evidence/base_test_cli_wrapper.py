"""CA-LOOP-1 tests: the CLI-wrapper v1 deterministic loop (P1-P12).

OFFLINE throughout — a fake harvester stub script is invoked via
subprocess exactly like the real one (it reads the GENERATED categories.yaml,
writes canned harvest_manifest.json / export_gate_report.json under the
config's output_dir, logs every invocation's argv, and exits with a
controlled code). No network, no real corpus, no model endpoint. The real
harvester is used ONLY as the read-only reference for the key-registry pin
and the validate_config acceptance probe (skipped when the reference tree
is absent, e.g. in CI).
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from corpus_architect import cli, evaluate, loop, runner
from corpus_architect.configgen import (
    CONFIG_CATEGORY_KEYS,
    CONFIG_HARVESTER_KEYS,
    CONFIG_LOCAL_LLM_KEYS,
    generate_configs,
    resolve_llm,
)
from corpus_architect.errors import CorpusArchitectError, LlmConfigError, RequestError
from corpus_architect.request import REQUEST_ID_PATTERN, load_request

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
VALID_REQUEST = json.loads((FIXTURE_DIR / "valid_request.json").read_text(encoding="utf-8"))
ATTEMPT_SCHEMA = json.loads((REPO_ROOT / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
RECORD_VALIDATOR = Draft202012Validator(ATTEMPT_SCHEMA)

HARVESTER_REFERENCE = Path(
    r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py"
)

CATEGORY = VALID_REQUEST["category"]
REQUEST_ID = VALID_REQUEST["request_id"]

# The fake harvester: a standalone script (invoked via subprocess like the
# real CLI) driven by env FAKE_SPEC (canned scenario JSON) and FAKE_LOG
# (jsonl argv log). --config is parsed, so the canned package lands exactly
# where the GENERATED config says — the rail and the collection share one
# path contract with the harvester's real layout.
FAKE_SRC = '''\
import json
import os
import sys
from pathlib import Path

import yaml

args = sys.argv[1:]


def flag(name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None


spec = json.loads(Path(os.environ["FAKE_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(os.environ["FAKE_LOG"])

if flag("--open-request") is not None:
    phase = "open-request"
elif flag("--clear-request") is not None:
    phase = "clear-request"
elif "--export-check" in args:
    phase = "export-check"
else:
    phase = "harvest"

with log_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({"phase": phase, "argv": args}) + "\\n")

config_path = flag("--config")
out_dir = None
if config_path:
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out_dir = Path(cfg["harvester"]["output_dir"])

if phase == "harvest":
    seen = 0
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if json.loads(line)["phase"] == "harvest":
            seen += 1
    exits = spec.get("harvest_exits", [0])
    code = exits[min(seen - 1, len(exits) - 1)]
    if code == 0 and "manifest" in spec and out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "harvest_manifest.json").write_text(
            json.dumps(spec["manifest"]), encoding="utf-8")
    sys.exit(code)

if phase == "export-check":
    code = spec.get("export_exit", 0)
    if "export_report" in spec and out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "export_gate_report.json").write_text(
            json.dumps(spec["export_report"]), encoding="utf-8")
    sys.exit(code)

sys.exit(spec.get("request_exit", 0))
'''


# ------------------------------------------------------------------ builders

def _summary(**overrides):
    summary = {
        "category": CATEGORY,
        "train_rows": 241,
        "eval_rows": 71,
        "duplicates_skipped": 68,
        "duplicate_sources": {"huggingface": 68, "kaggle": 0},
        "yield_exhausted": 0,
        "error_exhausted": 0,
    }
    summary.update(overrides)
    return summary


def _manifest(summary=None, datasets=None):
    return {
        "run": {"generated_at": "2026-12-12T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [summary or _summary()],
        "datasets": datasets or [],
    }


def _contributor(dataset_id, verdict, reason="POLICY_RESOLVED"):
    return {
        "dataset_id": dataset_id,
        "revision": "sha-" + dataset_id.replace("/", "."),
        "category": CATEGORY,
        "rows": 10,
        "views": ["train.jsonl"],
        "verdict": verdict,
        "reason": reason,
    }


def _export_report(contributors=None, view_failures_total=0):
    return {
        "schema": 1,
        "mode": "export-check",
        "categories": {
            CATEGORY: {
                "views": {},
                "view_failures": [],
                "contributors": contributors or [],
                "blocked": 0,
            }
        },
        "contributors_total": len(contributors or []),
        "contributors_blocked": sum(1 for c in contributors or [] if c["verdict"] != "ALLOWED"),
        "view_failures_total": view_failures_total,
    }


def _dataset(dataset_id, status="HARVESTED", records_saved=40, stats=None):
    entry = {
        "dataset_id": dataset_id,
        "category": CATEGORY,
        "status": status,
        "records_saved": records_saved,
        "quarantined": 0,
        "duplicates_skipped": 0,
        "rows_scanned": 100,
    }
    if stats is not None:
        entry["executed_test_stats"] = stats
    return entry


def _request(workspace="attempts/REQ-2026-12-11-001/attempt-1", verifier="python_ast_exec",
             with_sources=False, criteria=None):
    request = copy.deepcopy(VALID_REQUEST)
    request["workspace"]["request_dir"] = workspace
    request["shape"]["verifier"] = verifier
    if not with_sources:
        request["sources"]["kaggle_pins"] = None
        request["sources"]["discovery"] = None
    if criteria is not None:
        request["criteria"] = criteria
    return request


class _Harness:
    """tmp workspace + fake harvester stub + scenario + rail log."""

    def __init__(self, tmp_path: Path, monkeypatch, spec: dict):
        self.root = tmp_path / "proj"
        self.root.mkdir(parents=True, exist_ok=True)
        self.stub = self.root / "fake_harvester.py"
        self.stub.write_text(FAKE_SRC, encoding="utf-8")
        spec_path = self.root / "spec.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        self.log = self.root / "rail.jsonl"
        monkeypatch.setenv("FAKE_SPEC", str(spec_path))
        monkeypatch.setenv("FAKE_LOG", str(self.log))
        monkeypatch.setenv("CA_LLM_MODEL", "env-model")
        monkeypatch.setenv("CA_LLM_BASE_URL", "http://127.0.0.1:9/v1")
        monkeypatch.setenv("CA_LLM_API_KEY", "env-key")
        monkeypatch.chdir(self.root)

    def phases(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


def _success_spec(**overrides):
    spec = {
        "harvest_exits": [0],
        "manifest": _manifest(),
        "export_report": _export_report([_contributor("nvidia/python-instruct", "ALLOWED")]),
    }
    spec.update(overrides)
    return spec


def _run(harness: _Harness, request, attempt=None):
    return loop.run_attempt(request, harness.stub, _llm(), attempt=attempt, backoff_s=0.0)


def _llm():
    return {"model": "env-model", "base_url": "http://127.0.0.1:9/v1", "api_key": "env-key"}


# ---------------------------------------------------------- request + ids (P2)

def test_load_request_accepts_valid_request() -> None:
    doc = load_request(FIXTURE_DIR / "valid_request.json")
    assert doc["request_id"] == REQUEST_ID


def test_load_request_rejects_schema_violation(tmp_path: Path) -> None:
    doc = _request()
    doc["criteria"] = []
    path = tmp_path / "req.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(RequestError, match="criteria"):
        load_request(path)


@pytest.mark.parametrize("suffix", ["\n", " ", "\t", "\r\n", "\n\n"])
def test_padded_request_id_rejected_loudly(tmp_path: Path, suffix: str) -> None:
    # ID-LOCKSTEP-1: a padded id is rejected loudly and never issued. The
    # trailing-newline shape passes the SCHEMA (jsonschema `$` artifact) and
    # is stopped by the wrapper's re.fullmatch; the other padded shapes are
    # already schema-invalid — both paths raise the bounded RequestError.
    doc = _request()
    doc["request_id"] = REQUEST_ID + suffix
    path = tmp_path / "req.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(RequestError) as excinfo:
        load_request(path)
    if suffix == "\n":
        assert "full-match" in str(excinfo.value)  # the documented artifact shape


def test_plain_request_id_fullmatches() -> None:
    assert re.fullmatch(REQUEST_ID_PATTERN, REQUEST_ID)


# ------------------------------------------------- config generation (P3, D3)

def test_generated_config_uses_exactly_the_accepted_keys(tmp_path: Path) -> None:
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    request = _request(with_sources=True, verifier="python_io_exec")
    generated = generate_configs(request, attempt_dir, _llm())
    cfg = yaml.safe_load((attempt_dir / "categories.yaml").read_text(encoding="utf-8"))
    assert set(cfg) == {"harvester", "categories"}
    assert set(cfg["harvester"]) == {
        "top_k", "max_samples_per_dataset", "eval_holdout_ratio", "output_dir", "state_db",
        "license_allowlist", "license_missing_policy", "local_llm",
    }
    assert set(cfg["harvester"]) <= CONFIG_HARVESTER_KEYS
    assert set(cfg["harvester"]["local_llm"]) == CONFIG_LOCAL_LLM_KEYS
    assert cfg["harvester"]["eval_holdout_ratio"] == 0.10
    assert cfg["harvester"]["output_dir"].endswith("attempt-1/harvested_datasets")
    assert cfg["harvester"]["state_db"].endswith("attempt-1/harvester_state.db")
    entry = cfg["categories"][CATEGORY]
    assert set(entry) == CONFIG_CATEGORY_KEYS
    assert entry == {
        "search_query": request["search"][0],
        "modality": request["shape"]["modality"],
        "seq_len": request["shape"]["seq_len"],
        "verifier": "python_io_exec",
    }
    kaggle = yaml.safe_load(Path(generated["kaggle_config"]).read_text(encoding="utf-8"))
    assert kaggle == {"kaggle_datasets": request["sources"]["kaggle_pins"]}
    discovery = yaml.safe_load(Path(generated["discovery_config"]).read_text(encoding="utf-8"))
    assert discovery == {"discovery": request["sources"]["discovery"]}


def test_optional_config_files_only_when_present(tmp_path: Path) -> None:
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    generated = generate_configs(_request(with_sources=False), attempt_dir, _llm())
    assert generated["kaggle_config"] is None
    assert generated["discovery_config"] is None
    assert not (attempt_dir / "kaggle_pins.yaml").exists()
    assert not (attempt_dir / "discovery.yaml").exists()


@pytest.mark.skipif(
    not HARVESTER_REFERENCE.is_file(),
    reason="harvester reference tree not present (CA_HARVESTER_REFERENCE path)",
)
def test_generated_config_passes_the_real_harvester_validate_config(tmp_path: Path) -> None:
    # P3's hard requirement, against the READ-ONLY reference (import in
    # TESTS ONLY — the wrapper itself never imports the harvester).
    spec = importlib.util.spec_from_file_location("_hv_reference", HARVESTER_REFERENCE)
    assert spec is not None and spec.loader is not None
    hv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hv)
    assert CONFIG_HARVESTER_KEYS == hv.CONFIG_HARVESTER_KEYS
    assert CONFIG_CATEGORY_KEYS == hv.CONFIG_CATEGORY_KEYS
    assert CONFIG_LOCAL_LLM_KEYS == hv.CONFIG_LOCAL_LLM_KEYS
    assert runner.ACTION_LEVERS == frozenset(hv._ACTION_LEVERS)
    attempt_dir = tmp_path / "attempt-1"
    attempt_dir.mkdir()
    generated = generate_configs(
        _request(with_sources=True, verifier="python_io_exec"), attempt_dir, _llm()
    )
    cfg = yaml.safe_load(Path(generated["config"]).read_text(encoding="utf-8"))
    hv.validate_config(cfg)  # raises ConfigError on any drift


def test_llm_resolves_from_file_with_env_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CA_LLM_MODEL", "env-model")
    monkeypatch.setenv("CA_LLM_BASE_URL", "http://env:9/v1")
    monkeypatch.setenv("CA_LLM_API_KEY", "env-key")
    llm_file = tmp_path / "llm.yaml"
    llm_file.write_text(yaml.safe_dump({"model": "file-model", "base_url": "http://file:9/v1"}), encoding="utf-8")
    resolved = resolve_llm(llm_file)  # env=None -> live os.environ (monkeypatched)
    assert resolved == {"model": "file-model", "base_url": "http://file:9/v1", "api_key": "env-key"}


def test_llm_env_fallback_full(tmp_path: Path) -> None:
    env = {"CA_LLM_MODEL": "m", "CA_LLM_BASE_URL": "http://u", "CA_LLM_API_KEY": "k"}
    assert resolve_llm(None, env=env) == {"model": "m", "base_url": "http://u", "api_key": "k"}


def test_llm_unresolved_raises(tmp_path: Path) -> None:
    with pytest.raises(LlmConfigError, match="D3"):
        resolve_llm(None, env={})


def test_llm_file_rejects_unknown_keys(tmp_path: Path) -> None:
    bad = tmp_path / "llm.yaml"
    bad.write_text(yaml.safe_dump({"model": "m", "base_url": "u", "provider": "x"}), encoding="utf-8")
    with pytest.raises(LlmConfigError, match="unknown"):
        resolve_llm(bad, env={})


# --------------------------------------- the four-invocation rail (P4, P5)

def test_four_invocations_in_order_with_recorded_argv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _request(with_sources=True))
    phases = [entry["phase"] for entry in harness.phases()]
    assert phases == ["open-request", "harvest", "export-check", "clear-request"]
    for entry in harness.phases():
        levers = [flag for flag in entry["argv"] if flag in runner.ACTION_LEVERS]
        assert len(levers) <= 1, entry  # the one-action rail, per invocation
    record = result.record
    harvest_line = harness.phases()[1]["argv"]
    assert record["invocation"]["argv"] == [sys.executable, str(harness.stub)] + harvest_line
    assert record["invocation"]["exit_code"] == 0
    assert record["invocation"]["started"].endswith("Z")
    assert isinstance(record["invocation"]["elapsed_s"], float)
    assert harvest_line[:2] == ["--config", record["generated"]["config"]]
    assert ["--category", CATEGORY] in [harvest_line[i : i + 2] for i in range(len(harvest_line))]
    assert "--kaggle-config" in harvest_line and "--discovery-config" in harvest_line
    # rail sidecar mirrors every invocation for audit
    rail = json.loads((result.attempt_dir / "invocations.json").read_text(encoding="utf-8"))
    assert [entry["phase"] for entry in rail] == phases


def test_harvest_knobs_map_request_to_argv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    _run(harness, _request())
    harvest_line = [entry for entry in harness.phases() if entry["phase"] == "harvest"][0]["argv"]
    assert ["--timeout", "600"] == harvest_line[harvest_line.index("--timeout") : harvest_line.index("--timeout") + 2]
    assert ["--workers", "1"] == harvest_line[harvest_line.index("--workers") : harvest_line.index("--workers") + 2]


def test_exit2_bounded_retry_then_blocked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # D5: three bounded attempts, then outcome blocked — never a verdict
    # derived from exit 2. blocked is terminal: the tombstone is cleared.
    harness = _Harness(tmp_path, monkeypatch, _success_spec(harvest_exits=[2, 2, 2]))
    result = _run(harness, _request())
    harvests = [entry for entry in harness.phases() if entry["phase"] == "harvest"]
    assert len(harvests) == runner.HARVEST_MAX_ATTEMPTS == 3
    assert not [entry for entry in harness.phases() if entry["phase"] == "export-check"]
    record = result.record
    assert record["invocation"]["exit_code"] == 2
    assert record["outcome"] == "blocked"
    assert record["verdict"]["accepted"] is False
    assert record["verdict"]["confidence"] == 0.0
    assert [c["id"] for c in record["handoff"]["criteria"]] == [
        r["criterion_id"] for r in record["verdict"]["criteria_results"]
    ]
    assert [entry["phase"] for entry in harness.phases()][-1] == "clear-request"
    RECORD_VALIDATOR.validate(record)


def test_exit2_recovers_within_retry_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec(harvest_exits=[2, 0]))
    result = _run(harness, _request())
    harvests = [entry for entry in harness.phases() if entry["phase"] == "harvest"]
    assert len(harvests) == 2
    assert result.record["invocation"]["exit_code"] == 0
    assert result.record["outcome"] != "blocked"


def test_exit1_blocked_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec(harvest_exits=[1]))
    result = _run(harness, _request())
    record = result.record
    assert record["outcome"] == "blocked"
    assert record["invocation"]["exit_code"] == 1
    assert record["measured"] == {"new_rows": 0, "dup_ratio": None, "providers": []}
    assert all(r["satisfied"] is False for r in record["verdict"]["criteria_results"])
    assert "no package" in record["verdict"]["criteria_results"][0]["evidence"]
    phases = [entry["phase"] for entry in harness.phases()]
    assert "export-check" not in phases
    assert phases[-1] == "clear-request"
    RECORD_VALIDATOR.validate(record)


def test_export_exit3_collected_not_fatal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # D6: exit 3 rides the report — a REVIEW-only gate still mechanically
    # passes; the REVIEW dataset is excluded from approvals, not fatal.
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(
            export_exit=3,
            manifest=_manifest(datasets=[_dataset("nvidia/python-instruct", records_saved=312)]),
            export_report=_export_report([_contributor("nvidia/python-instruct", "REVIEW", "LICENSE_MISSING")]),
        ),
    )
    result = _run(harness, _request())
    record = result.record
    assert record["package"]["export_report"].endswith("export_gate_report.json")
    assert record["outcome"] == "pass-to-architect"  # confidence unchanged by exit 3
    assert record["verdict"]["accepted"] is True  # REVIEW is owner-resolved (D6)
    assert record["verdict"]["approved_datasets"] == []
    lessons = json.loads((result.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8"))
    assert lessons["excluded_datasets"] == [
        {"dataset_id": "nvidia/python-instruct", "reason": "export verdict REVIEW (owner-resolved, D1)"}
    ]


# ------------------------------------------------- measurement (P6)

def test_measurement_from_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(
            manifest=_manifest(summary=_summary(duplicate_sources={"huggingface": 60, "kaggle": 8})),
        ),
    )
    result = _run(harness, _request())
    measured = result.record["measured"]
    assert measured["new_rows"] == 241 + 71
    assert measured["dup_ratio"] == pytest.approx(68 / (68 + 312))
    assert measured["providers"] == ["huggingface", "kaggle"]  # nonzero keys, sorted


def test_dup_ratio_null_on_zero_denominator() -> None:
    measured = evaluate.measure(_manifest(summary=_summary(train_rows=0, eval_rows=0, duplicates_skipped=0)), CATEGORY)
    assert measured["dup_ratio"] is None
    assert measured["new_rows"] == 0


# -------------------------------------------------- criteria (P7, rule c)

def _criteria_request(verifier="python_ast_exec", **kw):
    return _request(verifier=verifier, **kw)


def test_min_new_rows_and_max_dup_ratio_boundaries() -> None:
    request = _criteria_request()
    measured = {"new_rows": 200, "dup_ratio": 0.5, "providers": ["huggingface"]}
    results = evaluate.evaluate_criteria(
        {"shape": request["shape"], "criteria": [
            {"id": "C-01", "description": "d", "check": {"type": "min_new_rows", "value": 200}},
            {"id": "C-02", "description": "d", "check": {"type": "max_dup_ratio", "value": 0.5}},
        ]},
        measured, True, None,
    )
    assert [r["satisfied"] for r in results] == [True, True]  # >= and <= at the boundary
    assert "200" in results[0]["evidence"] and "0.5" in results[1]["evidence"]


def test_require_providers_unsatisfied_lists_missing() -> None:
    results = evaluate.evaluate_criteria(
        {"shape": {"verifier": "python_ast_exec"}, "criteria": [
            {"id": "C-03", "description": "d", "check": {"type": "require_providers", "providers": ["huggingface", "kaggle"]}},
        ]},
        {"new_rows": 10, "dup_ratio": 0.0, "providers": ["huggingface"]},
        True, None,
    )
    assert results[0]["satisfied"] is False
    assert "kaggle" in results[0]["evidence"]


def test_min_test_pass_rate_non_io_exec_never_silently_passes() -> None:
    # rule (c): the AST verifier carries no executed stats; the criterion
    # fails with evidence naming the unavailable verifier.
    results = evaluate.evaluate_criteria(
        {"shape": {"verifier": "python_ast_exec"}, "criteria": [
            {"id": "C-04", "description": "d", "check": {"type": "min_test_pass_rate", "value": 0.9}},
        ]},
        {"new_rows": 10, "dup_ratio": 0.0, "providers": []},
        True, None,
    )
    assert results[0]["satisfied"] is False
    assert "python_io_exec" in results[0]["evidence"]
    assert "EXEC-1" in results[0]["evidence"]


def test_min_test_pass_rate_io_exec_without_stats_unsatisfied() -> None:
    results = evaluate.evaluate_criteria(
        {"shape": {"verifier": "python_io_exec"}, "criteria": [
            {"id": "C-04", "description": "d", "check": {"type": "min_test_pass_rate", "value": 0.9}},
        ]},
        {"new_rows": 10, "dup_ratio": 0.0, "providers": []},
        True, None,
    )
    assert results[0]["satisfied"] is False
    assert "executed_test_stats absent" in results[0]["evidence"]


def test_min_test_pass_rate_io_exec_stats_path() -> None:
    results = evaluate.evaluate_criteria(
        {"shape": {"verifier": "python_io_exec"}, "criteria": [
            {"id": "C-04", "description": "d", "check": {"type": "min_test_pass_rate", "value": 0.9}},
        ]},
        {"new_rows": 10, "dup_ratio": 0.0, "providers": []},
        True,
        (20, 18),
    )
    assert results[0]["satisfied"] is True
    assert "18/20" in results[0]["evidence"]


def test_io_exec_stats_aggregated_over_category() -> None:
    manifest = _manifest(datasets=[
        _dataset("a/x", stats={"records_attempted": 10, "records_passed": 9}),
        _dataset("b/y", stats={"records_attempted": 10, "records_passed": 7}),
        _dataset("c/z", stats={"records_attempted": 100, "records_passed": 0}),
    ])
    # the third entry belongs to another category and must not be counted
    manifest["datasets"][2]["category"] = "other-category"
    assert evaluate.executed_test_stats(manifest, CATEGORY) == (20, 16)


def test_criteria_coverage_exactly_once_and_confidence_rule_b(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    record = _run(harness, _criteria_request()).record
    declared = [c["id"] for c in record["handoff"]["criteria"]]
    reported = [r["criterion_id"] for r in record["verdict"]["criteria_results"]]
    assert declared == reported  # rule (a)
    satisfied = sum(1 for r in record["verdict"]["criteria_results"] if r["satisfied"])
    assert record["verdict"]["confidence"] == satisfied / len(reported)  # rule (b)


# ------------------------------------- verdict + routing + approvals (P8)

def test_confidence_boundary_075_routes_pass_to_architect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 4 criteria, C-04 unsatisfied by rule (c) (python_ast_exec): 3/4 = 0.75.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    record = _run(harness, _criteria_request()).record
    assert record["verdict"]["confidence"] == evaluate.CONFIDENCE_GATE == 0.75
    assert record["outcome"] == "pass-to-architect"
    assert record["verdict"]["accepted"] is True
    assert "architect_decision" not in record  # v1 never sets it


def test_below_gate_routes_request_more(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec(manifest=_manifest(summary=_summary(train_rows=50, eval_rows=10, duplicates_skipped=400))))
    record = _run(harness, _criteria_request()).record
    # C-01 (>=200) fails, C-04 fails by rule (c), C-02 (0.889 > 0.5) fails -> 1/4
    assert record["verdict"]["confidence"] < evaluate.CONFIDENCE_GATE
    assert record["outcome"] == "request-more"
    assert record["verdict"]["accepted"] is False


def test_exhaustion_routes_exhausted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(manifest=_manifest(
            summary=_summary(train_rows=0, eval_rows=0, duplicates_skipped=0, yield_exhausted=3,
                             duplicate_sources={"huggingface": 0}),
            datasets=[_dataset("a/x", status="YIELD_EXHAUSTED", records_saved=0)],
        )),
    )
    record = _run(harness, _criteria_request()).record
    assert record["measured"]["new_rows"] == 0
    assert record["outcome"] == "exhausted"


def test_blocked_beats_exhaustion_below_gate() -> None:
    # exhaustion is a BELOW-GATE route only (rule d stays unconditional at
    # the gate); with rows>0 it stays request-more.
    assert evaluate.source_exhaustion(_summary(train_rows=1, eval_rows=0), new_rows=1) is False


def test_mechanical_fail_blocked_export_falsifies_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # confidence 1.0 (io_exec + stats) but a BLOCKED contributor: accepted
    # false (D6: BLOCKED fails mechanical-pass); routing still gates (d).
    criteria_request = _criteria_request(verifier="python_io_exec")
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(
            export_exit=3,
            manifest=_manifest(datasets=[
                _dataset("nvidia/python-instruct", stats={"records_attempted": 10, "records_passed": 10}),
            ]),
            export_report=_export_report([_contributor("nvidia/python-instruct", "BLOCKED", "LICENSE_NOT_ALLOWED")]),
        ),
    )
    record = _run(harness, criteria_request).record
    assert record["verdict"]["confidence"] == 1.0
    assert record["verdict"]["accepted"] is False
    assert record["outcome"] == "pass-to-architect"
    assert record["verdict"]["approved_datasets"] == []


def test_view_failures_fail_mechanical_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(export_exit=3, export_report=_export_report(view_failures_total=2)),
    )
    record = _run(harness, _criteria_request()).record
    assert record["verdict"]["accepted"] is False  # 3/4 confidence but mechanical fail


def test_d1_approvals_harvested_saved_allowed_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    datasets = [
        _dataset("org/allowed", records_saved=12),
        _dataset("org/review", records_saved=12),
        _dataset("org/blocked", records_saved=12),
        _dataset("org/empty", status="HARVESTED_EMPTY", records_saved=0),
    ]
    report = _export_report([
        _contributor("org/allowed", "ALLOWED"),
        _contributor("org/review", "REVIEW", "LICENSE_AMBIGUOUS"),
        _contributor("org/blocked", "BLOCKED", "LICENSE_NOT_ALLOWED"),
    ])
    harness = _Harness(tmp_path, monkeypatch, _success_spec(manifest=_manifest(datasets=datasets), export_report=report))
    result = _run(harness, _criteria_request())
    record = result.record
    assert record["verdict"]["approved_datasets"] == ["org/allowed"]  # D1
    lessons = json.loads((result.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8"))
    excluded_ids = {entry["dataset_id"] for entry in lessons["excluded_datasets"]}
    assert excluded_ids == {"org/review", "org/blocked"}  # surfaced for the owner


# ------------------------------------- persistence + tombstone (P9, P10)

def test_attempt_record_persisted_and_valid(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request())
    record = json.loads((result.attempt_dir / "attempt_record.json").read_text(encoding="utf-8"))
    assert record == result.record
    RECORD_VALIDATOR.validate(record)
    assert record["request_id"] == REQUEST_ID
    assert record["handoff"] == _criteria_request()  # the request as issued, verbatim
    assert record["verdict"]["protocol"].endswith("qaqc_protocol.md")


def test_request_and_protocol_persisted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request())
    persisted = json.loads((result.attempt_dir / "request.json").read_text(encoding="utf-8"))
    assert persisted == _criteria_request()
    protocol = (result.attempt_dir / "qaqc_protocol.md").read_text(encoding="utf-8")
    for criterion in VALID_REQUEST["criteria"]:
        assert criterion["id"] in protocol
    assert "0.75" in protocol


def test_tombstone_cleared_on_terminal_left_open_on_request_more(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    _run(harness, _criteria_request())
    assert [entry["phase"] for entry in harness.phases()] == [
        "open-request", "harvest", "export-check", "clear-request",
    ]
    harness2 = _Harness(tmp_path / "b", monkeypatch, _success_spec(
        manifest=_manifest(summary=_summary(train_rows=1, eval_rows=0, duplicates_skipped=0,
                                            duplicate_sources={"huggingface": 0})),
    ))
    _run(harness2, _criteria_request())
    phases2 = [entry["phase"] for entry in harness2.phases()]
    assert phases2 == ["open-request", "harvest", "export-check"]  # no clear: request-more


def test_lessons_learned_appends_per_attempt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    request = _criteria_request()
    r1 = _run(harness, request, attempt=1)
    _run(harness, request, attempt=2)
    lines = (r1.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["attempt"] == 1
    assert set(first) == {
        "request_id", "attempt", "recorded_at", "ask", "measured", "verdict",
        "outcome", "approved_datasets", "excluded_datasets",
    }
    assert first["ask"]["category"] == CATEGORY
    assert first["measured"]["new_rows"] == 312


def test_attempt_number_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request(), attempt=3)
    assert result.attempt_dir.name == "attempt-3"
    assert result.record["attempt"] == 3
    assert result.request_dir == Path("attempts") / REQUEST_ID


# ------------------------------------------------------------------ CLI (P1)

def test_cli_validate_exits_zero(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(_criteria_request()), encoding="utf-8")
    assert cli.main(["validate", "--request", str(request_path)]) == 0
    assert "request OK" in capsys.readouterr().out
    assert harness.phases() == []  # P1: validate never invokes the harvester


def test_cli_validate_rejects_invalid_request(tmp_path: Path, capsys) -> None:
    bad = _criteria_request()
    bad["shape"]["verifier"] = "python_exec"
    request_path = tmp_path / "req.json"
    request_path.write_text(json.dumps(bad), encoding="utf-8")
    assert cli.main(["validate", "--request", str(request_path)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error:") and "verifier" in err
    assert "Traceback" not in err


def test_cli_run_padded_id_no_workspace_no_invocation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    request = _criteria_request()
    request["request_id"] = REQUEST_ID + "\n"  # schema-accepted, contract-rejected
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    assert cli.main(["run", "--request", str(request_path), "--harvester", str(harness.stub)]) == 1
    assert "full-match" in capsys.readouterr().err
    assert not (harness.root / "attempts").exists()  # no workspace
    assert harness.phases() == []  # no harvester invocation


def test_cli_run_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(_criteria_request()), encoding="utf-8")
    assert cli.main(["run", "--request", str(request_path), "--harvester", str(harness.stub)]) == 0
    out = capsys.readouterr().out
    assert "attempt_record:" in out and "pass-to-architect" in out
    record_path = harness.root / "attempts" / REQUEST_ID / "attempt-1" / "attempt_record.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    RECORD_VALIDATOR.validate(record)


def test_cli_run_missing_harvester(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(_criteria_request()), encoding="utf-8")
    assert cli.main(["run", "--request", str(request_path), "--harvester", str(harness.root / "nope.py")]) == 1
    assert "not found" in capsys.readouterr().err


def test_console_module_help() -> None:
    # P1: python -m corpus_architect works; console entry wired in pyproject.
    proc = subprocess.run(
        [sys.executable, "-m", "corpus_architect", "--help"],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
    )
    assert proc.returncode == 0
    assert "usage: corpus-architect" in proc.stdout
    assert "run" in proc.stdout and "validate" in proc.stdout


def test_wrapper_never_imports_the_harvester() -> None:
    # P fence: subprocess-only. Importing the package must not pull in the
    # harvester, and no package module may load it by file path either.
    assert cli.__name__ == "corpus_architect.cli"  # the package imported
    assert "gemma_dataset_harvester" not in sys.modules
    package_dir = Path(loop.__file__).parent
    for module in sorted(package_dir.glob("*.py")):
        source = module.read_text(encoding="utf-8")
        assert "import gemma_dataset_harvester" not in source
        assert "spec_from_file_location" not in source


def test_run_attempt_harvester_missing(tmp_path: Path) -> None:
    with pytest.raises(CorpusArchitectError, match="not found"):
        loop.run_attempt(_criteria_request(), tmp_path / "missing.py", _llm())
