"""QAQC evidence probe (read-only) - CA-V2-SCHEMA iter1.

Compares the WORKING-TREE schemas/attempt_record.schema.json against the exact
field tables in handoffs/CA-V2-SCHEMA_coder_handoff.md section 2 (S1/S2), and
against the base commit a6fd3cb for additivity (S3).  Read-only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WORK = REPO / "schemas" / "attempt_record.schema.json"
REQ = REPO / "schemas" / "harvest_request.schema.json"

failures = []


def check(cond, label, detail=""):
    status = "OK  " if cond else "FAIL"
    print(f"[{status}] {label}" + (f"  :: {detail}" if detail else ""))
    if not cond:
        failures.append(f"{label} :: {detail}")


schema = json.loads(WORK.read_text(encoding="utf-8"))
request = json.loads(REQ.read_text(encoding="utf-8"))
props = schema["properties"]

print("=== S1: suitability_review exact shape ===")
sr = props.get("suitability_review")
check(sr is not None, "suitability_review present at top level")
if sr is None:
    sys.exit(1)
check(sr.get("type") == "object", "suitability_review.type == object", repr(sr.get("type")))
check(sr.get("additionalProperties") is False, "suitability_review closed (additionalProperties:false)", repr(sr.get("additionalProperties")))
check(sr.get("required") == ["assessed", "judge_model", "score", "aspects", "sampled", "reviewed_at"],
      "suitability_review.required == the six handoff keys in order", repr(sr.get("required")))
sp = sr["properties"]
check(sp["assessed"].get("type") == "boolean", "assessed type boolean", repr(sp["assessed"].get("type")))
check(sp["judge_model"].get("type") == ["string", "null"], "judge_model type [string,null]", repr(sp["judge_model"].get("type")))
check(sp["judge_model"].get("minLength") == 1, "judge_model minLength 1", repr(sp["judge_model"].get("minLength")))
check(sp["score"].get("type") == ["number", "null"], "score type [number,null]", repr(sp["score"].get("type")))
check(sp["score"].get("minimum") == 0, "score minimum 0", repr(sp["score"].get("minimum")))
check(sp["score"].get("maximum") == 1, "score maximum 1", repr(sp["score"].get("maximum")))
check(sp["aspects"].get("type") == "array", "aspects type array", repr(sp["aspects"].get("type")))
check(sp["aspects"].get("minItems") == 0, "aspects minItems 0", repr(sp["aspects"].get("minItems")))
ai = sp["aspects"]["items"]
check(ai.get("additionalProperties") is False, "aspect object closed", repr(ai.get("additionalProperties")))
check(ai.get("required") == ["name", "assessment", "evidence"], "aspect required [name,assessment,evidence]", repr(ai.get("required")))
for k in ("name", "assessment", "evidence"):
    check(ai["properties"][k].get("type") == "string" and ai["properties"][k].get("minLength") == 1,
          f"aspect.{k} string minLength 1", repr(ai["properties"][k]))
check(sp["sampled"].get("type") == "array", "sampled type array", repr(sp["sampled"].get("type")))
check(sp["sampled"]["items"].get("type") == "string", "sampled items string", repr(sp["sampled"]["items"].get("type")))
approved_pattern = props["verdict"]["properties"]["approved_datasets"]["items"]["pattern"]
check(sp["sampled"]["items"].get("pattern") == approved_pattern,
      "sampled pattern == verdict.approved_datasets pattern (verbatim)",
      f'{sp["sampled"]["items"].get("pattern")!r} vs {approved_pattern!r}')
check(sp["sampled"]["items"].get("pattern") == r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$",
      "sampled pattern == handoff literal", repr(sp["sampled"]["items"].get("pattern")))
check(sp["reviewed_at"].get("type") == "string" and sp["reviewed_at"].get("minLength") == 1,
      "reviewed_at string minLength 1", repr(sp["reviewed_at"]))

print()
print("=== S2: refine_proposal exact shape ===")
rp = props.get("refine_proposal")
check(rp is not None, "refine_proposal present at top level")
if rp is None:
    sys.exit(1)
check(rp.get("type") == "object", "refine_proposal.type == object", repr(rp.get("type")))
check(rp.get("additionalProperties") is False, "refine_proposal closed", repr(rp.get("additionalProperties")))
check(rp.get("required") == ["rationale", "based_on_criteria"], "refine_proposal.required == [rationale,based_on_criteria]", repr(rp.get("required")))
check(rp.get("anyOf") == [{"required": ["proposed_search"]}, {"required": ["proposed_shape"]}],
      "refine_proposal.anyOf == [{required:[proposed_search]},{required:[proposed_shape]}]", repr(rp.get("anyOf")))
rp_p = rp["properties"]
check(rp_p["rationale"].get("type") == "string" and rp_p["rationale"].get("minLength") == 1,
      "rationale string minLength 1", repr(rp_p["rationale"]))
boc = rp_p["based_on_criteria"]
check(boc.get("type") == "array", "based_on_criteria array", repr(boc.get("type")))
check(boc.get("minItems") == 1, "based_on_criteria minItems 1", repr(boc.get("minItems")))
check(boc["items"].get("type") == "string", "based_on_criteria items string", repr(boc["items"].get("type")))
declared_pattern = request["properties"]["criteria"]["items"]["properties"]["id"].get("pattern")
check(boc["items"].get("pattern") == declared_pattern == "^C-[0-9]{2,}$",
      "based_on_criteria pattern == harvest_request criteria.id pattern",
      f'{boc["items"].get("pattern")!r} vs {declared_pattern!r}')
check(rp_p["proposed_search"].get("type") == "string" and rp_p["proposed_search"].get("minLength") == 1,
      "proposed_search string minLength 1", repr(rp_p["proposed_search"]))
ps = rp_p["proposed_shape"]
check(ps.get("type") == "object", "proposed_shape object", repr(ps.get("type")))
check(ps.get("additionalProperties") is False, "proposed_shape closed", repr(ps.get("additionalProperties")))
check(ps.get("minProperties") == 1, "proposed_shape minProperties 1", repr(ps.get("minProperties")))
psp = ps["properties"]
check(psp["modality"].get("type") == "string" and psp["modality"].get("minLength") == 1,
      "proposed_shape.modality string minLength 1", repr(psp["modality"]))
check(psp["seq_len"].get("type") == "integer" and psp["seq_len"].get("minimum") == 1,
      "proposed_shape.seq_len integer minimum 1", repr(psp["seq_len"]))
req_verifier = request["properties"]["shape"]["properties"]["verifier"]["enum"]
check(psp["verifier"].get("type") == "string", "proposed_shape.verifier type string", repr(psp["verifier"].get("type")))
check(psp["verifier"].get("enum") == req_verifier,
      "proposed_shape.verifier enum == harvest_request.shape.verifier enum (order + values)",
      f'{psp["verifier"].get("enum")!r} vs {req_verifier!r}')
check(len(psp["verifier"].get("enum", [])) == 5 and len(set(psp["verifier"].get("enum", []))) == 5,
      "verifier enum has five DISTINCT values", repr(psp["verifier"].get("enum")))
check("proposed_search" not in rp["required"] and "proposed_shape" not in rp["required"],
      "proposed_search / proposed_shape NOT in refine_proposal.required (anyOf carries them)", repr(rp["required"]))

print()
print("=== S3: additivity vs base a6fd3cb ===")
base = json.loads(subprocess.run(
    ["git", "-C", str(REPO), "show", "a6fd3cb:schemas/attempt_record.schema.json"],
    capture_output=True, text=True, check=True).stdout)
check(base.get("required") == schema.get("required"), "top-level required list unchanged vs base",
      f'{base.get("required")} vs {schema.get("required")}')
check(base.get("additionalProperties") == schema.get("additionalProperties"), "top-level additionalProperties unchanged")
check(base["properties"]["verdict"] == schema["properties"]["verdict"], "verdict object BYTE-EQUAL vs base (triple untouched)")
check(base["properties"]["measured"] == schema["properties"]["measured"], "measured object BYTE-EQUAL vs base (counters-only)")
for key in base["properties"]:
    check(key in schema["properties"], f"base property still present: {key}")
added = sorted(set(schema["properties"]) - set(base["properties"]))
check(added == ["refine_proposal", "suitability_review"], "exactly two new top-level properties added", repr(added))
for key, val in base["properties"].items():
    check(schema["properties"][key] == val, f"base property unmodified: {key}")
check(base["properties"] == {k: v for k, v in schema["properties"].items() if k in base["properties"]},
      "every base property structurally identical (pure insertion)")

print()
print("=== S3: existing fixtures byte-identical (git diff empty) ===")
for name in ("valid_attempt_record.json", "valid_attempt_record_below_gate.json",
             "valid_attempt_record_mechanical_fail.json"):
    diff = subprocess.run(["git", "-C", str(REPO), "diff", "a6fd3cb", "--", f"tests/fixtures/{name}"],
                           capture_output=True, text=True).stdout
    h = subprocess.run(["git", "-C", str(REPO), "hash-object", str(REPO / "tests" / "fixtures" / name)],
                       capture_output=True, text=True, check=True).stdout.strip()
    check(diff.strip() == "", f"{name}: git diff vs a6fd3cb EMPTY")
    print(f"       hash-object {name} = {h}")

print()
print("=" * 70)
if failures:
    print(f"SHAPE PROBE: {len(failures)} FAILURE(S)")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("SHAPE PROBE: ALL CHECKS PASS")
