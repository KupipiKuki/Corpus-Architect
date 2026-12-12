import pathlib, shutil, subprocess, sys
ROOT=pathlib.Path(r"C:\Git\Corpus Architect"); SB=pathlib.Path("mutation_sandbox/M_triple_full")
if SB.exists(): shutil.rmtree(SB)
for sub in ("schemas","docs","tests"): shutil.copytree(ROOT/sub, SB/sub, ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
shutil.copy2(ROOT/"pyproject.toml", SB/"pyproject.toml")
p=SB/"tests"/"test_schemas.py"; t=p.read_text(encoding="utf-8")
old='''def test_accepted_equals_the_gate_judgement() -> None:
    for record in _all_valid_records():
        judgement = record["verdict"]["confidence"] >= CONFIDENCE_GATE
        assert record["verdict"]["accepted"] is judgement, record["request_id"]
    assert VALID_RECORD["verdict"]["accepted"] is True'''
idx=t.index("def test_accepted_equals_the_gate_judgement")
endidx=t.index("def test_submit_rules_name_at_least_one_approved_dataset")
assert old.replace("def test_accepted_equals_the_gate_judgement() -> None:\n","") in t[idx:endidx], "needle mismatch"
newbody="def test_accepted_equals_the_gate_judgement() -> None:\n    pass  # MUTATED: pin neutered\n\n\n"
t2=t[:idx]+newbody+t[endidx:]
p.write_text(t2, encoding="utf-8", newline="\n")
r=subprocess.run([sys.executable,"-m","pytest","tests","-q","-p","no:cacheprovider"], cwd=str(SB), capture_output=True, text=True)
print("M_triple_full exit=",r.returncode)
fails=[l for l in r.stdout.splitlines() if l.startswith("FAILED")]
print("\n".join(fails) if fails else r.stdout.strip().splitlines()[-1])
