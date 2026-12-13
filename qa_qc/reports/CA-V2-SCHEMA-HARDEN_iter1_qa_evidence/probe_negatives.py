"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H1 coverage.

READ-ONLY against the repo: imports tests/test_schemas.py, replays every one
of the 30 NEW anchored negatives on a deep copy of the base record and checks
THREE things the handoff demands:

  1. NON-VACUITY: the mutated record yields EXACTLY ONE schema error (the
     record is otherwise valid) and the error validator keyword is expected.
  2. EXACT ANCHOR: error.absolute_path EQUALS the declared instance path
     (equality, not the suite prefix match - the auditor finding 10 noted
     _assert_rejected matches a path PREFIX).
  3. LIVE CONSTRAINT: the pinned keyword really exists in the fenced schema
     at that location, and the 30 declared constraints are DISTINCT (for
     `required` the constraint identity is the missing KEY, since jsonschema
     reports `required` errors at the parent object path).

No repo file is modified.  Writes nothing outside stdout.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

spec = importlib.util.spec_from_file_location(
    "ts_mod", REPO_ROOT / "tests" / "test_schemas.py"
)
assert spec and spec.loader
ts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ts)

NEW_SUIT = [
    "suit_wrong_type",
    "suit_assessed_wrong_type",
    "suit_judge_model_wrong_type",
    "suit_aspects_wrong_type",
    "suit_aspect_wrong_type",
    "suit_aspect_name_wrong_type",
    "suit_aspect_assessment_wrong_type",
    "suit_aspect_evidence_wrong_type",
    "suit_sampled_wrong_type",
    "suit_sampled_item_wrong_type",
    "suit_reviewed_at_wrong_type",
    "suit_judge_model_empty",
    "suit_aspect_name_empty",
    "suit_aspect_assessment_empty",
    "suit_aspect_evidence_empty",
    "suit_reviewed_at_empty",
    "suit_aspect_missing_name",
    "suit_aspect_missing_assessment",
]
NEW_REFINE = [
    "refine_wrong_type",
    "refine_rationale_wrong_type",
    "refine_based_on_criteria_wrong_type",
    "refine_criteria_item_wrong_type",
    "refine_search_wrong_type",
    "refine_shape_wrong_type",
    "refine_modality_wrong_type",
    "refine_seq_len_wrong_type",
    "refine_rationale_empty",
    "refine_modality_empty",
    "refine_shape_empty_object",
    "refine_seq_len_zero",
]


def locate(schema, path):
    """Subschema governing an instance path (array items for int elements)."""
    node = schema
    for elem in path:
        if isinstance(elem, int):
            node = node["items"]
        else:
            node = node["properties"][elem]
    return node


def constraint_present(schema, keyword, path):
    """Is the pinned keyword a LIVE constraint at that instance path?"""
    if path == ():
        return keyword in schema
    if keyword == "required":
        parent = locate(schema, path)
        return isinstance(parent.get("required"), list) and len(parent["required"]) > 0
    return keyword in locate(schema, path)


def missing_keys(base, mutated):
    """Keys present in base but absent in mutated (one level at the anchor)."""
    return sorted(set(base) - set(mutated))


def main():
    failures = []
    seen = {}

    for table, base_record, names in (
        (ts.SUITABILITY_NEGATIVES, ts.VALID_RECORD_SUITABILITY, NEW_SUIT),
        (ts.REFINE_NEGATIVES, ts.VALID_RECORD_REFINE_PROPOSAL, NEW_REFINE),
    ):
        errors = list(ts.RECORD_VALIDATOR.iter_errors(base_record))
        if errors:
            failures.append("BASE RECORD INVALID: %r" % (errors,))
        for name in names:
            mutate, keyword, prefix = table[name]
            doc = copy.deepcopy(base_record)
            mutate(doc)
            errs = list(ts.RECORD_VALIDATOR.iter_errors(doc))
            exact = [(e.validator, tuple(e.absolute_path)) for e in errs]
            ok = (
                len(errs) == 1
                and errs[0].validator == keyword
                and tuple(errs[0].absolute_path) == prefix
            )
            live = constraint_present(ts.ATTEMPT_SCHEMA, keyword, prefix)
            extra = ""
            if keyword == "required":
                parent_obj = doc
                for elem in prefix:
                    parent_obj = parent_obj[elem]
                base_parent = base_record
                for elem in prefix:
                    base_parent = base_parent[elem]
                lost = missing_keys(base_parent, parent_obj)
                extra = " missing_key=%s" % (lost,)
                live = (
                    lost == ["assessment"]
                    and locate(ts.ATTEMPT_SCHEMA, prefix)["required"]
                    == ["name", "assessment", "evidence"]
                ) or (
                    lost == ["name"]
                    and locate(ts.ATTEMPT_SCHEMA, prefix)["required"]
                    == ["name", "assessment", "evidence"]
                )
                ckey = (keyword, prefix, tuple(lost))
            else:
                ckey = (keyword, prefix)
            dup = ckey in seen
            seen[ckey] = name
            status = "OK " if (ok and live and not dup) else "FAIL"
            if status == "FAIL":
                failures.append(
                    "%s: single_error=%s keyword=%r expected_path=%s got=%r "
                    "live=%s duplicate=%s%s"
                    % (name, len(errs) == 1, keyword, prefix, exact, live, dup, extra)
                )
            print(
                "%s %s: errors=%d %r expected=(%r, %s) live=%s distinct=%s%s"
                % (status, name, len(errs), exact, keyword, prefix, live, not dup, extra)
            )

    print()
    print("TOTAL NEW NEGATIVES PROBED: %d" % (len(NEW_SUIT) + len(NEW_REFINE)))
    print("DISTINCT CONSTRAINT IDENTITIES: %d" % (len(seen),))
    for k in sorted(seen, key=lambda k: (k[0], str(k[1]))):
        print("   %-14s %-52s -> %s" % (k[0], k[1], seen[k]))
    print("PROBE FAILURES: %d" % (len(failures),))
    for f in failures:
        print("  FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())