"""Iter-3 evidence: fences, scope, and EOL/byte scan.

Baseline prefixes are the iteration-2 state, read at the start of this iteration
before any write (and cross-checked against the QAQC iteration-2 report section 4.7
/ iteration-1 audit section 1 values, which agree).
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

BASELINE = {
    "schemas/harvest_request.schema.json": "075f28e74a97603d",
    "schemas/attempt_record.schema.json": "ce6c513940f0c52c",
    "pyproject.toml": "0a8a1681b1141d66",
    ".github/workflows/ci.yml": "b4f73330e06271f1",
    ".gitignore": "572cde6dcb336c7a",
    "tests/fixtures/valid_request.json": "e1b94110d43a6dfb",
    "tests/fixtures/valid_attempt_record.json": "99983df65260e0da",
    "tests/fixtures/valid_attempt_record_below_gate.json": "72875c344d394ed7",
    "README.md": "7b9aed8fa23d8a6f",
    "LICENSE": "1eb85fc97224598d",
    ".gitattributes": "0a84e88e3b9f7698",
    "docs/CONTRACT.md": "92b76a315d160098",
    "docs/HARVEST_HANDOFF.md": "ef60a65df662da64",
    "tests/test_schemas.py": "028489e83831ab51",
}
FENCED = (
    "schemas/harvest_request.schema.json",
    "pyproject.toml",
    ".github/workflows/ci.yml",
    ".gitignore",
    "tests/fixtures/valid_request.json",
    "tests/fixtures/valid_attempt_record.json",
    "README.md",
    "LICENSE",
    ".gitattributes",
    "docs/CONTRACT.md",
)
EXPECTED_MODIFIED = {
    "schemas/attempt_record.schema.json",
    "docs/HARVEST_HANDOFF.md",
    "tests/test_schemas.py",
    "tests/fixtures/valid_attempt_record_below_gate.json",
}

print("=" * 78)
print("A. Fence / expected-change byte check (sha256 prefix vs iteration-2 baseline)")
print("=" * 78)
drift = []
for relative, expected in BASELINE.items():
    data = (REPO / relative).read_bytes()
    actual = hashlib.sha256(data).hexdigest()[:16]
    if relative in FENCED:
        ok = actual == expected
        if not ok:
            drift.append(relative)
        print(f"  {'FENCE OK ' if ok else 'FENCE MOVED!'} {relative:<50} {actual}")
    else:
        changed = actual != expected
        if not changed:
            drift.append(f"{relative} (expected to change, did not)")
        print(f"  {'CHANGED   ' if changed else 'UNCHANGED!'} {relative:<50} {actual} (was {expected})")
print("  fenced files that moved:", drift or "NONE")

print()
print("=" * 78)
print("B. EOL / encoding scan of every new or modified file this iteration")
print("=" * 78)
targets = sorted(EXPECTED_MODIFIED) + [
    "qa_qc/reports/CA-SCHEMA-1_iter3_coder.md",
]
targets += sorted(
    str(path.relative_to(REPO))
    for path in (REPO / "qa_qc/reports/CA-SCHEMA-1_iter3_coder_evidence").rglob("*")
    if path.is_file() and path.suffix in {".py", ".md", ".txt", ".json"}
)
for relative in targets:
    path = REPO / relative
    if not path.exists():
        print(f"  (pending) {relative}")
        continue
    data = path.read_bytes()
    try:
        data.decode("utf-8")
        utf8 = "ok"
    except UnicodeDecodeError as error:
        utf8 = f"BAD: {error}"
    print(
        f"  {relative:<74} CR={data.count(b'\r'):<3} BOM={'yes' if data.startswith(b'\xef\xbb\xbf') else 'no':<4}"
        f" utf8={utf8:<3} endLF={'yes' if data.endswith(b'\n') else 'no':<4} {len(data)}B"
    )

print()
print("=" * 78)
print("C. Scope: git status --porcelain (task tree vs the dispatch base)")
print("=" * 78)
run = subprocess.run(
    ["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True, encoding="utf-8"
)
print(run.stdout.rstrip())
print("exit:", run.returncode)

print()
print("=" * 78)
print("D. HEAD and the harvester repo (must be untouched)")
print("=" * 78)
for command in (
    ["git", "rev-parse", "--short", "HEAD"],
    ["git", "log", "--oneline", "-1", "--", "handoffs/CA-SCHEMA-1_coder_handoff_iter3.md"],
):
    print(" ", " ".join(command), "->", subprocess.run(command, cwd=REPO, capture_output=True, text=True, encoding="utf-8").stdout.strip())
harvester = Path(r"C:\Git\Dataset Harvester")
status = subprocess.run(
    ["git", "-C", str(harvester), "status", "--porcelain"], capture_output=True, text=True, encoding="utf-8"
)
head = subprocess.run(
    ["git", "-C", str(harvester), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, encoding="utf-8"
)
lines = [line for line in status.stdout.split("\n") if line.strip()]
print("  harvester dirty lines:", len(lines), "| harvester HEAD:", head.stdout.strip())
print(sys.version)
