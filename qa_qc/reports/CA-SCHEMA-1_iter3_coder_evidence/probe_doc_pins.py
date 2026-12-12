"""Iter-3 evidence: what the new document pins actually read.

Imports the task's own test module (read-only) and dumps the extracted gate block,
its route segments, and the pinned prose fragments, so a reviewer can see the pins
are anchored on real doc text and not on hard-coded fixture copies.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tests"))

import test_schemas as T  # noqa: E402

block = T._gate_block()
segments = T._route_segments(block)
print("=" * 78)
print("A. The extracted 4.1 gate-routing block (verbatim)")
print("=" * 78)
for line in block.split("\n"):
    print("  |", line)
print("  fenced blocks found in 4.1:", len(T._fenced_blocks(T._section_41())))
print()
print("B. Route segments after grouping (whitespace-normalised)")
for key, text in segments.items():
    print(f"  {key}: {text}")
above, below = segments["GE"].lower(), segments["LT"].lower()
print()
print("C. Route assertions")
print("  GE has pass-to-architect:", "pass-to-architect" in above)
print("  GE has submit + return-for-archival:", "submit" in above and "return-for-archival" in above)
print("  GE rivals absent:", {r: (r in above) for r in ("refine", "request-more", "exhausted", "blocked", "accept")})
print("  LT required routes:", {r: (r in below) for r in ("refine", "request-more", "exhausted", "blocked")})
print("  LT has pass-to-architect:", "pass-to-architect" in below)

print()
print("=" * 78)
print("D. Pinned prose fragments (RC2) - presence in docs/HARVEST_HANDOFF.md")
print("=" * 78)
doc = T._norm(T.HANDOFF_DOC.read_text(encoding="utf-8"))
enum = T.ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]
fragments = {
    "outcome-vocabulary line (derived from the schema enum)": f"The `outcome` enum is exactly `{' | '.join(enum)}`",
    "dated retirement note": "*(Retired 2026-12-11, CA-SCHEMA-1 iteration 3: the legacy `accept` value is removed.",
    "rule (d) prose: unconditional route": "the route to `pass-to-architect` is **unconditional**",
    "rule (d) prose: terminal below the gate": "`exhausted` and `blocked` are terminal routes **below the gate**",
    "rule (d) bullet": "routes the outcome to `pass-to-architect` unconditionally; below the gate",
    "rule (d) bullet terminal": "exhausted/blocked terminal only there",
    "triple definition: judgement": "`accepted` is this layer's **suitability judgement**",
    "triple definition: iff": "`true` if and only if `confidence >= 0.75`",
    "triple definition: routing": "`outcome` is the **routing** the gate produces (rule (d))",
    "triple pin name": "pinned by `test_accepted_equals_the_gate_judgement`",
    "submit coupling (rule f)": "a **`submit`** ruling names **at least one** approved dataset",
    "submit coupling: [] coherence": "`approved_datasets: []` is coherent only with `return-for-archival`",
    "submit coupling pin name": "pinned by `test_submit_rules_name_at_least_one_approved_dataset`",
    "rule (d) pin names": "pinned by `test_gate_routes_records` (the valid records) and `test_gate_routing_predicate_rejects_the_bypass_shapes`",
}
for label, fragment in fragments.items():
    hits = doc.lower().count(T._norm(fragment).lower())
    print(f"  [{'OK ' if hits else 'MISS'}] {label}: {hits} hit(s)")

print()
print("=" * 78)
print("E. Inverse-route phrases (RC2) - must be absent")
print("=" * 78)
contract = T._norm(T.CONTRACT_DOC.read_text(encoding="utf-8")).lower()
handoff = doc.lower()
for phrase in T.INVERSE_GATE_PHRASES:
    print(f"  {phrase!r}: HARVEST_HANDOFF.md={handoff.count(phrase)} CONTRACT.md={contract.count(phrase)}")

print()
print("=" * 78)
print("F. Retired-value sweep: every 'accept' occurrence in the two docs, classified")
print("=" * 78)
for name in ("docs/HARVEST_HANDOFF.md", "docs/CONTRACT.md"):
    lines = (REPO / name).read_text(encoding="utf-8").split("\n")
    print(f"  {name}:")
    for i, line in enumerate(lines, start=1):
        if "accept" not in line.lower():
            continue
        stripped = line.strip()
        if "acceptance" in stripped.lower():
            kind = "field/section name (acceptance)"
        elif '"accepted"' in stripped or "`accepted`" in stripped:
            kind = "verdict field (accepted)"
        else:
            kind = "PROSE"
        print(f"     :{i}: [{kind}] {stripped[:92]}")
