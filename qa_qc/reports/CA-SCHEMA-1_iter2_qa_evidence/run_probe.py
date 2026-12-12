"""Capture a probe's stdout to a UTF-8/LF file (Windows console is cp1252)."""
import io
import pathlib
import runpy
import sys

out = pathlib.Path(sys.argv[1])
target = sys.argv[2]
buf = io.StringIO()
old = sys.stdout
sys.stdout = buf
code = 0
try:
    runpy.run_path(target, run_name="__main__")
except SystemExit as e:
    code = e.code or 0
finally:
    sys.stdout = old
out.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
print(f"captured {out} bytes={out.stat().st_size} exit={code}")