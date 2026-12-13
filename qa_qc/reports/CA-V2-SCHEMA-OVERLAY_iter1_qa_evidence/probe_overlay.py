"""QAQC (iteration 1) independent probes for CA-V2-SCHEMA-OVERLAY.

Written by QAQC, NOT by the coder. Probes a schema file with shapes built here,
independently of tests/test_schemas.py helpers, to check O1 (overlay) and the
no-over-rejection requirement (handoff section 5 items 1 and 2).

Usage: python probe_overlay.py <schema.json> <fixtures_dir> <handoff_doc.md>
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(sys.argv[1])
FIXTURES = Path(sys.argv[2])
DOC = Path(sys.argv[3])

SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
V = Draft202012Validator(SCHEMA)

FAILURES = []
LINES = []


def out(line):
    LINES.append(line)
    print(line)


def check(ok, label, detail=""):
    out(("[OK ] " if ok else "[BAD] ") + label + (("  -- " + detail) if detail else ""))
    if not ok:
        FAILURES.append(label)
    return ok


def errset(doc):
    return sorted((e.validator, tuple(e.absolute_path)) for e in V.iter_errors(doc))


def valid(doc):
    return not list(V.iter_errors(doc))


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


REC = load("valid_attempt_record.json")
REC_BELOW = load("valid_attempt_record_below_gate.json")
REC_MECH = load("valid_attempt_record_mechanical_fail.json")
REC_SUIT = load("valid_attempt_record_suitability.json")
REC_REFINE = load("valid_attempt_record_refine_proposal.json")


def strip_jsonc(block):
    res, i, n = [], 0, len(block)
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
            res.append(block[i:j + 1])
            i = j + 1
            continue
        if block.startswith("//", i):
            i = block.find("\n", i)
            if i == -1:
                break
            continue
        if block.startswith("/*", i):
            i = block.find("*/", i) + 2
            continue
        res.append(c)
        i += 1
    return "".join(res)


def doc_example(heading):
    text = DOC.read_text(encoding="utf-8")
    start = text.index(heading)
    open_at = text.index("```jsonc", start)
    body_start = open_at + len("```jsonc")
    body = text[body_start:text.index("```", body_start)]
    return json.loads(strip_jsonc(body))


DOC_REC = doc_example("## 6. What this layer records per attempt")

out("=== P0: overlay structure (schema literals) ===")
allof = SCHEMA.get("allOf")
check(isinstance(allof, list), "top-level allOf is a list", repr(type(allof)))
check(isinstance(allof, list) and len(allof) == 2, "allOf has exactly 2 entries", "len=%s" % (len(allof) if isinstance(allof, list) else "n/a"))
for idx, entry in enumerate(allof or []):
    check(set(entry) <= {"description", "if", "then"}, "allOf[%d] keys are description/if/then only" % idx, repr(sorted(entry)))
    cond = entry.get("if", {})
    check(cond.get("required") == ["suitability_review"], "allOf[%d].if requires top-level ['suitability_review']" % idx, repr(cond.get("required")))
    inner = cond.get("properties", {}).get("suitability_review", {})
    check(inner.get("required") == ["assessed"], "allOf[%d].if requires ['assessed'] inside" % idx, repr(inner.get("required")))
    const = inner.get("properties", {}).get("assessed", {}).get("const")
    check(const in (True, False), "allOf[%d].if pins assessed const" % idx, repr(const))
    then_props = entry.get("then", {}).get("properties", {}).get("suitability_review", {}).get("properties", {})
    check(set(then_props) == {"judge_model", "score"}, "allOf[%d].then constrains exactly judge_model+score" % idx, repr(sorted(then_props)))
    types = dict((k, v.get("type")) for k, v in then_props.items())
    if const is True:
        check(types == {"judge_model": "string", "score": "number"}, "part 1 types string/number", repr(types))
    else:
        check(types == {"judge_model": "null", "score": "null"}, "part 2 types null/null", repr(types))
check("if" in (allof or [{}])[0] and "then" in (allof or [{}])[0], "entry 0 has if/then")
check("if" in (allof or [{}, {}])[1] and "then" in (allof or [{}, {}])[1], "entry 1 has if/then")
constraint_blob = json.dumps([dict((k, v) for k, v in e.items() if k != "description") for e in (allof or [])])
check("aspects" not in constraint_blob and "sampled" not in constraint_blob, "overlay CONSTRAINTS do not mention aspects/sampled (J1 shape stays expressible)")
check("aspects/sampled emptiness stays deliberately unconstrained" in json.dumps(allof), "overlay descriptions state that aspects/sampled emptiness is unconstrained")

out("")
out("=== P1: incoherent shapes MUST be REJECTED (assessed true) ===")
JM = ("suitability_review", "judge_model")
SC = ("suitability_review", "score")


def suit(assessed, judge, score, aspects=None, sampled=None):
    rec = copy.deepcopy(REC_SUIT)
    rec["suitability_review"] = {
        "assessed": assessed,
        "judge_model": judge,
        "score": score,
        "aspects": aspects if aspects is not None else copy.deepcopy(REC_SUIT["suitability_review"]["aspects"]),
        "sampled": sampled if sampled is not None else copy.deepcopy(REC_SUIT["suitability_review"]["sampled"]),
        "reviewed_at": REC_SUIT["suitability_review"]["reviewed_at"],
    }
    return rec


for label, (judge, score), expected in [
    ("assessed=true, judge null, score number", (None, 0.62), {("type", JM)}),
    ("assessed=true, judge string, score null", ("google/gemini-3-flash", None), {("type", SC)}),
    ("assessed=true, judge null, score null", (None, None), {("type", JM), ("type", SC)}),
]:
    rec = suit(True, judge, score)
    check(rec["suitability_review"]["assessed"] is True, label + ": probe really is assessed=true")
    got = errset(rec)
    check(set(got) == expected, label + ": REJECTED with exact error set " + repr(sorted(expected)), "got %s" % (got,))

out("")
out("=== P2: incoherent shapes MUST be REJECTED (assessed false) ===")
for label, (judge, score), expected in [
    ("assessed=false, judge string, score null", ("google/gemini-3-flash", None), {("type", JM)}),
    ("assessed=false, judge null, score number", (None, 0.62), {("type", SC)}),
    ("assessed=false, judge string, score number", ("google/gemini-3-flash", 0.62), {("type", JM), ("type", SC)}),
]:
    rec = suit(False, judge, score, aspects=[], sampled=[])
    got = errset(rec)
    check(set(got) == expected, label + ": REJECTED with exact error set " + repr(sorted(expected)), "got %s" % (got,))

out("")
out("=== P3: coherent shapes MUST stay VALID ===")
inc = suit(False, None, None, aspects=[], sampled=[])
check(valid(inc), "inconclusive (false, null pair, empty lists) is VALID", repr(errset(inc)))
j1_aspect = {
    "name": "judge_error",
    "assessment": "The judge call failed; no suitability judgement was made.",
    "evidence": "J1: judge timeout after the bounded retries (failed-judge record).",
}
j1 = suit(False, None, None, aspects=[j1_aspect], sampled=[])
check(valid(j1), "J1 failed-judge shape (false, null pair, ONE judge_error aspect) is VALID", repr(errset(j1)))
j1_many = suit(False, None, None, aspects=[j1_aspect, dict(j1_aspect)], sampled=[])
check(valid(j1_many), "two judge_error aspects still VALID (aspects emptiness unconstrained)", repr(errset(j1_many)))
full = suit(True, "google/gemini-3-flash", 0.62)
check(valid(full), "conclusive assessed=true with string/number is VALID", repr(errset(full)))

out("")
out("=== P4: the overlay must be INERT without suitability_review ===")
for name, rec in (("REC", REC), ("REC_BELOW", REC_BELOW), ("REC_MECH", REC_MECH), ("DOC_REC", DOC_REC)):
    check("suitability_review" not in rec, name + ": probe record has no suitability_review")
    check(valid(rec), name + ": record WITHOUT suitability_review is VALID (if must not fire)", repr(errset(rec)))

out("")
out("=== P5: every fixture + the doc example stay VALID ===")
for name, rec in (
    ("valid_attempt_record.json", REC),
    ("valid_attempt_record_below_gate.json", REC_BELOW),
    ("valid_attempt_record_mechanical_fail.json", REC_MECH),
    ("valid_attempt_record_suitability.json", REC_SUIT),
    ("valid_attempt_record_refine_proposal.json", REC_REFINE),
    ("doc example (HARVEST_HANDOFF.md section 6)", DOC_REC),
):
    check(valid(rec), name + " is VALID", repr(errset(rec)))
check(REC_SUIT["suitability_review"]["assessed"] is True, "suitability fixture is assessed=true")
check(REC_SUIT["suitability_review"]["judge_model"] is not None and REC_SUIT["suitability_review"]["score"] is not None, "suitability fixture carries a non-null pair")

out("")
out("=== P6: single-sided refine proposals stay VALID ===")
for dropped in ("proposed_search", "proposed_shape"):
    rec = copy.deepcopy(REC_REFINE)
    del rec["refine_proposal"][dropped]
    check(valid(rec), "single-sided proposal (dropped %s) is VALID" % dropped, repr(errset(rec)))

out("")
out("=== P7: the finite-score rule stays reader-side (NaN remains schema-legal) ===")
nan_rec = suit(True, "google/gemini-3-flash", float("nan"))
check(valid(nan_rec), "assessed=true with a NaN score is still SCHEMA-LEGAL", repr(errset(nan_rec)))
inf_rec = suit(True, "google/gemini-3-flash", float("inf"))
check(not valid(inf_rec), "assessed=true with +inf score is rejected (bound)", repr(errset(inf_rec)))

out("")
out("PROBE RESULT: " + ("ALL OK" if not FAILURES else "FAILURES: " + "; ".join(FAILURES)))
Path(__file__).with_suffix(".out.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
sys.exit(1 if FAILURES else 0)
