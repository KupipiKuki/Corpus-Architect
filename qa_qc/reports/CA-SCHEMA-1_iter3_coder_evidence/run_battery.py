"""Iter-3 evidence: the mandatory battery, captured verbatim with LF endings."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
REPO = EVIDENCE.parents[2]

COMMANDS = {
    "battery_pytest.out.txt": [sys.executable, "-m", "pytest", "tests", "-q"],
    "battery_pytest_collect.out.txt": [sys.executable, "-m", "pytest", "tests", "-q", "--collect-only"],
    "battery_pyflakes.out.txt": [sys.executable, "-m", "pyflakes", "tests"],
    "battery_compile.out.txt": [
        sys.executable,
        "-c",
        "import json,jsonschema; [jsonschema.Draft202012Validator.check_schema(json.load(open(p,encoding='utf-8')))"
        " for p in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];"
        " print('schemas compile')",
    ],
    "battery_git_status.out.txt": ["git", "status", "--porcelain"],
    "battery_git_log.out.txt": ["git", "log", "--oneline", "-1"],
}

for name, command in COMMANDS.items():
    run = subprocess.run(command, cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
    body = (
        f"$ {' '.join(command)}\n"
        f"{run.stdout}{run.stderr}"
        f"\nexit={run.returncode}\n"
    )
    (EVIDENCE / name).write_text(body, encoding="utf-8", newline="\n")
    tail = [line for line in run.stdout.splitlines() if line.strip()][-1:] or ["(no output)"]
    print(f"{name:<32} exit={run.returncode}  last: {tail[0][:78]}")
