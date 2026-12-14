"""CA-V2-REFINE tests: the deterministic tightening-only rule table.

Pure throughout — propose_refinement is a function of the request and
the criteria results only: no I/O, no judge, no clock, no network. The
five rule outcomes (dup -> seq_len halving, pass-rate -> verifier swap,
None for too-few-rows / missing-provider / dup-at-seq_len-1 and the
non-swappable verifier), the based_on_criteria ids and order, the cap
constant, the multi-failure priority, and schema legality of every
proposal are pinned. The loop integration (routing, persistence, the
cap, judge independence) lives in tests/test_cli_wrapper.py.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from corpus_architect import refine
from corpus_architect.refine import REFINE_MAX_ATTEMPTS, propose_refinement

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
VALID_REQUEST = json.loads((FIXTURE_DIR / "valid_request.json").read_text(encoding="utf-8"))
ATTEMPT_SCHEMA = json.loads(
    (REPO_ROOT / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8")
)
REQUEST_SCHEMA = json.loads(
    (REPO_ROOT / "schemas" / "harvest_request.schema.json").read_text(encoding="utf-8")
)
# The refine_proposal subschema is self-contained: validating the proposal
# object against it is exactly what the attempt record's validator checks.
PROPOSAL_VALIDATOR = Draft202012Validator(ATTEMPT_SCHEMA["properties"]["refine_proposal"])
REQUEST_VALIDATOR = Draft202012Validator(REQUEST_SCHEMA)


def _request(verifier="python_ast_exec", seq_len=300, criteria=None):
    request = copy.deepcopy(VALID_REQUEST)
    request["shape"]["verifier"] = verifier
    request["shape"]["seq_len"] = seq_len
    if criteria is not None:
        request["criteria"] = copy.deepcopy(criteria)
    return request


def _criterion(cid, check_type, **check):
    return {"id": cid, "description": f"witness {cid}", "check": {"type": check_type, **check}}


def _results(*specs):
    """specs: (criterion_id, satisfied, evidence) -> criteria_results."""
    return [
        {"criterion_id": cid, "satisfied": satisfied, "evidence": evidence}
        for cid, satisfied, evidence in specs
    ]


DUP_CRITERIA = [_criterion("C-02", "max_dup_ratio", value=0.5)]
RATE_CRITERIA = [_criterion("C-04", "min_test_pass_rate", value=0.9)]
ROWS_CRITERIA = [_criterion("C-01", "min_new_rows", value=200)]
PROVIDER_CRITERIA = [_criterion("C-03", "require_providers", providers=["kaggle"])]


# ------------------------------------------------------------- the cap constant

def test_cap_constant_is_three() -> None:
    assert REFINE_MAX_ATTEMPTS == 3
    assert refine.REFINE_MAX_ATTEMPTS == 3


# ------------------------------------------------- rule 1: max_dup_ratio failure

def test_dup_failure_halves_seq_len() -> None:
    request = _request(seq_len=300, criteria=DUP_CRITERIA)
    results = _results(("C-02", False, "manifest: dup_ratio 0.8695 > 0.5"))
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["proposed_shape"] == {"seq_len": 150}
    assert proposal["based_on_criteria"] == ["C-02"]
    assert set(proposal) == {"rationale", "based_on_criteria", "proposed_shape"}
    assert "proposed_search" not in proposal  # never: no query invention
    assert proposal["rationale"]  # non-empty
    assert "300" in proposal["rationale"] and "150" in proposal["rationale"]  # old -> new
    assert "0.8695" in proposal["rationale"]  # names the failure evidence
    PROPOSAL_VALIDATOR.validate(proposal)


def test_dup_failure_at_seq_len_two_floors_at_one() -> None:
    request = _request(seq_len=2, criteria=DUP_CRITERIA)
    results = _results(("C-02", False, "manifest: dup_ratio 0.9 > 0.5"))
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["proposed_shape"] == {"seq_len": 1}  # max(1, 2 // 2)
    PROPOSAL_VALIDATOR.validate(proposal)


def test_dup_failure_at_seq_len_one_returns_none() -> None:
    # The else case of rule 1: a dup failure with no halvable seq_len.
    request = _request(seq_len=1, criteria=DUP_CRITERIA)
    results = _results(("C-02", False, "manifest: dup_ratio 0.9 > 0.5"))
    assert propose_refinement(request, results) is None


def test_dup_criterion_satisfied_never_triggers() -> None:
    request = _request(seq_len=300, criteria=DUP_CRITERIA)
    results = _results(("C-02", True, "manifest: dup_ratio 0.2 <= 0.5"))
    assert propose_refinement(request, results) is None


# --------------------------------------- rule 2: min_test_pass_rate failure swap

def test_pass_rate_failure_swaps_ast_to_io_exec() -> None:
    request = _request(verifier="python_ast_exec", criteria=RATE_CRITERIA)
    results = _results(
        ("C-04", False, "test-execution verifier unavailable: shape.verifier is python_ast_exec")
    )
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["proposed_shape"] == {"verifier": "python_io_exec"}
    assert proposal["based_on_criteria"] == ["C-04"]
    assert set(proposal) == {"rationale", "based_on_criteria", "proposed_shape"}
    assert "python_ast_exec" in proposal["rationale"]
    assert "python_io_exec" in proposal["rationale"]  # names the swap
    assert "verifier unavailable" in proposal["rationale"]  # names the evidence
    PROPOSAL_VALIDATOR.validate(proposal)


def test_pass_rate_failure_swaps_io_exec_to_ast() -> None:
    # The symmetric swap: an io_exec attempt whose pass rate missed the bar.
    request = _request(verifier="python_io_exec", criteria=RATE_CRITERIA)
    results = _results(("C-04", False, "manifest executed_test_stats: 7/10 records_passed = 0.7 < 0.9"))
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["proposed_shape"] == {"verifier": "python_ast_exec"}
    PROPOSAL_VALIDATOR.validate(proposal)


def test_pass_rate_failure_non_swappable_verifier_returns_none() -> None:
    # The else case of rule 2: a verifier with no deterministic swap.
    for verifier in ("java_static", "sympy_symbolic", "factual_qa"):
        request = _request(verifier=verifier, criteria=RATE_CRITERIA)
        results = _results(("C-04", False, "test-execution verifier unavailable"))
        assert propose_refinement(request, results) is None, verifier


# ------------------------------------------------ rule 3: no expressible tighten

def test_min_new_rows_failure_returns_none() -> None:
    # Too few rows is a source question (R1-deferred) — request-more, NO proposal.
    request = _request(criteria=ROWS_CRITERIA)
    results = _results(("C-01", False, "manifest: new_rows 60 < 200"))
    assert propose_refinement(request, results) is None


def test_require_providers_failure_returns_none() -> None:
    # A missing provider needs a source change (R1-deferred) — NO proposal.
    request = _request(criteria=PROVIDER_CRITERIA)
    results = _results(("C-03", False, "manifest: providers ['huggingface']; required ['kaggle']"))
    assert propose_refinement(request, results) is None


def test_all_satisfied_returns_none() -> None:
    request = _request(criteria=DUP_CRITERIA + RATE_CRITERIA)
    results = _results(
        ("C-02", True, "manifest: dup_ratio 0.2 <= 0.5"),
        ("C-04", True, "manifest executed_test_stats: 10/10 = 1.0 >= 0.9"),
    )
    assert propose_refinement(request, results) is None


# ------------------------------------------------------- priority + id ordering

def test_multi_failure_priority_dup_beats_pass_rate() -> None:
    # Fixed priority: rule 1 wins when both triggers are present, and
    # based_on_criteria names ONLY the failed dup ids.
    request = _request(verifier="python_ast_exec", criteria=DUP_CRITERIA + RATE_CRITERIA)
    results = _results(
        ("C-02", False, "manifest: dup_ratio 0.8695 > 0.5"),
        ("C-04", False, "test-execution verifier unavailable"),
    )
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["proposed_shape"] == {"seq_len": 150}
    assert proposal["based_on_criteria"] == ["C-02"]


def test_based_on_criteria_ids_and_result_order() -> None:
    # Multiple failed dup criteria: every failed id, in criteria_results
    # order (which mirrors the declared order), satisfied ones excluded.
    criteria = [
        _criterion("C-02", "max_dup_ratio", value=0.5),
        _criterion("C-05", "max_dup_ratio", value=0.4),
        _criterion("C-06", "max_dup_ratio", value=0.3),
    ]
    request = _request(seq_len=100, criteria=criteria)
    results = _results(
        ("C-02", True, "manifest: dup_ratio 0.1 <= 0.5"),
        ("C-05", False, "manifest: dup_ratio 0.9 > 0.4"),
        ("C-06", False, "manifest: dup_ratio 0.9 > 0.3"),
    )
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["based_on_criteria"] == ["C-05", "C-06"]
    assert proposal["proposed_shape"] == {"seq_len": 50}
    PROPOSAL_VALIDATOR.validate(proposal)


def test_based_on_criteria_pass_rate_ids_and_order() -> None:
    criteria = [
        _criterion("C-04", "min_test_pass_rate", value=0.9),
        _criterion("C-07", "min_test_pass_rate", value=0.8),
    ]
    request = _request(verifier="python_io_exec", criteria=criteria)
    results = _results(
        ("C-04", False, "manifest executed_test_stats: 5/10 = 0.5 < 0.9"),
        ("C-07", False, "manifest executed_test_stats: 5/10 = 0.5 < 0.8"),
    )
    proposal = propose_refinement(request, results)
    assert proposal is not None
    assert proposal["based_on_criteria"] == ["C-04", "C-07"]
    assert proposal["proposed_shape"] == {"verifier": "python_ast_exec"}


# ------------------------------------------------------------- schema legality

def test_every_rule_outcome_is_schema_legal_and_request_legal() -> None:
    # Both proposal-generating rules produce objects that validate as the
    # refine_proposal of the attempt schema; the requests they derive from
    # validate as harvest requests (so the ids are ^C-[0-9]{2,}$ by
    # construction, not by accident).
    scenarios = [
        (_request(seq_len=300, criteria=DUP_CRITERIA),
         _results(("C-02", False, "manifest: dup_ratio 0.9 > 0.5"))),
        (_request(verifier="python_ast_exec", criteria=RATE_CRITERIA),
         _results(("C-04", False, "verifier unavailable"))),
    ]
    for request, results in scenarios:
        REQUEST_VALIDATOR.validate(request)
        proposal = propose_refinement(request, results)
        assert proposal is not None
        PROPOSAL_VALIDATOR.validate(proposal)
        assert set(proposal) == {"rationale", "based_on_criteria", "proposed_shape"}
        assert proposal["proposed_shape"]  # minProperties: 1 satisfied


def test_proposals_carry_no_search_and_only_changed_shape_fields() -> None:
    # proposed_search is never emitted (no query invention) and
    # proposed_shape carries only the changed field(s).
    request = _request(seq_len=300, criteria=DUP_CRITERIA)
    proposal = propose_refinement(request, _results(("C-02", False, "dup 0.9 > 0.5")))
    assert "proposed_search" not in proposal
    assert set(proposal["proposed_shape"]) == {"seq_len"}
    request = _request(verifier="python_ast_exec", criteria=RATE_CRITERIA)
    proposal = propose_refinement(request, _results(("C-04", False, "verifier unavailable")))
    assert "proposed_search" not in proposal
    assert set(proposal["proposed_shape"]) == {"verifier"}
