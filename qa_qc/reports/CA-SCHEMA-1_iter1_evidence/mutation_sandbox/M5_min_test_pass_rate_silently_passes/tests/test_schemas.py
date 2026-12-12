"""Schema and protocol tests for the CA-SCHEMA-1 evolution (no network).

Positive: the evolved fixtures and both HARVEST_HANDOFF.md fenced examples
validate against the draft 2020-12 schemas.

Negative: 24 mutations that the evolved schemas must reject, each pinned to
the expected validator keyword and instance path, so the suite cannot pass
vacuously (the criteria/confidence/outcome negatives are valid under the
pre-evolution schemas and invalid under the evolved ones - the evolution is
what these tests pin).

Semantic: the cross-field rules of docs/HARVEST_HANDOFF.md section 4.1, which
JSON Schema cannot express, checked on the valid fixtures and doc examples.
"""

from __future__ import annotations

import copy
import json
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
HANDOFF_DOC = REPO_ROOT / "docs" / "HARVEST_HANDOFF.md"

REQUEST_HEADING = "## 2. The request"
RECORD_HEADING = "## 6. What this layer records per attempt"

# Owner gate (CONTRACT.md 9b/9d) - an owner rule, not a request field.
CONFIDENCE_GATE = 0.75

# The harvester's qualified_dataset_key spelling (CONTRACT.md 9d decision 3).
QUALIFIED_KEY = re.compile(r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$")

CHECK_TYPES = {"min_new_rows", "max_dup_ratio", "require_providers", "min_test_pass_rate"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


REQUEST_SCHEMA = _load(REPO_ROOT / "schemas" / "harvest_request.schema.json")
ATTEMPT_SCHEMA = _load(REPO_ROOT / "schemas" / "attempt_record.schema.json")
VALID_REQUEST = _load(FIXTURE_DIR / "valid_request.json")
VALID_RECORD = _load(FIXTURE_DIR / "valid_attempt_record.json")

REQUEST_VALIDATOR = Draft202012Validator(REQUEST_SCHEMA)
RECORD_VALIDATOR = Draft202012Validator(ATTEMPT_SCHEMA)


def _strip_jsonc(block: str) -> str:
    """Remove // and /* */ comments from a jsonc block, respecting strings."""
    out: list[str] = []
    i, n = 0, len(block)
    while i < n:
        c = block[i]
        if c == '"':
            j = i + 1
            while j < n:
                if block[j] == "\\":
                    j += 2
                    continue
                if block[j] == '"':
                    break
                j += 1
            out.append(block[i : j + 1])
            i = j + 1
            continue
        if c == "/" and i + 1 < n and block[i + 1] == "/":
            while i < n and block[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and block[i + 1] == "*":
            i = block.index("*/", i + 2) + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _doc_example(heading: str) -> dict:
    """The first ```jsonc block under `heading`, parsed after comment stripping."""
    text = HANDOFF_DOC.read_text(encoding="utf-8")
    start = text.index(heading)
    open_at = text.index("```jsonc", start)
    body_start = open_at + len("```jsonc")
    body = text[body_start : text.index("```", body_start)]
    return json.loads(_strip_jsonc(body))


def _all_valid_records() -> list[dict]:
    return [VALID_RECORD, _doc_example(RECORD_HEADING)]


# ---------------------------------------------------------------- positives


def test_schemas_compile() -> None:
    Draft202012Validator.check_schema(REQUEST_SCHEMA)
    Draft202012Validator.check_schema(ATTEMPT_SCHEMA)


def test_valid_request_fixture_validates() -> None:
    REQUEST_VALIDATOR.validate(VALID_REQUEST)


def test_valid_record_fixture_validates() -> None:
    RECORD_VALIDATOR.validate(VALID_RECORD)


def test_record_embeds_the_valid_request() -> None:
    assert VALID_RECORD["handoff"] == VALID_REQUEST


def test_record_valid_without_optional_architect_decision() -> None:
    record = copy.deepcopy(VALID_RECORD)
    del record["architect_decision"]
    RECORD_VALIDATOR.validate(record)


def test_fixture_uses_all_four_check_shapes() -> None:
    types = {criterion["check"]["type"] for criterion in VALID_REQUEST["criteria"]}
    assert types == CHECK_TYPES


# ---------------------------------------------------------------- doc examples


def test_doc_request_example_validates() -> None:
    request = _doc_example(REQUEST_HEADING)
    assert "criteria" in request
    REQUEST_VALIDATOR.validate(request)


def test_doc_record_example_validates() -> None:
    record = _doc_example(RECORD_HEADING)
    RECORD_VALIDATOR.validate(record)
    assert record["handoff"] == _doc_example(REQUEST_HEADING)


# ---------------------------------------------------------------- negatives

Mutator = Callable[[dict], None]


def _set(keys: tuple, value: object) -> Mutator:
    def mutate(doc: dict) -> None:
        target = doc
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value

    return mutate


def _delete(keys: tuple) -> Mutator:
    def mutate(doc: dict) -> None:
        target = doc
        for key in keys[:-1]:
            target = target[key]
        del target[keys[-1]]

    return mutate


# name -> (mutation, expected validator keyword, expected instance path prefix)
REQUEST_NEGATIVES: dict[str, tuple[Mutator, str, tuple]] = {
    "missing_criteria": (_delete(("criteria",)), "required", ()),
    "empty_criteria": (_set(("criteria",), []), "minItems", ("criteria",)),
    "unknown_check_type": (_set(("criteria", 0, "check", "type"), "min_chat_rows"), "oneOf", ("criteria", 0, "check")),
    "check_extra_key": (_set(("criteria", 0, "check", "basis"), "manifest"), "oneOf", ("criteria", 0, "check")),
    "check_missing_value": (_delete(("criteria", 0, "check", "value")), "oneOf", ("criteria", 0, "check")),
    "min_new_rows_negative": (_set(("criteria", 0, "check", "value"), -3), "oneOf", ("criteria", 0, "check")),
    "require_providers_empty": (_set(("criteria", 2, "check", "providers"), []), "oneOf", ("criteria", 2, "check")),
    "malformed_criterion_id": (_set(("criteria", 0, "id"), "C-1"), "pattern", ("criteria", 0, "id")),
    "two_query_search": (_set(("search",), ["python code", "python exercises"]), "maxItems", ("search",)),
    "unknown_verifier": (_set(("shape", "verifier"), "python_exec"), "enum", ("shape", "verifier")),
    "per_request_confidence_threshold": (_set(("confidence_threshold",), 0.9), "additionalProperties", ()),
}

RECORD_NEGATIVES: dict[str, tuple[Mutator, str, tuple]] = {
    "confidence_below_zero": (_set(("verdict", "confidence"), -0.01), "minimum", ("verdict", "confidence")),
    "confidence_above_one": (_set(("verdict", "confidence"), 1.01), "maximum", ("verdict", "confidence")),
    "missing_verdict_confidence": (_delete(("verdict", "confidence")), "required", ("verdict",)),
    "missing_verdict_criteria_results": (_delete(("verdict", "criteria_results")), "required", ("verdict",)),
    "missing_verdict_approved_datasets": (_delete(("verdict", "approved_datasets")), "required", ("verdict",)),
    "empty_criteria_results": (_set(("verdict", "criteria_results"), []), "minItems", ("verdict", "criteria_results")),
    "criteria_results_extra_key": (_set(("verdict", "criteria_results", 0, "score"), 1), "additionalProperties", ("verdict", "criteria_results", 0)),
    "criteria_results_empty_evidence": (_set(("verdict", "criteria_results", 0, "evidence"), ""), "minLength", ("verdict", "criteria_results", 0, "evidence")),
    "criteria_results_non_boolean_satisfied": (_set(("verdict", "criteria_results", 0, "satisfied"), "yes"), "type", ("verdict", "criteria_results", 0, "satisfied")),
    "unknown_outcome": (_set(("outcome",), "escalate"), "enum", ("outcome",)),
    "malformed_approved_dataset_id": (_set(("verdict", "approved_datasets"), ["nvidia python instruct"]), "pattern", ("verdict", "approved_datasets", 0)),
    "unknown_architect_decision": (_set(("architect_decision", "decision"), "merge"), "enum", ("architect_decision", "decision")),
    "architect_decision_extra_key": (_set(("architect_decision", "signature"), "x"), "additionalProperties", ("architect_decision",)),
}


def _assert_rejected(validator: Draft202012Validator, doc: dict, name: str, keyword: str, prefix: tuple) -> None:
    errors = list(validator.iter_errors(doc))
    assert errors, f"{name}: the schema accepted a document it must reject"
    for error in errors:
        path = tuple(error.absolute_path)
        if error.validator == keyword and path[: len(prefix)] == prefix:
            return
    seen = sorted({(e.validator, tuple(e.absolute_path)) for e in errors})
    raise AssertionError(f"{name}: expected {keyword!r} anchored at {prefix}, got {seen}")


@pytest.mark.parametrize("name", list(REQUEST_NEGATIVES))
def test_request_negative_cases(name: str) -> None:
    mutate, keyword, prefix = REQUEST_NEGATIVES[name]
    doc = copy.deepcopy(VALID_REQUEST)
    mutate(doc)
    _assert_rejected(REQUEST_VALIDATOR, doc, name, keyword, prefix)


@pytest.mark.parametrize("name", list(RECORD_NEGATIVES))
def test_record_negative_cases(name: str) -> None:
    mutate, keyword, prefix = RECORD_NEGATIVES[name]
    doc = copy.deepcopy(VALID_RECORD)
    mutate(doc)
    _assert_rejected(RECORD_VALIDATOR, doc, name, keyword, prefix)


# ---------------------------------------------------------------- semantics
# Cross-field protocol rules (docs/HARVEST_HANDOFF.md 4.1) that JSON Schema
# cannot express; checked on every valid record.

def test_criteria_results_cover_handoff_ids_exactly_once() -> None:
    for record in _all_valid_records():
        declared = Counter(c["id"] for c in record["handoff"]["criteria"])
        reported = Counter(r["criterion_id"] for r in record["verdict"]["criteria_results"])
        assert declared == reported  # rule (a): no gaps, no duplicates


def test_confidence_equals_satisfied_fraction() -> None:
    for record in _all_valid_records():
        results = record["verdict"]["criteria_results"]
        expected = sum(1 for r in results if r["satisfied"]) / len(results)
        assert record["verdict"]["confidence"] == pytest.approx(expected)  # rule (b)


def test_min_test_pass_rate_never_silently_passes() -> None:
    for record in _all_valid_records():
        checks = {c["id"]: c["check"] for c in record["handoff"]["criteria"]}
        for result in record["verdict"]["criteria_results"]:
            if checks[result["criterion_id"]]["type"] != "min_test_pass_rate":
                continue
            # rule (c): until EXEC-1 lands, unsatisfied with verifier-unavailable evidence.
            assert result["satisfied"] is False
            assert "EXEC-1" in result["evidence"]
            assert "verifier" in result["evidence"].lower()


def test_gate_routes_records() -> None:
    for record in _all_valid_records():
        confidence = record["verdict"]["confidence"]
        if confidence >= CONFIDENCE_GATE:
            assert record["outcome"] == "pass-to-architect"  # rule (d)
        else:
            assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}


def test_record_fixture_sits_exactly_on_the_gate() -> None:
    # Boundary pin: confidence 3/4 = 0.75 routes to pass-to-architect.
    assert VALID_RECORD["verdict"]["confidence"] == CONFIDENCE_GATE
    assert VALID_RECORD["outcome"] == "pass-to-architect"


def test_approved_datasets_use_qualified_key_spelling() -> None:
    for record in _all_valid_records():
        for dataset in record["verdict"]["approved_datasets"]:
            assert QUALIFIED_KEY.fullmatch(dataset), dataset  # rule (e), spelling part


def test_approved_datasets_allow_empty() -> None:
    record = copy.deepcopy(VALID_RECORD)
    record["verdict"]["approved_datasets"] = []
    RECORD_VALIDATOR.validate(record)


def test_architect_decision_uses_owner_vocabulary() -> None:
    for record in _all_valid_records():
        decision = record.get("architect_decision")
        if decision is not None:  # rule (f)
            assert decision["decision"] in {"submit", "return-for-archival"}
            assert decision["decided_at"]
            assert "pass-to-architect" == record["outcome"]


def test_criteria_ids_unique() -> None:
    ids = [c["id"] for c in VALID_REQUEST["criteria"]]
    assert len(ids) == len(set(ids))
