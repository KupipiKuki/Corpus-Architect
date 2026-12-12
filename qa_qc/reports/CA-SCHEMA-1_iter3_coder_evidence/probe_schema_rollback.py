"""Iter-3 proof: the attempt_record schema change is the outcome enum ONLY.

Re-inserting the retired value restores the iteration-2 bytes exactly
(sha256 prefix recorded in the QAQC iteration-2 report, section 4.7:
attempt_record.schema.json iter1=ce6c513940f0c52c, unchanged in iteration 2).
"""

import hashlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCHEMA = REPO / "schemas" / "attempt_record.schema.json"

ITER2_PREFIX = "ce6c513940f0c52c"  # QAQC iter-2 report 4.7 (== iter-1 state)
NEW_ENUM = b'"enum": ["refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'
OLD_ENUM = b'"enum": ["accept", "refine", "request-more", "exhausted", "blocked", "pass-to-architect"]'

cur = SCHEMA.read_bytes()
rolled = cur.replace(NEW_ENUM, OLD_ENUM)

print("current sha256[:16]        :", hashlib.sha256(cur).hexdigest()[:16])
print("current contains NEW enum  :", NEW_ENUM in cur)
print("current contains OLD enum  :", OLD_ENUM in cur)
print("rollback (one substitution) sha256[:16]:", hashlib.sha256(rolled).hexdigest()[:16])
print("== iteration-2 recorded prefix         :", hashlib.sha256(rolled).hexdigest()[:16] == ITER2_PREFIX)
print("byte-length delta (new - iter2)        :", len(cur) - len(rolled))
print("CR bytes in current file   :", cur.count(b"\r"))
