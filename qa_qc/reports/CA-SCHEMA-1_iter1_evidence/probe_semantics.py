"""QAQC semantic-rule probe for CA-SCHEMA-1 iter1 (read-only w.r.t. task files).

Verifies rules (a)-(f) of docs/HARVEST_HANDOFF.md 4.1 on BOTH the fixture
record and the doc-extracted record, and probes for branch-coverage gaps.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tests"))
import test_schemas as T  # noqa: E402

GATE = 0.75
records = {
    "FIXTURE valid_attempt_record.json": T.VALID_RECORD,
    "DOC  HARVEST_HANDOFF.md section 6": T._doc_example(T.RECORD_HEADING),
}
requests = {
    "FIXTURE valid_request.json": T.VALID_REQUEST,
    "DOC  HARVEST_HANDOFF.md section 2": T._doc_example(T.REQUEST_HEADING),
}

print("=" * 78)
print("S1. doc extraction really reads the fenced block in the doc (not a copy)")
print("=" * 78)
doc_text = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
for label, heading in (("REQ", T.REQUEST_HEADING), ("REC", T.RECORD_HEADING)):
    i = doc_text.index(heading)
    j = doc_text.index("```jsonc", i)
    body = doc_text[j + len("```jsonc"): doc_text.index("```", j + len("```jsonc"))]
    print(f"{label} heading {heading!r} found at char {i}; jsonc block at {j}; body chars={len(body)}")
    print(f"   block contains 'criteria': {'criteria' in body}")
print("doc-extracted REQUEST == fixture REQUEST ?", requests["DOC  HARVEST_HANDOFF.md section 2"] == requests["FIXTURE valid_request.json"])
print("doc-extracted RECORD  == fixture RECORD  ?", records["DOC  HARVEST_HANDOFF.md section 6"] == records["FIXTURE valid_attempt_record.json"])

print()
print("=" * 78)
print("S2. rules (a)-(f) on both records")
print("=" * 78)
for label, rec in records.items():
    req = rec["handoff"]
    declared = Counter(c["id"] for c in req["criteria"])
    reported = Counter(r["criterion_id"] for r in rec["verdict"]["criteria_results"])
    sat = sum(1 for r in rec["verdict"]["criteria_results"] if r["satisfied"])
    dec = len(rec["verdict"]["criteria_results"])
    conf = rec["verdict"]["confidence"]
    print(f"--- {label}")
    print(f"  (a) declared ids {dict(declared)} == reported {dict(reported)} -> {declared == reported}")
    print(f"  (b) confidence={conf!r}  satisfied/declared = {sat}/{dec} = {sat/dec!r} -> {conf == sat/dec}")
    checks = {c["id"]: c["check"] for c in req["criteria"]}
    for r in rec["verdict"]["criteria_results"]:
        if checks[r["criterion_id"]]["type"] == "min_test_pass_rate":
            ev = r["evidence"]
            print(f"  (c) {r['criterion_id']} min_test_pass_rate satisfied={r['satisfied']!r} "
                  f"has_EXEC-1={'EXEC-1' in ev} mentions_verifier={'verifier' in ev.lower()}")
            print(f"        evidence: {ev}")
    print(f"  (d) confidence {conf} >= {GATE} -> outcome={rec['outcome']!r} (expect pass-to-architect)")
    ad = rec["verdict"]["approved_datasets"]
    bad = [d for d in ad if not re.fullmatch(r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$", d)]
    print(f"  (e) approved_datasets={ad} bad_spelling={bad}")
    adl = rec.get("architect_decision")
    print(f"  (f) architect_decision={adl}")

print()
print("=" * 78)
print("S3. rule (d) branch coverage: which side of the gate do the records sit on?")
print("=" * 78)
for label, rec in records.items():
    c = rec["verdict"]["confidence"]
    print(f"{label}: confidence={c}  >= gate? {c >= GATE}  branch exercised = {'GE' if c >= GATE else 'LT'}")
print("=> the 'confidence < 0.75' branch of test_gate_routes_records is exercised by NO record.")

print()
print("=" * 78)
print("S4. does the doc's terminal-route override hold on the >= gate side?")
print("=" * 78)
doc_44 = doc_text[doc_text.index("### 4.1"): doc_text.index("## 5.")]
for line in doc_44.splitlines():
    if "exhausted" in line or "blocked" in line or "regardless" in line:
        print("  DOC:", line.strip())
print()
print("  Test assertion (tests/test_schemas.py:261-267):")
print("    if confidence >= 0.75: assert outcome == 'pass-to-architect'   # NO terminal-route exception")
print("    else: outcome in {refine, request-more, exhausted, blocked}")
print()
for label, rec in records.items():
    probe = copy.deepcopy(rec)
    probe["outcome"] = "exhausted"  # terminal route, confidence unchanged (>= gate)
    ok = True
    try:
        T.RECORD_VALIDATOR.validate(probe)
    except Exception as e:
        ok = False
    print(f"  {label}: outcome='exhausted' at confidence {probe['verdict']['confidence']} "
          f"-> schema accepts: {ok}; test_gate_routes_records would: "
          f"{'PASS' if probe['verdict']['confidence'] >= GATE and probe['outcome']=='pass-to-architect' else 'FAIL'}")
print("  => doc says exhausted/blocked are terminal 'regardless of confidence'; the >= gate branch")
print("     of the test has no terminal-route exception -> the two disagree for conf>=0.75 + exhausted/blocked.")

print()
print("=" * 78)
print("S5. fixture arithmetic")
print("=" * 78)
m = T.VALID_RECORD["measured"]
print(f"  measured.new_rows = {m['new_rows']}")
print(f"  measured.dup_ratio = {m['dup_ratio']}")
print(f"  241 + 71 = {241+71}  (claimed 'train_rows 241 + eval_rows 71 = 312') -> {241+71 == m['new_rows']}")
print(f"  68 / (68 + 312) = {68/(68+312):.6f} -> rounds to {round(68/(68+312),3)}  (claimed '= 0.179') -> {round(68/(68+312),3)==0.179}")
print(f"  3/4 = {3/4}  (claimed confidence 0.75) -> {3/4 == 0.75}")
print(f"  criterion C-02 threshold max_dup_ratio = 0.5 ; 0.179 <= 0.5 -> {0.179 <= 0.5}")
print(f"  criterion C-01 threshold min_new_rows = 200 ; 312 >= 200 -> {312 >= 200}")
print(f"  C-03 require_providers = ['huggingface'] ; measured.providers = {m['providers']} -> {'huggingface' in m['providers']}")
print(f"  satisfied count = {sum(1 for r in T.VALID_RECORD['verdict']['criteria_results'] if r['satisfied'])} / {len(T.VALID_RECORD['verdict']['criteria_results'])}")
print(f"  fixture confidence = {T.VALID_RECORD['verdict']['confidence']}")

print()
print("=" * 78)
print("S6. per-request threshold field anywhere in the schemas?")
print("=" * 78)
for name in ("harvest_request", "attempt_record"):
    raw = (REPO / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8")
    hits = re.findall(r'"[^"]*threshold[^"]*"', raw, flags=re.I)
    print(f"  {name}: threshold-ish keys = {hits or 'NONE'}")
    print(f"     'confidence_threshold' present: {'confidence_threshold' in raw}")
for doc in ("CONTRACT.md", "HARVEST_HANDOFF.md"):
    raw = (REPO / "docs" / doc).read_text(encoding="utf-8")
    print(f"  docs/{doc}: mentions of 'per-request threshold' = {raw.lower().count('per-request threshold')}")
