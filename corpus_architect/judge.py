"""The ADVISORY suitability judge — design option C (CA-V2-JUDGE).

A separate, optional judge endpoint reviews the attempt's finalized
package: a deterministic 5-row sample (3 train / 2 eval, owner decision
D1, seed default 0 / --judge-seed) is prompted with the request's intent
and criteria descriptions, and the parsed review rides the attempt record
as `suitability_review` — placed outside `verdict`, deliberately: the
review is evidence and NEVER changes accepted/confidence/outcome/reason/
criteria_results/approved_datasets (advisory invariant, design §2).

Egress discipline (owner decision D3): nothing is ever sent unless an
explicit judge endpoint is configured (--judge-config YAML or
CA_JUDGE_MODEL / CA_JUDGE_BASE_URL / CA_JUDGE_API_KEY). Unconfigured =>
resolve_judge returns None, review_attempt records the J1 shape
(assessed:false, judge_model:null, score:null, EXACTLY one aspect named
judge_error) and NO socket is ever opened. A configured judge that fails
(call error, unparseable payload, corrupt split files) yields the same
J1 shape and the record still persists. Asymmetric verification
(design §2): the judge must not be the same (base_url, model) pair that
harvested the data — assert_distinct_endpoint enforces it at the CLI.

Stdlib only: urllib/json/hashlib/math (+ the existing PyYAML dependency
for the config file, mirroring configgen.resolve_llm).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping

import yaml

from . import runner
from .errors import CorpusArchitectError, JudgeConfigError, JudgeResponseError

DEFAULT_JUDGE_SEED = 0
SAMPLE_K_TRAIN = 3
SAMPLE_K_EVAL = 2
HTTP_TIMEOUT_S = 30.0

JUDGE_CONFIG_KEYS = frozenset({"model", "base_url", "api_key"})
JUDGE_ENV_NAMES: Mapping[str, str] = {
    "model": "CA_JUDGE_MODEL",
    "base_url": "CA_JUDGE_BASE_URL",
    "api_key": "CA_JUDGE_API_KEY",
}

# J4: every text field in the prompt is bounded; the total prompt is capped.
FIELD_LIMIT = 1500
LIST_ITEM_LIMIT = 5
PROMPT_LIMIT = 60000

_ERROR_MAX_CHARS = 300


def _bound(text: Any) -> str:
    """Bound an operator-visible message (the repo's bounded-error idiom)."""
    text = " ".join(str(text).split())
    if len(text) > _ERROR_MAX_CHARS:
        text = text[:_ERROR_MAX_CHARS] + "...[truncated]"
    return text


# ------------------------------------------------------------- J1 (D3): config


def resolve_judge(
    judge_config_path: Path | str | None,
    env: Mapping[str, str] | None = None,
) -> dict[str, str] | None:
    """Resolve the judge endpoint from --judge-config and the CA_JUDGE_* env.

    Mirrors configgen.resolve_llm (per key the file wins, then the env
    fallback; api_key may be ""), but with its own env names — and with the
    D3 twist: UNCONFIGURED (no file and both model and base_url env empty)
    returns None instead of raising. Partially configured (model or
    base_url missing while the other is present) raises a bounded
    JudgeConfigError.
    """
    if env is None:
        env = os.environ
    file_values: dict[str, str] = {}
    if judge_config_path is not None:
        path = Path(judge_config_path)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise JudgeConfigError(_bound(f"--judge-config could not be read: {exc}")) from exc
        if not isinstance(data, dict):
            raise JudgeConfigError("--judge-config must be a YAML mapping of model/base_url/api_key")
        extra = sorted(set(data) - JUDGE_CONFIG_KEYS)
        if extra:
            raise JudgeConfigError(
                f"--judge-config unknown key(s): {extra} (allowed: model, base_url, api_key)"
            )
        for key, value in data.items():
            if not isinstance(value, str):
                raise JudgeConfigError(
                    f"--judge-config '{key}' must be a string, got {type(value).__name__}"
                )
        file_values = dict(data)
    resolved: dict[str, str] = {}
    for key, env_name in JUDGE_ENV_NAMES.items():
        resolved[key] = str(file_values.get(key) or env.get(env_name, ""))
    if judge_config_path is None and not resolved["model"].strip() and not resolved["base_url"].strip():
        return None  # D3: unconfigured — no endpoint, no egress, no raise
    if not resolved["model"].strip() or not resolved["base_url"].strip():
        missing = "base_url" if resolved["model"].strip() else "model"
        raise JudgeConfigError(
            _bound(
                "judge config partial: " + missing + " is empty; supply both via --judge-config "
                "(YAML model/base_url/api_key) or CA_JUDGE_MODEL/CA_JUDGE_BASE_URL (design D3)"
            )
        )
    return resolved


def assert_distinct_endpoint(
    judge: Mapping[str, str] | None,
    llm: Mapping[str, str],
) -> None:
    """Asymmetric verification (design §2): the judge must not be the
    mechanism that harvested the data. A judge whose (base_url.rstrip('/'),
    model) pair equals the harvest local_llm's pair raises a bounded
    JudgeConfigError naming the shared endpoint; anything else (different
    model on the same base_url, different base_url, or no judge) passes.
    """
    if judge is None:
        return
    judge_pair = (str(judge["base_url"]).rstrip("/"), str(judge["model"]))
    llm_pair = (str(llm["base_url"]).rstrip("/"), str(llm["model"]))
    if judge_pair == llm_pair:
        raise JudgeConfigError(
            _bound(
                "asymmetric verification (design section 2): the judge endpoint "
                f"({judge_pair[1]} @ {judge_pair[0]}) is identical to the harvest "
                "local_llm endpoint — configure a distinct judge"
            )
        )


# ---------------------------------------------------- J3 (D1): deterministic sample


def load_split_rows(
    output_dir: Path | str,
    category: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Read the attempt's finalized <output_dir>/<category>/{train,eval}.jsonl.

    Missing file -> []; blank lines skipped; a non-object (or non-JSON)
    line is a bounded CorpusArchitectError naming the file and line.
    """
    pools: list[list[dict[str, Any]]] = []
    for split in ("train", "eval"):
        path = Path(output_dir) / category / f"{split}.jsonl"
        pool: list[dict[str, Any]] = []
        if path.is_file():
            with path.open(encoding="utf-8") as handle:
                for number, line in enumerate(handle, start=1):
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise CorpusArchitectError(
                            _bound(f"{path.name} line {number} is not valid JSON: {exc}")
                        ) from exc
                    if not isinstance(row, dict):
                        raise CorpusArchitectError(
                            _bound(f"{path.name} line {number} is not a JSON object")
                        )
                    pool.append(row)
        pools.append(pool)
    return (pools[0], pools[1])


def _rank_digest(seed: int, split: str, index: int, row: Mapping[str, Any]) -> str:
    """The documented ranking key (J3): sha256 over the 0-based line index,
    the qualified dataset id, and the dataset revision sha — the sha is
    shared by every row of a dataset, so the index is the tiebreak."""
    source_dataset = row.get("source_dataset", "")
    sha = row.get("sha", "")
    key = f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def sample_records(
    train_rows: list[Mapping[str, Any]],
    eval_rows: list[Mapping[str, Any]],
    *,
    k_train: int = SAMPLE_K_TRAIN,
    k_eval: int = SAMPLE_K_EVAL,
    seed: int = DEFAULT_JUDGE_SEED,
) -> list[dict[str, Any]]:
    """Deterministic stratified sample (D1): 3 train / 2 eval, never padded
    across splits. Per split, every row is ranked by ascending
    sha256(f"{seed}\x00{split}\x00{index}\x00{source_dataset}\x00{sha}")
    (UTF-8) and the first min(k, len(pool)) are taken — train selections
    first (in rank order), then eval selections (in rank order). Same
    seed + input => identical selection."""
    chosen: list[dict[str, Any]] = []
    for split, pool, k in (("train", train_rows, k_train), ("eval", eval_rows, k_eval)):
        ranked = sorted(
            (_rank_digest(seed, split, index, row), index) for index, row in enumerate(pool)
        )
        for _, index in ranked[: max(0, min(k, len(pool)))]:
            chosen.append({"split": split, "row": pool[index]})
    return chosen


def sampled_dataset_ids(chosen: list[Mapping[str, Any]]) -> list[str]:
    """Sorted unique source_dataset values of the chosen rows (J3: the same
    qualified spelling as verdict.approved_datasets). Rows without a
    usable source_dataset contribute nothing."""
    ids: set[str] = set()
    for entry in chosen:
        dataset_id = entry["row"].get("source_dataset")
        if isinstance(dataset_id, str) and dataset_id.strip():
            ids.add(dataset_id)
    return sorted(ids)


# --------------------------------------------------------------- J4: prompt + parse


def _bound_value(value: Any) -> Any:
    """Bound one row value for the prompt: strings <=1500 chars, lists and
    dicts capped in size (J4: keep the total prompt bounded)."""
    if isinstance(value, str):
        return value[:FIELD_LIMIT]
    if isinstance(value, list):
        return [_bound_value(item) for item in value[:LIST_ITEM_LIMIT]]
    if isinstance(value, dict):
        return {str(key): _bound_value(item) for key, item in list(value.items())[:LIST_ITEM_LIMIT]}
    return value


def build_messages(
    request: Mapping[str, Any],
    chosen: list[Mapping[str, Any]],
) -> list[dict[str, str]]:
    """Chat messages for the judge: system instruction with the strict
    response contract, user payload with request.intent, every
    criteria[].description, and the sampled rows (each text field bounded)."""
    system = (
        "You are an ADVISORY suitability judge for a harvested dataset package. "
        "Assess how well the sampled records serve the stated intent and the declared "
        "criteria. Reply with ONLY a JSON object of the shape: "
        '{"score": <finite number 0..1>, "aspects": [{"name": "<string>", '
        '"assessment": "<string>", "evidence": "<string>"}]}. '
        "aspects must be a non-empty list; each aspect names a reviewed aspect, its "
        "assessment, and evidence quoting the sample. Your review is advisory: it "
        "never changes the deterministic verdict."
    )
    user_payload = {
        "intent": str(request["intent"])[:FIELD_LIMIT],
        "criteria": [
            {"id": criterion["id"], "description": str(criterion["description"])[:FIELD_LIMIT]}
            for criterion in request["criteria"]
        ],
        "sampled_records": [
            {"split": entry["split"], "row": _bound_value(entry["row"])} for entry in chosen
        ],
    }
    user = json.dumps(user_payload, ensure_ascii=False)
    if len(user) > PROMPT_LIMIT:
        user = user[:PROMPT_LIMIT] + "...[truncated]"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_judgement(text: str) -> dict[str, Any]:
    """Strict parse of the judge's reply (J4): a JSON object with a FINITE
    numeric score in [0,1] (bool is not a number) and a non-empty aspects
    list of objects carrying non-empty string name/assessment/evidence.
    Extra top-level keys are ignored; anything else raises a bounded
    JudgeResponseError."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise JudgeResponseError(_bound(f"judgement is not valid JSON: {exc}")) from exc
    if not isinstance(data, dict):
        raise JudgeResponseError("judgement must be a JSON object")
    if "score" not in data:
        raise JudgeResponseError("judgement is missing the required key 'score'")
    raw_score = data["score"]
    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        raise JudgeResponseError(
            _bound(f"'score' must be a number, got {type(raw_score).__name__}")
        )
    score = float(raw_score)
    if not math.isfinite(score):
        raise JudgeResponseError("'score' must be a finite number (NaN/inf rejected)")
    if score < 0.0 or score > 1.0:
        raise JudgeResponseError(_bound(f"'score' must be within [0,1], got {score}"))
    if "aspects" not in data:
        raise JudgeResponseError("judgement is missing the required key 'aspects'")
    raw_aspects = data["aspects"]
    if not isinstance(raw_aspects, list) or not raw_aspects:
        raise JudgeResponseError("'aspects' must be a non-empty list")
    aspects: list[dict[str, str]] = []
    for index, aspect in enumerate(raw_aspects):
        if not isinstance(aspect, dict):
            raise JudgeResponseError(_bound(f"aspect {index} must be a JSON object"))
        extra = sorted(set(aspect) - {"name", "assessment", "evidence"})
        if extra:
            raise JudgeResponseError(_bound(f"aspect {index} unknown key(s): {extra}"))
        built: dict[str, str] = {}
        for key in ("name", "assessment", "evidence"):
            value = aspect.get(key)
            if not isinstance(value, str) or not value.strip():
                raise JudgeResponseError(
                    _bound(f"aspect {index} '{key}' must be a non-empty string")
                )
            built[key] = value
        aspects.append(built)
    return {"score": score, "aspects": aspects}


# ----------------------------------------------------------------- J5: HTTP caller


def http_judge_caller(
    judge_config: Mapping[str, str],
) -> Callable[[Mapping[str, str], list[dict[str, str]]], str]:
    """Build the stdlib HTTP caller for an OpenAI-style chat endpoint (J5).

    The returned caller(cfg, messages) POSTs {model, messages} to
    cfg['base_url'].rstrip('/') + '/chat/completions' with
    Content-Type: application/json and Authorization: Bearer <api_key> ONLY
    when the api_key is non-empty, under a bounded timeout, and returns
    choices[0].message.content. Transport/HTTP/JSON-shape failures raise a
    bounded JudgeResponseError. Tests inject fake callers instead; this
    path is never exercised offline.
    """

    def caller(cfg: Mapping[str, str], messages: list[dict[str, str]]) -> str:
        url = str(cfg["base_url"]).rstrip("/") + "/chat/completions"
        payload = json.dumps({"model": cfg["model"], "messages": messages, "temperature": 0})
        headers = {"Content-Type": "application/json"}
        api_key = str(cfg.get("api_key", ""))
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        request = urllib.request.Request(  # noqa: S310 - the operator-configured judge endpoint
            url, data=payload.encode("utf-8"), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S) as response:
                body = response.read().decode("utf-8")
        except (urllib.error.URLError, OSError) as exc:
            raise JudgeResponseError(_bound(f"judge endpoint unreachable: {exc}")) from exc
        try:
            data = json.loads(body)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise JudgeResponseError(_bound(f"judge response has no choices[0].message.content: {exc}")) from exc
        if not isinstance(content, str):
            raise JudgeResponseError(
                _bound(f"choices[0].message.content must be a string, got {type(content).__name__}")
            )
        return content

    return caller


# ------------------------------------------------- J6: review builder + J1 shape


def _unassessed(evidence: str) -> dict[str, Any]:
    """The J1 shape: assessed:false, judge_model:null, score:null, and
    EXACTLY one aspect named judge_error (the writer invariant the
    CA-V2-SCHEMA-OVERLAY auditor flagged; the schema overlay deliberately
    leaves the aspect count unconstrained, so the writer pins it)."""
    return {
        "assessed": False,
        "judge_model": None,
        "score": None,
        "aspects": [
            {"name": "judge_error", "assessment": "not assessed", "evidence": evidence}
        ],
        "sampled": [],
        "reviewed_at": runner.utc_now(),
    }


def review_attempt(
    request: Mapping[str, Any],
    output_dir: Path | str,
    judge: Mapping[str, str] | None,
    *,
    seed: int = DEFAULT_JUDGE_SEED,
    caller: Callable[[Mapping[str, str], list[dict[str, str]]], str] | None = None,
) -> dict[str, Any]:
    """Build the attempt's suitability_review (J6). ALWAYS returns a complete,
    schema-coherent review dict — the judge is advisory, so every failure
    degrades to the J1 shape instead of raising:

    - judge is None (D3 unconfigured): no endpoint called, nothing sent;
    - configured but the finalized splits are unreadable/corrupt: the
      read/sample fault is recorded in the same J1 shape — the judge
      never aborts the attempt;
    - configured but zero sampleable rows: the caller is never invoked;
    - configured + rows but the caller raises or parse_judgement rejects
      the payload: one judge_error aspect names the bounded failure;
    - success: assessed:true, judge_model = the model id ONLY (J2),
      the parsed score/aspects, the sampled dataset ids (J3), reviewed_at.
    """
    if judge is None:
        return _unassessed("judge not configured (D3): no endpoint called; nothing sent")
    try:
        train_rows, eval_rows = load_split_rows(output_dir, request["category"])
        chosen = sample_records(train_rows, eval_rows, k_train=SAMPLE_K_TRAIN, k_eval=SAMPLE_K_EVAL, seed=seed)
    except Exception as exc:  # noqa: BLE001 - advisory: a read/sample fault is recorded, never fatal
        return _unassessed(_bound(f"judge failure: {type(exc).__name__}: {exc}"))
    if not chosen:
        return _unassessed(
            "no sampleable rows: the attempt's finalized train/eval splits are empty "
            "or absent; judge not called"
        )
    active_caller = caller if caller is not None else http_judge_caller(judge)
    messages = build_messages(request, chosen)
    try:
        raw = active_caller(judge, messages)
        parsed = parse_judgement(raw)
    except Exception as exc:  # noqa: BLE001 - advisory: any judge failure is recorded, never fatal
        return _unassessed(_bound(f"judge failure: {type(exc).__name__}: {exc}"))
    return {
        "assessed": True,
        "judge_model": str(judge["model"]),
        "score": parsed["score"],
        "aspects": parsed["aspects"],
        "sampled": sampled_dataset_ids(chosen),
        "reviewed_at": runner.utc_now(),
    }
