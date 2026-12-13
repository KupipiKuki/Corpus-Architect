"""Schema and protocol tests for the CA-SCHEMA-1 evolution (no network).

Positive: the evolved fixtures and both HARVEST_HANDOFF.md fenced examples
validate against the draft 2020-12 schemas.

Negative: 26 mutations that the evolved schemas must reject, each pinned to
the expected validator keyword and instance path, so the suite cannot pass
vacuously (the criteria/confidence/outcome negatives are valid under the
pre-evolution schemas and invalid under the evolved ones - the evolution is
what these tests pin; the outcome_accept_* negatives pin the value that was
retired from the enum in iteration 3).

Semantic: the cross-field rules of docs/HARVEST_HANDOFF.md section 4.1, which
JSON Schema cannot express, checked on the valid fixtures and doc examples.

CA-V2-SCHEMA (additive judgement layer, 2026-12-13): the two optional top-level
objects suitability_review and refine_proposal, pinned with two new positive
fixtures and 22 further anchored negatives, plus four semantic pins (score and
judge_model nullity coupling, the inconclusive assessed:false review shape,
refine_proposal => outcome "refine", and the proposed_shape.verifier enum
drift pin against harvest_request.shape.verifier). The three pre-existing
fixtures and the doc example stay byte-identical and validate unchanged - the
extension is additive.

CA-V2-SCHEMA-HARDEN (2026-12-13, auditor-sweep closure; schemas FENCED): 30
further anchored negatives pin every live constraint the 74-mutation sweep
found unpinned (19 `type`, 7 `minLength`, the two aspect `required` entries,
`proposed_shape.minProperties: 1`, `proposed_shape.seq_len.minimum: 1`), so a
repeat sweep leaves only the two harmless survivors (aspects `minItems: 0` has
no effect; the proposed_shape.verifier `type` is guarded by its enum). These
are regression pins: the base schema already rejects every mutated record. Two
new semantic pins cover the auditor's findings 2 and 3: `assessed` is True iff
judge_model and score are non-null (the counter-witnesses were schema-legal
then - CA-V2-SCHEMA-OVERLAY flipped them to rejection, see below), and a
non-null score must be FINITE (a schema-legal NaN is rejected only by the
predicate; the future writer must serialize with allow_nan=False).

CA-V2-SCHEMA-OVERLAY (2026-12-13, auditor overlay ruling adopted): the
suitability coupling became STRUCTURAL - a top-level allOf if/then overlay in
attempt_record.schema.json rejects every incoherent assessed/judge_model/score
shape (assessed true with a null pair, assessed false with a non-null pair,
and the single-sided variants) at `type` on the violated property, pinned by
the rewritten counter-witness halves with the FULL error set. The predicates
remain as the reader-side belt. The J1 failed-judge shape (assessed false,
null pair, one judge_error aspect) and the empty-lists inconclusive shape
validate - the overlay does not touch aspects/sampled. NaN stays schema-legal
(the bounds cannot reject it); the finite-score test is unchanged. Also added:
the two single-sided refine_proposal positives (search-only, shape-only).

Document: section 4.1's normative prose is pinned too (the gate-routing block,
rule (d)'s sentences, the documented outcome vocabulary, and the absence of the
inverse "regardless of confidence" route), so a doc-only edit that contradicts
the owner's gate fails the suite.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

# CA-V2-CARRIES (g): this suite previously RE-DECLARED the owner gate as an
# independent literal; nothing pinned it to the wrapper's value (threshold-
# drift gap). The gate constant now flows from its single production source.
from corpus_architect import evaluate

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
HANDOFF_DOC = REPO_ROOT / "docs" / "HARVEST_HANDOFF.md"
CONTRACT_DOC = REPO_ROOT / "docs" / "CONTRACT.md"

REQUEST_HEADING = "## 2. The request"
RECORD_HEADING = "## 6. What this layer records per attempt"
SECTION_41_HEADING = "### 4.1 Criteria, confidence, and the 0.75 gate"
SECTION_5_HEADING = "## 5. Operational constraints"

# Owner gate (CONTRACT.md 9b/9d) - an owner rule, not a request field.
# CA-V2-CARRIES (g): aliased to evaluate.CONFIDENCE_GATE (no independent
# re-declaration); test_gate_constant_pinned below cross-checks the OWNER
# VALUE, so neither the alias nor the rule can drift silently.
CONFIDENCE_GATE = evaluate.CONFIDENCE_GATE

# The harvester's qualified_dataset_key spelling (CONTRACT.md 9d decision 3).
QUALIFIED_KEY = re.compile(r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$")

CHECK_TYPES = {"min_new_rows", "max_dup_ratio", "require_providers", "min_test_pass_rate"}

# Iteration 3 (CA-SCHEMA-1 RC1): `accept` is retired from the outcome enum - there
# is no CA-level final acceptance, that ruling is architect_decision.decision
# "submit" (docs/HARVEST_HANDOFF.md 4.1). Any legal outcome routes through the gate.
GATE_OUTCOMES = {"refine", "request-more", "exhausted", "blocked", "pass-to-architect"}

# Phrases that would reinstate the iteration-1 contradicted route (RC2).
INVERSE_GATE_PHRASES = (
    "regardless of confidence",
    "irrespective of confidence",
    "independent of confidence",
    "no matter the confidence",
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


REQUEST_SCHEMA = _load(REPO_ROOT / "schemas" / "harvest_request.schema.json")
ATTEMPT_SCHEMA = _load(REPO_ROOT / "schemas" / "attempt_record.schema.json")
VALID_REQUEST = _load(FIXTURE_DIR / "valid_request.json")
VALID_RECORD = _load(FIXTURE_DIR / "valid_attempt_record.json")
VALID_RECORD_BELOW_GATE = _load(FIXTURE_DIR / "valid_attempt_record_below_gate.json")
# CA-DOC-1 (D3): the mechanical-fail shape - confidence at 1.0, accepted vetoed by
# the export gate, outcome still pass-to-architect. Schema-VALID; mechanical_pass is
# NOT a field here (the schema is closed and does not carry it; the pin models it).
VALID_RECORD_MECHANICAL_FAIL = _load(FIXTURE_DIR / "valid_attempt_record_mechanical_fail.json")
# CA-V2-SCHEMA: the two new positive fixtures for the additive judgement layer.
# valid_attempt_record_suitability.json carries a suitability_review (assessed
# true, non-null judge_model/score, aspects >= 1, sampled >= 1);
# valid_attempt_record_refine_proposal.json carries a refine_proposal on a
# refine-outcome record with both proposed_search and proposed_shape.
VALID_RECORD_SUITABILITY = _load(FIXTURE_DIR / "valid_attempt_record_suitability.json")
VALID_RECORD_REFINE_PROPOSAL = _load(FIXTURE_DIR / "valid_attempt_record_refine_proposal.json")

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
    return [
        VALID_RECORD,
        VALID_RECORD_BELOW_GATE,
        VALID_RECORD_MECHANICAL_FAIL,
        VALID_RECORD_SUITABILITY,
        VALID_RECORD_REFINE_PROPOSAL,
        _doc_example(RECORD_HEADING),
    ]


# CA-DOC-1 (D2): the verdict triple splits the mechanical veto (`accepted`) from the
# confidence routing (`outcome`, rule (d)). `mechanical_pass` is protocol state, not
# an attempt_record field - the schema is closed (additionalProperties:false) and
# deliberately does not carry it - so the canonical pin models it per record: every
# record above is mechanically clean except VALID_RECORD_MECHANICAL_FAIL, the veto
# witness that makes the mechanical conjunct load-bearing.
_MECHANICAL_FAIL_ID = VALID_RECORD_MECHANICAL_FAIL["request_id"]


def _records_with_mechanical_pass() -> list[tuple[dict, bool]]:
    return [
        (record, record["request_id"] != _MECHANICAL_FAIL_ID)
        for record in _all_valid_records()
    ]


# ----------------------------------------------------------- doc prose helpers
# Iteration 3 (RC2/RC1): section 4.1's normative prose is pinned, not just its
# JSON examples. All matching is whitespace-normalised, so re-wrapping a paragraph
# cannot flip a pin; changing what the rule *says* can.


def _norm(text: str) -> str:
    """Collapse every whitespace run (including newlines) to a single space."""
    return " ".join(text.split())


def _section_41() -> str:
    """Raw markdown of docs/HARVEST_HANDOFF.md section 4.1."""
    text = HANDOFF_DOC.read_text(encoding="utf-8")
    start = text.index(SECTION_41_HEADING)
    return text[start : text.index(SECTION_5_HEADING, start)]


def _fenced_blocks(markdown: str) -> list[str]:
    """Bodies of every ```-fenced block in `markdown`, fence lines excluded."""
    blocks: list[str] = []
    current: list[str] | None = None
    for line in markdown.split("\n"):
        if line.strip().startswith("```"):
            if current is None:
                current = []
            else:
                blocks.append("\n".join(current))
                current = None
            continue
        if current is not None:
            current.append(line)
    assert current is None, "unbalanced code fence in docs/HARVEST_HANDOFF.md"
    return blocks


def _gate_block() -> str:
    """The 4.1 gate-routing block (the fenced block that compares confidence to
    the gate and shows an arrow). Deliberately NOT selected by the presence of
    `pass-to-architect`: a rewrite that changes where the gate routes must fail
    the route assertions below, not merely make the block unfindable."""
    candidates = [block for block in _fenced_blocks(_section_41()) if "0.75" in block and "->" in block]
    assert len(candidates) == 1, (
        f"expected exactly one gate-routing block in 4.1, found {len(candidates)}"
    )
    return candidates[0]


def _route_segments(block: str) -> dict[str, str]:
    """Group the gate block into route segments keyed 'GE' / 'LT'.

    A segment starts at a line that compares `confidence` to the gate and absorbs
    the continuation lines under it, so the block may be re-wrapped freely.
    """
    comparison = re.compile(r"confidence\s*(>=|<=|>|<)\s*0\.75", re.IGNORECASE)
    segments: dict[str, list[str]] = {}
    key: str | None = None
    for raw in block.split("\n"):
        line = _norm(raw)
        if not line:
            continue
        match = comparison.match(line)
        if match:
            key = "GE" if match.group(1) in (">=", ">") else "LT"
            segments.setdefault(key, []).append(line)
        elif key is not None:
            segments[key].append(line)
    return {name: _norm(" ".join(lines)) for name, lines in segments.items()}


def _routes_through_the_gate(record: dict) -> bool:
    """4.1d: at/above the gate the only legal outcome is `pass-to-architect`;
    below it, refine/request-more or a terminal exhausted/blocked.

    The schema carries a flat enum, so this is protocol, not validation - which is
    why the predicate is applied to constructed records as well as the valid set.
    """
    confidence = record["verdict"]["confidence"]
    outcome = record["outcome"]
    if confidence >= CONFIDENCE_GATE:
        return outcome == "pass-to-architect"
    return outcome in GATE_OUTCOMES - {"pass-to-architect"}


def _submit_rule_names_an_approved_dataset(record: dict) -> bool:
    """4.1f coupling (RC3): a `submit` ruling implies >= 1 approved dataset.

    JSON Schema has no conditional keywords here, so `submit` + `[]` is
    schema-legal but incoherent: a submission that approves no data routes
    nothing downstream. `[]` is coherent only with `return-for-archival`.
    """
    decision = record.get("architect_decision")
    if decision is not None and decision["decision"] == "submit":
        return len(record["verdict"]["approved_datasets"]) >= 1
    return True


# ---------------------------------------------------------------- positives


def test_schemas_compile() -> None:
    Draft202012Validator.check_schema(REQUEST_SCHEMA)
    Draft202012Validator.check_schema(ATTEMPT_SCHEMA)


def test_valid_request_fixture_validates() -> None:
    REQUEST_VALIDATOR.validate(VALID_REQUEST)


def test_valid_record_fixture_validates() -> None:
    RECORD_VALIDATOR.validate(VALID_RECORD)


def test_below_gate_record_fixture_validates() -> None:
    RECORD_VALIDATOR.validate(VALID_RECORD_BELOW_GATE)


def test_below_gate_record_embeds_a_valid_request() -> None:
    REQUEST_VALIDATOR.validate(VALID_RECORD_BELOW_GATE["handoff"])


def test_mechanical_fail_record_fixture_validates() -> None:
    # CA-DOC-1 (D3): the mechanical-fail shape is schema-VALID - the veto is a
    # protocol rule the semantic pin enforces, not something the record encodes
    # (no new fields; the schema is deliberately not coupled accepted->confidence).
    RECORD_VALIDATOR.validate(VALID_RECORD_MECHANICAL_FAIL)
    REQUEST_VALIDATOR.validate(VALID_RECORD_MECHANICAL_FAIL["handoff"])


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


# ------------------------------------- CA-LOOP-1 P11 (design D2): enum fix
def test_python_io_exec_verifier_validates() -> None:
    # D2 positive test: the verified CA<->HV divergence is closed — the
    # harvester's VERIFIER_STRATEGIES carries python_io_exec (the EXEC-1B
    # opt-in io_exec executor, reference gemma_dataset_harvester.py:3776-
    # 3782), so a request asking for it validates. Additive only.
    doc = copy.deepcopy(VALID_REQUEST)
    doc["shape"]["verifier"] = "python_io_exec"
    REQUEST_VALIDATOR.validate(doc)


def test_verifier_enum_pins_the_harvester_accepted_spellings() -> None:
    # Pin the SCHEMA enum itself, not a hard-coded literal elsewhere: the
    # four original spellings plus the D2 addition, nothing invented. The
    # unknown_verifier negative still uses a genuinely unknown name.
    enum = REQUEST_SCHEMA["properties"]["shape"]["properties"]["verifier"]["enum"]
    assert set(enum) == {
        "python_ast_exec",
        "python_io_exec",
        "java_static",
        "sympy_symbolic",
        "factual_qa",
    }
    assert "python_exec" not in enum
    assert "io_exec" not in enum  # the internal strategy name is not an accepted spelling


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


def _accept_at_full_confidence(doc: dict) -> None:
    """The auditor's exact probe shape (iteration-1 audit, finding 1): confidence
    1.0 + outcome "accept" was schema-legal and passed the whole 47-test suite,
    i.e. an escape from the gate that never involved the primary architect.
    Retiring `accept` from the enum must reject it at the `outcome` keyword."""
    doc["verdict"]["confidence"] = 1.0
    doc["outcome"] = "accept"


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
    # RC1 (iteration-1 audit finding 1): `accept` is retired from the enum, so the
    # gate bypass is impossible at any confidence, not merely routed around.
    "outcome_accept_retired": (_set(("outcome",), "accept"), "enum", ("outcome",)),
    "outcome_accept_at_full_confidence": (
        _accept_at_full_confidence,
        "enum",
        ("outcome",),
    ),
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


def _assert_exact_rejections(
    validator: Draft202012Validator, doc: dict, name: str, expected: set[tuple[str, tuple]]
) -> None:
    """CA-V2-SCHEMA-OVERLAY: the rejection form for the now-structural coupling
    shapes. Unlike _assert_rejected (>= 1 anchored error), this pins the FULL
    error set: every rejection at its keyword and complete instance path, and
    nothing else - the allOf overlay must add exactly the expected type errors."""
    errors = {(error.validator, tuple(error.absolute_path)) for error in validator.iter_errors(doc)}
    assert errors == expected, (
        f"{name}: expected exactly {sorted(map(repr, expected))}, got {sorted(map(repr, errors))}"
    )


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


# ------------------------------------- ID-LOCKSTEP-1: request_id full-match
# Cross-repo lockstep with the Dataset Harvester (TOMB-1 auditor finding 1,
# owner direction 2026-12-12). The schema pattern STAYS the ECMA-portable
# shared spelling (`$` anchors; in ECMA, `$` means end-of-input and rejects a
# trailing newline). The full-string requirement is a documented CONTRACT
# (docs/HARVEST_HANDOFF.md 2; the schema description) enforced by the
# harvester's re.fullmatch - tombstone rows are created there. Python differs
# from ECMA: `$` inside re.match accepts ONE trailing newline, and jsonschema
# evaluates `pattern` with Python re - so the library ACCEPTS a newline-padded
# id that the contract forbids. These tests pin BOTH behaviors: the intent
# (Python re.fullmatch rejects the newline id, plain id accepted) and the
# known jsonschema artifact (it accepts the newline id), so a future
# jsonschema that tightens `$` fails the artifact pin instead of silently
# changing validation semantics.

REQUEST_ID_PATTERN = REQUEST_SCHEMA["properties"]["request_id"]["pattern"]
PLAIN_RID = VALID_REQUEST["request_id"]
NEWLINE_RID = PLAIN_RID + "\n"


def test_request_id_pattern_is_the_shared_ecma_spelling() -> None:
    # B1/C1: the pattern is the literal shared contract string, anchored
    # with `$` (NOT `\Z`) - byte-identical to the harvester's
    # _REQUEST_ID_PATTERN. Tightening it here would break ECMA portability
    # (the architect's binding design decision) and the lockstep.
    assert REQUEST_ID_PATTERN == "^REQ-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"


def test_request_id_full_match_intent() -> None:
    # B2 intent pin: the CONTRACT is full-string. The plain id matches;
    # every padded shape - trailing newline (the finding-1 shape), double
    # newline, CRLF, space, tab, leading whitespace, embedded newline -
    # fails Python re.fullmatch.
    assert re.fullmatch(REQUEST_ID_PATTERN, PLAIN_RID)
    for rejected in (
        NEWLINE_RID,
        PLAIN_RID + "\n\n",
        PLAIN_RID + "\r\n",
        PLAIN_RID + " ",
        PLAIN_RID + "\t",
        " " + PLAIN_RID,
        "\n" + PLAIN_RID,
        PLAIN_RID[:10] + "\n" + PLAIN_RID[10:],  # embedded newline
    ):
        assert re.fullmatch(REQUEST_ID_PATTERN, rejected) is None, rejected


def test_jsonschema_dollar_artifact_accepts_the_newline_id() -> None:
    # B2 artifact pin (the known divergence): jsonschema 4.26.0 evaluates
    # the ECMA-`$` pattern with Python re, so "...\n" is ACCEPTED while the
    # full-match contract rejects it. Pinning the acceptance is deliberate:
    # if a future jsonschema tightens `$` to end-of-input, this test fails
    # and the contract note is re-reviewed rather than silently outdated.
    doc = copy.deepcopy(VALID_REQUEST)
    doc["request_id"] = NEWLINE_RID
    assert list(REQUEST_VALIDATOR.iter_errors(doc)) == []
    # Control: the artifact is newline-specific, not a broken pattern -
    # padded/garbage shapes that Python re rejects are rejected at the
    # `pattern` keyword through jsonschema too.
    for bad in (PLAIN_RID + " ", " " + PLAIN_RID, PLAIN_RID + "1"):
        doc = copy.deepcopy(VALID_REQUEST)
        doc["request_id"] = bad
        errors = list(REQUEST_VALIDATOR.iter_errors(doc))
        assert errors and all(e.validator == "pattern" for e in errors), bad


def test_harvest_request_schema_description_states_the_full_match_contract() -> None:
    # B1: the contract lives in the schema itself - a description carrying
    # the full-string rule, the harvester fullmatch safety net, and the
    # jsonschema `$` artifact naming. Loose (whitespace-normalised) so the
    # prose can be re-wrapped but not vacated.
    description = " ".join(
        REQUEST_SCHEMA["properties"]["request_id"]["description"].split()
    ).lower()
    assert "full-string contract" in description
    assert "id-lockstep-1" in description
    assert "jsonschema" in description and "artifact" in description
    assert "harvester" in description and "fullmatch" in description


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


def test_gate_routing_predicate_rejects_the_bypass_shapes() -> None:
    # RC1 (auditor finding 1): retiring `accept` removes the named escape, but the
    # same class of bypass is any non-pass outcome at/above the gate. Rule (d) is
    # protocol (the schema has no conditional keywords), so the predicate is
    # exercised on constructed records: schema-legal, protocol-illegal.
    for record in _all_valid_records():
        assert _routes_through_the_gate(record), record["request_id"]
    for outcome in sorted(GATE_OUTCOMES - {"pass-to-architect"}):
        record = copy.deepcopy(VALID_RECORD)
        record["verdict"]["confidence"] = 1.0
        record["outcome"] = outcome
        RECORD_VALIDATOR.validate(record)
        assert _routes_through_the_gate(record) is False, outcome


def test_record_fixture_sits_exactly_on_the_gate() -> None:
    # Boundary pin: confidence 3/4 = 0.75 routes to pass-to-architect.
    assert VALID_RECORD["verdict"]["confidence"] == CONFIDENCE_GATE
    assert VALID_RECORD["outcome"] == "pass-to-architect"


def test_below_gate_record_sits_below_the_gate() -> None:
    # Mirror of the boundary pin for the < branch (FAILURE 2): rule (d)'s
    # below-gate direction is exercised on real data, not a dead branch.
    confidence = VALID_RECORD_BELOW_GATE["verdict"]["confidence"]
    assert confidence < CONFIDENCE_GATE
    assert confidence == pytest.approx(2 / 4)
    assert VALID_RECORD_BELOW_GATE["outcome"] == "refine"


def test_gate_constant_pinned_to_the_wrapper_and_the_owner_value() -> None:
    # CA-V2-CARRIES (g): the schema suite's gate is no longer an independent
    # re-declaration - it IS evaluate.CONFIDENCE_GATE (single production
    # source, import above) - and the OWNER RULE itself stays 0.75
    # (CONTRACT.md 9b/9d). Drift in either direction fails here.
    assert CONFIDENCE_GATE == evaluate.CONFIDENCE_GATE == 0.75


def test_near_gate_record_lands_in_the_drift_band() -> None:
    # CA-V2-CARRIES (g): closes the threshold-drift gap the auditor found -
    # no fixture in [0.7, 0.75). A constructed 7/10 = 0.7 record is schema-
    # legal and routes BELOW the gate (request-more/refine, never pass-to-
    # architect), pinned against the PRODUCTION gate: if
    # evaluate.CONFIDENCE_GATE ever dropped to <= 0.7 the band assertion
    # fails instead of silently re-routing this shape upward.
    record = copy.deepcopy(VALID_RECORD)
    criteria = [
        {
            "id": f"C-{index:02d}",
            "description": "near-gate witness criterion",
            "check": {"type": "min_new_rows", "value": 200},
        }
        for index in range(1, 11)
    ]
    results = [
        {
            "criterion_id": f"C-{index:02d}",
            "satisfied": index <= 7,
            "evidence": f"synthetic near-gate witness {index}",
        }
        for index in range(1, 11)
    ]
    record["handoff"]["criteria"] = criteria
    record["verdict"]["criteria_results"] = results
    record["verdict"]["confidence"] = 7 / 10  # 0.7, inside the band
    record["outcome"] = "request-more"
    REQUEST_VALIDATOR.validate(record["handoff"])
    RECORD_VALIDATOR.validate(record)
    confidence = record["verdict"]["confidence"]
    assert confidence == pytest.approx(0.7)
    assert 0.7 <= confidence < evaluate.CONFIDENCE_GATE
    assert confidence < CONFIDENCE_GATE
    assert record["outcome"] != "pass-to-architect"
    assert _routes_through_the_gate(record)  # rule (d) below-gate direction


def test_below_gate_terminal_routes_are_legal() -> None:
    # 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):
    # exhausted/blocked are terminal routes only BELOW the gate. At/above it the
    # pass-to-architect route is unconditional - see test_gate_routes_records,
    # which has no exception there.
    for outcome in ("exhausted", "blocked"):
        record = copy.deepcopy(VALID_RECORD_BELOW_GATE)
        record["outcome"] = outcome
        RECORD_VALIDATOR.validate(record)
        assert record["verdict"]["confidence"] < CONFIDENCE_GATE


def test_approved_datasets_use_qualified_key_spelling() -> None:
    for record in _all_valid_records():
        for dataset in record["verdict"]["approved_datasets"]:
            assert QUALIFIED_KEY.fullmatch(dataset), dataset  # rule (e), spelling part


def test_approved_datasets_allow_empty() -> None:
    # Schema-level only: the verdict may carry an empty approval list (an
    # unapproved or return-for-archival outcome). On a `submit` ruling it is
    # incoherent - see test_submit_with_no_approvals_fails_the_semantic_check.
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


def test_architect_decision_enum_is_owner_vocabulary() -> None:
    # RC3 / iter-1 M8: pin the schema enum ITSELF, not a hard-coded set —
    # narrowing it to ["submit"] must fail this suite.
    enum = ATTEMPT_SCHEMA["properties"]["architect_decision"]["properties"]["decision"]["enum"]
    assert set(enum) == {"submit", "return-for-archival"}


def test_return_for_archival_variant_validates() -> None:
    # RC3: exercise the second ruling. return-for-archival is a legal
    # architect_decision on a pass-to-architect record (4.1f); the second
    # variant is validated through the schema, so M8-class enum narrowing fails.
    record = copy.deepcopy(VALID_RECORD)
    record["architect_decision"] = {
        "decision": "return-for-archival",
        "decided_at": "2026-12-11T12:40:05Z",
        "reason": "Sample review found off-target rows; returned for archival.",
    }
    RECORD_VALIDATOR.validate(record)
    assert record["architect_decision"]["decision"] == "return-for-archival"
    assert record["outcome"] == "pass-to-architect"


def test_criteria_ids_unique() -> None:
    ids = [c["id"] for c in VALID_REQUEST["criteria"]]
    assert len(ids) == len(set(ids))


# -------------------------------------- iteration 3: gate-vocabulary doc + pins
# The auditor's two material findings (CA-SCHEMA-1 iteration 1-2 audit: F1 the
# ungoverned `accept` outcome, F2 the unpinned rule-(d) prose) plus the promoted
# observations RC3-RC6.


def test_outcome_enum_has_retired_accept() -> None:
    # RC1: pin the SCHEMA enum itself (the iteration-2 RC3/M8 lesson). A retained
    # `accept` is legal at any confidence - the gate bypass the auditor proved -
    # so re-adding it must fail this suite, not only the outcome_accept_* negatives.
    enum = ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]
    assert "accept" not in enum
    assert set(enum) == GATE_OUTCOMES
    assert len(enum) == len(set(enum)) == 5


def test_handoff_doc_documents_the_outcome_enum() -> None:
    # RC1: 4.1 documents the vocabulary and the dated retirement, and the documented
    # list is compared against the schema enum (not a literal), so prose and schema
    # cannot drift apart silently in either direction.
    doc = _norm(HANDOFF_DOC.read_text(encoding="utf-8"))
    enum = ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]
    assert f"The `outcome` enum is exactly `{' | '.join(enum)}`" in doc
    assert (
        "*(Retired 2026-12-11, CA-SCHEMA-1 iteration 3: the legacy `accept` value "
        "is removed." in doc
    )
    assert '"accept"' not in _norm(_gate_block())  # no accept route in the gate block


def test_handoff_doc_gate_block_routes_the_gate() -> None:
    # RC2 (audit F2): extract the 4.1 gate-routing block and pin its route lines,
    # tolerant of whitespace/re-wrapping but not of a changed route.
    segments = _route_segments(_gate_block())
    assert set(segments) == {"GE", "LT"}, segments
    above = segments["GE"].lower()
    below = segments["LT"].lower()
    assert "pass-to-architect" in above  # the only >= 0.75 route
    assert "submit" in above and "return-for-archival" in above  # the architect rules
    for rival in ("refine", "request-more", "exhausted", "blocked", "accept"):
        assert rival not in above, f"the >= 0.75 route drifted to {rival!r}: {above!r}"
    for required in ("refine", "request-more", "exhausted", "blocked"):
        assert required in below, f"4.1 lost the below-gate route {required!r}: {below!r}"
    assert "pass-to-architect" not in below  # terminal routes stay below the gate


def test_handoff_doc_rule_d_prose_states_the_one_rule() -> None:
    # RC2: both prose statements of rule (d) are pinned next to the block, so the
    # paragraph that iteration 1 failed on cannot be rewritten in place.
    doc = _norm(HANDOFF_DOC.read_text(encoding="utf-8")).lower()
    assert "the route to `pass-to-architect` is **unconditional**" in doc
    assert "`exhausted` and `blocked` are terminal routes **below the gate**" in doc
    assert "routes the outcome to `pass-to-architect` unconditionally; below the gate" in doc
    assert "exhausted/blocked terminal only there" in doc
    assert doc.count("this is the one rule (d)") == 1


def test_handoff_docs_carry_no_inverse_gate_route() -> None:
    # RC2 (iteration-1 FAILURE 1, re-armed by the auditor's mutation): the
    # contradicted phrase stays out of both normative docs.
    for path in (HANDOFF_DOC, CONTRACT_DOC):
        text = _norm(path.read_text(encoding="utf-8")).lower()
        for phrase in INVERSE_GATE_PHRASES:
            assert phrase not in text, f"{path.name} reintroduced {phrase!r}"


def test_accepted_equals_the_gate_judgement() -> None:
    # RC4 (audit F4): the triple is defined in 4.1 and pinned here - `accepted` is
    # the suitability judgement, `outcome` only says who decides next.
    # CA-DOC-1 (D2) STRENGTHENING, per the CA-LOOP-1 auditor ruling (flag a): the
    # pinned general rule is now `accepted == (confidence >= CONFIDENCE_GATE AND
    # mechanical_pass)` - the conjunct the 4.1 definition always had. The clean
    # fixtures are mechanical-pass True; VALID_RECORD_MECHANICAL_FAIL sits at
    # confidence 1.0 (>= gate) with accepted false and outcome pass-to-architect,
    # so dropping the mechanical conjunct (the pre-CA-DOC-1 assertion
    # `accepted is (confidence >= gate)`) FAILS on that record. This is a
    # strengthening, not a weakening: the old clean-fixture sweep is preserved in
    # full and one witness record extends it.
    for record, mechanical_pass in _records_with_mechanical_pass():
        gate = record["verdict"]["confidence"] >= CONFIDENCE_GATE
        assert record["verdict"]["accepted"] is (gate and mechanical_pass), record["request_id"]
    assert VALID_RECORD["verdict"]["accepted"] is True  # exactly on the gate
    assert VALID_RECORD_BELOW_GATE["verdict"]["accepted"] is False
    # The witness: at/above the gate the confidence conjunct alone is True while
    # accepted is False - the mechanical veto is what separates the two, and the
    # rule-(d) routing stands: outcome is pass-to-architect despite the veto.
    fail = VALID_RECORD_MECHANICAL_FAIL
    assert fail["verdict"]["confidence"] >= CONFIDENCE_GATE
    assert fail["verdict"]["accepted"] is False
    assert fail["outcome"] == "pass-to-architect"
    assert fail["verdict"]["approved_datasets"] == []  # a BLOCKED export approves nothing
    assert (fail["verdict"]["confidence"] >= CONFIDENCE_GATE) is not fail["verdict"]["accepted"]


def test_submit_rules_name_at_least_one_approved_dataset() -> None:
    # RC3 (audit F3): the 4.1f coupling, on every valid record - and the record set
    # must actually contain a submission for the pin to mean anything.
    submissions = [
        record
        for record in _all_valid_records()
        if (record.get("architect_decision") or {}).get("decision") == "submit"
    ]
    assert submissions, "no submit ruling is exercised by the valid record set"
    for record in _all_valid_records():
        assert _submit_rule_names_an_approved_dataset(record), record["request_id"]


def test_submit_with_no_approvals_fails_the_semantic_check() -> None:
    # RC3: the constructed incoherent variant. The schema still accepts it (it has
    # no conditional keywords, 4.1 "Protocol rules"), which is exactly why this is
    # protocol; the semantic check rejects it, and return-for-archival keeps []
    # coherent (nothing is routed downstream).
    record = copy.deepcopy(VALID_RECORD)
    record["verdict"]["approved_datasets"] = []
    assert record["architect_decision"]["decision"] == "submit"
    RECORD_VALIDATOR.validate(record)
    assert _submit_rule_names_an_approved_dataset(record) is False
    returned = copy.deepcopy(record)
    returned["architect_decision"]["decision"] = "return-for-archival"
    assert _submit_rule_names_an_approved_dataset(returned) is True


def test_below_gate_fixture_exercises_the_acceptance_criteria_duality() -> None:
    # RC6 (audit F6): the attempt-level `acceptance` floors are looser than the
    # requirement-level `criteria` bars, so "where the two overlap, criteria is
    # authoritative" (4) is exercised on data instead of assumed.
    acceptance = VALID_RECORD_BELOW_GATE["handoff"]["acceptance"]
    checks = {c["id"]: c["check"] for c in VALID_RECORD_BELOW_GATE["handoff"]["criteria"]}
    measured = VALID_RECORD_BELOW_GATE["measured"]
    assert acceptance["min_new_rows"] != checks["C-01"]["value"]
    assert acceptance["max_dup_ratio"] != checks["C-02"]["value"]
    assert measured["new_rows"] >= acceptance["min_new_rows"]  # acceptance floor met
    assert measured["new_rows"] < checks["C-01"]["value"]  # criteria bar missed: C-01
    assert measured["dup_ratio"] <= checks["C-02"]["value"] <= acceptance["max_dup_ratio"]
    results = {
        r["criterion_id"]: r["satisfied"]
        for r in VALID_RECORD_BELOW_GATE["verdict"]["criteria_results"]
    }
    assert results["C-01"] is False and results["C-02"] is True


# ------------------------------------ CA-V2-SCHEMA: judgement-layer fields
# The two optional top-level objects (docs/DESIGN_CLI_WRAPPER_V2.md section 4,
# owner-approved 2026-12-13): suitability_review and refine_proposal. The two
# new positive fixtures pin the shape; 52 anchored negatives pin the closures
# (22 from CA-V2-SCHEMA: required lists, additionalProperties:false, bounds,
# patterns, the anyOf; 30 from CA-V2-SCHEMA-HARDEN: every live `type`,
# `minLength`, aspect `required`, `minProperties` and `minimum` the auditor's
# 74-mutation sweep found unpinned); optionality and the unchanged required
# lists pin the additive-only rule; the six semantic pins cover what JSON
# Schema cannot express (three cross-field protocol rules, the verifier-enum
# drift pin, the assessed coupling and the finite-score rule).


def test_suitability_review_fixture_validates() -> None:
    RECORD_VALIDATOR.validate(VALID_RECORD_SUITABILITY)
    REQUEST_VALIDATOR.validate(VALID_RECORD_SUITABILITY["handoff"])
    review = VALID_RECORD_SUITABILITY["suitability_review"]
    # S4 positive shape: assessed true, non-null judge_model and score,
    # >= 1 aspect, >= 1 sampled id, reviewed_at.
    assert review["assessed"] is True
    assert isinstance(review["judge_model"], str) and review["judge_model"]
    assert isinstance(review["score"], (int, float)) and 0 <= review["score"] <= 1
    assert len(review["aspects"]) >= 1
    assert len(review["sampled"]) >= 1
    assert review["reviewed_at"]


def test_refine_proposal_fixture_validates() -> None:
    RECORD_VALIDATOR.validate(VALID_RECORD_REFINE_PROPOSAL)
    REQUEST_VALIDATOR.validate(VALID_RECORD_REFINE_PROPOSAL["handoff"])
    proposal = VALID_RECORD_REFINE_PROPOSAL["refine_proposal"]
    # S4 positive shape: a refine outcome, non-empty rationale, >= 1 criterion,
    # and both proposal sides present (the anyOf accepts either alone).
    assert VALID_RECORD_REFINE_PROPOSAL["outcome"] == "refine"
    assert proposal["rationale"]
    assert len(proposal["based_on_criteria"]) >= 1
    assert proposal["proposed_search"]
    assert proposal["proposed_shape"]


def test_v1_records_validate_with_neither_new_field() -> None:
    # S3: a v1 record carrying neither new field validates unchanged - the
    # three pre-existing fixtures and the fenced doc example, untouched.
    for record in (
        VALID_RECORD,
        VALID_RECORD_BELOW_GATE,
        VALID_RECORD_MECHANICAL_FAIL,
        _doc_example(RECORD_HEADING),
    ):
        assert "suitability_review" not in record
        assert "refine_proposal" not in record
        RECORD_VALIDATOR.validate(record)


def test_new_judgement_fields_are_optional() -> None:
    # S3: stripping both new fields from the new fixtures leaves valid
    # records - the fields are optional, not fixtures-only side effects.
    for fixture in (VALID_RECORD_SUITABILITY, VALID_RECORD_REFINE_PROPOSAL):
        record = copy.deepcopy(fixture)
        record.pop("suitability_review", None)
        record.pop("refine_proposal", None)
        RECORD_VALIDATOR.validate(record)


def test_extension_is_additive_required_lists_unchanged() -> None:
    # S3/S7: no existing required list changed; the verdict triple and the
    # counters-only measured stay as-is and closed; the new objects are closed.
    assert ATTEMPT_SCHEMA["additionalProperties"] is False
    assert ATTEMPT_SCHEMA["required"] == [
        "request_id", "attempt", "handoff", "invocation", "package", "measured", "verdict", "outcome",
    ]
    verdict = ATTEMPT_SCHEMA["properties"]["verdict"]
    assert verdict["additionalProperties"] is False
    assert verdict["required"] == [
        "accepted", "decided_at", "confidence", "criteria_results", "approved_datasets",
    ]
    assert ATTEMPT_SCHEMA["properties"]["suitability_review"]["additionalProperties"] is False
    assert ATTEMPT_SCHEMA["properties"]["refine_proposal"]["additionalProperties"] is False


SUITABILITY_NEGATIVES: dict[str, tuple[Mutator, str, tuple]] = {
    # Base: VALID_RECORD_SUITABILITY. Each pinned to keyword + instance path.
    "suit_missing_assessed": (_delete(("suitability_review", "assessed")), "required", ("suitability_review",)),
    "suit_missing_judge_model": (_delete(("suitability_review", "judge_model")), "required", ("suitability_review",)),
    "suit_missing_score": (_delete(("suitability_review", "score")), "required", ("suitability_review",)),
    "suit_missing_aspects": (_delete(("suitability_review", "aspects")), "required", ("suitability_review",)),
    "suit_missing_sampled": (_delete(("suitability_review", "sampled")), "required", ("suitability_review",)),
    "suit_missing_reviewed_at": (_delete(("suitability_review", "reviewed_at")), "required", ("suitability_review",)),
    "suit_extra_key": (_set(("suitability_review", "reviewer"), "x"), "additionalProperties", ("suitability_review",)),
    "suit_aspect_extra_key": (_set(("suitability_review", "aspects", 0, "verdict"), "x"), "additionalProperties", ("suitability_review", "aspects", 0)),
    "suit_aspect_missing_key": (_delete(("suitability_review", "aspects", 0, "evidence")), "required", ("suitability_review", "aspects", 0)),
    "suit_score_above_one": (_set(("suitability_review", "score"), 1.01), "maximum", ("suitability_review", "score")),
    "suit_score_below_zero": (_set(("suitability_review", "score"), -0.01), "minimum", ("suitability_review", "score")),
    "suit_score_wrong_type": (_set(("suitability_review", "score"), "0.82"), "type", ("suitability_review", "score")),
    "suit_sampled_malformed_id": (_set(("suitability_review", "sampled", 0), "nvidia python instruct"), "pattern", ("suitability_review", "sampled", 0)),
    # CA-V2-SCHEMA-HARDEN (audit finding 1): the 18 live constraints the
    # 74-mutation sweep found unpinned in suitability_review - 11 `type`,
    # 5 `minLength`, the 2 aspect `required` entries. Each mutated record is
    # otherwise valid and yields exactly ONE error at the exact keyword and
    # full instance path (probe-recorded). Regression pins: the fenced base
    # schema already rejects all of them. (aspects `minItems: 0` is the
    # deliberate survivor - it has no effect; score `type` stays pinned by
    # suit_score_wrong_type above.)
    "suit_wrong_type": (_set(("suitability_review",), "review"), "type", ("suitability_review",)),
    "suit_assessed_wrong_type": (_set(("suitability_review", "assessed"), "yes"), "type", ("suitability_review", "assessed")),
    "suit_judge_model_wrong_type": (_set(("suitability_review", "judge_model"), 3.5), "type", ("suitability_review", "judge_model")),
    "suit_aspects_wrong_type": (_set(("suitability_review", "aspects"), {"0": {}}), "type", ("suitability_review", "aspects")),
    "suit_aspect_wrong_type": (_set(("suitability_review", "aspects", 0), "on_target"), "type", ("suitability_review", "aspects", 0)),
    "suit_aspect_name_wrong_type": (_set(("suitability_review", "aspects", 0, "name"), 7), "type", ("suitability_review", "aspects", 0, "name")),
    "suit_aspect_assessment_wrong_type": (_set(("suitability_review", "aspects", 0, "assessment"), 7), "type", ("suitability_review", "aspects", 0, "assessment")),
    "suit_aspect_evidence_wrong_type": (_set(("suitability_review", "aspects", 0, "evidence"), 7), "type", ("suitability_review", "aspects", 0, "evidence")),
    "suit_sampled_wrong_type": (_set(("suitability_review", "sampled"), "nvidia/python-instruct"), "type", ("suitability_review", "sampled")),
    "suit_sampled_item_wrong_type": (_set(("suitability_review", "sampled", 0), 7), "type", ("suitability_review", "sampled", 0)),
    "suit_reviewed_at_wrong_type": (_set(("suitability_review", "reviewed_at"), 7), "type", ("suitability_review", "reviewed_at")),
    "suit_judge_model_empty": (_set(("suitability_review", "judge_model"), ""), "minLength", ("suitability_review", "judge_model")),
    "suit_aspect_name_empty": (_set(("suitability_review", "aspects", 0, "name"), ""), "minLength", ("suitability_review", "aspects", 0, "name")),
    "suit_aspect_assessment_empty": (_set(("suitability_review", "aspects", 0, "assessment"), ""), "minLength", ("suitability_review", "aspects", 0, "assessment")),
    "suit_aspect_evidence_empty": (_set(("suitability_review", "aspects", 0, "evidence"), ""), "minLength", ("suitability_review", "aspects", 0, "evidence")),
    "suit_reviewed_at_empty": (_set(("suitability_review", "reviewed_at"), ""), "minLength", ("suitability_review", "reviewed_at")),
    "suit_aspect_missing_name": (_delete(("suitability_review", "aspects", 0, "name")), "required", ("suitability_review", "aspects", 0)),
    "suit_aspect_missing_assessment": (_delete(("suitability_review", "aspects", 0, "assessment")), "required", ("suitability_review", "aspects", 0)),
}


def _drop_both_proposals(doc: dict) -> None:
    """The anyOf witness: a proposal that proposes neither search nor shape."""
    del doc["refine_proposal"]["proposed_search"]
    del doc["refine_proposal"]["proposed_shape"]


REFINE_NEGATIVES: dict[str, tuple[Mutator, str, tuple]] = {
    # Base: VALID_RECORD_REFINE_PROPOSAL (a refine outcome carrying both
    # proposal sides). Each pinned to keyword + instance path.
    "refine_missing_rationale": (_delete(("refine_proposal", "rationale")), "required", ("refine_proposal",)),
    "refine_missing_based_on_criteria": (_delete(("refine_proposal", "based_on_criteria")), "required", ("refine_proposal",)),
    "refine_extra_key": (_set(("refine_proposal", "decided_by"), "x"), "additionalProperties", ("refine_proposal",)),
    "refine_shape_extra_key": (_set(("refine_proposal", "proposed_shape", "beam_size"), 2), "additionalProperties", ("refine_proposal", "proposed_shape")),
    "refine_search_empty": (_set(("refine_proposal", "proposed_search"), ""), "minLength", ("refine_proposal", "proposed_search")),
    "refine_criteria_bad_pattern": (_set(("refine_proposal", "based_on_criteria", 0), "C-1"), "pattern", ("refine_proposal", "based_on_criteria", 0)),
    "refine_criteria_empty": (_set(("refine_proposal", "based_on_criteria"), []), "minItems", ("refine_proposal", "based_on_criteria")),
    "refine_unknown_verifier": (_set(("refine_proposal", "proposed_shape", "verifier"), "python_exec"), "enum", ("refine_proposal", "proposed_shape", "verifier")),
    # CA-V2-SCHEMA-HARDEN (audit finding 1): the 12 live constraints the
    # 74-mutation sweep found unpinned in refine_proposal - 8 `type`, 2
    # `minLength`, `minProperties: 1` and `seq_len.minimum: 1`. Single-error
    # at the exact keyword + full path, non-vacuous. (proposed_search
    # `minLength` stays pinned by refine_search_empty above; the verifier
    # `type` is the deliberate survivor - its enum already guards it.)
    "refine_wrong_type": (_set(("refine_proposal",), "x"), "type", ("refine_proposal",)),
    "refine_rationale_wrong_type": (_set(("refine_proposal", "rationale"), 7), "type", ("refine_proposal", "rationale")),
    "refine_based_on_criteria_wrong_type": (_set(("refine_proposal", "based_on_criteria"), "C-01"), "type", ("refine_proposal", "based_on_criteria")),
    "refine_criteria_item_wrong_type": (_set(("refine_proposal", "based_on_criteria", 0), 7), "type", ("refine_proposal", "based_on_criteria", 0)),
    "refine_search_wrong_type": (_set(("refine_proposal", "proposed_search"), 7), "type", ("refine_proposal", "proposed_search")),
    "refine_shape_wrong_type": (_set(("refine_proposal", "proposed_shape"), "code"), "type", ("refine_proposal", "proposed_shape")),
    "refine_modality_wrong_type": (_set(("refine_proposal", "proposed_shape", "modality"), 7), "type", ("refine_proposal", "proposed_shape", "modality")),
    "refine_seq_len_wrong_type": (_set(("refine_proposal", "proposed_shape", "seq_len"), 256.5), "type", ("refine_proposal", "proposed_shape", "seq_len")),
    "refine_rationale_empty": (_set(("refine_proposal", "rationale"), ""), "minLength", ("refine_proposal", "rationale")),
    "refine_modality_empty": (_set(("refine_proposal", "proposed_shape", "modality"), ""), "minLength", ("refine_proposal", "proposed_shape", "modality")),
    # The auditor's finding-1 witness: {} satisfies the anyOf (the key is
    # present) and is rejected ONLY by minProperties: 1.
    "refine_shape_empty_object": (_set(("refine_proposal", "proposed_shape"), {}), "minProperties", ("refine_proposal", "proposed_shape")),
    "refine_seq_len_zero": (_set(("refine_proposal", "proposed_shape", "seq_len"), 0), "minimum", ("refine_proposal", "proposed_shape", "seq_len")),
    # The anyOf: at least one of proposed_search / proposed_shape is required.
    "refine_no_proposal_at_all": (_drop_both_proposals, "anyOf", ("refine_proposal",)),
}


@pytest.mark.parametrize("name", list(SUITABILITY_NEGATIVES))
def test_suitability_review_negative_cases(name: str) -> None:
    mutate, keyword, prefix = SUITABILITY_NEGATIVES[name]
    doc = copy.deepcopy(VALID_RECORD_SUITABILITY)
    mutate(doc)
    _assert_rejected(RECORD_VALIDATOR, doc, name, keyword, prefix)


@pytest.mark.parametrize("name", list(REFINE_NEGATIVES))
def test_refine_proposal_negative_cases(name: str) -> None:
    mutate, keyword, prefix = REFINE_NEGATIVES[name]
    doc = copy.deepcopy(VALID_RECORD_REFINE_PROPOSAL)
    mutate(doc)
    _assert_rejected(RECORD_VALIDATOR, doc, name, keyword, prefix)


def _score_nullity_matches_judge(review: dict) -> bool:
    """Pin (a): score is None iff judge_model is None. Since
    CA-V2-SCHEMA-OVERLAY the coupling is also schema-structural (top-level
    allOf), so this predicate is the READER-SIDE BELT, not the only line."""
    return (review["score"] is None) == (review["judge_model"] is None)


def test_score_is_none_iff_judge_model_is_none() -> None:
    for record in _all_valid_records():
        review = record.get("suitability_review")
        if review is not None:
            assert _score_nullity_matches_judge(review), record["request_id"]
    # CA-V2-SCHEMA-OVERLAY: the single-sided-null shapes are NO LONGER
    # schema-legal - the top-level allOf rejects each at `type` on exactly the
    # violated property. The former assertion here was RECORD_VALIDATOR.validate
    # (schema-legal, predicate-rejected); it now pins the rejection, and the
    # predicate assert stays as the reader-side belt (CA-V2-JUDGE mirrors it).
    for judge, score, path in (
        (None, 0.62, ("suitability_review", "judge_model")),  # assessed True base
        ("google/gemini-3-flash", None, ("suitability_review", "score")),
    ):
        record = copy.deepcopy(VALID_RECORD_SUITABILITY)
        record["suitability_review"]["judge_model"] = judge
        record["suitability_review"]["score"] = score
        assert record["suitability_review"]["assessed"] is True
        _assert_exact_rejections(
            RECORD_VALIDATOR, record, f"assessed_true_single_null_{path[-1]}",
            {("type", path)},
        )
        assert _score_nullity_matches_judge(record["suitability_review"]) is False
    # The assessed-false side likewise: a single-sided non-null violates the
    # second if/then at exactly that property's `type`.
    for judge, score, path in (
        ("google/gemini-3-flash", None, ("suitability_review", "judge_model")),
        (None, 0.62, ("suitability_review", "score")),
    ):
        record = copy.deepcopy(VALID_RECORD_SUITABILITY)
        record["suitability_review"] = {
            "assessed": False,
            "judge_model": judge,
            "score": score,
            "aspects": [],
            "sampled": [],
            "reviewed_at": "2026-12-13T11:05:00Z",
        }
        _assert_exact_rejections(
            RECORD_VALIDATOR, record, f"assessed_false_single_nonnull_{path[-1]}",
            {("type", path)},
        )
        assert _score_nullity_matches_judge(record["suitability_review"]) is False


def test_inconclusive_review_validates() -> None:
    # Pin (b): the assessed:false inconclusive path - null judge_model/score,
    # empty aspects/sampled - validates (nullable types, minItems 0), and the
    # pin (a) predicate stands for it.
    record = copy.deepcopy(VALID_RECORD_SUITABILITY)
    record["suitability_review"] = {
        "assessed": False,
        "judge_model": None,
        "score": None,
        "aspects": [],
        "sampled": [],
        "reviewed_at": "2026-12-13T11:05:00Z",
    }
    RECORD_VALIDATOR.validate(record)
    assert _score_nullity_matches_judge(record["suitability_review"])


def test_j1_failed_judge_shape_validates() -> None:
    # CA-V2-SCHEMA-OVERLAY positive (auditor finding 4): the J1 failed-judge
    # shape - assessed False, null judge/score pair, exactly ONE judge_error
    # aspect - must stay VALID. The overlay couples only the pair to the
    # boolean; it deliberately does not constrain aspects/sampled emptiness,
    # which is what keeps this legitimate inconclusive-with-evidence shape
    # expressible (the old description's "empty aspects/sampled" said otherwise).
    record = copy.deepcopy(VALID_RECORD_SUITABILITY)
    record["suitability_review"] = {
        "assessed": False,
        "judge_model": None,
        "score": None,
        "aspects": [
            {
                "name": "judge_error",
                "assessment": "The judge call failed; no suitability judgement was made.",
                "evidence": "J1: judge timeout after the bounded retries (failed-judge record).",
            }
        ],
        "sampled": [],
        "reviewed_at": "2026-12-13T11:05:00Z",
    }
    RECORD_VALIDATOR.validate(record)
    assert _score_nullity_matches_judge(record["suitability_review"])
    assert _assessed_review_is_conclusive(record["suitability_review"])


def _proposal_matches_outcome(record: dict) -> bool:
    """Pin (c): refine_proposal present => outcome == "refine". Protocol rule."""
    return "refine_proposal" not in record or record["outcome"] == "refine"


def test_refine_proposal_implies_refine_outcome() -> None:
    for record in _all_valid_records():
        assert _proposal_matches_outcome(record), record["request_id"]
    # The witness exists, and the incoherent shape is schema-legal: attaching
    # the proposal to a pass-to-architect record validates while the semantic
    # predicate rejects it (which is why the rule needs this pin).
    assert "refine_proposal" in VALID_RECORD_REFINE_PROPOSAL
    record = copy.deepcopy(VALID_RECORD_SUITABILITY)
    record["refine_proposal"] = copy.deepcopy(VALID_RECORD_REFINE_PROPOSAL["refine_proposal"])
    RECORD_VALIDATOR.validate(record)
    assert _proposal_matches_outcome(record) is False


def test_single_sided_proposals_validate() -> None:
    # CA-V2-SCHEMA-OVERLAY (auditor finding 2 closure): the anyOf accepts each
    # side alone - the search-only and shape-only proposals validate, while
    # refine_no_proposal_at_all (REFINE_NEGATIVES) pins the both-missing half.
    base = copy.deepcopy(VALID_RECORD_REFINE_PROPOSAL)["refine_proposal"]
    assert "proposed_search" in base and "proposed_shape" in base
    for dropped in ("proposed_search", "proposed_shape"):
        record = copy.deepcopy(VALID_RECORD_REFINE_PROPOSAL)
        del record["refine_proposal"][dropped]
        RECORD_VALIDATOR.validate(record)
        assert _proposal_matches_outcome(record)


def test_proposed_shape_verifier_enum_equals_harvest_request_verifier_enum() -> None:
    # Pin (d): the drift pin - read BOTH schemas and compare the enum sets.
    # A verifier added to one spelling only fails here, exactly like the
    # CA-V2-CARRIES version drift pin guards two version literals.
    proposed = ATTEMPT_SCHEMA["properties"]["refine_proposal"]["properties"]["proposed_shape"]["properties"]["verifier"]["enum"]
    requested = REQUEST_SCHEMA["properties"]["shape"]["properties"]["verifier"]["enum"]
    assert set(proposed) == set(requested)
    assert len(proposed) == len(set(proposed)) == 5


def _assessed_review_is_conclusive(review: dict) -> bool:
    """Pin (e) (CA-V2-SCHEMA-HARDEN, audit finding 2): `assessed` is True iff
    the review is conclusive, i.e. judge_model AND score are both non-null.
    Pin (a) already couples the nullity of judge_model and score; this closes
    the remaining gap - the boolean itself. CA-V2-SCHEMA-OVERLAY (auditor
    overlay ruling, adopted 2026-12-13) made the coupling SCHEMA-STRUCTURAL
    (the top-level allOf if/then overlay): `assessed: true` with a null
    judge/score, and `assessed: false` with a non-null pair, are now REJECTED
    by the validator. This predicate stays as the reader-side belt - the
    CA-V2-JUDGE writer/reader mirrors it independently of the schema."""
    return review["assessed"] is (
        review["judge_model"] is not None and review["score"] is not None
    )


def test_assessed_true_iff_judge_model_and_score_present() -> None:
    for record in _all_valid_records():
        review = record.get("suitability_review")
        if review is not None:
            assert _assessed_review_is_conclusive(review), record["request_id"]
    # Coherent positive (both directions of the iff): the inconclusive shape
    # - assessed False with the null pair - satisfies the predicate too, and
    # the overlay (part 2) accepts it.
    inconclusive = {
        "assessed": False,
        "judge_model": None,
        "score": None,
        "aspects": [],
        "sampled": [],
        "reviewed_at": "2026-12-13T11:05:00Z",
    }
    assert _assessed_review_is_conclusive(inconclusive)
    # COUNTER-WITNESS, REWRITTEN by CA-V2-SCHEMA-OVERLAY (was: schema-legal,
    # predicate-rejected): assessed True with a null judge AND a null score is
    # now REJECTED - exactly two `type` errors, one per violated property,
    # pinned at the full instance path (the allOf then-clause reports the
    # inner keyword at the property). The predicate assert stays as the
    # reader-side belt.
    record = copy.deepcopy(VALID_RECORD_SUITABILITY)
    record["suitability_review"]["judge_model"] = None
    record["suitability_review"]["score"] = None
    assert record["suitability_review"]["assessed"] is True
    _assert_exact_rejections(
        RECORD_VALIDATOR, record, "assessed_true_null_pair",
        {("type", ("suitability_review", "judge_model")),
         ("type", ("suitability_review", "score"))},
    )
    assert _assessed_review_is_conclusive(record["suitability_review"]) is False
    # Converse incoherence, likewise flipped from validate() to rejection:
    # assessed False with a conclusive non-null pair violates the second
    # if/then at both properties.
    record = copy.deepcopy(VALID_RECORD)
    review = copy.deepcopy(VALID_RECORD_SUITABILITY["suitability_review"])
    review["assessed"] = False
    record["suitability_review"] = review
    _assert_exact_rejections(
        RECORD_VALIDATOR, record, "assessed_false_conclusive_pair",
        {("type", ("suitability_review", "judge_model")),
         ("type", ("suitability_review", "score"))},
    )
    assert _assessed_review_is_conclusive(review) is False


def _score_is_finite(review: dict) -> bool:
    """Pin (f) (CA-V2-SCHEMA-HARDEN, audit finding 3): a non-null score must be
    FINITE. jsonschema evaluates minimum/maximum as `instance < minimum` /
    `instance > maximum`, and every NaN comparison is False, so a NaN score
    passes the schema while corrupting the record: json.dumps writes it as a
    bare `NaN` token that strict JSON parsers reject. Production rule for
    CA-V2-JUDGE: the writer MUST serialize with json.dumps(..., allow_nan=False)
    so a NaN can never reach disk; this predicate is the reader-side pin and
    will be mirrored there. Precondition: the review passed schema validation,
    so score is number-or-null (math.isfinite on a str would be a bug)."""
    score = review["score"]
    return score is None or math.isfinite(score)


def test_nan_score_is_schema_legal_but_rejected_by_the_finite_predicate() -> None:
    for record in _all_valid_records():
        review = record.get("suitability_review")
        if review is not None:
            assert _score_is_finite(review), record["request_id"]
    # Schema-legal COUNTER-WITNESS (audit finding 3): float("nan") violates
    # neither bound - the validator accepts it - and the predicate rejects it.
    record = copy.deepcopy(VALID_RECORD_SUITABILITY)
    record["suitability_review"]["score"] = float("nan")
    RECORD_VALIDATOR.validate(record)
    assert _score_is_finite(record["suitability_review"]) is False
    # Contrast witness: +infinity is NOT schema-legal (inf > 1 fires
    # maximum), so NaN is the only non-finite number that slips through the
    # bounds - pinning that asymmetry, not just the NaN half.
    record["suitability_review"]["score"] = float("inf")
    _assert_rejected(RECORD_VALIDATOR, record, "finite_score_inf", "maximum", ("suitability_review", "score"))
    # Coherent positive: an ordinary in-range score stands.
    record["suitability_review"]["score"] = 0.82
    RECORD_VALIDATOR.validate(record)
    assert _score_is_finite(record["suitability_review"]) is True


def test_sampled_pattern_is_the_qualified_dataset_key_spelling() -> None:
    # S1: sampled reuses the verdict.approved_datasets pattern verbatim.
    sampled = ATTEMPT_SCHEMA["properties"]["suitability_review"]["properties"]["sampled"]["items"]["pattern"]
    approved = ATTEMPT_SCHEMA["properties"]["verdict"]["properties"]["approved_datasets"]["items"]["pattern"]
    assert sampled == approved == r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$"


def test_based_on_criteria_pattern_is_the_criterion_id_spelling() -> None:
    # S2: based_on_criteria reuses the harvest_request criteria.id spelling.
    proposed = ATTEMPT_SCHEMA["properties"]["refine_proposal"]["properties"]["based_on_criteria"]["items"]["pattern"]
    declared = REQUEST_SCHEMA["properties"]["criteria"]["items"]["properties"]["id"]["pattern"]
    assert proposed == declared == "^C-[0-9]{2,}$"
