"""QAQC iteration-2 evidence probe for CA-SCHEMA-1 (READ-ONLY w.r.t. task files).

Writes to stdout only; the caller captures stdout into a UTF-8/LF file.
Nothing here mutates the task tree (mutations live in probe_mutations_iter2.py,
on copies under this evidence dir).
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
ITER1 = REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter1_evidence"
SB1 = ITER1 / "mutation_sandbox"

sys.path.insert(0, str(REPO / "tests"))
import test_schemas as T  # noqa: E402  (task's own test module, imported read-only)

GATE = 0.75
HH = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
CT = (REPO / "docs" / "CONTRACT.md").read_text(encoding="utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def head(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True).stdout


head("1. GREP SWEEP - the two sentences behind iteration-1 FAILURE 1 / FLAG 2")
print("  'regardless of confidence' in HARVEST_HANDOFF.md :", HH.count("regardless of confidence"))
print("  'regardless of confidence' in CONTRACT.md        :", CT.count("regardless of confidence"))
print("  'machine-readable mirror' in HARVEST_HANDOFF.md  :", HH.count("machine-readable mirror"))
print("  'mirror' occurrences in HARVEST_HANDOFF.md       :", HH.count("mirror"))
for i, l in enumerate(HH.splitlines(), 1):
    if "mirror" in l:
        print(f"    HARVEST_HANDOFF.md:{i}: {l.strip()}")
print("  'No confidence figure exists anywhere in the chain today' in CONTRACT.md :", CT.count("No confidence figure exists anywhere in the chain today"))
print("  'What 75% measures is still open' in CONTRACT.md :", CT.count('What "75%" measures is still open'))
ct_lines = CT.splitlines()
for i, l in enumerate(ct_lines, 1):
    if "No confidence figure exists anywhere in the chain today" in l:
        print(f"    CONTRACT.md:{i}: {l.strip()}")
    if "Superseded 2026-12-11" in l:
        print(f"    CONTRACT.md:{i}: {l.strip()}")
mline = next(i for i, l in enumerate(ct_lines, 1) if "Superseded 2026-12-11" in l)
sline = next(i for i, l in enumerate(ct_lines, 1) if "No confidence figure exists anywhere in the chain today" in l)
mblock = "\n".join(ct_lines[mline - 1: mline + 5])
table_line = next(i for i, l in enumerate(ct_lines, 1) if l.strip().startswith("| Source |"))
print(f"  marker at :{mline}, surviving sentence at :{sline} -> marker precedes sentence: {mline < sline}")
print(f"  marker text mentions 'the table it introduces': {'the table it introduces' in mblock}")
print(f"  table header at :{table_line} (after sentence :{sline}) -> {table_line > sline}")

head("2. RULE (d) - every 4.1 sentence mentioning exhausted/blocked/pass-to-architect, and the shipped pin")
s41 = HH.index("### 4.1")
s5 = HH.index("## 5.")
sec41 = HH[s41:s5]
for l in sec41.splitlines():
    if re.search(r"exhausted|blocked|pass-to-architect|0\.75", l):
        print("  4.1 | " + l.rstrip())
print()
src = (REPO / "tests" / "test_schemas.py").read_text(encoding="utf-8")
i = src.index("def test_gate_routes_records")
print("  shipped pin (tests/test_schemas.py):")
print("   " + "\n   ".join(src[i:src.index("\n\n\n", i)].splitlines()))
print()
print("  rule (d) bullet (full, wrapped):")
for l in sec41.splitlines():
    if l.strip().startswith("- **(d)**") or (l.startswith("  ") and "exhausted/blocked" in l) or "unconditionally; below the gate" in l:
        print("   " + l.strip())

head("3. PROBE - confidence 0.75 + outcome 'exhausted' (the iteration-1 QAQC case)")
probe = copy.deepcopy(T.VALID_RECORD)
probe["outcome"] = "exhausted"
schema_ok = True
try:
    T.RECORD_VALIDATOR.validate(probe)
except Exception as e:
    schema_ok = False
    print("  schema rejected:", e)
print(f"  schema accepts a 0.75+exhausted record   : {schema_ok}")
pin_accepts = probe["verdict"]["confidence"] >= GATE and probe["outcome"] == "pass-to-architect"
print(f"  test_gate_routes_records would accept it  : {pin_accepts}  (>= branch asserts outcome == 'pass-to-architect')")
print(f"  doc permits it? 'regardless of confidence': {HH.count('regardless of confidence')} hits -> NOT permitted")

head("4. BELOW-GATE FIXTURE - full semantic check (rules a-f) + arithmetic")
rec = T.VALID_RECORD_BELOW_GATE
req = rec["handoff"]
declared = Counter(c["id"] for c in req["criteria"])
reported = Counter(r["criterion_id"] for r in rec["verdict"]["criteria_results"])
sat = sum(1 for r in rec["verdict"]["criteria_results"] if r["satisfied"])
dec = len(rec["verdict"]["criteria_results"])
conf = rec["verdict"]["confidence"]
print("  source: tests/fixtures/valid_attempt_record_below_gate.json")
print(f"  (a) declared {dict(declared)} == reported {dict(reported)} -> {declared == reported}")
print(f"  (b) confidence={conf!r}  satisfied/declared = {sat}/{dec} = {sat/dec!r} -> {conf == sat/dec}")
checks = {c["id"]: c["check"] for c in req["criteria"]}
for r in rec["verdict"]["criteria_results"]:
    if checks[r["criterion_id"]]["type"] == "min_test_pass_rate":
        ev = r["evidence"]
        print(f"  (c) {r['criterion_id']} min_test_pass_rate satisfied={r['satisfied']!r} has_EXEC-1={'EXEC-1' in ev} mentions_verifier={'verifier' in ev.lower()}")
        print(f"        evidence: {ev}")
print(f"  (d) confidence {conf} < {GATE} -> outcome={rec['outcome']!r} (below-gate branch)")
print(f"  (e) approved_datasets={rec['verdict']['approved_datasets']}")
bad = [d for d in rec["verdict"]["approved_datasets"] if not re.fullmatch(r"^([a-z0-9][a-z0-9-]*:)?[^/\s]+/[^/\s]+$", d)]
print(f"      qualified-key spelling violations: {bad or 'NONE'}")
print(f"  (f) architect_decision present: {'architect_decision' in rec} -> {rec.get('architect_decision')}")
T.RECORD_VALIDATOR.validate(rec)
T.REQUEST_VALIDATOR.validate(req)
print("  schema validates the below-gate record and its embedded request: True")
m = rec["measured"]
print(f"  measured.new_rows={m['new_rows']}  measured.dup_ratio={m.get('dup_ratio')}  providers={m.get('providers')}")
print(f"  C-01 min_new_rows {checks['C-01']['value']} <= new_rows {m['new_rows']} -> {m['new_rows'] >= checks['C-01']['value']}")
print(f"  C-02 max_dup_ratio {checks['C-02']['value']} >= dup_ratio {m.get('dup_ratio')} -> {m.get('dup_ratio') <= checks['C-02']['value']}")
print(f"  C-03 require_providers {checks['C-03']['providers']} subset of {m.get('providers')} -> {all(p in m.get('providers', []) for p in checks['C-03']['providers'])}")
print(f"  record.request_id {rec['request_id']!r} == embedded request_id {req['request_id']!r} -> {rec['request_id'] == req['request_id']}")

head("4b. BRANCH COVERAGE of test_gate_routes_records over _all_valid_records()")
for label, r in (("FIXTURE valid_attempt_record.json", T.VALID_RECORD),
                 ("FIXTURE valid_attempt_record_below_gate.json", T.VALID_RECORD_BELOW_GATE),
                 ("DOC    HARVEST_HANDOFF.md section 6", T._doc_example(T.RECORD_HEADING))):
    c = r["verdict"]["confidence"]
    print(f"  {label:<46} confidence={c:<6} branch={'GE' if c >= GATE else 'LT'}")
branches = {"GE" if r["verdict"]["confidence"] >= GATE else "LT" for r in T._all_valid_records()}
print(f"  branches exercised: {sorted(branches)} -> both sides covered: {branches == {'GE', 'LT'}}")

head("5. EXACT-0.75 BOUNDARY pin still intact")
print(f"  VALID_RECORD confidence {T.VALID_RECORD['verdict']['confidence']!r} == gate {GATE} -> {T.VALID_RECORD['verdict']['confidence'] == GATE}")
print(f"  VALID_RECORD outcome {T.VALID_RECORD['outcome']!r}")
i = src.index("def test_record_fixture_sits_exactly_on_the_gate")
print("   " + "\n   ".join(src[i:src.index("\n\n\n", i)].splitlines()))

head("6. DOC EXAMPLES still extracted-and-validated (real markdown read)")
doc_req = T._doc_example(T.REQUEST_HEADING)
doc_rec = T._doc_example(T.RECORD_HEADING)
T.REQUEST_VALIDATOR.validate(doc_req)
T.RECORD_VALIDATOR.validate(doc_rec)
print("  section 2 request : extracted + validates OK")
print("  section 6 record  : extracted + validates OK")
print("  section 6 record['handoff'] == section 2 request ->", doc_rec["handoff"] == doc_req)
print("  doc record == fixture record ->", doc_rec == T.VALID_RECORD, "(False expected: sibling variant)")
print("  doc record confidence:", doc_rec["verdict"]["confidence"], "outcome:", doc_rec["outcome"])
print("  doc request has 'criteria':", "criteria" in doc_req, "| exactly one search query:", len(doc_req["search"]) == 1)