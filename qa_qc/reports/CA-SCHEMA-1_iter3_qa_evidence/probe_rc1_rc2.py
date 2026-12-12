"""QAQC iter3 probe 1 - RC1 (accept retirement) and RC2 (rule-d prose pins).

Independent of the coder's probes: own schema load, own doc parsing, own
bypass construction.  Nothing here mutates a task file.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs" / "HARVEST_HANDOFF.md"
CONTRACT = ROOT / "docs" / "CONTRACT.md"
SCHEMA = json.loads((ROOT / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
VALID = json.loads((ROOT / "tests" / "fixtures" / "valid_attempt_record.json").read_text(encoding="utf-8"))
V = Draft202012Validator(SCHEMA)

print("== A. schema outcome enum ==")
enum = SCHEMA["properties"]["outcome"]["enum"]
print("   enum         :", enum)
print("   count        :", len(enum))
print("   'accept' in? :", "accept" in enum)
print("   exact 5 set  :", set(enum) == {"refine", "request-more", "exhausted", "blocked", "pass-to-architect"})
print("   no dupes     :", len(enum) == len(set(enum)))
print("   architect_decision enum:", SCHEMA["properties"]["architect_decision"]["properties"]["decision"]["enum"])
print("   verdict required:", SCHEMA["properties"]["verdict"]["required"])

print("\n== B. the auditor's bypass probe, constructed independently ==")
probe = copy.deepcopy(VALID)
probe["verdict"]["confidence"] = 1.0
probe["outcome"] = "accept"
errs = list(V.iter_errors(probe))
print("   confidence 1.0 + outcome 'accept' -> errors:", len(errs))
for e in errs:
    print("     keyword=%r path=%s msg=%s" % (e.validator, tuple(e.absolute_path), e.message))
enum_err = [e for e in errs if e.validator == "enum" and tuple(e.absolute_path) == ("outcome",)]
print("   anchored at keyword enum @ ['outcome']:", bool(enum_err))
print("   same probe at every confidence:")
for c in (0.0, 0.5, 0.74, 0.75, 0.9, 1.0):
    p = copy.deepcopy(VALID)
    p["verdict"]["confidence"] = c
    p["outcome"] = "accept"
    e = list(V.iter_errors(p))
    hit = [x for x in e if x.validator == "enum" and tuple(x.absolute_path) == ("outcome",)]
    print("     confidence=%-5s outcome=accept -> rejected_by_enum_at_outcome=%s (errors=%d)" % (c, bool(hit), len(e)))

print("\n== C. the named negative is registered in the suite ==")
test_src = (ROOT / "tests" / "test_schemas.py").read_text(encoding="utf-8")
for name in ("outcome_accept_retired", "outcome_accept_at_full_confidence"):
    print("   %r present in RECORD_NEGATIVES: %s" % (name, name in test_src))
print("   set-outcome-accept negative:",
      bool(re.search(r'"outcome_accept_retired":\s*\(_set\(\("outcome"\),\s*"accept"\)', test_src)))
print("   confidence 1.0 + accept mutator present:",
      bool(re.search(r'doc\["verdict"\]\["confidence"\]\s*=\s*1\.0\s*\n\s*doc\["outcome"\]\s*=\s*"accept"', test_src)))
print("   test_outcome_enum_has_retired_accept present:", "def test_outcome_enum_has_retired_accept" in test_src)
print("   test_handoff_doc_documents_the_outcome_enum present:", "def test_handoff_doc_documents_the_outcome_enum" in test_src)

print("\n== D. doc sweep: every 'accept' occurrence (independent classification) ==")
doc_lines = DOC.read_text(encoding="utf-8").split("\n")
for i, line in enumerate(doc_lines, 1):
    for m in re.finditer(r"`accept`|\"accept\"|'accept'|\baccept\b", line):
        seg = line[max(0, m.start() - 55): m.end() + 55]
        print("   HARVEST_HANDOFF.md:%d %r :: ...%s..." % (i, m.group(0), seg.strip()))

print("\n== E. 4.1 vocabulary line + dated retirement note ==")
text = DOC.read_text(encoding="utf-8")
norm = " ".join(text.split())
expected = "The `outcome` enum is exactly `%s`" % (" | ".join(enum))
print("   vocabulary line present (derived from schema enum):", expected in norm)
print("   dated retirement note present:",
      "*(Retired 2026-12-11, CA-SCHEMA-1 iteration 3: the legacy `accept` value is removed." in norm)
print("   note names the architect_decision submit ruling:",
      'architect_decision.decision: "submit"' in norm)
print("   note distinguishes generic English in CONTRACT.md:",
      'Generic English "accept" in responsibility prose' in norm)

print("\n== F. section 6 enum comment swept ==")
sec6_start = text.index("## 6. What this layer records per attempt")
for i, line in enumerate(text[sec6_start:].split("\n"), 1):
    if "outcome" in line and "//" in line:
        print("   section 6 comment line:", line.strip())

print("\n== G. RC2 - inverse gate phrases absent from BOTH docs ==")
phrases = ("regardless of confidence", "irrespective of confidence",
           "independent of confidence", "no matter the confidence")
for path in (DOC, CONTRACT):
    t = " ".join(path.read_text(encoding="utf-8").split()).lower()
    print("   %s: %s" % (path.name, ", ".join("%s=%d" % (p, t.count(p)) for p in phrases)))

print("\n== H. RC2 - gate-routing block extracted INDEPENDENTLY + routes ==")
start = text.index("### 4.1 Criteria, confidence, and the 0.75 gate")
sec41 = text[start:text.index("## 5. Operational constraints", start)]
blocks, cur = [], None
for line in sec41.split("\n"):
    if line.strip().startswith("```"):
        if cur is None:
            cur = []
        else:
            blocks.append("\n".join(cur))
            cur = None
        continue
    if cur is not None:
        cur.append(line)
print("   fenced blocks in 4.1:", len(blocks))
cands = [b for b in blocks if "0.75" in b and "->" in b]
print("   gate blocks (contains 0.75 and ->):", len(cands))
gb = cands[0]
print("   --- block verbatim ---")
for line in gb.split("\n"):
    print("   |" + line)
print("   --- end block ---")
segs, key = {}, None
for raw in gb.split("\n"):
    line = " ".join(raw.split())
    if not line:
        continue
    m = re.match(r"confidence\s*(>=|<=|>|<)\s*0\.75", line, re.IGNORECASE)
    if m:
        key = "GE" if m.group(1) in (">=", ">") else "LT"
        segs.setdefault(key, []).append(line)
    elif key is not None:
        segs[key].append(line)
segs = {k: " ".join(v) for k, v in segs.items()}
print("   GE segment:", segs.get("GE"))
print("   LT segment:", segs.get("LT"))
ge = segs.get("GE", "").lower()
lt = segs.get("LT", "").lower()
print("   GE has pass-to-architect:", "pass-to-architect" in ge)
print("   GE has submit + return-for-archival:", "submit" in ge and "return-for-archival" in ge)
for rival in ("refine", "request-more", "exhausted", "blocked", "accept"):
    print("   GE rival %r absent: %s" % (rival, rival not in ge))
for req in ("refine", "request-more", "exhausted", "blocked"):
    print("   LT has %r: %s" % (req, req in lt))
print("   LT lacks pass-to-architect:", "pass-to-architect" not in lt)

print("\n== I. RC2 - rule (d) prose statements present ==")
low = norm.lower()
for frag in ("the route to `pass-to-architect` is **unconditional**",
             "`exhausted` and `blocked` are terminal routes **below the gate**",
             "routes the outcome to `pass-to-architect` unconditionally; below the gate",
             "exhausted/blocked terminal only there"):
    print("   %r: %s" % (frag, frag in low))
print("   'this is the one rule (d)' count:", low.count("this is the one rule (d)"))