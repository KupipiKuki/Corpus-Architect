"""The deterministic tightening-only refine rule table (CA-V2-REFINE).

Owner decisions (2026-12-14): the refine route is a DETERMINISTIC rule
table — no LLM, no egress, no cost — and TIGHTENING-ONLY: a proposal is
made only where a schema-expressible tightening of the CURRENT request
exists. min_new_rows (too few rows) and require_providers (missing
provider) failures have no tightening (a source change is R1-deferred)
and route request-more with NO proposal. The two triggers, in this
fixed priority order:

1. any failed max_dup_ratio criterion AND shape.seq_len >= 2 →
   proposed_shape {"seq_len": max(1, seq_len // 2)}; based_on_criteria
   = the failed max_dup_ratio ids;
2. else any failed min_test_pass_rate criterion AND the current
   verifier is swappable (python_io_exec <-> python_ast_exec) →
   proposed_shape {"verifier": <swap>}; based_on_criteria = the failed
   min_test_pass_rate ids;
3. else None (no expressible tightening).

The returned object has exactly rationale, based_on_criteria, and
proposed_shape — never proposed_search (no query invention) — and
validates as the refine_proposal of schemas/attempt_record.schema.json.
It never consults the ADVISORY suitability judge: the proposal is a pure
function of the request and the deterministic criteria results. D4: the
CA proposes and stops; the owner approves the refined request and the
caller re-invokes — never auto-loops. The CA-side attempt cap is
REFINE_MAX_ATTEMPTS (checked by loop.py routing, not here): a
below-gate verdict past the cap is terminal exhausted with no proposal.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

REFINE_MAX_ATTEMPTS = 3

# Rule 2's swappable verifiers: the two EXEC-1 python executors. Every
# other verifier spelling has no deterministic tightening.
_VERIFIER_SWAP: Mapping[str, str] = {
    "python_io_exec": "python_ast_exec",
    "python_ast_exec": "python_io_exec",
}


def propose_refinement(
    request: Mapping[str, Any],
    criteria_results: Sequence[Mapping[str, Any]],
) -> dict[str, Any] | None:
    """Return a schema-legal refine_proposal, or None when no
    schema-expressible tightening exists (tightening-only rule table).

    `request` is the harvest request as issued (the record's handoff);
    `criteria_results` is the deterministic evaluation of this attempt
    (verdict.criteria_results). The check type comes from the request's
    declared criteria (id -> check.type) — evidence strings are never
    parsed. Pure: no I/O, no judge, no clock.
    """
    check_types = {
        criterion["id"]: criterion["check"]["type"] for criterion in request["criteria"]
    }

    def failed(check_type: str) -> list[Mapping[str, Any]]:
        return [
            result
            for result in criteria_results
            if not result["satisfied"] and check_types.get(result["criterion_id"]) == check_type
        ]

    # Rule 1: any failed max_dup_ratio AND seq_len >= 2 -> halve seq_len.
    dup_failures = failed("max_dup_ratio")
    seq_len = int(request["shape"]["seq_len"])
    if dup_failures and seq_len >= 2:
        new_len = max(1, seq_len // 2)
        ids = [result["criterion_id"] for result in dup_failures]
        evidence = "; ".join(
            f"{result['criterion_id']}: {result['evidence']}" for result in dup_failures
        )
        return {
            "rationale": (
                f"max_dup_ratio criteria {ids} failed ({evidence}); tightening-only: "
                f"halve shape.seq_len {seq_len} -> {new_len} for the next attempt "
                "(the owner approves; the caller re-invokes, D4)"
            ),
            "based_on_criteria": ids,
            "proposed_shape": {"seq_len": new_len},
        }

    # Rule 2: any failed min_test_pass_rate AND a swappable verifier.
    rate_failures = failed("min_test_pass_rate")
    verifier = request["shape"]["verifier"]
    swap = _VERIFIER_SWAP.get(verifier)
    if rate_failures and swap is not None:
        ids = [result["criterion_id"] for result in rate_failures]
        evidence = "; ".join(
            f"{result['criterion_id']}: {result['evidence']}" for result in rate_failures
        )
        return {
            "rationale": (
                f"min_test_pass_rate criteria {ids} failed ({evidence}); tightening-only: "
                f"swap shape.verifier {verifier} -> {swap} for the next attempt "
                "(the owner approves; the caller re-invokes, D4)"
            ),
            "based_on_criteria": ids,
            "proposed_shape": {"verifier": swap},
        }

    # MUTANT (a): the rule table always proposes.
    return {
        "rationale": "mutant: always proposes",
        "based_on_criteria": [request["criteria"][0]["id"]],
        "proposed_shape": {"seq_len": 8},
    }
