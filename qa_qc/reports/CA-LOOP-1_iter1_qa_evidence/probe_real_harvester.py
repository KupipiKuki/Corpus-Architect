"""QAQC iteration-1 probe #2: the generated config against the REAL harvester.

- imports the read-only harvester reference IN THE PROBE ONLY (the wrapper
  itself never imports it) and runs its real validate_config on a config the
  wrapper generated;
- runs the REAL harvester binary as a subprocess with the wrapper's exact
  open-request / clear-request argv shape to confirm rc 0 and that the
  tombstone lands in the GENERATED config's state DB (deviation 1).

Writes nothing into the harvester repo: the state_db / output_dir / config
all live under the scratch dir passed on the command line.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Corpus Architect")
HV = Path(r"C:\Git\Dataset Harvester\gemma_dataset_harvester.py")
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402
from corpus_architect.configgen import generate_configs  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((bool(ok), name, detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" :: " + detail) if detail else ""))


def main():
    scratch = Path(sys.argv[1]).resolve()
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    attempt = scratch / "attempt-1"
    attempt.mkdir()

    request = json.loads((REPO / "tests" / "fixtures" / "valid_request.json").read_text(encoding="utf-8"))
    request["shape"]["verifier"] = "python_io_exec"
    llm = {"model": "qa-model", "base_url": "http://127.0.0.1:9/v1", "api_key": "qa-key"}

    generated = generate_configs(request, attempt, llm)
    cfg = yaml.safe_load(Path(generated["config"]).read_text(encoding="utf-8"))

    # ---- 1. the REAL harvester's validate_config on the wrapper's config
    spec = importlib.util.spec_from_file_location("_hv_ref_probe", HV)
    hv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hv)
    try:
        hv.validate_config(cfg)
        check("P3 the REAL harvester validate_config ACCEPTS the generated config", True)
    except Exception as exc:  # noqa: BLE001
        check("P3 the REAL harvester validate_config ACCEPTS the generated config", False, repr(exc))
    check("P3 the wrapper's mirrored CONFIG_HARVESTER_KEYS == the real registry",
          hv.CONFIG_HARVESTER_KEYS == __import__("corpus_architect.configgen",
                                                  fromlist=["x"]).CONFIG_HARVESTER_KEYS)
    check("P3 the wrapper's mirrored CONFIG_CATEGORY_KEYS == the real registry",
          hv.CONFIG_CATEGORY_KEYS == __import__("corpus_architect.configgen",
                                                  fromlist=["x"]).CONFIG_CATEGORY_KEYS)
    check("P3 the wrapper's mirrored CONFIG_LOCAL_LLM_KEYS == the real registry",
          hv.CONFIG_LOCAL_LLM_KEYS == __import__("corpus_architect.configgen",
                                                   fromlist=["x"]).CONFIG_LOCAL_LLM_KEYS)
    from corpus_architect import runner
    check("P4 the wrapper's ACTION_LEVERS mirror == the real _ACTION_LEVERS",
          runner.ACTION_LEVERS == frozenset(hv._ACTION_LEVERS))
    check("P3 the generated category's verifier is an accepted real spelling",
          cfg["categories"]["python-exercises"]["verifier"] in hv.VERIFIER_STRATEGIES,
          cfg["categories"]["python-exercises"]["verifier"])

    # ---- 2. the REAL harvester, subprocess, with the wrapper's exact argv shape
    cfg_rel = str(generated["config"])
    open_argv = [sys.executable, str(HV), "--config", cfg_rel, "--open-request",
                 request["request_id"]]
    proc = subprocess.run(open_argv, cwd=str(scratch), capture_output=True, text=True)
    check("DEV1 the REAL harvester accepts --config <generated> --open-request <id> (rc 0)",
          proc.returncode == 0, "rc=%d err=%r" % (proc.returncode, proc.stderr.strip()[:300]))

    db = Path(cfg["harvester"]["state_db"])
    check("DEV1 the tombstone state DB is the GENERATED one (under the attempt dir)",
          db.is_file() and str(db).startswith(str(attempt)), str(db))
    rows = []
    if db.is_file():
        con = sqlite3.connect(str(db))
        try:
            rows = con.execute("SELECT request_id FROM request_tombstones").fetchall()
        finally:
            con.close()
    check("DEV1 the tombstone row landed in the generated state DB",
          [r[0] for r in rows] == [request["request_id"]], str(rows))

    clear_argv = [sys.executable, str(HV), "--config", cfg_rel, "--clear-request",
                  request["request_id"]]
    proc2 = subprocess.run(clear_argv, cwd=str(scratch), capture_output=True, text=True)
    rows2 = []
    if db.is_file():
        con = sqlite3.connect(str(db))
        try:
            rows2 = con.execute("SELECT request_id FROM request_tombstones").fetchall()
        finally:
            con.close()
    check("DEV1 the REAL harvester accepts --config <generated> --clear-request <id> (rc 0)",
          proc2.returncode == 0, "rc=%d err=%r" % (proc2.returncode, proc2.stderr.strip()[:300]))
    check("DEV1 the tombstone is gone after the clear", rows2 == [], str(rows2))

    # ---- 3. the REAL harvester refuses a padded id (the safety net)
    padded = [sys.executable, str(HV), "--config", cfg_rel, "--open-request",
              request["request_id"] + "\n"]
    proc3 = subprocess.run(padded, cwd=str(scratch), capture_output=True, text=True)
    check("P2 the REAL harvester refuses a newline-padded request id (fullmatch net)",
          proc3.returncode != 0, "rc=%d" % proc3.returncode)

    # ---- 4. the REAL harvester refuses TWO action levers in one invocation
    two = [sys.executable, str(HV), "--config", cfg_rel, "--open-request",
           request["request_id"], "--export-check"]
    proc4 = subprocess.run(two, cwd=str(scratch), capture_output=True, text=True)
    check("P4 the REAL harvester's one-action guard refuses two levers (the rail must stay split)",
          proc4.returncode != 0, "rc=%d err=%r" % (proc4.returncode, proc4.stderr.strip()[:200]))

    # ---- 5. the REAL harvester refuses harvest knobs next to an action lever
    knob = [sys.executable, str(HV), "--config", cfg_rel, "--open-request",
            request["request_id"], "--workers", "1"]
    proc5 = subprocess.run(knob, cwd=str(scratch), capture_output=True, text=True)
    check("P4 the REAL harvester refuses a harvest knob beside an action lever",
          proc5.returncode != 0, "rc=%d err=%r" % (proc5.returncode, proc5.stderr.strip()[:200]))

    failed = [r for r in RESULTS if not r[0]]
    print("")
    print("=== PROBE2 SUMMARY: %d checks, %d failed ===" % (len(RESULTS), len(failed)))
    for _, name, detail in failed:
        print("  FAILED: %s :: %s" % (name, detail))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
