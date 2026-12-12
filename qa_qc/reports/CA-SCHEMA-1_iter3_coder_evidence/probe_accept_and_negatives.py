"""Iter-3 evidence probe: negative non-vacuity + the closed `accept` bypass.

Read-only w.r.t. task files; imports the task's own test module.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "tests"))

import test_schemas as T  # noqa: E402

BASE_REC = json.loads(
    (REPO / "qa_qc/reports/CA-SCHEMA-1_iter1_evidence/base_attempt_record.schema.json").read_text(
        encoding="utf-8"
    )
)
BASE_REC_V = Draft202012Validator(BASE_REC)

# The iteration-2 schema, reconstructed byte-for-byte from the current file by
# re-inserting the retired enum value (see probe_schema_rollback.py, which proves
# this substitution restores the recorded iteration-2 sha256 prefix).
ITER2_REC = copy.deepcopy(T.ATTEMPT_SCHEMA)
ITER2_REC["properties"]["outcome"]["enum"] = ["accept", *T.ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]]
ITER2_REC_V = Draft202012Validator(ITER2_REC)


def first_error(validator, doc):
    errors = list(validator.iter_errors(doc))
    if not errors:
        return None
    error = errors[0]
    return f"{error.validator} @ {list(error.absolute_path)} :: {error.message[:110]}"


print("=" * 78)
print("A. NEGATIVE NON-VACUITY (all", len(T.REQUEST_NEGATIVES) + len(T.RECORD_NEGATIVES), "cases)")
print("=" * 78)
vacuous: list[str] = []
for label, cases, base_doc, validator in (
    ("request", T.REQUEST_NEGATIVES, T.VALID_REQUEST, T.REQUEST_VALIDATOR),
    ("record", T.RECORD_NEGATIVES, T.VALID_RECORD, T.RECORD_VALIDATOR),
):
    for name, (mutate, keyword, prefix) in cases.items():
        doc = copy.deepcopy(base_doc)
        mutate(doc)
        errors = list(validator.iter_errors(doc))
        anchor = any(
            e.validator == keyword and tuple(e.absolute_path)[: len(prefix)] == prefix for e in errors
        )
        if not errors or not anchor:
            vacuous.append(name)
        if name.startswith("outcome_accept"):
            print(f"  {label} {name:<38} {'REJECT' if errors else 'ACCEPT!':<7} anchor={anchor} {first_error(validator, doc)}")
print("negatives failing to reject / anchor:", vacuous or "NONE")
print("counts: request =", len(T.REQUEST_NEGATIVES), "record =", len(T.RECORD_NEGATIVES),
      "total =", len(T.REQUEST_NEGATIVES) + len(T.RECORD_NEGATIVES))

print()
print("=" * 78)
print("B. RC1: outcome 'accept' at every confidence - iteration-2 schema vs iteration-3")
print("=" * 78)
print("outcome enum now:", T.ATTEMPT_SCHEMA["properties"]["outcome"]["enum"])
print("enum at iter-2  :", ITER2_REC["properties"]["outcome"]["enum"], "(reconstructed, rollback-proven)")
for confidence in (0.0, 0.5, 0.75, 0.9, 1.0):
    record = copy.deepcopy(T.VALID_RECORD)
    record["verdict"]["confidence"] = confidence
    record["outcome"] = "accept"
    evolved = first_error(T.RECORD_VALIDATOR, record) or "ACCEPTED (BAD)"
    iter2 = "VALID (the bypass)" if ITER2_REC_V.is_valid(record) else first_error(ITER2_REC_V, record)
    print(f"  confidence={confidence:<4} iter-2 schema: {iter2}")
    print(f"  {'':<14} iter-3 schema: {evolved}")
print("b8f8474 base enum:", BASE_REC["properties"]["outcome"]["enum"],
      "(pre-evolution; also carried accept)")
base_style = copy.deepcopy(T.VALID_RECORD)
for key in ("confidence", "criteria_results", "approved_datasets"):
    base_style["verdict"].pop(key)
base_style.pop("architect_decision", None)
base_style["outcome"] = "accept"
print("old-shape record (outcome accept, no verdict trio):",
      "valid vs b8f8474 =", BASE_REC_V.is_valid(base_style),
      "| vs iteration-3 =", T.RECORD_VALIDATOR.is_valid(base_style),
      "|", first_error(T.RECORD_VALIDATOR, base_style))
print()
print("=" * 78)
print("C. The auditor's exact probe shape (confidence 1.0 + outcome 'accept')")
print("=" * 78)
probe = copy.deepcopy(T.VALID_RECORD)
probe["verdict"]["confidence"] = 1.0
probe["outcome"] = "accept"
print("valid under the ITERATION-2 schema (audit finding 1):", ITER2_REC_V.is_valid(probe))
print("valid under the ITERATION-3 schema                   :", T.RECORD_VALIDATOR.is_valid(probe))
print("first iteration-3 error                              :", first_error(T.RECORD_VALIDATOR, probe))
print("named as a suite negative                            :", "outcome_accept_at_full_confidence" in T.RECORD_NEGATIVES)

print()
print("=" * 78)
print("D. Gate outcomes / triple / coupling on the valid record set")
print("=" * 78)
for record in T._all_valid_records():
    verdict = record["verdict"]
    print(
        f"  {record['request_id']:<22} outcome={record['outcome']:<17} confidence={verdict['confidence']:<5}"
        f" accepted={str(verdict['accepted']):<6} triple-holds={verdict['accepted'] is (verdict['confidence'] >= T.CONFIDENCE_GATE)}"
        f" submit+[]-incoherent={not T._submit_rule_names_an_approved_dataset(record)}"
        f" approvals={len(verdict['approved_datasets'])}"
    )

print()
print("=" * 78)
print("D2. RC1: no non-pass outcome is gate-legal at/above 0.75 (rule (d) predicate)")
print("=" * 78)
for outcome in sorted(T.GATE_OUTCOMES - {"pass-to-architect"}):
    record = copy.deepcopy(T.VALID_RECORD)
    record["verdict"]["confidence"] = 1.0
    record["outcome"] = outcome
    print(
        f"  confidence=1.0 outcome={outcome:<15} schema-legal={T.RECORD_VALIDATOR.is_valid(record)!s:<6}"
        f" gate-legal={T._routes_through_the_gate(record)}"
    )
for outcome in ("refine", "request-more", "exhausted", "blocked", "pass-to-architect"):
    record = copy.deepcopy(T.VALID_RECORD_BELOW_GATE)
    record["outcome"] = outcome
    print(
        f"  confidence=0.5 outcome={outcome:<15} schema-legal={T.RECORD_VALIDATOR.is_valid(record)!s:<6}"
        f" gate-legal={T._routes_through_the_gate(record)}"
    )
retired = copy.deepcopy(T.VALID_RECORD)
retired["verdict"]["confidence"] = 1.0
retired["outcome"] = "accept"
retired = copy.deepcopy(T.VALID_RECORD)
retired["verdict"]["confidence"] = 1.0
retired["outcome"] = "accept"
print(
    "  confidence=1.0 outcome=accept          schema-legal =",
    T.RECORD_VALIDATOR.is_valid(retired),
    "(the iteration-1 bypass class is closed at the schema)"
)

print()
print("=" * 78)
print("E. RC6: below-gate fixture duality (acceptance vs criteria)")
print("=" * 78)
fixture = T.VALID_RECORD_BELOW_GATE
checks = {c["id"]: c["check"] for c in fixture["handoff"]["criteria"]}
print("acceptance:", json.dumps(fixture["handoff"]["acceptance"]))
print("criteria  :", {cid: check for cid, check in checks.items()})
print("measured  :", json.dumps(fixture["measured"]))
print("C-01 met acceptance?", fixture["measured"]["new_rows"] >= fixture["handoff"]["acceptance"]["min_new_rows"],
      "| C-01 met criteria?", fixture["measured"]["new_rows"] >= checks["C-01"]["value"],
      "| reported satisfied:", [r["satisfied"] for r in fixture["verdict"]["criteria_results"]])
print("confidence:", fixture["verdict"]["confidence"], "= 2/4 ->", fixture["verdict"]["confidence"] == 2 / 4,
      "| accepted:", fixture["verdict"]["accepted"], "| outcome:", fixture["outcome"])
print("schema validates the mutated fixture:", T.RECORD_VALIDATOR.is_valid(fixture),
      "| embedded request:", T.REQUEST_VALIDATOR.is_valid(fixture["handoff"]))
