"""QAQC evidence probe - CA-V2-SCHEMA iter1: MUTATION SANDBOX (non-vacuity).

Runs INSIDE the disposable falsification worktree (post-fix schema + post-fix
test file + 2 new fixtures overlaid onto a6fd3cb).  Each mutation breaks one
contract; the pytest run must FAIL the tests that are supposed to catch it.

A mutation that breaks a contract but leaves the suite GREEN is a COVERAGE GAP
(flagged, not a failure of this task's acceptance criteria).

Nothing in the real repo is touched: only the disposable worktree copy.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WT = Path(sys.argv[1])
SCHEMA = WT / "schemas" / "attempt_record.schema.json"
PRISTINE = SCHEMA.read_text(encoding="utf-8")


def run(kfilter: str) -> tuple[list[str], str]:
    cmd = [sys.executable, "-m", "pytest", "tests/test_schemas.py", "-q", "--tb=no"]
    if kfilter:
        cmd += ["-k", kfilter]
    p = subprocess.run(cmd, cwd=WT, capture_output=True, text=True)
    failed = sorted({l.split("::")[-1].split(" ")[0] for l in p.stdout.splitlines() if l.startswith("FAILED ")})
    return failed, p.stdout.strip().splitlines()[-1]


def write_schema(obj) -> None:
    SCHEMA.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


MUTATIONS = []


def mut(name, kfilter, expect_fail, note=""):
    def deco(fn):
        MUTATIONS.append((name, kfilter, expect_fail, note, fn))
        return fn
    return deco


@mut("M1 top-level required += suitability_review",
     "v1_records_validate_with_neither_new_field or new_judgement_fields_are_optional",
     {"test_v1_records_validate_with_neither_new_field", "test_new_judgement_fields_are_optional"},
     "proves the two BASE-PASSING additive guards are load-bearing, not vacuous")
def m1(s):
    s["required"] = s["required"] + ["suitability_review"]


@mut("M2 top-level required += refine_proposal",
     "v1_records_validate_with_neither_new_field or new_judgement_fields_are_optional",
     {"test_v1_records_validate_with_neither_new_field", "test_new_judgement_fields_are_optional"},
     "proves the two BASE-PASSING additive guards are load-bearing, not vacuous")
def m2(s):
    s["required"] = s["required"] + ["refine_proposal"]


@mut("M3 refine_proposal.anyOf removed",
     "refine_no_proposal_at_all", {"test_refine_proposal_negative_cases[refine_no_proposal_at_all]"},
     "the anyOf witness is load-bearing")
def m3(s):
    del s["properties"]["refine_proposal"]["anyOf"]


@mut("M4 proposed_shape.verifier enum gains a 6th value",
     "proposed_shape_verifier_enum_equals", {"test_proposed_shape_verifier_enum_equals_harvest_request_verifier_enum"},
     "the cross-schema drift pin is load-bearing")
def m4(s):
    s["properties"]["refine_proposal"]["properties"]["proposed_shape"]["properties"]["verifier"]["enum"].append("rust_exec")


@mut("M5 sampled pattern drifts from approved_datasets",
     "sampled_pattern_is_the_qualified", {"test_sampled_pattern_is_the_qualified_dataset_key_spelling"},
     "the sampled spelling pin is load-bearing")
def m5(s):
    s["properties"]["suitability_review"]["properties"]["sampled"]["items"]["pattern"] = "^.+$"


@mut("M6 based_on_criteria pattern drifts from criteria.id",
     "based_on_criteria_pattern_is_the_criterion", {"test_based_on_criteria_pattern_is_the_criterion_id_spelling"},
     "the criteria-id spelling pin is load-bearing")
def m6(s):
    s["properties"]["refine_proposal"]["properties"]["based_on_criteria"]["items"]["pattern"] = "^C-"


@mut("M7 suitability_review.additionalProperties -> true",
     "suit_extra_key", {"test_suitability_review_negative_cases[suit_extra_key]"},
     "the review closure is load-bearing")
def m7(s):
    s["properties"]["suitability_review"]["additionalProperties"] = True


@mut("M8 aspect item additionalProperties -> true",
     "suit_aspect_extra_key", {"test_suitability_review_negative_cases[suit_aspect_extra_key]"},
     "the aspect closure is load-bearing")
def m8(s):
    s["properties"]["suitability_review"]["properties"]["aspects"]["items"]["additionalProperties"] = True


@mut("M9 proposed_shape.additionalProperties -> true",
     "refine_shape_extra_key", {"test_refine_proposal_negative_cases[refine_shape_extra_key]"},
     "the proposed_shape closure is load-bearing")
def m9(s):
    s["properties"]["refine_proposal"]["properties"]["proposed_shape"]["additionalProperties"] = True


@mut("M10 score minimum+maximum removed",
     "suit_score_above_one or suit_score_below_zero",
     {"test_suitability_review_negative_cases[suit_score_above_one]", "test_suitability_review_negative_cases[suit_score_below_zero]"},
     "the score bounds are load-bearing")
def m10(s):
    sc = s["properties"]["suitability_review"]["properties"]["score"]
    sc.pop("minimum", None)
    sc.pop("maximum", None)


@mut("M11 aspects.minItems 0 -> 1",
     "inconclusive_review_validates", {"test_inconclusive_review_validates"},
     "the inconclusive (empty aspects) path is load-bearing")
def m11(s):
    s["properties"]["suitability_review"]["properties"]["aspects"]["minItems"] = 1


@mut("M12 suitability_review.required drops 'score'",
     "suit_missing_score", {"test_suitability_review_negative_cases[suit_missing_score]"},
     "the required-list negative is load-bearing")
def m12(s):
    s["properties"]["suitability_review"]["required"] = [k for k in s["properties"]["suitability_review"]["required"] if k != "score"]


@mut("M13 proposed_shape.minProperties 1 removed",
     "refine", set(),
     "COVERAGE-GAP probe: is minProperties:1 pinned by any test?")
def m13(s):
    s["properties"]["refine_proposal"]["properties"]["proposed_shape"].pop("minProperties", None)


@mut("M14 judge_model.minLength removed",
     "suit_", set(),
     "COVERAGE-GAP probe: is judge_model minLength pinned by any test?")
def m14(s):
    s["properties"]["suitability_review"]["properties"]["judge_model"].pop("minLength", None)


@mut("M15 reviewed_at.minLength removed",
     "suit_", set(),
     "COVERAGE-GAP probe: is reviewed_at minLength pinned by any test?")
def m15(s):
    s["properties"]["suitability_review"]["properties"]["reviewed_at"].pop("minLength", None)


@mut("M16 rationale.minLength removed",
     "refine", set(),
     "COVERAGE-GAP probe: is rationale minLength pinned by any test?")
def m16(s):
    s["properties"]["refine_proposal"]["properties"]["rationale"].pop("minLength", None)


@mut("M17 proposed_shape.seq_len minimum removed",
     "refine", set(),
     "COVERAGE-GAP probe: is seq_len minimum pinned by any test?")
def m17(s):
    s["properties"]["refine_proposal"]["properties"]["proposed_shape"]["properties"]["seq_len"].pop("minimum", None)


print("### baseline (unmutated overlay) ###")
base_failed, base_tail = run("")
print("  baseline result:", base_tail)
print("  baseline failures:", base_failed)
assert not base_failed, "baseline overlay must be GREEN before mutations"
print()

results = []
for name, kfilter, expect_fail, note, fn in MUTATIONS:
    SCHEMA.write_text(PRISTINE, encoding="utf-8")
    obj = json.loads(PRISTINE)
    fn(obj)
    write_schema(obj)
    failed, tail = run(kfilter)
    gap = not expect_fail and not failed
    hit = bool(expect_fail) and expect_fail.issubset(set(failed))
    verdict = "OK(load-bearing)" if hit else ("GAP(no test caught it)" if gap else "UNEXPECTED")
    print(f"[{verdict}] {name}")
    print(f"    note      : {note}")
    print(f"    expected  : {sorted(expect_fail) if expect_fail else '(none - gap probe)'}")
    print(f"    observed  : {failed}")
    print(f"    pytest    : {tail}")
    print()
    results.append((name, verdict, failed, sorted(expect_fail)))

SCHEMA.write_text(PRISTINE, encoding="utf-8")
# verify restore
assert SCHEMA.read_text(encoding="utf-8") == PRISTINE, "schema not restored"
print("schema restored to pristine overlay copy")
print()
gaps = [r[0] for r in results if r[1].startswith("GAP")]
unexpected = [r[0] for r in results if r[1] == "UNEXPECTED"]
print(f"SUMMARY: {len(results)} mutations; load-bearing={sum(1 for r in results if r[1].startswith('OK'))}; "
      f"coverage-gaps={len(gaps)}; unexpected={len(unexpected)}")
for g in gaps:
    print("  GAP:", g)
for u in unexpected:
    print("  UNEXPECTED:", u)
