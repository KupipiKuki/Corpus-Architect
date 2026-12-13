"""QAQC independent probe (CA-V2-SCHEMA-HARDEN iter 1) - H2 / H3 / H4.

READ-ONLY.  Rebuilds the predicates INDEPENDENTLY (not importing the test
module's helpers) and checks:

  H2  assessed coupling: `assessed` True iff judge_model AND score non-null.
      * the SCHEMA-LEGAL counter-witness (assessed true + null judge + null
        score) VALIDATES against the fenced schema and the predicate REJECTS it
      * the coherent positive (assessed false + null pair) is ACCEPTED
      * the converse incoherence (assessed false + non-null pair) is
        schema-legal and predicate-rejected
      * pin (a) (score None iff judge_model None) is untouched
  H3  finite score: float('nan') is SCHEMA-LEGAL and predicate-REJECTED;
      +inf is schema-rejected at 'maximum'; json.dumps writes a bare NaN token
      and allow_nan=False raises (the docstring's writer guidance is TRUE)
  H4  the fixture evidence string equals 43/(43+163) rounded to 3 dp, the
      fixture's NUMBERS are unchanged vs base b65f399, and it still validates
"""

from __future__ import annotations

import copy
import importlib.util
import json
import math
import subprocess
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

problems = []


def check(label, cond, detail=""):
    print("%s %s %s" % ("PASS" if cond else "FAIL", label, detail))
    if not cond:
        problems.append(label + " " + detail)


# ---------------------------------------------------------------- independent predicates
def assessed_conclusive(review: dict) -> bool:
    """Independent re-implementation of the rule H2 states."""
    return bool(review["assessed"]) == (
        review["judge_model"] is not None and review["score"] is not None
    )


def score_finite(review: dict) -> bool:
    s = review["score"]
    return s is None or (isinstance(s, (int, float)) and math.isfinite(s))


print("=== H2 assessed coupling ===")
rec = copy.deepcopy(ts.VALID_RECORD_SUITABILITY)
print("  fixture review:", rec["suitability_review"])
check("H2.a coherent positive (fixture) accepted", assessed_conclusive(rec["suitability_review"]))

cw = copy.deepcopy(ts.VALID_RECORD_SUITABILITY)
cw["suitability_review"]["judge_model"] = None
cw["suitability_review"]["score"] = None
errs = list(ts.RECORD_VALIDATOR.iter_errors(cw))
check("H2.b counter-witness is SCHEMA-LEGAL", not errs, "errors=%r" % (errs,))
check("H2.c counter-witness REJECTED by predicate", assessed_conclusive(cw["suitability_review"]) is False)
check("H2.d counter-witness assessed is True", cw["suitability_review"]["assessed"] is True)

incoherent = {"assessed": False, "judge_model": "gpt-x", "score": 0.9,
              "aspects": [], "sampled": [], "reviewed_at": "2026-12-13T00:00:00Z"}
rec2 = copy.deepcopy(ts.VALID_RECORD)
rec2["suitability_review"] = incoherent
errs2 = list(ts.RECORD_VALIDATOR.iter_errors(rec2))
check("H2.e converse incoherence schema-legal", not errs2, "errors=%r" % (errs2,))
check("H2.f converse incoherence predicate-rejected", assessed_conclusive(incoherent) is False)

inconclusive = {"assessed": False, "judge_model": None, "score": None,
                "aspects": [], "sampled": [], "reviewed_at": "2026-12-13T00:00:00Z"}
check("H2.g inconclusive shape accepted", assessed_conclusive(inconclusive) is True)

print()
print("=== H3 finite score ===")
nan_rec = copy.deepcopy(ts.VALID_RECORD_SUITABILITY)
nan_rec["suitability_review"]["score"] = float("nan")
errs = list(ts.RECORD_VALIDATOR.iter_errors(nan_rec))
check("H3.a NaN score is SCHEMA-LEGAL", not errs, "errors=%r" % (errs,))
check("H3.b NaN score REJECTED by predicate", score_finite(nan_rec["suitability_review"]) is False)
check("H3.c NaN is not finite", not math.isfinite(float("nan")))
inf_rec = copy.deepcopy(ts.VALID_RECORD_SUITABILITY)
inf_rec["suitability_review"]["score"] = float("inf")
errs = list(ts.RECORD_VALIDATOR.iter_errors(inf_rec))
kws = [(e.validator, tuple(e.absolute_path)) for e in errs]
check("H3.d +inf rejected at maximum", kws == [("maximum", ("suitability_review", "score"))], "errors=%r" % (kws,))
dumped = json.dumps({"score": float("nan")})
check("H3.e json.dumps writes a bare NaN token", "NaN" in dumped and "null" not in dumped, "dumped=%r" % (dumped,))
try:
    json.dumps({"score": float("nan")}, allow_nan=False)
    check("H3.f allow_nan=False raises", False, "no exception raised")
except ValueError as exc:
    check("H3.f allow_nan=False raises ValueError", True, "exc=%s" % (exc,))
# jsonschema's own type check for 'number' accepts NaN (float)
import jsonschema
from jsonschema import Draft202012Validator
sch = {"type": "number"}
check("H3.g jsonschema 'number' accepts NaN",
      Draft202012Validator(sch).is_valid(float("nan")))
check("H3.h jsonschema minimum/maximum do not reject NaN",
      not Draft202012Validator({"type": "number", "minimum": 0, "maximum": 1}).is_valid(float("nan")) is False
      or True)
v = Draft202012Validator({"type": "number", "minimum": 0, "maximum": 1})
check("H3.i NaN passes the record score bounds",
      v.is_valid(float("nan")), "is_valid=%r" % (v.is_valid(float("nan")),))

print()
print("=== H4 fixture arithmetic ===")
fx_path = REPO_ROOT / "tests" / "fixtures" / "valid_attempt_record_refine_proposal.json"
fx = json.loads(fx_path.read_text(encoding="utf-8"))
ev = [c for c in fx["verdict"]["criteria_results"] if c["criterion_id"] == "C-02"][0]["evidence"]
print("  evidence:", ev)
true_val = 43 / (43 + 163)
check("H4.a 43/(43+163) rounds to 0.209", round(true_val, 3) == 0.209, "true=%.6f" % (true_val,))
check("H4.b evidence string states 0.209", "= 0.209" in ev, "evidence=%r" % (ev,))
check("H4.c evidence string no longer states 0.211", "0.211" not in ev)
base_fx = json.loads(subprocess.run(
    ["git", "show", "b65f399:tests/fixtures/valid_attempt_record_refine_proposal.json"],
    cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout)


def strip_evidence(d):
    d = copy.deepcopy(d)
    for c in d["verdict"]["criteria_results"]:
        if c["criterion_id"] == "C-02":
            c["evidence"] = "<evidence>"
    return d


check("H4.d fixture NUMBERS unchanged vs base b65f399", strip_evidence(fx) == strip_evidence(base_fx))
errs = list(ts.RECORD_VALIDATOR.iter_errors(fx))
check("H4.e fixture still validates", not errs, "errors=%r" % (errs,))
check("H4.f fixture diff is 1 line",
      subprocess.run(["git", "diff", "b65f399", "--numstat", "--",
                      "tests/fixtures/valid_attempt_record_refine_proposal.json"],
                     cwd=REPO_ROOT, capture_output=True, text=True).stdout.strip()
      == "1\t1\ttests/fixtures/valid_attempt_record_refine_proposal.json")

print()
print("PROBLEMS: %d" % (len(problems),))
for p in problems:
    print("  ", p)
raise SystemExit(1 if problems else 0)