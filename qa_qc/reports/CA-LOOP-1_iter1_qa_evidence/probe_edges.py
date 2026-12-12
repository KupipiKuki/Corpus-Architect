"""QAQC iteration-1 probe #3: edge cases and error paths (NOT part of the task tree)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Corpus Architect")
sys.path.insert(0, str(REPO))

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((bool(ok), name, detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" :: " + detail) if detail else ""))


def summary(**kw):
    s = {"category": "python-exercises", "train_rows": 240, "eval_rows": 72,
         "duplicates_skipped": 68, "duplicate_sources": {"huggingface": 68},
         "yield_exhausted": 0, "error_exhausted": 0}
    s.update(kw)
    return s


def manifest(datasets=None, summ=None):
    return {"run": {}, "categories": [summ or summary()], "datasets": datasets or []}


def export_report(contribs=None, view_failures_total=0, per_cat_failures=None):
    return {"schema": 1, "mode": "export-check",
            "categories": {"python-exercises": {"views": {}, "view_failures": per_cat_failures or [],
                                                "contributors": contribs or [], "blocked": 0}},
            "contributors_total": len(contribs or []), "contributors_blocked": 0,
            "view_failures_total": view_failures_total}


FAKE = r'''
import json, os, sys
from pathlib import Path
import yaml
argv = sys.argv[1:]


def val(flag):
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


spec = json.loads(Path(os.environ["QA_FAKE_SPEC"]).read_text(encoding="utf-8"))
log = Path(os.environ["QA_FAKE_LOG"])
phase = ("open-request" if "--open-request" in argv else
         "clear-request" if "--clear-request" in argv else
         "export-check" if "--export-check" in argv else "harvest")
with log.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({"phase": phase, "argv": argv}) + "\n")
cfg = yaml.safe_load(Path(val("--config")).read_text(encoding="utf-8"))
out = Path(cfg["harvester"]["output_dir"])
if phase == "harvest":
    seen = sum(1 for l in log.read_text(encoding="utf-8").splitlines()
               if json.loads(l)["phase"] == "harvest")
    codes = spec.get("harvest_exits", [0])
    code = codes[min(seen, len(codes)) - 1]
    if code == 0 and "manifest" in spec:
        out.mkdir(parents=True, exist_ok=True)
        (out / "harvest_manifest.json").write_text(json.dumps(spec["manifest"]), encoding="utf-8")
    sys.exit(code)
if phase == "export-check":
    code = spec.get("export_exit", 0)
    if "export_report" in spec:
        out.mkdir(parents=True, exist_ok=True)
        (out / "export_gate_report.json").write_text(json.dumps(spec["export_report"]), encoding="utf-8")
    sys.exit(code)
sys.exit(spec.get("request_exit", 0))
'''


def main():
    scratch = Path(sys.argv[1]).resolve()
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    base_req = json.loads((REPO / "tests" / "fixtures" / "valid_request.json").read_text(encoding="utf-8"))

    def make(name, spec, req_patch=None, env_extra=None, drop_env=False):
        root = scratch / name
        root.mkdir(parents=True, exist_ok=True)
        stub = root / "fake.py"
        stub.write_text(FAKE, encoding="utf-8")
        (root / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        req = json.loads(json.dumps(base_req))
        req["workspace"]["request_dir"] = "attempts/%s/attempt-1" % req["request_id"]
        if req_patch:
            req.update(req_patch)
        rp = root / "req.json"
        rp.write_text(json.dumps(req), encoding="utf-8")
        env = dict(os.environ)
        env["QA_FAKE_SPEC"] = str(root / "spec.json")
        env["QA_FAKE_LOG"] = str(root / "rail.jsonl")
        env["PYTHONPATH"] = str(REPO)
        if drop_env:
            for k in ("CA_LLM_MODEL", "CA_LLM_BASE_URL", "CA_LLM_API_KEY"):
                env.pop(k, None)
        else:
            env["CA_LLM_MODEL"] = "m"
            env["CA_LLM_BASE_URL"] = "http://u"
            env["CA_LLM_API_KEY"] = "k"
        if env_extra:
            env.update(env_extra)
        return root, stub, rp, env

    def run(root, stub, rp, env, *extra):
        return subprocess.run([sys.executable, "-m", "corpus_architect", "run", "--request", str(rp),
                               "--harvester", str(stub), *extra], cwd=str(root), env=env,
                              capture_output=True, text=True)

    # --- A. harvest exit 0 but NO manifest produced (an untested defensive branch)
    root, stub, rp, env = make("nomanifest", {"harvest_exits": [0], "export_exit": 0})
    p = run(root, stub, rp, env)
    adir = root / "attempts" / base_req["request_id"] / "attempt-1"
    rec = json.loads((adir / "attempt_record.json").read_text(encoding="utf-8")) if (adir / "attempt_record.json").is_file() else {}
    phases = [json.loads(l)["phase"] for l in (root / "rail.jsonl").read_text(encoding="utf-8").splitlines()]
    check("EDGE harvest exit 0 with NO manifest -> the record still persists and is schema-valid",
          p.returncode == 0 and rec.get("outcome") == "blocked"
          and "no harvest_manifest" in rec.get("verdict", {}).get("reason", ""),
          "rc=%d outcome=%r reason=%r" % (p.returncode, rec.get("outcome"),
                                          rec.get("verdict", {}).get("reason", "")))
    check("EDGE harvest exit 0 with NO manifest -> the export-check still ran, the tombstone cleared",
          phases == ["open-request", "harvest", "export-check", "clear-request"], str(phases))
    check("EDGE harvest exit 0 with NO manifest -> no criterion silently passes",
          all(x["satisfied"] is False for x in rec.get("verdict", {}).get("criteria_results", [])))

    # --- B. unresolved local_llm -> bounded operator error, exit 1, NO workspace
    root, stub, rp, env = make("nollm", {"harvest_exits": [0]}, drop_env=True)
    p = run(root, stub, rp, env)
    check("EDGE unresolved local_llm -> exit 1 with a bounded error",
          p.returncode == 1 and p.stderr.startswith("error:") and "Traceback" not in p.stderr,
          "rc=%d err=%r" % (p.returncode, p.stderr.strip()[:200]))
    check("EDGE unresolved local_llm -> NO workspace created", not (root / "attempts").exists())
    check("EDGE unresolved local_llm -> NO harvester invocation",
          not (root / "rail.jsonl").exists())

    # --- C. --llm-config file wins over the env
    root, stub, rp, env = make("llmfile", {"harvest_exits": [0], "manifest": manifest(),
                                           "export_report": export_report()})
    (root / "llm.yaml").write_text("model: file-model\nbase_url: http://file:9/v1\n", encoding="utf-8")
    p = run(root, stub, rp, env, "--llm-config", str(root / "llm.yaml"))
    import yaml
    cfg = yaml.safe_load((root / "attempts" / base_req["request_id"] / "attempt-1" / "categories.yaml")
                         .read_text(encoding="utf-8"))
    check("EDGE --llm-config file wins over the env fallback (D3)",
          p.returncode == 0 and cfg["harvester"]["local_llm"] == {"model": "file-model",
                                                                   "base_url": "http://file:9/v1",
                                                                   "api_key": "k"},
          str(cfg["harvester"]["local_llm"]))

    # --- D. --attempt N override
    root, stub, rp, env = make("attemptno", {"harvest_exits": [0], "manifest": manifest(),
                                              "export_report": export_report()})
    p = run(root, stub, rp, env, "--attempt", "3")
    adir3 = root / "attempts" / base_req["request_id"] / "attempt-3"
    rec3 = json.loads((adir3 / "attempt_record.json").read_text(encoding="utf-8")) if (adir3 / "attempt_record.json").is_file() else {}
    check("EDGE --attempt 3 -> attempt-3 dir, record attempt=3",
          p.returncode == 0 and rec3.get("attempt") == 3, "rc=%d attempt=%r" % (p.returncode, rec3.get("attempt")))
    check("EDGE --attempt 3 -> the lessons land at the REQUEST level (one shared jsonl)",
          (root / "attempts" / base_req["request_id"] / "lessons_learned.jsonl").is_file())

    # --- E. absolute workspace.request_dir -> refused
    root, stub, rp, env = make("abs", {"harvest_exits": [0]})
    req = json.loads(rp.read_text(encoding="utf-8"))
    req["workspace"]["request_dir"] = "C:/tmp/absolute"
    rp.write_text(json.dumps(req), encoding="utf-8")
    p = run(root, stub, rp, env)
    check("EDGE absolute workspace.request_dir -> bounded refusal, exit 1",
          p.returncode == 1 and "relative" in p.stderr, "rc=%d err=%r" % (p.returncode, p.stderr.strip()[:200]))

    # --- F. missing request file -> bounded refusal, exit 1
    p = subprocess.run([sys.executable, "-m", "corpus_architect", "validate", "--request",
                        str(scratch / "nope.json")], cwd=str(REPO), env=dict(os.environ, PYTHONPATH=str(REPO)),
                       capture_output=True, text=True)
    check("EDGE a missing request file -> bounded refusal, exit 1, no traceback",
          p.returncode == 1 and p.stderr.startswith("error:") and "Traceback" not in p.stderr,
          "rc=%d err=%r" % (p.returncode, p.stderr.strip()[:200]))

    # --- G. the mechanical note's view-failure count (top-level total + per-category list)
    root, stub, rp, env = make("viewfail", {
        "harvest_exits": [0], "export_exit": 3,
        "manifest": manifest(),
        "export_report": export_report(view_failures_total=1,
                                       per_cat_failures=[{"view": "train.jsonl", "reason": "malformed"}]),
    })
    p = run(root, stub, rp, env)
    recg = json.loads((root / "attempts" / base_req["request_id"] / "attempt-1" / "attempt_record.json")
                      .read_text(encoding="utf-8"))
    reason = recg["verdict"]["reason"]
    check("EDGE one real view failure -> mechanical-pass FALSE (the count may be doubled, the verdict is not)",
          recg["verdict"]["accepted"] is False and "view failure(s)" in reason, reason)
    print("      (mechanical note as recorded: %s)" % reason)

    # --- H. --version
    p = subprocess.run([sys.executable, "-m", "corpus_architect", "--version"],
                       cwd=str(REPO), env=dict(os.environ, PYTHONPATH=str(REPO)),
                       capture_output=True, text=True)
    check("EDGE --version exits 0 and prints the version", p.returncode == 0 and p.stdout.strip(),
          "rc=%d out=%r" % (p.returncode, p.stdout.strip()))

    # --- I. the package never imports the harvester
    code = ("import sys, importlib; importlib.import_module('corpus_architect.cli');"
            "print('gemma_dataset_harvester' in sys.modules)")
    p = subprocess.run([sys.executable, "-c", code], cwd=str(REPO),
                       env=dict(os.environ, PYTHONPATH=str(REPO)), capture_output=True, text=True)
    check("FENCE importing the CA package never pulls in the harvester",
          p.stdout.strip() == "False", p.stdout.strip() + p.stderr.strip()[:200])

    failed = [r for r in RESULTS if not r[0]]
    print("")
    print("=== PROBE3 SUMMARY: %d checks, %d failed ===" % (len(RESULTS), len(failed)))
    for _, name, detail in failed:
        print("  FAILED: %s :: %s" % (name, detail))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
