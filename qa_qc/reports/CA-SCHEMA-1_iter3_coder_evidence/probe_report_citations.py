"""Iter-3 self-check: every file:line citation used in the coder report resolves.

Read-only. Also CR-scans the report itself.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
REPORT = REPO / "qa_qc" / "reports" / "CA-SCHEMA-1_iter3_coder.md"

CITATIONS = {
    "tests/test_schemas.py": {
        160: "def _gate_block() -> str:",
        191: "return {name: _norm(\" \".join(lines)) for name, lines in segments.items()}",
        300: "def _accept_at_full_confidence(doc: dict) -> None:",
        306: "doc[\"outcome\"] = \"accept\"",
        415: "def test_gate_routing_predicate_rejects_the_bypass_shapes() -> None:",
        446: "# 4.1d (option B, architect adjudication of the owner rule, 2026-12-11):",
        514: "def test_outcome_enum_has_retired_accept() -> None:",
        524: "def test_handoff_doc_documents_the_outcome_enum() -> None:",
        538: "def test_handoff_doc_gate_block_routes_the_gate() -> None:",
        554: "def test_handoff_doc_rule_d_prose_states_the_one_rule() -> None:",
        565: "def test_handoff_docs_carry_no_inverse_gate_route() -> None:",
        574: "def test_accepted_equals_the_gate_judgement() -> None:",
        581: "assert VALID_RECORD_BELOW_GATE[\"verdict\"][\"accepted\"] is False",
        584: "def test_submit_rules_name_at_least_one_approved_dataset() -> None:",
        597: "def test_submit_with_no_approvals_fails_the_semantic_check() -> None:",
        609: "assert _submit_rule_names_an_approved_dataset(returned) is True",
        612: "def test_below_gate_fixture_exercises_the_acceptance_criteria_duality() -> None:",
    },
    "docs/HARVEST_HANDOFF.md": {
        209: "`test_gate_routes_records` (the valid records) and",
        214: "**Outcome vocabulary.** The `outcome` enum is exactly",
        216: "(`schemas/attempt_record.schema.json`). *(Retired 2026-12-11, CA-SCHEMA-1",
        226: "Generic English \"accept\" in responsibility prose — `CONTRACT.md` §1 item 5 and",
        227: "§4.5 — is not this value.)*",
        229: "**The verdict triple.** `confidence`, `accepted` and `outcome` answer three",
        238: "`test_accepted_equals_the_gate_judgement`.",
        240: "**Protocol rules.** JSON Schema cannot express the cross-field rules (a), (b),",
        256: "- **(d)** confidence ≥ 0.75 routes the outcome to `pass-to-architect`",
        263: "- **(f)** `architect_decision` (`submit` | `return-for-archival`) is recorded",
        265: "ruling names **at least one** approved dataset — `approved_datasets: []` is",
        268: "`test_submit_rules_name_at_least_one_approved_dataset`.",
        290: "`tests/fixtures/valid_attempt_record_below_gate.json` (the below-gate case:",
        294: "authoritative\" (§4) is exercised on data, not assumed).",
        387: "\"outcome\": \"pass-to-architect\",          // refine | request-more | exhausted | blocked | pass-to-architect  (accept retired 2026-12-11, §4.1)",
    },
}

report_bytes = REPORT.read_bytes()
cr = report_bytes.count(bytes([13]))
bom = report_bytes.startswith(bytes([0xEF, 0xBB, 0xBF]))
endlf = report_bytes.endswith(bytes([10]))
print(f"report: {REPORT.name} {len(report_bytes)}B CR={cr} BOM={bom} endLF={endlf}")

bad = 0
for relative, rows in CITATIONS.items():
    lines = (REPO / relative).read_text(encoding="utf-8").split("\n")
    for number, expected in sorted(rows.items()):
        actual = lines[number - 1].strip()
        ok = actual == expected.strip()
        if not ok:
            bad += 1
            print(f"  MISS {relative}:{number}")
            print(f"       expected: {expected!r}")
            print(f"       actual  : {actual!r}")
        else:
            print(f"  OK   {relative}:{number}  {actual[:74]}")
print("citation failures:", bad)
