import pathlib, shutil, subprocess, sys, json
ROOT=pathlib.Path(r"C:\Git\Corpus Architect"); SB=pathlib.Path("mutation_sandbox/M_triple_fixture")
if SB.exists(): shutil.rmtree(SB)
for sub in ("schemas","docs","tests"): shutil.copytree(ROOT/sub, SB/sub, ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
shutil.copy2(ROOT/"pyproject.toml", SB/"pyproject.toml")
# flip accepted=true on the BELOW-gate fixture (0.5) -> breaks accepted==(conf>=0.75)
p=SB/"tests"/"fixtures"/"valid_attempt_record_below_gate.json"
d=json.loads(p.read_text(encoding="utf-8"))
d["verdict"]["accepted"]=True
p.write_text(json.dumps(d, indent=2), encoding="utf-8", newline="\n")
r=subprocess.run([sys.executable,"-m","pytest","tests","-q","-p","no:cacheprovider"], cwd=str(SB), capture_output=True, text=True)
print("M_triple_fixture(BELOW accepted:True) exit=",r.returncode)
fails=[l for l in r.stdout.splitlines() if l.startswith("FAILED")]
print("\n".join(fails) if fails else r.stdout.strip().splitlines()[-1])
