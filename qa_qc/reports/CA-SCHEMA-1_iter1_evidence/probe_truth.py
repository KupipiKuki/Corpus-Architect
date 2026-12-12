"""QAQC truthfulness sweep for CA-SCHEMA-1 iter1: verify each NEW doc sentence
against facts available in the repo (and read-only checks in the harvester)."""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "tests"))
import test_schemas as T  # noqa: E402

cur_h = (REPO / "docs" / "HARVEST_HANDOFF.md").read_text(encoding="utf-8")
cur_c = (REPO / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
base_h = (EVID / "base_HARVEST_HANDOFF.md").read_text(encoding="utf-8")
base_c = (EVID / "base_CONTRACT.md").read_text(encoding="utf-8")

print("=" * 78)
print("T1. manifest field names claimed in HARVEST_HANDOFF 4.1 evaluation table")
print("=" * 78)
for term in ["train_rows", "eval_rows", "duplicates_skipped", "duplicate_sources", "provider"]:
    print(f"  {term!r:<22} in BASE CONTRACT.md: {term in base_c!s:<6} "
          f"in BASE HARVEST_HANDOFF.md: {term in base_h!s:<6} "
          f"in CURRENT CONTRACT.md: {term in cur_c!s:<6} in CURRENT HARVEST_HANDOFF.md: {term in cur_h!s}")

print()
print("=" * 78)
print("T2. 'A machine-readable mirror lives in tests/fixtures/valid_attempt_record.json'")
print("   -- is the fixture actually a mirror of the doc section 6 example?")
print("=" * 78)
doc_rec = T._doc_example(T.RECORD_HEADING)
fix_rec = T.VALID_RECORD
doc_req = T._doc_example(T.REQUEST_HEADING)
fix_req = T.VALID_REQUEST
print("  doc record == fixture record ?", doc_rec == fix_rec)
print("  doc request == fixture request ?", doc_req == fix_req)
print("  doc record['handoff'] == doc request ?", doc_rec["handoff"] == doc_req)
print("  fixture record['handoff'] == fixture request ?", fix_rec["handoff"] == fix_req)
print("  DIFFERENCES doc-vs-fixture record:")
for k in sorted(set(doc_rec) | set(fix_rec)):
    a, b = doc_rec.get(k, "<absent>"), fix_rec.get(k, "<absent>")
    if a != b:
        print(f"    {k}:")
        print(f"        doc    : {json.dumps(a)[:180]}")
        print(f"        fixture: {json.dumps(b)[:180]}")
print("  doc-request vs fixture-request differences:")
for k in sorted(set(doc_req) | set(fix_req)):
    a, b = doc_req.get(k, "<absent>"), fix_req.get(k, "<absent>")
    if a != b:
        print(f"    {k}: doc={json.dumps(a)[:120]} | fixture={json.dumps(b)[:120]}")

print()
print("=" * 78)
print("T3. CONTRACT.md 9b 'still open' prose preserved + superseded marker placement")
print("=" * 78)
i = cur_c.index("### 9b")
j = cur_c.index("### 9c")
sec9b = cur_c[i:j]
print(sec9b)

print("=" * 78)
print("T4. owner-decision provenance (read-only) in the harvester cycle_log")
print("=" * 78)
cl = Path(r"C:\Git\Dataset Harvester\qa_qc\cycle_log.md")
print("  cycle_log exists:", cl.exists())
if cl.exists():
    txt = cl.read_text(encoding="utf-8", errors="replace")
    for probe in ["OWNER DECISION", "75%", "criteria", "qualified_dataset_key", "EXEC-1"]:
        print(f"    {probe!r:<24} present: {probe in txt}")
    m = re.search(r"OWNER DECISION[^\n]*", txt)
    print("    first OWNER DECISION line:", m.group(0)[:200] if m else "NONE")

print()
print("=" * 78)
print("T5. dated/attributed decision records present in CONTRACT.md")
print("=" * 78)
for pat in [r"RESOLVED 2026-12-11 \(owner\)", r"Decision \(owner, 2026-12-11\)",
            r"### 9d\.", r"Superseded 2026-12-11", r"option 2 adopted",
            r"qualified_dataset_key", r"one cheap\s*step"]:
    print(f"  {pat!r:<42} -> {bool(re.search(pat, cur_c))}")
print("  base CONTRACT.md still contains the pre-existing 'still open' prose?",
      "What \"75%\" measures is still open" in base_c)
print("  current CONTRACT.md still contains that prose (not deleted)?",
      "What \"75%\" measures is still open" in cur_c)
print("  base 9c 'option 2' prose still present?", "option 2" in base_c.lower())
