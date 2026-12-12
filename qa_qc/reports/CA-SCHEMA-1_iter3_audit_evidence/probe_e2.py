import pathlib, shutil, subprocess, sys
ROOT=pathlib.Path(r"C:\Git\Corpus Architect")
def fresh(name):
    d=pathlib.Path("mutation_sandbox")/name
    if d.exists(): shutil.rmtree(d)
    for sub in ("schemas","docs","tests"): shutil.copytree(ROOT/sub, d/sub, ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
    shutil.copy2(ROOT/"pyproject.toml", d/"pyproject.toml"); return d
def run(name):
    r=subprocess.run([sys.executable,"-m","pytest","tests","-q","-p","no:cacheprovider"], cwd=str(pathlib.Path("mutation_sandbox")/name), capture_output=True, text=True)
    print(f"  {name}: exit={r.returncode} | "+(r.stdout.strip().splitlines()[-1]))
    for f in [l for l in r.stdout.splitlines() if l.startswith('FAILED')]: print('     ',f.split('::')[-1])
def repl(name, old, new):
    d=fresh(name); p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
    assert old in t, f"absent: {old!r}"; p.write_text(t.replace(old,new,1),encoding="utf-8",newline="\n"); run(name)
# E2b: accept WITH quotes on LT line
repl("E2b_lt_quoted_accept", "confidence <  0.75  ->  refine or request-more,", 'confidence <  0.75  ->  refine or request-more or "accept",')
# E2c: add a rival OUTCOME on LT line that is a legal vocab token not in LT required list (retired accept unquoted already tested)
repl("E2c_lt_gains_pass", "confidence <  0.75  ->  refine or request-more,", "confidence <  0.75  ->  refine or request-more or pass-to-architect,")
