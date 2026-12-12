"""Runner: execute a probe with captured output and write UTF-8/LF evidence.

Usage: python run_probe.py <probe-file> <out-file>
(subprocess text mode normalises newlines, so the written evidence has CR=0.)
"""

import subprocess
import sys
from pathlib import Path

probe, out = Path(sys.argv[1]), Path(sys.argv[2])
run = subprocess.run(
    [sys.executable, str(probe)],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
)
out.write_text(
    f"$ python {probe.name}\n{run.stdout}{run.stderr}\nexit={run.returncode}\n",
    encoding="utf-8",
    newline="\n",
)
sys.stdout.write(run.stdout)
sys.stdout.write(run.stderr)
sys.exit(run.returncode)
