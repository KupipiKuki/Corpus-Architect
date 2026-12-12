"""QAQC iter3 probe 5 - MY OWN mutation driver.  Every mutation is applied to a
COPY under my evidence dir; the task tree is never written to.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVID = Path(__file__).resolve().parent
SANDBOX = EVID / "mutation_sandbox"

SOURCES = ["docs", "schemas", "tests", "pyproject.toml"]


def make_copy(name: str) -> Path:
    dst = SANDBOX / name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for s in SOURCES:
        src = ROOT / s
        if src.is_dir():
            shutil.copytree(src, dst / s, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        else:
            shutil.copy2(src, dst / s)
    return dst


def patch(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    n = text.count(old)
    assert n == 1, f"needle occurs {n}x in {path}: {old!r}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def run(name: str, root: Path) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                          cwd=root, capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    tail = [l for l in out.splitlines() if l.strip()][-1] if out.strip() else "(no output)"
    fails = [l for l in out.splitlines() if l.startswith("FAILED")]
    return proc.returncode, tail + ("\n    " + "\n    ".join(fails) if fails else "")


SANDBOX.mkdir(parents=True, exist_ok=True)
print("=" * 78)
print("CONTROL - honest copy of the current task tree")
print("=" * 78)
ctl = make_copy("honest_control")
rc, tail = run("honest_control", ctl)
print(f"VARIANT honest_control: exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-accept (RC1) - re-insert \"accept\" into the outcome enum")
print("=" * 78)
v = make_copy("M_accept")
patch(v / "schemas" / "attempt_record.schema.json",
      '"enum": ["refine", ', '"enum": ["accept", "refine", ')
rc, tail = run("M_accept", v)
print(f"VARIANT M_accept: exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-prose (RC2) - the auditor's own mutation: restore 'regardless of confidence'")
print("=" * 78)
v = make_copy("M_prose")
patch(v / "docs" / "HARVEST_HANDOFF.md",
      "`exhausted` and `blocked` are terminal routes\n**below the gate**",
      "`exhausted` and `blocked` are terminal routes\n**regardless of confidence**")
rc, tail = run("M_prose", v)
print(f"VARIANT M_prose: exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-route (RC2) - rewrite the >= 0.75 destination")
print("=" * 78)
v = make_copy("M_route")
patch(v / "docs" / "HARVEST_HANDOFF.md",
      'confidence >= 0.75  ->  outcome "pass-to-architect"',
      'confidence >= 0.75  ->  outcome "refine"')
rc, tail = run("M_route", v)
print(f"VARIANT M_route: exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-ws (RC2 claim: the route pin is WHITESPACE-TOLERANT) - re-wrap the gate block")
print("=" * 78)
v = make_copy("M_ws")
old_block = (
    'confidence >= 0.75  ->  outcome "pass-to-architect"  ->  primary architect rules:\n'
    '                                                          submit | return-for-archival\n'
    'confidence <  0.75  ->  refine or request-more, with exhausted/blocked\n'
    '                        as terminal routes when neither is viable'
)
new_block = (
    'confidence>=0.75 -> outcome "pass-to-architect" -> primary architect rules:\n'
    'submit | return-for-archival\n'
    'confidence<0.75 -> refine or request-more, with exhausted/blocked as terminal\n'
    'routes when neither is viable'
)
patch(v / "docs" / "HARVEST_HANDOFF.md", old_block, new_block)
rc, tail = run("M_ws", v)
print(f"VARIANT M_ws: exit={rc}\n  {tail}")
print("   (EXPECTED: still green - the pin must tolerate re-wrapping)")

print("\n" + "=" * 78)
print("M-doc-enum (RC1 claim: the doc vocabulary line is pinned to the SCHEMA)")
print("=" * 78)
v = make_copy("M_doc_enum")
patch(v / "docs" / "HARVEST_HANDOFF.md",
      "The `outcome` enum is exactly\n`refine | request-more | exhausted | blocked | pass-to-architect`",
      "The `outcome` enum is exactly\n`refine | request-more | exhausted | blocked`")
rc, tail = run("M_doc_enum", v)
print(f"VARIANT M_doc_enum: exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-submit (RC3 claim: the submit=>non-empty-approvals coupling is pinned)")
print("=" * 78)
v = make_copy("M_submit")
patch(v / "tests" / "test_schemas.py",
      "    submissions = [\n", "    submissions = [] or [\n")
rc, tail = run("M_submit", v)
print(f"VARIANT M_submit (mutant keeps a submit ruling): exit={rc}\n  {tail}")
v = make_copy("M_submit_unpin")
patch(v / "tests" / "test_schemas.py",
      "        return len(record[\"verdict\"][\"approved_datasets\"]) >= 1",
      "        return True")
rc, tail = run("M_submit_unpin", v)
print(f"VARIANT M_submit_unpin (predicate neutered): exit={rc}\n  {tail}")

print("\n" + "=" * 78)
print("M-triple (RC4 claim: accepted == (confidence >= 0.75) is pinned)")
print("=" * 78)
v = make_copy("M_triple")
patch(v / "tests" / "test_schemas.py",
      "        judgement = record[\"verdict\"][\"confidence\"] >= CONFIDENCE_GATE",
      "        judgement = True")
rc, tail = run("M_triple", v)
print(f"VARIANT M_triple: exit={rc}\n  {tail}")