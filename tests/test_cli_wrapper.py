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
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from corpus_architect import cli, evaluate, judge, loop, refine, runner
from corpus_architect.configgen import (
    CONFIG_CATEGORY_KEYS,
    CONFIG_HARVESTER_KEYS,
    CONFIG_LOCAL_LLM_KEYS,
    OUTPUT_DIRNAME,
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

# CA-V2-CARRIES (d): the read-only reference path is env-overridable via
# CA_HARVESTER_REFERENCE; the default is the local harvester checkout.
HARVESTER_REFERENCE = Path(
    os.environ.get(
        "CA_HARVESTER_REFERENCE",
        r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py",
    )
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

if flag("--decide-license") is not None:
    phase = "decide-license"
elif flag("--open-request") is not None:
    phase = "open-request"
elif flag("--clear-request") is not None:
    phase = "clear-request"
elif "--list-requests" in args:
    phase = "list-requests"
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

# DBF-G1-POLICY: the fake --decide-license lever — records the decision
# to fake_decisions.jsonl next to the rail log (fresh subprocess per
# invocation, so the state rides the file like the real state DB).
if phase == "decide-license":
    decisions_path = log_path.parent / "fake_decisions.jsonl"
    with decisions_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "dataset_id": flag("--decide-license"),
            "category": flag("--category"),
            "sha": flag("--decision-sha"),
            "decision": flag("--decision"),
            "decided_by": flag("--decided-by"),
            "note": flag("--decision-note"),
        }) + "\\n")
    sys.exit(spec.get("decide_exit", 0))

# DBF-G2-LIFECYCLE: the fake --list-requests lever — prints the canned
# open tombstones (spec["open_requests"]: [{id, opened_at}]) for THIS
# config's attempt-local state, minus the ids cleared by earlier
# --clear-request invocations on the SAME config (each attempt has its
# own state DB; the state rides cleared_requests.jsonl next to the rail
# log).
if phase == "list-requests":
    cleared_path = log_path.parent / "cleared_requests.jsonl"
    cleared = set()
    config_key = str(Path(config_path).resolve()) if config_path else None
    if cleared_path.exists():
        for line in cleared_path.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry.get("config") == config_key:
                cleared.add(entry.get("id"))
    requests = [r for r in spec.get("open_requests", []) if r.get("id") not in cleared]
    if requests:
        print(f"OPEN REQUESTS ({len(requests)}):")
        for r in requests:
            print(f"REQUEST {r['id']} opened_at={r['opened_at']}")
    else:
        print("No open request tombstones - the harvester holds no open requests.")
    sys.exit(spec.get("list_requests_exit", 0))

# DBF-G2-LIFECYCLE: the fake --clear-request lever — records the cleared
# id per attempt config (idempotent state, like the real tombstone delete)
# and exits clear_request_exit (defaulting to the legacy request_exit).
if phase == "clear-request":
    cleared_path = log_path.parent / "cleared_requests.jsonl"
    with cleared_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "config": str(Path(config_path).resolve()) if config_path else None,
            "id": flag("--clear-request"),
        }) + "\\n")
    sys.exit(spec.get("clear_request_exit", spec.get("request_exit", 0)))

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
        # CA-V2-CARRIES (e): mirror the harvester's per-category staging
        # layout <output_dir>/<category>/staging (reference :3868, :5577).
        category = flag("--category")
        if category:
            staging_dir = out_dir / category / "staging"
            staging_dir.mkdir(parents=True, exist_ok=True)
            (staging_dir / "sample.jsonl").write_text("{}\\n", encoding="utf-8")
    sys.exit(code)

if phase == "export-check":
    code = spec.get("export_exit", 0)
    if "export_report" in spec and out_dir is not None:
        report = json.loads(json.dumps(spec["export_report"]))
        # DBF-G1-POLICY: recorded decisions win over the canned policy
        # verdicts (exact (dataset_id, category, sha) lookup, like the real
        # gate); spec["decisions_apply"] = False sabotages the overlay for
        # verify_failed scenarios.
        if spec.get("decisions_apply", True):
            decisions_path = log_path.parent / "fake_decisions.jsonl"
            latest = {}
            if decisions_path.exists():
                for line in decisions_path.read_text(encoding="utf-8").splitlines():
                    decision = json.loads(line)
                    latest[(decision["dataset_id"], decision["category"], decision["sha"])] = decision
            for cat_report in report.get("categories", {}).values():
                for contributor in cat_report.get("contributors", []):
                    decision = latest.get(
                        (contributor["dataset_id"], contributor.get("category"), contributor["revision"])
                    )
                    if decision is not None:
                        contributor["verdict"] = "ALLOWED" if decision["decision"] == "allow" else "BLOCKED"
                        contributor["reason"] = "DECISION_ALLOW" if decision["decision"] == "allow" else "DECISION_BLOCK"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "export_gate_report.json").write_text(
            json.dumps(report), encoding="utf-8")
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
    reason="no harvester reference file at the CA_HARVESTER_REFERENCE path (env-overridable)",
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


def test_harvester_reference_honours_the_env_var(tmp_path: Path) -> None:
    # CA-V2-CARRIES (d): the literal is a DEFAULT; CA_HARVESTER_REFERENCE is
    # actually read at import. Re-execute this module in a fresh interpreter
    # with the env set and pin that HARVESTER_REFERENCE follows the env (at
    # the base commit the lookup did not exist and the literal always won).
    probe = tmp_path / "some-other-harvester.py"
    probe.write_text("print('probe')\n", encoding="utf-8")
    env = dict(os.environ, CA_HARVESTER_REFERENCE=str(probe))
    code = (
        "import importlib.util\n"
        "spec = importlib.util.spec_from_file_location('cw_probe', "
        + repr(str(Path(__file__)))
        + ")\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "print(mod.HARVESTER_REFERENCE)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], cwd=str(REPO_ROOT), env=env,
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert Path(proc.stdout.strip()) == probe


@pytest.mark.skipif(
    not HARVESTER_REFERENCE.is_file(),
    reason="no harvester reference file at the CA_HARVESTER_REFERENCE path (env-overridable)",
)
def test_provider_mirror_pins_the_harvester_semantics() -> None:
    # CA-V2-CARRIES (a): evaluate.provider_of_dataset_id reproduces the
    # harvester's provider_of_dataset_id (reference :7623) exactly — the
    # widened-providers derivation stands on that mirror (import in TESTS
    # ONLY; the wrapper never imports the harvester).
    spec = importlib.util.spec_from_file_location("_hv_provider_ref", HARVESTER_REFERENCE)
    assert spec is not None and spec.loader is not None
    hv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hv)
    assert evaluate._QUALIFIED_KEY_PROVIDERS == frozenset(hv.QUALIFIED_KEY_PROVIDERS)
    assert evaluate._HF_PROVIDER == hv.HF_PROVIDER
    for dataset_id in ("org/raw-hf", "kaggle:org/pin", "weird:literal", "a:b:c", "unknown", ""):
        assert evaluate.provider_of_dataset_id(dataset_id) == hv.provider_of_dataset_id(dataset_id), dataset_id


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


def test_exit2_custom_max_attempts_reason_names_actual_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CA-V2-CARRIES (f): the caller's budget is threaded into the retry AND
    # the exit-2 reason — no hardcoded HARVEST_MAX_ATTEMPTS lie on override.
    harness = _Harness(tmp_path, monkeypatch, _success_spec(harvest_exits=[2, 2, 2]))
    result = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0, max_attempts=2
    )
    harvests = [entry for entry in harness.phases() if entry["phase"] == "harvest"]
    assert len(harvests) == 2  # the actual budget ran, not the default 3
    record = result.record
    assert record["outcome"] == "blocked"
    assert "after 2 bounded attempts" in record["verdict"]["reason"]
    assert "3 bounded attempts" not in record["verdict"]["reason"]
    RECORD_VALIDATOR.validate(record)


def test_exit2_default_reason_matches_default_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # CA-V2-CARRIES (f) pin: with no override the reason names the D5 default.
    harness = _Harness(tmp_path, monkeypatch, _success_spec(harvest_exits=[2, 2, 2]))
    result = _run(harness, _criteria_request())
    reason = result.record["verdict"]["reason"]
    assert f"after {runner.HARVEST_MAX_ATTEMPTS} bounded attempts" in reason


def test_run_attempt_rejects_nonpositive_max_attempts(tmp_path: Path) -> None:
    # CA-V2-CARRIES (f): the threaded budget is guarded like the other knobs.
    with pytest.raises(CorpusArchitectError, match="max_attempts"):
        loop.run_attempt(_criteria_request(), tmp_path / "missing.py", _llm(), max_attempts=0)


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


def test_exit0_without_manifest_blocked_pinned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # CA-V2-CARRIES (c): pin the loop's exit-0-no-manifest branch (loop.py
    # :223-224 at base). Behavior unchanged — a clean exit that produced no
    # package is blocked (terminal, tombstone cleared) with a schema-valid
    # record; it was simply untested.
    spec = {"harvest_exits": [0], "export_exit": 0}  # exits 0, writes nothing
    harness = _Harness(tmp_path, monkeypatch, spec)
    result = _run(harness, _criteria_request())
    record = result.record
    assert record["invocation"]["exit_code"] == 0
    assert record["outcome"] == "blocked"
    assert record["verdict"]["accepted"] is False
    assert record["verdict"]["confidence"] == 0.0
    assert "exited 0" in record["verdict"]["reason"]
    assert "no harvest_manifest.json" in record["verdict"]["reason"]
    assert all(r["satisfied"] is False for r in record["verdict"]["criteria_results"])
    assert not (result.attempt_dir / OUTPUT_DIRNAME / "harvest_manifest.json").exists()
    assert record["package"]["export_report"] is None
    # terminal: the tombstone is cleared (blocked closes the request)
    assert [entry["phase"] for entry in harness.phases()] == [
        "open-request", "harvest", "export-check", "clear-request",
    ]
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


# --- CA-V2-CARRIES (a): providers from dataset-id provenance, not only dups ---

def test_providers_include_kaggle_with_zero_skipped_duplicates() -> None:
    # A provider with no skipped duplicates still appears: the kaggle:-prefixed
    # dataset-id is the source (base read ONLY nonzero duplicate_sources -> []).
    manifest = _manifest(
        summary=_summary(duplicates_skipped=0, duplicate_sources={"huggingface": 0, "kaggle": 0}),
        datasets=[_dataset("kaggle:some-org/py-drills")],
    )
    assert evaluate.measure(manifest, CATEGORY)["providers"] == ["kaggle"]


def test_providers_huggingface_for_fresh_all_hf_package() -> None:
    # HF sidecars carry no provider key; the raw dataset-id is the source
    # (HV :4103-4113). A fresh all-HF package yields huggingface.
    manifest = _manifest(
        summary=_summary(duplicates_skipped=0, duplicate_sources={"huggingface": 0, "kaggle": 0}),
        datasets=[_dataset("nvidia/python-instruct"), _dataset("okopen/openorca")],
    )
    assert evaluate.measure(manifest, CATEGORY)["providers"] == ["huggingface"]


def test_providers_category_scoped_union_of_both_sources() -> None:
    # Both sources compose (dataset-id spelling UNION nonzero duplicate_sources)
    # and stay scoped to this category's entries.
    manifest = _manifest(
        summary=_summary(duplicate_sources={"huggingface": 5, "kaggle": 0}),
        datasets=[_dataset("kaggle:org/x"), _dataset("nvidia/y"), _dataset("zzz/other")],
    )
    manifest["datasets"][2]["category"] = "other-category"
    assert evaluate.measure(manifest, CATEGORY)["providers"] == ["huggingface", "kaggle"]


def test_require_providers_consumes_the_widened_set() -> None:
    # require_providers judges the widened providers: kaggle required, zero
    # skipped kaggle duplicates, kaggle present via dataset-id spelling.
    manifest = _manifest(
        summary=_summary(duplicates_skipped=0, duplicate_sources={"huggingface": 0, "kaggle": 0}),
        datasets=[_dataset("kaggle:some-org/py-drills")],
    )
    measured = evaluate.measure(manifest, CATEGORY)
    results = evaluate.evaluate_criteria(
        {"shape": {"verifier": "python_ast_exec"}, "criteria": [
            {"id": "C-03", "description": "d", "check": {"type": "require_providers", "providers": ["kaggle"]}},
        ]},
        measured, True, None,
    )
    assert results[0]["satisfied"] is True
    assert "missing none" in results[0]["evidence"]


def test_e2e_widened_providers_persist_in_the_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The fake-harvester e2e witnesses the widened providers in the persisted,
    # schema-valid record (battery requirement).
    manifest = _manifest(
        summary=_summary(duplicates_skipped=0, duplicate_sources={"huggingface": 0, "kaggle": 0}),
        datasets=[_dataset("kaggle:some-org/py-drills"), _dataset("nvidia/python-instruct")],
    )
    harness = _Harness(tmp_path, monkeypatch, _success_spec(manifest=manifest))
    record = _run(harness, _criteria_request()).record
    assert record["measured"]["providers"] == ["huggingface", "kaggle"]
    RECORD_VALIDATOR.validate(record)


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


def test_near_gate_confidence_070_routes_below_the_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # CA-V2-CARRIES (g): the [0.7, 0.75) drift band, routed by the REAL gate.
    # 10 declared criteria, 7 satisfied (min_new_rows bars met/missed against
    # new_rows = 312) -> confidence 7/10 = 0.7 < evaluate.CONFIDENCE_GATE:
    # request-more, never pass-to-architect. If the gate ever dropped to
    # <= 0.7 this witness flips and the suite fails.
    criteria = [
        {
            "id": f"C-{index:02d}",
            "description": "near-gate witness criterion",
            "check": {"type": "min_new_rows", "value": 100 if index <= 7 else 100000},
        }
        for index in range(1, 11)
    ]
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    record = _run(harness, _request(criteria=criteria)).record
    assert record["verdict"]["confidence"] == pytest.approx(7 / 10) == 0.7
    assert 0.7 <= record["verdict"]["confidence"] < evaluate.CONFIDENCE_GATE
    assert record["outcome"] == "request-more"
    assert record["outcome"] != "pass-to-architect"
    assert record["verdict"]["accepted"] is False
    RECORD_VALIDATOR.validate(record)


def test_below_gate_routes_request_more(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # CA-V2-REFINE: below the gate the dup-failure shape now routes refine
    # (rule 1: a failed max_dup_ratio with seq_len 300 >= 2), so this pin
    # uses a too-few-rows shape — no expressible tightening — and stays
    # request-more. The dup -> refine route has its own test below.
    criteria = [
        {"id": "C-01", "description": "The package adds at least 100000 new rows.",
         "check": {"type": "min_new_rows", "value": 100000}},
    ]
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    record = _run(harness, _request(criteria=criteria)).record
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


def test_view_failure_note_counts_one_source() -> None:
    # CA-V2-CARRIES (b): view_failures_total IS the sum of the per-category
    # lists (HV :10981-10983) — the base read BOTH and the note doubled the
    # count. A composed 1-failure report reads as 1, not 2; the boolean
    # (mechanical fail) is unchanged.
    report = _export_report(view_failures_total=1)
    report["categories"][CATEGORY]["view_failures"] = ["python/train.jsonl: unreadable view"]
    passed, note = evaluate.mechanical_pass(report)
    assert passed is False
    assert "1 view failure(s)" in note
    assert "2 view failure(s)" not in note
    # clean report: unchanged boolean and count
    clean_passed, clean_note = evaluate.mechanical_pass(_export_report())
    assert clean_passed is True
    assert "0 view failure(s)" in clean_note
    # absent top-level total: the per-category lists are the single source
    fallback = {"schema": 1, "mode": "export-check",
                "categories": {CATEGORY: {"view_failures": ["v1", "v2"], "contributors": []}}}
    fallback_passed, fallback_note = evaluate.mechanical_pass(fallback)
    assert fallback_passed is False
    assert "2 view failure(s)" in fallback_note


def test_view_failure_note_single_source_e2e(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The composed-shape report through the full loop: the persisted reason
    # names the TRUE failure count once.
    report = _export_report(view_failures_total=1)
    report["categories"][CATEGORY]["view_failures"] = ["python/train.jsonl: unreadable view"]
    harness = _Harness(tmp_path, monkeypatch, _success_spec(export_exit=3, export_report=report))
    record = _run(harness, _criteria_request()).record
    assert "1 view failure(s)" in record["verdict"]["reason"]
    assert "2 view failure(s)" not in record["verdict"]["reason"]
    assert record["verdict"]["accepted"] is False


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


def test_staging_dir_records_true_per_category_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # CA-V2-CARRIES (e): package.staging_dir names the REAL staging location —
    # <output_dir>/<category>/staging (created by the fake, mirroring the
    # harvester layout) — not the non-existent flat <output_dir>/staging.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request())
    recorded = Path(result.record["package"]["staging_dir"])
    assert recorded == result.attempt_dir / OUTPUT_DIRNAME / CATEGORY / "staging"
    assert recorded.is_dir()
    assert (recorded / "sample.jsonl").is_file()
    # the old convention path is gone (never created, never recorded)
    assert not (result.attempt_dir / OUTPUT_DIRNAME / "staging").exists()
    RECORD_VALIDATOR.validate(result.record)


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
    assert phases2 == ["open-request", "harvest", "export-check"]
    # no clear: below-gate (refine here via the C-04 swap rule) is non-terminal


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


def test_version_drift_pin() -> None:
    # CA-V2-CARRIES iter2 (V2): pyproject [project] version, the package
    # __version__ that cli.py --version reads, and the live --version output
    # are ONE truth. No hard-coded version literal here — a third pin is
    # exactly what caused V1 (bumping pyproject alone left the binary
    # printing 0.1.0 from the stale package attribute).
    with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
        declared = tomllib.load(fh)["project"]["version"]
    import corpus_architect

    assert corpus_architect.__version__ == declared
    proc = subprocess.run(
        [sys.executable, "-m", "corpus_architect", "--version"],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert corpus_architect.__version__ in proc.stdout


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


# ------------------------------------------------- CA-V2-JUDGE: advisory layer
#
# The judge is ADVISORY ONLY: it may annotate the record with
# suitability_review but must never change accepted/confidence/outcome/
# reason/criteria_results/approved_datasets. All callers are injected
# fakes — no test ever opens a socket (D3 egress fence, offline suite).


def _split_row(dataset_id: str, sha: str, n: int = 0) -> dict:
    return {
        "domain": CATEGORY,
        "header": f"header {n}",
        "full_code": f"print({n})",
        "unit_tests": [],
        "source_dataset": dataset_id,
        "sha": sha,
        "harvested_at": "2026-12-14T00:00:00Z",
    }


def _write_splits(attempt_dir: Path, n_train: int = 5, n_eval: int = 3) -> None:
    """Pre-stage the attempt's finalized split rows (the fake harvester
    writes the manifest/staging; the splits land where the judge reads
    them, under <output_dir>/<category>/)."""
    category_dir = attempt_dir / OUTPUT_DIRNAME / CATEGORY
    category_dir.mkdir(parents=True, exist_ok=True)
    for split, count in (("train", n_train), ("eval", n_eval)):
        rows = [
            _split_row(f"org/{split}-src", f"rev-{index}", index) for index in range(count)
        ]
        lines = [json.dumps(row) for row in rows]
        (category_dir / f"{split}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _judge_config() -> dict:
    return {"model": "judge-m", "base_url": "http://127.0.0.1:7/v1", "api_key": ""}


def _judge_payload(score: float) -> str:
    return json.dumps({
        "score": score,
        "aspects": [
            {
                "name": "relevance",
                "assessment": "on-intent" if score >= 0.5 else "off-intent",
                "evidence": "sampled rows reviewed against the intent",
            }
        ],
    })


def _judge_caller(payload: str):
    calls: list[dict] = []

    def caller(cfg, messages):
        calls.append({"config": dict(cfg), "messages": messages})
        return payload

    return caller, calls


def _forbidden_caller():
    def caller(cfg, messages):
        raise AssertionError("judge caller invoked")

    return caller


def _verdict_triple(record: dict) -> dict:
    """The advisory-invariant fields: byte-identical with or without a judge."""
    verdict = record["verdict"]
    return {
        "accepted": verdict["accepted"],
        "reason": verdict["reason"],
        "confidence": verdict["confidence"],
        "criteria_results": verdict["criteria_results"],
        "approved_datasets": verdict["approved_datasets"],
        "outcome": record["outcome"],
    }


def test_advisory_invariance_judge_score_zero_keeps_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # J7/J10(a): a judge that scores 0.0 on a PASSING attempt changes
    # nothing — accepted stays true, the route stays pass-to-architect.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    _write_splits(harness.root / "attempts" / REQUEST_ID / "attempt-1")
    caller, calls = _judge_caller(_judge_payload(0.0))
    judged = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=caller,
    ).record
    twin_harness = _Harness(tmp_path / "twin", monkeypatch, _success_spec())
    twin = _run(twin_harness, _criteria_request()).record
    assert _verdict_triple(judged) == _verdict_triple(twin)
    assert judged["outcome"] == "pass-to-architect"
    assert judged["verdict"]["accepted"] is True
    assert judged["verdict"]["confidence"] == evaluate.CONFIDENCE_GATE
    # the review rides the record after verdict, before outcome (J7)
    keys = list(judged)
    assert keys.index("verdict") < keys.index("suitability_review") < keys.index("outcome")
    review = judged["suitability_review"]
    assert review["assessed"] is True
    assert review["judge_model"] == "judge-m"
    assert review["score"] == 0.0  # a terrible advisory score changed nothing
    assert review["sampled"] == ["org/eval-src", "org/train-src"]  # J3 spelling
    assert review["reviewed_at"].endswith("Z")
    assert len(calls) == 1
    RECORD_VALIDATOR.validate(judged)


def test_advisory_invariance_judge_score_one_keeps_below_gate_routing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # a judge that scores 1.0 on a BELOW-GATE attempt changes nothing either.
    harness = _Harness(
        tmp_path,
        monkeypatch,
        _success_spec(manifest=_manifest(summary=_summary(train_rows=50, eval_rows=10, duplicates_skipped=400))),
    )
    _write_splits(harness.root / "attempts" / REQUEST_ID / "attempt-1")
    caller, _ = _judge_caller(_judge_payload(1.0))
    judged = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=caller,
    ).record
    twin_harness = _Harness(
        tmp_path / "twin",
        monkeypatch,
        _success_spec(manifest=_manifest(summary=_summary(train_rows=50, eval_rows=10, duplicates_skipped=400))),
    )
    twin = _run(twin_harness, _criteria_request()).record
    assert _verdict_triple(judged) == _verdict_triple(twin)
    # CA-V2-REFINE: this dup-failure shape now routes refine (rule 1) —
    # the score-1.0 judge still changes nothing about that decision.
    assert judged["outcome"] == "refine" == twin["outcome"]
    assert judged["refine_proposal"] == twin["refine_proposal"]
    assert judged["verdict"]["accepted"] is False
    assert judged["verdict"]["confidence"] < evaluate.CONFIDENCE_GATE
    assert judged["suitability_review"]["score"] == 1.0
    RECORD_VALIDATOR.validate(judged)


def test_unconfigured_judge_run_records_d3_j1_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # D3/J1: no judge config => no call at all (the sentinel caller would
    # explode), the record still carries a coherent suitability_review.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=None, judge_caller=_forbidden_caller(),
    )
    record = result.record
    review = record["suitability_review"]
    assert review["assessed"] is False
    assert review["judge_model"] is None
    assert review["score"] is None
    assert review["sampled"] == []
    assert review["aspects"] == [{
        "name": "judge_error",
        "assessment": "not assessed",
        "evidence": "judge not configured (D3): no endpoint called; nothing sent",
    }]
    persisted = json.loads((result.attempt_dir / "attempt_record.json").read_text(encoding="utf-8"))
    assert persisted["suitability_review"] == review
    RECORD_VALIDATOR.validate(persisted)


def test_configured_judge_failure_persists_j1_and_keeps_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # J1: a configured judge whose call fails yields the J1 shape; the
    # record still persists, validates, and the verdict is untouched.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    _write_splits(harness.root / "attempts" / REQUEST_ID / "attempt-1")

    def broken_caller(cfg, messages):
        raise RuntimeError("endpoint down")

    result = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=broken_caller,
    )
    record = result.record
    review = record["suitability_review"]
    assert review["assessed"] is False
    assert review["judge_model"] is None and review["score"] is None
    assert len(review["aspects"]) == 1
    assert review["aspects"][0]["name"] == "judge_error"
    assert "endpoint down" in review["aspects"][0]["evidence"]
    assert record["outcome"] == "pass-to-architect"  # advisory: routing untouched
    assert record["verdict"]["accepted"] is True
    RECORD_VALIDATOR.validate(record)


def test_corrupt_split_judge_degrades_to_j1_attempt_persists_verdict_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CA-V2-JUDGE iter2 (K2): a successful harvest whose finalized train
    # split is corrupt must NOT be aborted by the judge — the read/sample
    # fault degrades to the J1 shape, the record persists schema-valid,
    # and the verdict is identical to the same run without a judge.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    category_dir = attempt_dir / OUTPUT_DIRNAME / CATEGORY
    category_dir.mkdir(parents=True, exist_ok=True)
    (category_dir / "train.jsonl").write_text('{"broken": \n', encoding="utf-8")
    result = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=_forbidden_caller(),
    )
    record = result.record
    review = record["suitability_review"]
    assert review["assessed"] is False
    assert review["judge_model"] is None and review["score"] is None
    assert review["sampled"] == []
    assert [aspect["name"] for aspect in review["aspects"]] == ["judge_error"]
    assert "train.jsonl" in review["aspects"][0]["evidence"]
    assert record["outcome"] == "pass-to-architect"  # the harvest itself succeeded
    twin_harness = _Harness(tmp_path / "twin", monkeypatch, _success_spec())
    twin = _run(twin_harness, _criteria_request()).record
    assert _verdict_triple(record) == _verdict_triple(twin)
    persisted = json.loads((attempt_dir / "attempt_record.json").read_text(encoding="utf-8"))
    assert persisted["suitability_review"] == review
    RECORD_VALIDATOR.validate(persisted)


def test_poisoned_nan_caller_yields_j1_and_valid_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # J4/J9: a caller returning the bare NaN literal — which json.loads
    # ACCEPTS — is caught by parse_judgement, degraded to the J1 shape,
    # and the persisted file stays strict-JSON valid (no NaN anywhere).
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    _write_splits(harness.root / "attempts" / REQUEST_ID / "attempt-1")
    poison = '{"score": NaN, "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]}'
    result = loop.run_attempt(
        _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=lambda cfg, messages: poison,
    )
    review = result.record["suitability_review"]
    assert review["assessed"] is False
    assert review["judge_model"] is None and review["score"] is None
    assert len(review["aspects"]) == 1 and review["aspects"][0]["name"] == "judge_error"
    assert "finite" in review["aspects"][0]["evidence"]
    assert result.record["verdict"]["accepted"] is True  # advisory invariant holds
    raw = (result.attempt_dir / "attempt_record.json").read_text(encoding="utf-8")
    assert '"score": NaN' not in raw  # the only "NaN" is inside the evidence prose

    def _no_constants(value):
        raise AssertionError(f"non-finite JSON constant persisted: {value}")

    loaded = json.loads(raw, parse_constant=_no_constants)
    RECORD_VALIDATOR.validate(loaded)


def test_writer_refuses_nan_record_last_line_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # J7/J10(d): allow_nan=False is the LAST-LINE finiteness guard. The
    # J4 parse guard is simulated as regressed (a pass-through parse), so
    # a NaN score reaches the writer: the write must REFUSE (bounded
    # RecordError, no file) rather than persist invalid JSON. Flipping
    # allow_nan to True lets the NaN through and turns this test red.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    attempt_dir = harness.root / "attempts" / REQUEST_ID / "attempt-1"
    _write_splits(attempt_dir)
    poison = '{"score": NaN, "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}]}'

    def passthrough(text):
        data = json.loads(text)  # accepts the bare NaN literal
        return {
            "score": float(data["score"]),
            "aspects": [{"name": "a", "assessment": "b", "evidence": "c"}],
        }

    monkeypatch.setattr(judge, "parse_judgement", passthrough)
    with pytest.raises(CorpusArchitectError, match="non-finite"):
        loop.run_attempt(
            _criteria_request(), harness.stub, _llm(), backoff_s=0.0,
            judge=_judge_config(), judge_caller=lambda cfg, messages: poison,
        )
    assert not (attempt_dir / "attempt_record.json").exists()


def test_protocol_names_advisory_judge_and_d3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # J7: the emitted protocol is truthful about the judge layer — the
    # "deterministic evaluation only" phrasing is gone; the criteria ids
    # and the 0.75 gate stay.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request())
    protocol = (result.attempt_dir / "qaqc_protocol.md").read_text(encoding="utf-8")
    assert "deterministic evaluation only" not in protocol
    assert "ADVISORY" in protocol
    assert "D1" in protocol and "D3" in protocol
    for criterion in VALID_REQUEST["criteria"]:
        assert criterion["id"] in protocol
    assert "0.75" in protocol


def test_cli_judge_flags_thread_through_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    # J1: --judge-config resolves, --judge-seed parses, both thread into
    # run_attempt; with neither flag the judge is None (D3 skip) and the
    # seed is the documented default 0.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    for name in ("CA_JUDGE_MODEL", "CA_JUDGE_BASE_URL", "CA_JUDGE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(_criteria_request()), encoding="utf-8")
    judge_yaml = harness.root / "judge.yaml"
    judge_yaml.write_text(
        yaml.safe_dump({"model": "judge-m", "base_url": "http://judge:7/v1"}), encoding="utf-8"
    )
    captured: dict = {}

    def fake_run_attempt(request, harvester, llm, attempt=None, **kwargs):
        captured.clear()
        captured.update(
            request=request, harvester=harvester, llm=dict(llm), attempt=attempt, **kwargs
        )
        return loop.AttemptResult(
            record={"verdict": {"accepted": True, "confidence": 0.75}, "outcome": "pass-to-architect"},
            attempt_dir=harness.root / "attempts" / REQUEST_ID / "attempt-1",
            request_dir=harness.root / "attempts" / REQUEST_ID,
            rail=[],
        )

    monkeypatch.setattr(cli, "run_attempt", fake_run_attempt)
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
        "--judge-config", str(judge_yaml), "--judge-seed", "7",
    ]) == 0
    assert captured["judge"] == {"model": "judge-m", "base_url": "http://judge:7/v1", "api_key": ""}
    assert captured["judge_seed"] == 7
    assert captured["llm"]["model"] == "env-model"  # the harvest endpoint resolved as before
    assert cli.main([
        "run", "--request", str(request_path), "--harvester", str(harness.stub),
    ]) == 0
    assert captured["judge"] is None  # unconfigured: D3 skip, no caller
    assert captured["judge_seed"] == judge.DEFAULT_JUDGE_SEED == 0


def test_cli_rejects_judge_identical_to_harvest_endpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    # J2 at the CLI: a judge resolved from CA_JUDGE_* env identical to
    # the harvest CA_LLM_* pair exits 1 with one bounded error line, and
    # run_attempt is never reached (no workspace, no invocation).
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    monkeypatch.setenv("CA_JUDGE_MODEL", "env-model")  # == CA_LLM_MODEL
    monkeypatch.setenv("CA_JUDGE_BASE_URL", "http://127.0.0.1:9/v1")  # == CA_LLM_BASE_URL
    monkeypatch.delenv("CA_JUDGE_API_KEY", raising=False)
    request_path = harness.root / "req.json"
    request_path.write_text(json.dumps(_criteria_request()), encoding="utf-8")
    assert cli.main(["run", "--request", str(request_path), "--harvester", str(harness.stub)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error:") and "asymmetric verification" in err
    assert "Traceback" not in err
    assert harness.phases() == []
    assert not (harness.root / "attempts").exists()


# ------------------------------------------- CA-V2-REFINE: deterministic refine
#
# The below-gate route is the deterministic tightening-only rule table
# (corpus_architect/refine.py): a failed max_dup_ratio halves shape.seq_len,
# a failed min_test_pass_rate swaps the python verifier, anything else is
# request-more with NO proposal; past REFINE_MAX_ATTEMPTS (3) refine
# proposals the outcome is terminal exhausted naming the cap. The judge is
# never consulted by the refine decision (advisory invariant, pinned here
# again for refine/request-more/cap). All offline (fake harvester only).


def _dup_fail_spec():
    # Below the gate via a failed C-02 max_dup_ratio (dup 400/460 ~ 0.87 >
    # 0.5) with rows on the package (not source-exhausted). The default
    # request has shape.seq_len 300, so rule 1 fires: refine, seq_len -> 150.
    return _success_spec(
        manifest=_manifest(summary=_summary(train_rows=50, eval_rows=10, duplicates_skipped=400))
    )


def _too_few_rows_request():
    # A single min_new_rows criterion the package cannot meet: below the
    # gate with NO expressible tightening (too few rows is a source
    # question, R1-deferred) -> request-more.
    return _request(criteria=[
        {"id": "C-01", "description": "The package adds at least 100000 new rows.",
         "check": {"type": "min_new_rows", "value": 100000}},
    ])


def _refine_block(result):
    lessons_path = result.request_dir / "lessons_learned.jsonl"
    lines = lessons_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[-1])
    assert entry["attempt"] == result.record["attempt"]
    return entry["refine"]


def test_below_gate_dup_failure_routes_refine_with_persisted_proposal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # R2: below the gate, not source-exhausted, attempt 1: the dup failure
    # yields outcome refine + a top-level schema-legal refine_proposal;
    # refine is NON-terminal (tombstone left open).
    harness = _Harness(tmp_path, monkeypatch, _dup_fail_spec())
    result = _run(harness, _criteria_request())
    record = result.record
    assert record["verdict"]["confidence"] < evaluate.CONFIDENCE_GATE
    assert record["outcome"] == "refine"
    assert record["verdict"]["accepted"] is False
    proposal = record["refine_proposal"]
    assert set(proposal) == {"rationale", "based_on_criteria", "proposed_shape"}
    assert proposal["based_on_criteria"] == ["C-02"]  # only the failed dup id
    assert proposal["proposed_shape"] == {"seq_len": 150}  # 300 // 2
    assert "300" in proposal["rationale"] and "150" in proposal["rationale"]
    assert "proposed_search" not in proposal  # never: no query invention
    # the proposal sits top-level after suitability_review, before outcome
    keys = list(record)
    assert keys.index("suitability_review") < keys.index("refine_proposal") < keys.index("outcome")
    # the persisted record is byte-equal and schema-valid (the schema
    # validation of a persisted refine proposal, battery requirement)
    persisted = json.loads(
        (result.attempt_dir / "attempt_record.json").read_text(encoding="utf-8")
    )
    assert persisted == record
    RECORD_VALIDATOR.validate(persisted)
    assert persisted["refine_proposal"] == proposal
    # non-terminal: no clear-request, the tombstone stays open
    assert [entry["phase"] for entry in harness.phases()] == [
        "open-request", "harvest", "export-check",
    ]
    # R3: the lessons refine block, proposed with a null reason
    block = _refine_block(result)
    assert block == {"proposed": True, "rationale": proposal["rationale"], "reason": None}


def test_below_gate_too_few_rows_routes_request_more_no_proposal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # R2/R3: no expressible tightening -> request-more, NO refine_proposal,
    # lessons reason naming it; the tombstone stays open.
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _too_few_rows_request())
    record = result.record
    assert record["verdict"]["confidence"] < evaluate.CONFIDENCE_GATE
    assert record["outcome"] == "request-more"
    assert "refine_proposal" not in record  # protocol pin: proposal => refine
    assert "no expressible tightening" in record["verdict"]["reason"]
    RECORD_VALIDATOR.validate(record)
    assert [entry["phase"] for entry in harness.phases()] == [
        "open-request", "harvest", "export-check",
    ]
    block = _refine_block(result)
    assert block["proposed"] is False
    assert block["rationale"] is None
    assert block["reason"] is not None and "no expressible tightening" in block["reason"]
    # the existing lessons keys all survive (R3: every existing key kept)
    entry = json.loads(
        (result.request_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()[-1]
    )
    assert {"request_id", "attempt", "recorded_at", "ask", "measured", "verdict",
            "outcome", "approved_datasets", "excluded_datasets"} <= set(entry)


def test_attempt_four_below_gate_routes_terminal_exhausted_at_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # R2: a below-gate verdict PAST the cap is terminal exhausted, the
    # reason names the attempt cap (not source exhaustion), no proposal,
    # tombstone cleared. At the cap (attempt 3) the proposal still flows.
    harness = _Harness(tmp_path, monkeypatch, _dup_fail_spec())
    result = _run(harness, _criteria_request(), attempt=4)
    record = result.record
    assert record["attempt"] == 4
    assert record["outcome"] == "exhausted"
    assert "REFINE_MAX_ATTEMPTS" in record["verdict"]["reason"]
    assert "attempt cap" in record["verdict"]["reason"]
    assert "refine_proposal" not in record
    RECORD_VALIDATOR.validate(record)
    # terminal: the tombstone is cleared
    assert [entry["phase"] for entry in harness.phases()][-1] == "clear-request"
    block = _refine_block(result)
    assert block["proposed"] is False and block["rationale"] is None
    assert "attempt cap" in block["reason"]
    # the boundary: attempt 3 (== the cap) still refines, non-terminal
    harness3 = _Harness(tmp_path / "at-cap", monkeypatch, _dup_fail_spec())
    at_cap = _run(harness3, _criteria_request(), attempt=3)
    assert at_cap.record["attempt"] == 3 == refine.REFINE_MAX_ATTEMPTS
    assert at_cap.record["outcome"] == "refine"
    assert at_cap.record["refine_proposal"]["proposed_shape"] == {"seq_len": 150}
    assert [entry["phase"] for entry in harness3.phases()] == [
        "open-request", "harvest", "export-check",
    ]


def test_judge_scores_never_change_the_refine_request_more_or_cap_decisions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # R2/R4: the judge is ADVISORY — scores 0.0 and 1.0 leave the refine
    # decision (and the proposal itself) identical to a no-judge twin, a
    # 1.0 score does not rescue too-few-rows into refine, and it does not
    # soften the cap. propose_refinement is a pure function of the request
    # and the deterministic criteria results.
    request = _criteria_request()
    twin_harness = _Harness(tmp_path / "twin", monkeypatch, _dup_fail_spec())
    twin = _run(twin_harness, request).record
    assert twin["outcome"] == "refine"
    for score in (0.0, 1.0):
        harness = _Harness(tmp_path / f"j{score}", monkeypatch, _dup_fail_spec())
        _write_splits(harness.root / "attempts" / REQUEST_ID / "attempt-1")
        caller, calls = _judge_caller(_judge_payload(score))
        judged = loop.run_attempt(
            request, harness.stub, _llm(), backoff_s=0.0,
            judge=_judge_config(), judge_caller=caller,
        ).record
        assert judged["outcome"] == "refine" == twin["outcome"]
        assert judged["refine_proposal"] == twin["refine_proposal"]
        assert judged["verdict"]["confidence"] == twin["verdict"]["confidence"]
        assert judged["suitability_review"]["score"] == score
        assert len(calls) == 1
        RECORD_VALIDATOR.validate(judged)
    # a 1.0 score on a no-tightening below-gate attempt: still request-more
    rm_harness = _Harness(tmp_path / "rm", monkeypatch, _success_spec())
    _write_splits(rm_harness.root / "attempts" / REQUEST_ID / "attempt-1")
    caller, _ = _judge_caller(_judge_payload(1.0))
    rm = loop.run_attempt(
        _too_few_rows_request(), rm_harness.stub, _llm(), backoff_s=0.0,
        judge=_judge_config(), judge_caller=caller,
    ).record
    assert rm["outcome"] == "request-more"
    assert "refine_proposal" not in rm
    assert rm["suitability_review"]["score"] == 1.0
    # a 1.0 score past the cap: still terminal exhausted
    cap_harness = _Harness(tmp_path / "cap", monkeypatch, _dup_fail_spec())
    _write_splits(cap_harness.root / "attempts" / REQUEST_ID / "attempt-4")
    caller, _ = _judge_caller(_judge_payload(1.0))
    cap = loop.run_attempt(
        request, cap_harness.stub, _llm(), attempt=4, backoff_s=0.0,
        judge=_judge_config(), judge_caller=caller,
    ).record
    assert cap["outcome"] == "exhausted"
    assert "refine_proposal" not in cap
    assert "REFINE_MAX_ATTEMPTS" in cap["verdict"]["reason"]


def test_protocol_names_deterministic_tightening_only_refine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # R5: the emitted protocol is truthful about the below-gate route:
    # deterministic tightening-only refine with the attempt cap, or
    # request-more; the owner approves before re-invocation (D4).
    harness = _Harness(tmp_path, monkeypatch, _success_spec())
    result = _run(harness, _criteria_request())
    protocol = (result.attempt_dir / "qaqc_protocol.md").read_text(encoding="utf-8")
    assert "tightening-only" in protocol
    assert "REFINE_MAX_ATTEMPTS" in protocol
    assert "request-more" in protocol
    assert "D4" in protocol
    # the pre-existing pins hold: criteria ids, the gate, the judge block
    for criterion in VALID_REQUEST["criteria"]:
        assert criterion["id"] in protocol
    assert "0.75" in protocol
    assert "ADVISORY" in protocol
