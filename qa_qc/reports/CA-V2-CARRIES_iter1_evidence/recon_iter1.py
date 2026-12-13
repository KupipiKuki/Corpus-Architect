"""Reconstruct the iteration-1 state of tests/test_cli_wrapper.py by removing the
iteration-2 additions (the drift-pin function + the tomllib import), then
compare its numstat against the base to independently check the coder's
recorded iter1 numstat (255/2)."""
import difflib
import pathlib
import re
import subprocess
import sys

repo = pathlib.Path(r"C:\Git\Corpus Architect")
ev = repo / "qa_qc" / "reports" / "CA-V2-CARRIES_iter1_evidence"
cur = (repo / "tests" / "test_cli_wrapper.py").read_text(encoding="utf-8")

lines = cur.splitlines(keepends=True)
out = []
i = 0
removed_func = False
removed_import = False
while i < len(lines):
    line = lines[i]
    if line.strip() == "import tomllib":
        removed_import = True
        i += 1
        continue
    if line.startswith("def test_version_drift_pin("):
        removed_func = True
        i += 1
        while i < len(lines) and not (lines[i].startswith("def ") and i > 0 and lines[i - 1] == "\n"):
            i += 1
        continue
    out.append(line)
    i += 1

recon = "".join(out)
recon_path = ev / "recon_iter1_test_cli_wrapper.py"
recon_path.write_text(recon, encoding="utf-8", newline="")
print("removed tomllib import:", removed_import, "| removed drift pin:", removed_func)

base = ev / "base_test_cli_wrapper.py"
d = subprocess.run(
    ["git", "diff", "--no-index", "--numstat", str(base), str(recon_path)],
    capture_output=True, text=True, cwd=str(repo),
)
print("recon iter1 vs base numstat:", d.stdout.strip(), "| stderr:", d.stderr.strip()[:200])
d2 = subprocess.run(
    ["git", "diff", "--no-index", "--numstat", str(base), str(repo / "tests" / "test_cli_wrapper.py")],
    capture_output=True, text=True, cwd=str(repo),
)
print("current  vs base numstat:", d2.stdout.strip())
print("coder iter1 report recorded: 255 insertions / 2 deletions")
