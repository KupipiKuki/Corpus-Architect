import os, shutil, subprocess, sys, textwrap

TASK = r"C:\Git\Corpus Architect"
SB = os.path.join(TASK, "qa_qc", "reports", "CA-SCHEMA-1_audit_evidence", "mutations")
shutil.rmtree(SB, ignore_errors=True)
os.makedirs(SB, exist_ok=True)

def nsandbox():
    d = os.path.join(SB, "_ns", "w")
    for sub in ("schemas", "tests", "docs"):
        shutil.copytree(os.path.join(TASK, sub), os.path.join(d, sub))

def run(name):
    d = os.path.join(SB, name)
    shutil.copytree(os.path.join(SB, "_ns", "w"), d)
    p = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                       cwd=d, capture_output=True, text=True)
    lines = [l for l in (p.stdout + p.stderr).splitlines() if l.strip()]
    summ = [l for l in lines if "passed" in l or "failed" in l or "error" in l.lower()]
    failed = [l.split("::")[-1] for l in lines if l.startswith("FAILED")]
    return p.returncode, (summ[-1] if summ else lines[-1] if lines else ""), failed, lines

def mutate_file(rel, old, new, cnt=1):
    p = os.path.join(SB, "_ns", "w", rel)
    t = open(p, encoding="utf-8", newline="").read()
    assert t.count(old) >= 1, f"pattern not found in {rel}"
    t2 = t.replace(old, new, cnt)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="").write(t2)

def reset():
    shutil.rmtree(os.path.join(SB, "_ns"), ignore_errors=True)
    nsandbox()

results = []
def one(name, mutate=None, expect="fail"):
    reset()
    if mutate:
        try: mutate()
        except Exception as e:
            results.append((name, "MUTATE-ERR", str(e))); return
    rc, summ, failed, lines = run(name)
    caught = rc != 0
    tag = "CAUGHT" if caught else ("NOT-CAUGHT" if name!="control" else "GREEN")
    if name != "control" and expect=="fail" and not caught: tag += " <-- GAP"
    if name != "control" and expect=="pass" and caught: tag += " <-- OVERCONSTRAINED"
    results.append((name, tag, summ, failed[:4]))

one("control")
one("M6_below_gate_inverted",
    lambda: mutate_file("tests/test_schemas.py",
        '            assert record["outcome"] in {"refine", "request-more", "exhausted", "blocked"}',
        '            assert record["outcome"] == "pass-to-architect"'))
one("M8_enum_submit_only",
    lambda: mutate_file("schemas/attempt_record.schema.json",
        '"enum": ["submit", "return-for-archival"]', '"enum": ["submit"]'))
one("M_new_accept_at_gate_doc",       # ? would a wrong impl permit 'accept'? drift the test's below-branch set to add 'accept'
    lambda: mutate_file("tests/test_schemas.py",
        '"exhausted", "blocked"}', '"exhausted", "blocked", "accept"}'))
one("M_gate_constant_0_5",            # the gate value itself: 0.75 -> 0.5 in the test
    lambda: mutate_file("tests/test_schemas.py", 'CONFIDENCE_GATE = 0.75', 'CONFIDENCE_GATE = 0.5'))
one("M_drop_min_test_pass_rate_from_shapes",  # schema: remove the 4th check shape (S1 says 'exactly these four')
    lambda: mutate_file("schemas/harvest_request.schema.json",
        '''              {
                "type": "object",
                "additionalProperties": false,
                "required": ["type", "value"],
                "properties": {
                  "type": { "const": "min_test_pass_rate" },
                  "value": { "type": "number", "minimum": 0, "maximum": 1 }
                }
              }
''', ''))
one("M_criteria_results_minItems_removed",
    lambda: mutate_file("schemas/attempt_record.schema.json",
        '"minItems": 1,\n          "description": "One entry per declared criterion.',
        '"description": "One entry per declared criterion.'))
one("M_confidence_max_removed",
    lambda: mutate_file("schemas/attempt_record.schema.json", '"minimum": 0,\n          "maximum": 1,\n          "description": "Fraction', '"minimum": 0,\n          "description": "Fraction'))
one("M_approved_datasets_pattern_widened",
    lambda: mutate_file("schemas/attempt_record.schema.json",
        '"pattern": "^([a-z0-9][a-z0-9-]*:)?[^/\\\\s]+/[^/\\\\s]+$"', '"pattern": "^.+$"'))
one("M_doc_rule_d_loses_scoping",  # mutate the DOC only: restore 'regardless of confidence'
    lambda: mutate_file("docs/HARVEST_HANDOFF.md",
        "**below the gate** — when confidence < 0.75 and neither refine nor request-more\nis viable.",
        "**regardless of confidence** — even at or above 0.75."))
one("M_doc_example_confidence_0_74",  # doc-example confidence drift -> should break arithmetic pin
    lambda: mutate_file("docs/HARVEST_HANDOFF.md",
        '    "confidence": 0.75,                                 // satisfied / declared (§4.1)',
        '    "confidence": 0.74,                                 // satisfied / declared (§4.1)'))
one("M_doc_example_outcome_refine",   # doc-§6 outcome flip: does gate pin read the doc?
    lambda: mutate_file("docs/HARVEST_HANDOFF.md",
        '  "outcome": "pass-to-architect",          // accept',
        '  "outcome": "refine",          // accept'))
one("M_doc_C04_satisfied_true",       # rule (c) on doc example
    lambda: mutate_file("docs/HARVEST_HANDOFF.md",
        '{ "criterion_id": "C-04", "satisfied": false, "evidence": "test-execution verifier unavailable (EXEC-1 not built); never silently passes (§4.1c)" }',
        '{ "criterion_id": "C-04", "satisfied": true, "evidence": "test-execution verifier unavailable (EXEC-1 not built); never silently passes (§4.1c)" }'))
one("M_doc_criteria_id_c05_missing",  # coverage rule (a) on doc example: rename one criterion id in doc, not in results
    lambda: mutate_file("docs/HARVEST_HANDOFF.md",
        '''      {
        "id": "C-03",
        "description": "Hugging Face must be among the providers",
        "check": { "type": "require_providers", "providers": ["huggingface"] }
      },''',
        '''      {
        "id": "C-05",
        "description": "Hugging Face must be among the providers",
        "check": { "type": "require_providers", "providers": ["huggingface"] }
      },'''))
one("M_below_gate_fixture_confidence_0_6",  # below-gate fixture confidence drift
    lambda: mutate_file("tests/fixtures/valid_attempt_record_below_gate.json",
        '"confidence": 0.5,', '"confidence": 0.6,'))

print("\n=== AUDIT MUTATION SWEEP (my own, copies under qa_qc/reports/CA-SCHEMA-1_audit_evidence/mutations) ===")
for r in results:
    print(f"  {r[0]:42s} {r[1]:14s}  {r[2] if len(r)>2 else ''}")
    if len(r)>3 and r[3]: print(f"      failed: {r[3]}")
