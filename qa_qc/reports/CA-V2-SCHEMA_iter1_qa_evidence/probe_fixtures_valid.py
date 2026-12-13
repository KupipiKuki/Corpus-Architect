"""QAQC evidence probe (read-only) - existing fixtures + doc example still validate."""
import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))
schema = json.loads((REPO / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
v = Draft202012Validator(schema)
import test_schemas as T

problems = []
for label, rec in (("valid_attempt_record.json", T.VALID_RECORD),
                   ("valid_attempt_record_below_gate.json", T.VALID_RECORD_BELOW_GATE),
                   ("valid_attempt_record_mechanical_fail.json", T.VALID_RECORD_MECHANICAL_FAIL),
                   ("valid_attempt_record_suitability.json", T.VALID_RECORD_SUITABILITY),
                   ("valid_attempt_record_refine_proposal.json", T.VALID_RECORD_REFINE_PROPOSAL),
                   ("doc example HARVEST_HANDOFF.md section 6", T._doc_example(T.RECORD_HEADING))):
    errs = list(v.iter_errors(rec))
    has_new = ("suitability_review" in rec) or ("refine_proposal" in rec)
    print(f"[{'OK  ' if not errs else 'FAIL'}] {label}: valid={not errs} carries_new_field={has_new}"
          + ("" if not errs else f" errors={[(e.validator, tuple(e.absolute_path)) for e in errs]}"))
    if errs:
        problems.append(label)

print()
print("=== the three EXISTING fixtures carry NEITHER new field (v1 shape) ===")
for label, rec in (("valid_attempt_record.json", T.VALID_RECORD),
                   ("valid_attempt_record_below_gate.json", T.VALID_RECORD_BELOW_GATE),
                   ("valid_attempt_record_mechanical_fail.json", T.VALID_RECORD_MECHANICAL_FAIL),
                   ("doc example", T._doc_example(T.RECORD_HEADING))):
    neither = ("suitability_review" not in rec) and ("refine_proposal" not in rec)
    print(f"[{'OK  ' if neither else 'FAIL'}] {label}: neither new field present")
    if not neither:
        problems.append(label + " (carries a new field)")

print()
print("PROBLEMS:", problems if problems else "none")
sys.exit(1 if problems else 0)
