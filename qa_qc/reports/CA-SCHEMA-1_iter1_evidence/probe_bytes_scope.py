"""QAQC byte-level audit for CA-SCHEMA-1 iter1."""
from __future__ import annotations
import hashlib, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

TASK_FILES = [
    "schemas/harvest_request.schema.json",
    "schemas/attempt_record.schema.json",
    "docs/CONTRACT.md",
    "docs/HARVEST_HANDOFF.md",
    "pyproject.toml",
    "tests/test_schemas.py",
    "tests/fixtures/valid_request.json",
    "tests/fixtures/valid_attempt_record.json",
    ".github/workflows/ci.yml",
    "qa_qc/reports/CA-SCHEMA-1_iter1_coder.md",
]

MUST_BE_IDENTICAL = ["README.md", "LICENSE", ".gitattributes"]

print("=" * 78)
print("1. CR byte-scan (CR count) + encoding + trailing newline + BOM")
print("=" * 78)
print(f"{'file':<52} {'bytes':>8} {'CR':>4} {'utf8':>5} {'BOM':>4} {'LF-end':>7}")
for rel in TASK_FILES:
    b = (REPO / rel).read_bytes()
    try:
        b.decode("utf-8"); enc = "ok"
    except UnicodeDecodeError:
        enc = "NO"
    print(f"{rel:<52} {len(b):>8} {b.count(b'\r'):>4} {enc:>5} "
          f"{'yes' if b.startswith(b'\xef\xbb\xbf') else 'no':>4} "
          f"{'yes' if b.endswith(b'\n') else 'NO':>7}")

print()
print("=" * 78)
print("2. byte-identity of README.md / LICENSE / .gitattributes vs b8f8474")
print("=" * 78)
for rel in MUST_BE_IDENTICAL:
    cur = (REPO / rel).read_bytes()
    base = subprocess.run(["git", "show", f"b8f8474:{rel}"], cwd=REPO, capture_output=True, check=True).stdout
    same = cur == base
    print(f"  {rel:<20} base_sha256={hashlib.sha256(base).hexdigest()[:16]} "
          f"cur_sha256={hashlib.sha256(cur).hexdigest()[:16]} identical={same} "
          f"CR_cur={cur.count(b'\r')}")
    if not same:
        print("     !!! DIFFERENT")

print()
print("=" * 78)
print("3. git diff --stat for the three must-be-identical paths (must be empty)")
print("=" * 78)
out = subprocess.run(["git", "diff", "--stat", "b8f8474", "--", *MUST_BE_IDENTICAL],
                     cwd=REPO, capture_output=True, text=True).stdout
print(repr(out), "<- empty means clean")

print()
print("=" * 78)
print("4. base tree had no tests/ directory (no pre-existing tests weakened/deleted)")
print("=" * 78)
ls = subprocess.run(["git", "ls-tree", "-r", "--name-only", "b8f8474"], cwd=REPO,
                     capture_output=True, text=True).stdout.splitlines()
print("  b8f8474 tracked files:")
for f in ls:
    print("   ", f)
print("  tests/ present at b8f8474?", any(f.startswith("tests/") for f in ls))
print("  pytest config at b8f8474?", [f for f in ls if "conftest" in f or "pytest.ini" in f or "tox.ini" in f])

print()
print("=" * 78)
print("5. harvester repo untouched (read-only check)")
print("=" * 78)
h = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "status", "--porcelain"],
                   capture_output=True, text=True)
lines = [l for l in h.stdout.splitlines() if l.strip()]
print(f"  harvester status lines: {len(lines)}")
for l in lines:
    print("   ", l)
hh = subprocess.run(["git", "-C", r"C:\Git\Dataset Harvester", "rev-parse", "--short", "HEAD"],
                    capture_output=True, text=True).stdout.strip()
print("  harvester HEAD:", hh)
