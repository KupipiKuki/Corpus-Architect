# -*- coding: utf-8 -*-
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
    return r.returncode
def repl(name, old, new, count=1):
    d=fresh(name); p=d/"docs"/"HARVEST_HANDOFF.md"; t=p.read_text(encoding="utf-8")
    assert old in t, f"needle absent: {old!r}"
    p.write_text(t.replace(old,new,count),encoding="utf-8",newline="\n"); run(name)

# G1 deletion of unconditional sentence (lines 205-206)
repl("G1_delete_unconditional", "is **unconditional** (owner\nrule, `CONTRACT.md`", "is the rule (owner\nrule, `CONTRACT.md`")
# G2 below-gate -> at any confidence (prose statement)
repl("G2_terminal_any_conf", "`exhausted` and `blocked` are terminal routes\n**below the gate**", "`exhausted` and `blocked` are terminal routes\n**at any confidence**")
# G3 GE destination -> blocked (legal outcome, wrong route)
repl("G3_ge_to_blocked", 'confidence >= 0.75  ->  outcome "pass-to-architect"', 'confidence >= 0.75  ->  outcome "blocked"')
# G4 GE threshold flipped
repl("G4_ge_threshold_flip", 'confidence >= 0.75  ->  outcome "pass-to-architect"', 'confidence <= 0.75  ->  outcome "pass-to-architect"')
# G5 (d) bullet soften unconditionally -> conditionally
repl("G5_d_bullet_soften", "routes the outcome to `pass-to-architect`\n  unconditionally; below the gate", "routes the outcome to `pass-to-architect`\n  conditionally; below the gate")
