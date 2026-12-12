import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(r"C:\Git\Corpus Architect")
EV = Path(r"C:\Git\Corpus Architect\qa_qc\reports\CA-SCHEMA-1_iter3_audit_evidence")
SB = EV/"mutation_sandbox"

def fresh(name):
    d = SB/name
    if d.exists(): shutil.rmtree(d)
    for sub in ("schemas","docs","tests"):
        shutil.copytree(ROOT/sub, d/sub, ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
    shutil.copy2(ROOT/"pyproject.toml", d/"pyproject.toml")
    return d

def run(name):
    d = SB/name
    r = subprocess.run([sys.executable,"-m","pytest","tests","-q","-p","no:cacheprovider"], cwd=str(d), capture_output=True, text=True)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    fails = [l for l in r.stdout.splitlines() if l.startswith("FAILED")]
    print(f"  VARIANT {name}: exit={r.returncode} | {tail}")
    for f in fails: print("     ", f)
    return r.returncode

def mutate_once(path, old, new):
    t = path.read_text(encoding="utf-8")
    n = t.count(old)
    assert n==1, f"needle count {n} != 1 in {path.name}: {old!r}"
    path.write_text(t.replace(old,new), encoding="utf-8", newline="\n")

import re
print("== control =="); fresh("control"); run("control")
print("== M_accept: re-add \"accept\" to enum =="); d=fresh("M_accept")
mutate_once(d/"schemas"/"attempt_record.schema.json", '"enum": ["refine", ', '"enum": ["accept", "refine", '); run("M_accept")
print("== M_prose: restore regardless of confidence =="); d=fresh("M_prose")
mutate_once(d/"docs"/"HARVEST_HANDOFF.md", "`exhausted` and `blocked` are terminal routes\n**below the gate**", "`exhausted` and `blocked` are terminal routes\n**regardless of confidence**")
# also flip the fenced block line? keep prose mutation only to isolate
run("M_prose")
print("== M_route: >= destination rewritten to refine =="); d=fresh("M_route")
mutate_once(d/"docs"/"HARVEST_HANDOFF.md", 'confidence >= 0.75  ->  outcome "pass-to-architect"', 'confidence >= 0.75  ->  outcome "refine"'); run("M_route")
print("== M_route2: >= destination accept via block =="); d=fresh("M_route2")
mutate_once(d/"docs"/"HARVEST_HANDOFF.md", 'confidence >= 0.75  ->  outcome "pass-to-architect"', 'confidence >= 0.75  ->  outcome "accept"'); run("M_route2")
print("== M_ws: re-wrap gate block (harmless) =="); d=fresh("M_ws")
mutate_once(d/"docs"/"HARVEST_HANDOFF.md", 'confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:\n                                                          submit | return-for-archival', 'confidence >= 0.75 -> outcome "pass-to-architect" -> primary architect rules: submit | return-for-archival'); run("M_ws")
print("== M_triple: neuter accepted==gate predicate =="); d=fresh("M_triple")
mutate_once(d/"tests"/"test_schemas.py", "    for record in _all_valid_records():\n        judgement = record[\"verdict\"][\"confidence\"] >= CONFIDENCE_GATE\n        assert record[\"verdict\"][\"accepted\"] is judgement, record[\"request_id\"]", "    for record in _all_valid_records():\n        judgement = record[\"verdict\"][\"confidence\"] >= CONFIDENCE_GATE\n        _ = judgement\n        pass")
run("M_triple")
print("== M_submitunpin: neuter submit=>approvals predicate =="); d=fresh("M_submitunpin")
mutate_once(d/"tests"/"test_schemas.py", '        return len(record["verdict"]["approved_datasets"]) >= 1', '        return True')
run("M_submitunpin")
print("== M_dropneg: drop the accept-at-full-conf negative =="); d=fresh("M_dropneg")
mutate_once(d/"tests"/"test_schemas.py", '    "outcome_accept_at_full_confidence": (\n        _accept_at_full_confidence,\n        "enum",\n        ("outcome",),\n    ),\n', '')
run("M_dropneg")
print("== M_dropepin: drop the schema-enum pin =="); d=fresh("M_dropepin")
mutate_once(d/"tests"/"test_schemas.py", '    enum = ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]\n    assert "accept" not in enum\n    assert set(enum) == GATE_OUTCOMES\n    assert len(enum) == len(set(enum)) == 5', '    enum = ATTEMPT_SCHEMA["properties"]["outcome"]["enum"]\n    assert "accept" not in enum')
run("M_dropepin")
