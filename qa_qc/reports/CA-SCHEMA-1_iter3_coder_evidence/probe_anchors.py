"""Iter-3 self-check: exact line anchors for the report's citations."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HH = (REPO / "docs/HARVEST_HANDOFF.md").read_text(encoding="utf-8").split("\n")
TS = (REPO / "tests/test_schemas.py").read_text(encoding="utf-8").split("\n")

print("== docs/HARVEST_HANDOFF.md anchors ==")
for i, line in enumerate(HH, 1):
    if any(
        key in line
        for key in (
            "**Outcome vocabulary.**",
            "is not this value.)*",
            "**The verdict triple.**",
            "`test_accepted_equals_the_gate_judgement`.",
            "**Protocol rules.**",
            "- **(d)**",
            "- **(e)**",
            "- **(f)**",
            "names **at least one**",
            "(the below-gate case:",
            "not assumed).",
            "accept retired 2026-12-11",
            "`test_gate_routes_records` (the valid records)",
            "tests/test_schemas.py`.",
        )
    ):
        print(f"  HH:{i}: {line.strip()[:92]}")

print("== tests/test_schemas.py anchors ==")
for i, line in enumerate(TS, 1):
    if line.startswith("def ") or "architect adjudication" in line or "outcome_accept" in line:
        print(f"  TS:{i}: {line.strip()[:86]}")
