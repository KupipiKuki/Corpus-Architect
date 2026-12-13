"""QAQC evidence probe (read-only) - CA-V2-SCHEMA iter1: negative anchoring +
non-vacuity of the 22 CA-V2-SCHEMA anchored negatives.

For each negative:
  (a) the UNMUTATED base fixture must validate (the mutation is the cause);
  (b) the mutated doc must be rejected with the EXPECTED keyword;
  (c) the error set must be EXACTLY the expected (keyword, path) - no other
      error can mask the intended one and no other error is present;
  (d) the mutated doc with the new top-level field(s) STRIPPED must validate
      again (proves the rejection is attributable to the new field's own
      constraint and not to an unrelated defect in the fixture);
  (e) the mutated doc at the BASE schema (a6fd3cb) must fail for the
      ADDITIVE reason only (root additionalProperties), i.e. the base cannot
      even see the new field.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

from jsonschema import Draft202012Validator  # noqa: E402

import test_schemas as T  # noqa: E402

BASE_SCHEMA = json.loads(subprocess.run(
    ["git", "-C", str(REPO), "show", "a6fd3cb:schemas/attempt_record.schema.json"],
    capture_output=True, text=True, check=True).stdout)
BASE_VALIDATOR = Draft202012Validator(BASE_SCHEMA)

problems = []
n_checked = 0

for table_name, table, base_doc, field in (
    ("SUITABILITY_NEGATIVES", T.SUITABILITY_NEGATIVES, T.VALID_RECORD_SUITABILITY, "suitability_review"),
    ("REFINE_NEGATIVES", T.REFINE_NEGATIVES, T.VALID_RECORD_REFINE_PROPOSAL, "refine_proposal"),
):
    print(f"=== {table_name} ({len(table)} entries) ===")
    # (a) the unmutated base doc must validate
    errors = list(T.RECORD_VALIDATOR.iter_errors(base_doc))
    if errors:
        problems.append(f"{table_name}: base fixture does not validate: {errors}")
    for name, (mutate, keyword, prefix) in table.items():
        n_checked += 1
        doc = copy.deepcopy(base_doc)
        mutate(doc)
        errs = list(T.RECORD_VALIDATOR.iter_errors(doc))
        seen = sorted({(e.validator, tuple(e.absolute_path)) for e in errs})
        ok = (seen == [(keyword, prefix)])
        print(f"[{'OK  ' if ok else 'FAIL'}] {name}: expected {keyword} @ {prefix}")
        print(f"        seen = {seen}")
        if not ok:
            problems.append(f"{name}: expected exactly [{keyword} @ {prefix}], got {seen}")
            continue
        # (d) strip the new field -> must validate again (rejection attributable
        #     to the new field's own constraint)
        stripped = copy.deepcopy(doc)
        stripped.pop(field, None)
        s_errs = list(T.RECORD_VALIDATOR.iter_errors(stripped))
        if s_errs:
            problems.append(f"{name}: doc with '{field}' stripped still invalid: {[(e.validator, tuple(e.absolute_path)) for e in s_errs]}")
            print(f"        [FAIL] stripped doc still invalid: {[(e.validator, tuple(e.absolute_path)) for e in s_errs]}")
        else:
            print("        [OK  ] doc with the new field stripped validates again")
        # (e) at the BASE schema the doc must fail for the additive reason only
        b_errs = list(BASE_VALIDATOR.iter_errors(doc))
        b_seen = sorted({(e.validator, tuple(e.absolute_path)) for e in b_errs})
        b_ok = b_seen == [("additionalProperties", ())]
        print(f"[{'OK  ' if b_ok else 'FAIL'}] base-schema failure is the ADDITIVE reason only: {b_seen}")
        if not b_ok:
            problems.append(f"{name}: base-schema failure set is {b_seen}, expected [('additionalProperties', ())]")
    print()

print("=" * 70)
print(f"negatives checked: {n_checked}")
if problems:
    print(f"NEGATIVE PROBE: {len(problems)} PROBLEM(S)")
    for p in problems:
        print("  -", p)
    sys.exit(1)
print("NEGATIVE PROBE: ALL 22 NEGATIVES ANCHORED EXACTLY + NON-VACUOUS")

