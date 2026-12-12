"""QAQC iter3 probe 4 - corrected rollback proof for attempt_record.schema.json."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ITER2 = ROOT / "qa_qc" / "reports" / "CA-SCHEMA-1_iter2_qa_evidence" / "mutation_sandbox" / "honest_control"

old_b = (ITER2 / "schemas" / "attempt_record.schema.json").read_bytes()
new_b = (ROOT / "schemas" / "attempt_record.schema.json").read_bytes()
old_s, new_s = old_b.decode("utf-8"), new_b.decode("utf-8")

print("iteration-2 enum line:")
print("  ", [l for l in old_s.split("\n") if '"enum"' in l and "refine" in l][0].strip())
print("iteration-3 enum line:")
print("  ", [l for l in new_s.split("\n") if '"enum"' in l and "refine" in l][0].strip())

# correct rollback: re-insert `"accept", ` BEFORE "refine" (the value the enum lost)
rolled = new_s.replace('"enum": ["refine", ', '"enum": ["accept", "refine", ', 1)
print("\nrolled-back sha256 == iteration-2 sha256:",
      hashlib.sha256(rolled.encode("utf-8")).hexdigest() == hashlib.sha256(old_b).hexdigest())
print("rolled-back sha256[:16] :", hashlib.sha256(rolled.encode("utf-8")).hexdigest()[:16])
print("iteration-2  sha256[:16] :", hashlib.sha256(old_b).hexdigest()[:16])
print("recorded in my iter-2 report: ce6c513940f0c52c")
print("rolled-back == recorded prefix:",
      hashlib.sha256(rolled.encode("utf-8")).hexdigest().startswith("ce6c513940f0c52c"))
print("byte delta (iter3 - iter2):", len(new_b) - len(old_b))
print("JSON equal after rollback:", json.loads(rolled) == json.loads(old_s))
print("\n=> the entire iteration-3 schema change is the single insertion/removal of")
print("   the literal `\"accept\", ` (10 bytes) inside the outcome enum; every other byte")
print("   is byte-identical to the iteration-2 file (sha256 equality proves it).")