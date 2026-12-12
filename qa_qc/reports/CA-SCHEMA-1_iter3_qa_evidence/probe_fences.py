"""QAQC iter3 probe 3 - fences, byte-identity, EOL, rollback proof, prior evidence."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
ITER2 = ROOT / "qa_qc" / "reports" / "CA-SCHEMA-1_iter2_qa_evidence" / "mutation_sandbox" / "honest_control"

def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

print("== A. iteration-3 file set: iteration-2 baseline vs current ==")
pairs = [
    ("docs/CONTRACT.md", "docs/CONTRACT.md"),
    ("docs/HARVEST_HANDOFF.md", "docs/HARVEST_HANDOFF.md"),
    ("schemas/attempt_record.schema.json", "schemas/attempt_record.schema.json"),
    ("schemas/harvest_request.schema.json", "schemas/harvest_request.schema.json"),
    ("tests/test_schemas.py", "tests/test_schemas.py"),
    ("tests/fixtures/valid_attempt_record.json", "tests/fixtures/valid_attempt_record.json"),
    ("tests/fixtures/valid_attempt_record_below_gate.json", "tests/fixtures/valid_attempt_record_below_gate.json"),
    ("tests/fixtures/valid_request.json", "tests/fixtures/valid_request.json"),
]
changed = []
for old_rel, new_rel in pairs:
    o = sha(ITER2 / old_rel); n = sha(ROOT / new_rel)
    same = o == n
    print("   %-48s iter2=%s now=%s  %s" % (new_rel, o[:16], n[:16], "IDENTICAL" if same else "CHANGED"))
    if not same:
        changed.append(new_rel)
print("   files changed in iteration 3:", changed)
print("   iteration-3 changed set == handoff S4 expected set:",
      set(changed) == {"docs/HARVEST_HANDOFF.md", "schemas/attempt_record.schema.json",
                       "tests/test_schemas.py", "tests/fixtures/valid_attempt_record_below_gate.json"})

print("\n== B. fenced files (not in the iteration-2 sandbox): sha256 now ==")
fences = ["schemas/harvest_request.schema.json", "pyproject.toml", ".github/workflows/ci.yml",
          ".gitignore", "tests/fixtures/valid_request.json",
          "tests/fixtures/valid_attempt_record.json", "README.md", "LICENSE", ".gitattributes",
          "docs/CONTRACT.md"]
for rel in fences:
    p = ROOT / rel
    print("   %-48s %s  %d bytes" % (rel, sha(p)[:16], p.stat().st_size))

print("\n== C. attempt_record schema: ONLY the outcome enum changed (byte proof) ==")
old_b = (ITER2 / "schemas" / "attempt_record.schema.json").read_bytes()
new_b = (ROOT / "schemas" / "attempt_record.schema.json").read_bytes()
old_s, new_s = old_b.decode("utf-8"), new_b.decode("utf-8")
rolled = new_s.replace('"refine", ', '"accept", ', 1)
print("   rollback substitution count (new->iter2):", new_s.count('"refine", '))
print("   rolled-back sha256 == iteration-2 sha256:",
      hashlib.sha256(rolled.encode("utf-8")).hexdigest() == hashlib.sha256(old_b).hexdigest())
print("   rolled-back sha256[:16]:", hashlib.sha256(rolled.encode("utf-8")).hexdigest()[:16],
      "iteration-2 recorded prefix: ce6c513940f0c52c")
print("   byte delta (new - iter2):", len(new_b) - len(old_b))
import difflib
d = [l for l in difflib.unified_diff(old_s.split("\n"), new_s.split("\n"), lineterm="", n=0)
     if l.startswith("+") or l.startswith("-")]
print("   unified-diff changed lines:")
for l in d:
    print("     ", l)
# structural equality of everything else
o = json.loads(old_s); n2 = json.loads(new_s)
o2 = json.loads(rolled)
print("   JSON equal to rolled-back iteration-2:", n2 == o2)
print("   every other property identical:",
      {k: v for k, v in o["properties"].items() if k != "outcome"} ==
      {k: v for k, v in n2["properties"].items() if k != "outcome"})
print("   enum iter-2:", o["properties"]["outcome"]["enum"])
print("   enum iter-3:", n2["properties"]["outcome"]["enum"])
print("   top-level required unchanged:", o["required"] == n2["required"])

print("\n== D. EOL / encoding of the iteration-3 new-or-modified files ==")
targets = ["docs/HARVEST_HANDOFF.md", "schemas/attempt_record.schema.json",
           "tests/test_schemas.py", "tests/fixtures/valid_attempt_record_below_gate.json",
           "qa_qc/reports/CA-SCHEMA-1_iter3_coder.md"]
for rel in targets:
    b = (ROOT / rel).read_bytes()
    cr = b.count(13)
    bom = b[:3] == b"\xef\xbb\xbf"
    try:
        b.decode("utf-8"); utf8 = True
    except UnicodeDecodeError:
        utf8 = False
    print("   %-56s bytes=%-7d CR=%d BOM=%s utf8=%s endLF=%s"
          % (rel, len(b), cr, bom, utf8, b.endswith(b"\n")))

print("\n== E. prior evidence untouched (mtime scan) ==")
for d in ("CA-SCHEMA-1_iter1_evidence", "CA-SCHEMA-1_iter2_evidence",
          "CA-SCHEMA-1_iter2_qa_evidence", "CA-SCHEMA-1_audit_evidence",
          "CA-SCHEMA-1_iter3_coder_evidence"):
    dd = ROOT / "qa_qc" / "reports" / d
    files = [p for p in dd.rglob("*") if p.is_file()] if dd.exists() else []
    if not files:
        print("   %-40s MISSING" % d); continue
    newest = max(files, key=lambda p: p.stat().st_mtime)
    agg = hashlib.sha256()
    for p in sorted(files):
        agg.update(str(p.relative_to(ROOT)).encode())
        agg.update(hashlib.sha256(p.read_bytes()).digest())
    print("   %-40s files=%-4d newest=%s  agg_sha256[:16]=%s"
          % (d, len(files), __import__("time").strftime("%Y-%m-%dT%H:%M:%S", __import__("time").localtime(newest.stat().st_mtime)), agg.hexdigest()[:16]))
for r in ("CA-SCHEMA-1_iter1_coder.md", "CA-SCHEMA-1_iter1_qa.md", "CA-SCHEMA-1_iter1_audit.md",
          "CA-SCHEMA-1_iter2_coder.md", "CA-SCHEMA-1_iter2_qa.md", "CA-SCHEMA-1_iter3_coder.md"):
    p = ROOT / "qa_qc" / "reports" / r
    print("   report %-40s mtime=%s sha256[:16]=%s"
          % (r, __import__("time").strftime("%Y-%m-%dT%H:%M:%S", __import__("time").localtime(p.stat().st_mtime)), sha(p)[:16]))

print("\n== F. harvester repo (read-only) ==")
h = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "status", "--porcelain"],
                   capture_output=True, text=True)
print("   dirty lines:", len(h.stdout.splitlines()), repr(h.stdout))
hd = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "rev-parse", "--short", "HEAD"],
                    capture_output=True, text=True)
print("   HEAD:", hd.stdout.strip())

print("\n== G. git scope ==")
g = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True)
print(g.stdout)
gs = subprocess.run(["git", "-C", str(ROOT), "diff", "--stat", "6205227"], capture_output=True, text=True)
print(gs.stdout)