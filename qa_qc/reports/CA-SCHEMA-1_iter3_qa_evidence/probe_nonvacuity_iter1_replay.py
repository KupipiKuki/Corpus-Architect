"""QAQC evidence probe (read-only w.r.t. task files).

Non-vacuity analysis for CA-SCHEMA-1 iter1.

For every negative case in tests/test_schemas.py:
  * is the mutated doc REJECTED by the EVOLVED schema? (must be)
  * is the mutated doc ACCEPTED by the BASE (b8f8474) schema? (evolution-sensitive
    negatives must be; pre-existing-guard negatives need not be)
  * is the expected validator keyword/path actually present? (keyword anchoring real)

Plus falsification both ways.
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

import test_schemas as T  # noqa: E402  (the task's own test module, imported read-only)

BASE_REQ = json.loads((EVID / "base_harvest_request.schema.json").read_text(encoding="utf-8"))
BASE_REC = json.loads((EVID / "base_attempt_record.schema.json").read_text(encoding="utf-8"))

BASE_REQ_V = Draft202012Validator(BASE_REQ)
BASE_REC_V = Draft202012Validator(BASE_REC)


def errs(validator, doc):
    return list(validator.iter_errors(doc))


def first_error(validator, doc):
    es = errs(validator, doc)
    if not es:
        return None
    e = es[0]
    return f"{e.validator} @ {list(e.absolute_path)} :: {e.message[:140]}"


print("=" * 78)
print("A. REQUEST NEGATIVES - evolved REJECTS? / base ACCEPTS? (evolution-sensitive)")
print("=" * 78)
print(f"{'case':<34} {'evolved':<10} {'base':<10} {'anchor-ok':<10} first evolved error")
req_vacuous = []
for name, (mutate, keyword, prefix) in T.REQUEST_NEGATIVES.items():
    doc = copy.deepcopy(T.VALID_REQUEST)
    mutate(doc)
    ev = errs(T.REQUEST_VALIDATOR, doc)
    ba = errs(BASE_REQ_V, doc)
    anchor = any(e.validator == keyword and tuple(e.absolute_path)[: len(prefix)] == prefix for e in ev)
    print(
        f"{name:<34} {'REJECT' if ev else 'ACCEPT!':<10} "
        f"{'ACCEPT' if not ba else 'reject':<10} {str(anchor):<10} "
        f"{first_error(T.REQUEST_VALIDATOR, doc)}"
    )
    if not ev or not anchor:
        req_vacuous.append(name)
    if ba:
        print(f"{'':<34} base-error: {first_error(BASE_REQ_V, doc)}")

print()
print("=" * 78)
print("B. RECORD NEGATIVES - evolved REJECTS? / base ACCEPTS? (evolution-sensitive)")
print("=" * 78)
print(f"{'case':<34} {'evolved':<10} {'base':<10} {'anchor-ok':<10} first evolved error")
rec_vacuous = []
for name, (mutate, keyword, prefix) in T.RECORD_NEGATIVES.items():
    doc = copy.deepcopy(T.VALID_RECORD)
    mutate(doc)
    ev = errs(T.RECORD_VALIDATOR, doc)
    ba = errs(BASE_REC_V, doc)
    anchor = any(e.validator == keyword and tuple(e.absolute_path)[: len(prefix)] == prefix for e in ev)
    print(
        f"{name:<34} {'REJECT' if ev else 'ACCEPT!':<10} "
        f"{'ACCEPT' if not ba else 'reject':<10} {str(anchor):<10} "
        f"{first_error(T.RECORD_VALIDATOR, doc)}"
    )
    if not ev or not anchor:
        rec_vacuous.append(name)
    if ba:
        print(f"{'':<34} base-error: {first_error(BASE_REC_V, doc)}")

print()
print("=" * 78)
print("C. FALSIFICATION both ways")
print("=" * 78)
print("new valid REQUEST vs BASE request schema:", first_error(BASE_REQ_V, T.VALID_REQUEST) or "ACCEPTED (BAD)")
print("new valid RECORD  vs BASE record  schema:", first_error(BASE_REC_V, T.VALID_RECORD) or "ACCEPTED (BAD)")
print("new valid REQUEST vs EVOLVED request schema:", first_error(T.REQUEST_VALIDATOR, T.VALID_REQUEST) or "ACCEPTED (BAD)")
print("new valid RECORD  vs EVOLVED record  schema:", first_error(T.RECORD_VALIDATOR, T.VALID_RECORD) or "ACCEPTED (BAD)")

base_style = copy.deepcopy(T.VALID_RECORD)
for key in ("confidence", "criteria_results", "approved_datasets"):
    base_style["verdict"].pop(key)
base_style.pop("architect_decision", None)
base_style["outcome"] = "accept"
print("base-style RECORD vs EVOLVED record schema:", first_error(T.RECORD_VALIDATOR, base_style) or "ACCEPTED (BAD)")
print("base-style RECORD vs BASE record  schema:", first_error(BASE_REC_V, base_style) or "ACCEPTED (BAD)")

base_style_req = copy.deepcopy(T.VALID_REQUEST)
base_style_req.pop("criteria")
print("base-style REQUEST vs EVOLVED request schema:", first_error(T.REQUEST_VALIDATOR, base_style_req) or "ACCEPTED (BAD)")
print("base-style REQUEST vs BASE request  schema:", first_error(BASE_REQ_V, base_style_req) or "ACCEPTED (BAD)")

print()
print("=" * 78)
print("D. SUMMARY")
print("=" * 78)
print("request negatives failing to reject / anchor:", req_vacuous or "NONE")
print("record  negatives failing to reject / anchor:", rec_vacuous or "NONE")
print("counts: request negatives =", len(T.REQUEST_NEGATIVES), " record negatives =", len(T.RECORD_NEGATIVES),
      " total =", len(T.REQUEST_NEGATIVES) + len(T.RECORD_NEGATIVES))
