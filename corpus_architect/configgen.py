"""Generated harvester configs + the local_llm source (handoff P3, D3).

The generated `categories.yaml` uses EXACTLY the harvester's accepted key
surface — the registries mirrored from the read-only reference
(gemma_dataset_harvester.py:9527-9543: CONFIG_HARVESTER_KEYS /
CONFIG_LOCAL_LLM_KEYS / CONFIG_CATEGORY_KEYS). Unknown keys are
hard-rejected by the harvester's validate_config, so the mirror is pinned
against the real registries in tests (the wrapper itself NEVER imports
the harvester — CONTRACT.md section 7, design section 8).

local_llm (design D3): the endpoint is an operator/deployment fact, never
part of the request; it resolves from --llm-config (YAML
{model, base_url, api_key}) with CA_LLM_MODEL/CA_LLM_BASE_URL/
CA_LLM_API_KEY env fallback, per key.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

import yaml

from .errors import CorpusArchitectError, LlmConfigError

# Mirror of the harvester's accepted config surface (reference, read-only).
CONFIG_TOP_LEVEL_KEYS = frozenset({"harvester", "categories"})
CONFIG_HARVESTER_KEYS = frozenset(
    {
        "top_k",
        "max_samples_per_dataset",
        "eval_holdout_ratio",
        "output_dir",
        "state_db",
        "license_allowlist",
        "license_missing_policy",
        "train_split_aliases",
        "heldout_source_splits",
        "local_llm",
    }
)
CONFIG_LOCAL_LLM_KEYS = frozenset({"model", "base_url", "api_key"})
CONFIG_CATEGORY_KEYS = frozenset({"search_query", "modality", "seq_len", "verifier"})

# Documented default (docs/HARVEST_HANDOFF.md section 3.1 example).
DEFAULT_EVAL_HOLDOUT_RATIO = 0.10

CONFIG_FILENAME = "categories.yaml"
RESTORED_CONFIG_FILENAME = "restored_operational_config.yaml"
KAGGLE_FILENAME = "kaggle_pins.yaml"
DISCOVERY_FILENAME = "discovery.yaml"
OUTPUT_DIRNAME = "harvested_datasets"
STATE_DB_FILENAME = "harvester_state.db"

LLM_ENV_NAMES: Mapping[str, str] = {
    "model": "CA_LLM_MODEL",
    "base_url": "CA_LLM_BASE_URL",
    "api_key": "CA_LLM_API_KEY",
}


def _bound(text: str) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= 400 else text[:400] + "...[truncated]"


def resolve_llm(
    llm_config_path: Path | str | None,
    env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Resolve local_llm from the --llm-config file and the env fallback (D3).

    Per key the file wins; a missing key falls back to its CA_LLM_* env
    var; api_key may finally default to "" (a keyless local endpoint is
    legal per the harvester's validate_config). model/base_url must end up
    non-empty or this raises a bounded LlmConfigError.
    """
    if env is None:
        env = os.environ
    file_values: dict[str, str] = {}
    if llm_config_path is not None:
        path = Path(llm_config_path)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise LlmConfigError(_bound(f"--llm-config could not be read: {exc}")) from exc
        if not isinstance(data, dict):
            raise LlmConfigError("--llm-config must be a YAML mapping of model/base_url/api_key")
        extra = sorted(set(data) - CONFIG_LOCAL_LLM_KEYS)
        if extra:
            raise LlmConfigError(
                f"--llm-config unknown key(s): {extra} (allowed: model, base_url, api_key)"
            )
        for key, value in data.items():
            if not isinstance(value, str):
                raise LlmConfigError(f"--llm-config '{key}' must be a string, got {type(value).__name__}")
        file_values = dict(data)
    resolved: dict[str, str] = {}
    for key, env_name in LLM_ENV_NAMES.items():
        value = file_values.get(key) or env.get(env_name, "")
        resolved[key] = str(value)
    if not resolved["model"].strip() or not resolved["base_url"].strip():
        raise LlmConfigError(
            "local_llm unresolved: supply --llm-config (YAML model/base_url/api_key) or "
            "CA_LLM_MODEL/CA_LLM_BASE_URL (design D3)"
        )
    return resolved


def _dump_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        yaml.safe_dump(payload, sort_keys=False, default_flow_style=False, allow_unicode=True),
        encoding="utf-8",
        newline="\n",
    )


def redact_config_api_key(path: Path | str) -> bool:
    """DBF-G5-EVIDENCE (V1): redact ``harvester.local_llm.api_key`` to ``""``
    in the generated config, keeping model/base_url and every other
    key/value intact; atomic UTF-8/LF rewrite. Returns whether the file was
    changed; a MISSING file is a no-op (False). An unreadable/unparseable
    config raises a bounded CorpusArchitectError — the loop's ``finally``
    guards so a redaction fault never masks the in-flight attempt
    exception, and the strict redaction check is the evidence freeze (V2).
    """
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    except (OSError, UnicodeDecodeError) as exc:
        raise CorpusArchitectError(_bound(f"generated config could not be read for redaction: {exc}")) from exc
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise CorpusArchitectError(
            _bound(f"generated config is not parseable YAML, redaction refused: {exc}")
        ) from exc
    if not isinstance(data, dict) or not isinstance(data.get("harvester"), dict):
        raise CorpusArchitectError("generated config redaction refused: harvester mapping missing")
    local_llm = data["harvester"].get("local_llm")
    if not isinstance(local_llm, dict):
        raise CorpusArchitectError("generated config redaction refused: harvester.local_llm mapping missing")
    api_key = local_llm.get("api_key")
    if not isinstance(api_key, str) or api_key == "":
        return False
    local_llm["api_key"] = ""
    payload = yaml.safe_dump(
        data, sort_keys=False, default_flow_style=False, allow_unicode=True
    ).encode("utf-8")
    temp = path.with_name(path.name + ".redact.tmp")
    try:
        temp.write_bytes(payload)
        os.replace(temp, path)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise CorpusArchitectError(_bound(f"generated config redaction could not be written: {exc}")) from exc
    return True


def write_restored_operational_config(
    frozen_config_path: Path | str,
    state_db: Path | str,
    output_dir: Path | str,
    dest_path: Path | str,
) -> Path:
    """DBF-G5-REMEDIATION (R3): derive the runtime operational config from
    the frozen redacted config, retargeted at the RESTORED workspace.

    The frozen ``categories.yaml`` stays untouched evidence; this helper
    parses it, requires the ``harvester``/``local_llm`` mappings and a
    redacted ``local_llm.api_key == ""`` (a non-redacted frozen config is a
    bounded ``CorpusArchitectError``), rewrites ONLY
    ``harvester.state_db``/``harvester.output_dir`` to the provided
    (restored) paths, preserves every other key and ``categories``, and
    writes UTF-8/LF atomically. Returns the written path."""
    frozen_path = Path(frozen_config_path)
    dest = Path(dest_path)
    try:
        raw = frozen_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CorpusArchitectError(
            _bound(f"frozen config could not be read for the operational config: {exc}")
        ) from exc
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise CorpusArchitectError(
            _bound(f"frozen config is not parseable YAML, operational config refused: {exc}")
        ) from exc
    if not isinstance(data, dict) or not isinstance(data.get("harvester"), dict):
        raise CorpusArchitectError(
            "operational config refused: the frozen config harvester mapping is missing"
        )
    harvester = data["harvester"]
    local_llm = harvester.get("local_llm")
    if not isinstance(local_llm, dict):
        raise CorpusArchitectError(
            "operational config refused: the frozen config harvester.local_llm mapping is missing"
        )
    if local_llm.get("api_key") != "":
        raise CorpusArchitectError(
            "operational config refused: the frozen config harvester.local_llm.api_key "
            "must be the empty string (redacted)"
        )
    harvester["state_db"] = Path(state_db).as_posix()
    harvester["output_dir"] = Path(output_dir).as_posix()
    local_llm["api_key"] = ""
    payload = yaml.safe_dump(
        data, sort_keys=False, default_flow_style=False, allow_unicode=True
    ).encode("utf-8")
    temp = dest.with_name(dest.name + ".tmp")
    try:
        temp.write_bytes(payload)
        os.replace(temp, dest)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise CorpusArchitectError(
            _bound(f"restored operational config could not be written: {exc}")
        ) from exc
    return dest


def generate_configs(
    request: Mapping[str, Any],
    attempt_dir: Path | str,
    llm: Mapping[str, str],
) -> dict[str, Any]:
    """Write the attempt's config files; return the record's `generated` block.

    One category named by request.category; search_query = the single
    `search` element; output_dir/state_db live under the attempt dir; the
    optional kaggle_pins.yaml / discovery.yaml ride ONLY when the request
    carries them. Paths are posix strings (portable, deterministic).
    """
    attempt_dir = Path(attempt_dir)
    limits = request["limits"]
    license_ = request["license"]
    shape = request["shape"]
    category = request["category"]

    harvester: dict[str, Any] = {
        "top_k": limits["top_k"],
        "max_samples_per_dataset": limits["max_samples_per_dataset"],
        "eval_holdout_ratio": DEFAULT_EVAL_HOLDOUT_RATIO,
        "output_dir": (attempt_dir / OUTPUT_DIRNAME).as_posix(),
        "state_db": (attempt_dir / STATE_DB_FILENAME).as_posix(),
        "license_allowlist": list(license_["allowlist"]),
        "license_missing_policy": license_["missing_policy"],
        "local_llm": {key: llm[key] for key in ("model", "base_url", "api_key")},
    }
    category_entry = {
        "search_query": request["search"][0],
        "modality": shape["modality"],
        "seq_len": shape["seq_len"],
        "verifier": shape["verifier"],
    }
    config_path = attempt_dir / CONFIG_FILENAME
    _dump_yaml(config_path, {"harvester": harvester, "categories": {category: category_entry}})

    generated: dict[str, Any] = {
        "config": config_path.as_posix(),
        "kaggle_config": None,
        "discovery_config": None,
    }
    pins = request["sources"].get("kaggle_pins")
    if pins:
        kaggle_path = attempt_dir / KAGGLE_FILENAME
        _dump_yaml(kaggle_path, {"kaggle_datasets": [dict(pin) for pin in pins]})
        generated["kaggle_config"] = kaggle_path.as_posix()
    discovery = request["sources"].get("discovery")
    if discovery:
        discovery_path = attempt_dir / DISCOVERY_FILENAME
        _dump_yaml(discovery_path, {"discovery": {cat: dict(rule) for cat, rule in discovery.items()}})
        generated["discovery_config"] = discovery_path.as_posix()
    return generated
