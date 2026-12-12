"""QAQC iter3 probe 2 - RC3/RC4/RC5/RC6 semantics + no-regression AST analysis.

Reads the iteration-2 baseline from my own copy of the iteration-2 honest
control tree (never mutates prior evidence).
"""
from __future__ import annotations

import ast
import copy
import difflib
import json
import re
import shutil
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
ITER2 = ROOT / "qa_qc" / "reports" / "CA-SCHEMA-1_iter2_qa_evidence" / "mutation_sandbox" / "honest_control"

DOC = ROOT / "docs" / "HARVEST_HANDOFF.md"
SCHEMA = json.loads((ROOT / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
REQ_SCHEMA = json.loads((ROOT / "schemas" / "harvest_request.schema.json").read_text(encoding="utf-8"))
VALID = json.loads((ROOT / "tests" / "fixtures" / "valid_attempt_record.json").read_text(encoding="utf-8"))
BELOW = json.loads((ROOT / "tests" / "fixtures" / "valid_attempt_record_below_gate.json").read_text(encoding="utf-8"))
V = Draft202012Validator(SCHEMA)
RV = Draft202012Validator(REQ_SCHEMA)
GATE = 0.75


def strip_jsonc(block: str) -> str:
    out, i, n = [], 0, len(block)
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
            out.append(block[i:j + 1]); i = j + 1; continue
        if c == "/" and i + 1 < n and block[i + 1] == "/":
            while i < n and block[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and block[i + 1] == "*":
            i = block.index("*/", i + 2) + 2; continue
        out.append(c); i += 1
    return "".join(out)


def doc_example(heading: str) -> dict:
    text = DOC.read_text(encoding="utf-8")
    start = text.index(heading)
    open_at = text.index("```jsonc", start)
    body_start = open_at + len("```jsonc")
    body = text[body_start:text.index("```", body_start)]
    return json.loads(strip_jsonc(body))


REC_HEAD = "## 6. What this layer records per attempt"
REQ_HEAD = "## 2. The request"
doc_rec = doc_example(REC_HEAD)
doc_req = doc_example(REQ_HEAD)
ALL = [VALID, BELOW, doc_rec]

print("== RC3: submit implies >= 1 approved dataset ==")
subs = [r for r in ALL if (r.get("architect_decision") or {}).get("decision") == "submit"]
print("   submit rulings in the valid record set:", [r["request_id"] for r in subs])
print("   non-vacuous (>=1 submission):", bool(subs))
for r in ALL:
    d = (r.get("architect_decision") or {}).get("decision")
    n = len(r["verdict"]["approved_datasets"])
    print("     %s decision=%s approved=%d -> coherent=%s" % (r["request_id"], d, n, not (d == "submit" and n < 1)))
constructed = copy.deepcopy(VALID)
constructed["verdict"]["approved_datasets"] = []
print("   constructed submit+[] schema-valid:", not list(V.iter_errors(constructed)))
print("   constructed submit+[] semantic predicate:", (constructed.get("architect_decision") or {}).get("decision") == "submit" and len(constructed["verdict"]["approved_datasets"]) >= 1)
back = copy.deepcopy(constructed)
back["architect_decision"]["decision"] = "return-for-archival"
print("   return-for-archival keeps [] coherent:", not ((back.get("architect_decision") or {}).get("decision") == "submit" and len(back["verdict"]["approved_datasets"]) < 1))
doc = " ".join(DOC.read_text(encoding="utf-8").split())
print("   4.1 rule (f) text names the coupling:",
      "a **`submit`** ruling names **at least one** approved dataset" in doc)
print("   '[] is coherent only with return-for-archival' stated:",
      "`approved_datasets: []` is coherent only with `return-for-archival`" in doc)
print("   protocol enumeration mentions the coupling:",
      "nor (f)'s coupling of a `submit` ruling to a non-empty" in doc)

print("\n== RC4: the verdict triple ==")
for r in ALL:
    conf = r["verdict"]["confidence"]; acc = r["verdict"]["accepted"]; out = r["outcome"]
    print("   %-22s confidence=%-5s accepted=%-5s outcome=%-18s accepted==(conf>=0.75): %s"
          % (r["request_id"], conf, acc, out, acc is (conf >= GATE)))
print("   below-gate fixture accepted is False:", BELOW["verdict"]["accepted"] is False)
print("   doc defines the triple:", "**The verdict triple.**" in doc)
print("   doc states accepted == (confidence >= 0.75):", "`accepted == (confidence >= 0.75)`" in doc)

print("\n== RC6: acceptance vs criteria duality in the below-gate fixture ==")
acc = BELOW["handoff"]["acceptance"]
checks = {c["id"]: c["check"] for c in BELOW["handoff"]["criteria"]}
meas = BELOW["measured"]
print("   acceptance:", acc)
print("   criteria  :", {k: v for k, v in checks.items()})
print("   measured  :", meas)
print("   acceptance.min_new_rows != C-01.value:", acc["min_new_rows"] != checks["C-01"]["value"])
print("   acceptance.max_dup_ratio != C-02.value:", acc["max_dup_ratio"] != checks["C-02"]["value"])
print("   acceptance floor met (measured %d >= %d):" % (meas["new_rows"], acc["min_new_rows"]), meas["new_rows"] >= acc["min_new_rows"])
print("   criteria bar missed (measured %d < %d):" % (meas["new_rows"], checks["C-01"]["value"]), meas["new_rows"] < checks["C-01"]["value"])
print("   dup chain (%.3f <= %.1f <= %.1f):" % (meas["dup_ratio"], checks["C-02"]["value"], acc["max_dup_ratio"]),
      meas["dup_ratio"] <= checks["C-02"]["value"] <= acc["max_dup_ratio"])
vec = {r["criterion_id"]: r["satisfied"] for r in BELOW["verdict"]["criteria_results"]}
print("   satisfied vector:", [vec[k] for k in ("C-01", "C-02", "C-03", "C-04")])
print("   confidence == satisfied/declared:", BELOW["verdict"]["confidence"] == sum(1 for v in vec.values() if v) / len(vec))
print("   outcome:", BELOW["outcome"], "| accepted:", BELOW["verdict"]["accepted"])
print("   evidence arithmetic: 144+31 =", 144 + 31, "(measured %d)" % meas["new_rows"])
print("   evidence arithmetic: 42/(42+175) = %.6f -> rounds to %.3f (measured %s)"
      % (42 / (42 + 175), round(42 / (42 + 175), 3), meas["dup_ratio"]))
print("   embedded request validates:", not list(RV.iter_errors(BELOW["handoff"])))
print("   doc section 6 pointer states the duality:",
      "its `acceptance` floors are deliberately" in doc and "clears `acceptance` at 150 rows but" in doc)

print("\n== RC5: provenance comment ==")
src = (ROOT / "tests" / "test_schemas.py").read_text(encoding="utf-8")
print("   'architect adjudication of the owner rule' present:",
      "architect adjudication of the owner rule" in src)
print("   old string 'owner ruling' gone:", "owner ruling" not in src)

print("\n== NO REGRESSION: AST diff vs the iteration-2 test file ==")
old_src = (ITER2 / "tests" / "test_schemas.py").read_text(encoding="utf-8")


def funcs(code: str) -> dict:
    tree = ast.parse(code)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            out[node.name] = node
    return out


old_f, new_f = funcs(old_src), funcs(src)
removed = sorted(set(old_f) - set(new_f))
added = sorted(set(new_f) - set(old_f))
changed = sorted(n for n in set(old_f) & set(new_f)
                 if ast.dump(old_f[n]) != ast.dump(new_f[n]))
print("   iteration-2 test functions:", len(old_f), "-> iteration-3:", len(new_f))
print("   removed:", removed or "NONE")
print("   added  :", len(added), added)
print("   changed (AST-inequivalent):", changed or "NONE")
for name in changed:
    o = ast.get_source_segment(old_src, old_f[name]) or ""
    n = ast.get_source_segment(src, new_f[name]) or ""
    dl = list(difflib.unified_diff(o.split("\n"), n.split("\n"), lineterm="", n=0))
    non_comment = [l for l in dl
                   if (l.startswith("+") or l.startswith("-"))
                   and not l.startswith("+++") and not l.startswith("---")
                   and l[1:].strip() and not l[1:].strip().startswith("#")]
    print("     %-45s diff lines=%d  non-comment changed lines=%d" % (name, len(dl), len(non_comment)))
    for l in dl:
        print("        " + l)
print("   skip/xfail markers:", len(re.findall(r"pytest\.mark\.skip|pytest\.mark\.xfail|pytest\.skip\(", src)))
print("   'except' occurrences in code:", [l.strip() for l in src.split("\n") if "except" in l])
print("   assert count:", src.count("assert "), "(iter-2:", old_src.count("assert "), ")")

print("\n== NO REGRESSION: doc examples still extracted and validated ==")
print("   doc request example validates:", not list(RV.iter_errors(doc_req)))
print("   doc record example validates:", not list(V.iter_errors(doc_rec)))
print("   doc record handoff == doc request:", doc_rec["handoff"] == doc_req)
print("   doc record != fixture record (sibling variant):", doc_rec != VALID)

print("\n== NO REGRESSION: boundary + both gate branches ==")
print("   VALID_RECORD confidence == 0.75 == GATE:", VALID["verdict"]["confidence"] == GATE, "| outcome:", VALID["outcome"])
print("   BELOW confidence < GATE:", BELOW["verdict"]["confidence"] < GATE, "| outcome:", BELOW["outcome"])
print("   doc example confidence >= GATE:", doc_rec["verdict"]["confidence"] >= GATE, "| outcome:", doc_rec["outcome"])
print("   branches exercised:", sorted({"GE" if r["verdict"]["confidence"] >= GATE else "LT" for r in ALL}))