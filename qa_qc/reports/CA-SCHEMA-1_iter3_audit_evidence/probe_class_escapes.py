import pathlib, shutil, subprocess, sys
ROOT=pathlib.Path(r"C:\Git\Corpus Architect"); EV=pathlib.Path(".")
def fresh(name):
    d=pathlib.Path("mutation_sandbox")/name
    if d.exists(): shutil.rmtree(d)
    for sub in ("schemas","docs","tests"): shutil.copytree(ROOT/sub, d/sub, ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
    shutil.copy2(ROOT/"pyproject.toml", d/"pyproject.toml")
    return d
def run(name):
    r=subprocess.run([sys.executable,"-m","pytest","tests","-q","-p","no:cacheprovider"], cwd=str(pathlib.Path("mutation_sandbox")/name), capture_output=True, text=True)
    fails=[l for l in r.stdout.splitlines() if l.startswith("FAILED")]
    print(f"  {name}: exit={r.returncode} | "+(r.stdout.strip().splitlines()[-1]))
    for f in fails: print("     ",f)
    return r.returncode

# E1: prose route contradiction appended AFTER the pinned sentences (keeps literals, adds a contradicting route)
d=fresh("E1_append_contradiction")
p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
anchor="This is the one rule (d), stated here and pinned by"
t=t.replace(anchor, "Below the gate too, accept remains a legal outcome at any confidence. "+anchor, 1)
p.write_text(t,encoding="utf-8",newline="\n"); run("E1_append_contradiction")

# E2: rename the gate-block '->' destination wording but keep pass-to-architect, add accept on the LT line
d=fresh("E2_lt_gains_accept")
p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
t=t.replace("confidence <  0.75  ->  refine or request-more, with exhausted/blocked", "confidence <  0.75  ->  refine or request-more or accept, with exhausted/blocked",1)
p.write_text(t,encoding="utf-8",newline="\n"); run("E2_lt_gains_accept")

# E3: 'regardless of confidence' with different spacing/newlines (whitespace bypass of INVERSE scan)
d=fresh("E3_inverse_wrapped")
p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
t=t.replace("**below the gate**","**regardless of\nconfidence**",1)
p.write_text(t,encoding="utf-8",newline="\n"); run("E3_inverse_wrapped")

# E4: rename pass-to-architect destination while keeping >= routing (semantic route drift)
d=fresh("E4_rename_dest")
p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
t=t.replace('outcome "pass-to-architect"  ->  primary architect rules','outcome "pass-to-architect-ish"  ->  primary architect rules',1)
t=t.replace('confidence >= 0.75  ->  outcome "pass-to-architect-ish"\n', 'confidence >= 0.75  ->  outcome "pass-to-architectish"\n',1)
p.write_text(t,encoding="utf-8",newline="\n"); run("E4_rename_dest")
