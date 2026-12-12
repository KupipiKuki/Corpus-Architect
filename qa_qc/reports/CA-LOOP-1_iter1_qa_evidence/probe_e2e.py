"""QAQC iteration-1 independent probe for CA-LOOP-1 (NOT part of the task tree).

Written by the QAQC role; drives the CA CLI-wrapper as a SUBPROCESS against an
independently written fake harvester (NOT the coder's FAKE_SRC). Read-only with
respect to the CA repo and to the harvester repo: every artifact lands under the
approved opencode temp scratch.

Usage:  python qa_qc/reports/CA-LOOP-1_iter1_probe.py <scratch_dir>
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Corpus Architect")
SCHEMA = json.loads((REPO / "schemas" / "attempt_record.schema.json").read_text(encoding="utf-8"))
REQ_SCHEMA = json.loads((REPO / "schemas" / "harvest_request.schema.json").read_text(encoding="utf-8"))
VALID_REQUEST = json.loads((REPO / "tests" / "fixtures" / "valid_request.json").read_text(encoding="utf-8"))

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((bool(ok), name, detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" :: " + detail) if detail else ""))
    return bool(ok)


FAKE = r'''
import json, os, sys
from pathlib import Path
import yaml

argv = sys.argv[1:]


def val(flag, default=None):
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


spec = json.loads(Path(os.environ["QA_FAKE_SPEC"]).read_text(encoding="utf-8"))
log = Path(os.environ["QA_FAKE_LOG"])

if "--open-request" in argv:
    phase = "open-request"
elif "--clear-request" in argv:
    phase = "clear-request"
elif "--export-check" in argv:
    phase = "export-check"
else:
    phase = "harvest"

with log.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({"phase": phase, "argv": argv}) + "\n")

cfg = yaml.safe_load(Path(val("--config", "")).read_text(encoding="utf-8"))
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

LEVERS = {
    "--revise", "--recover", "--clear-schema-cache", "--list-deadletters", "--open-request",
    "--clear-request", "--list-requests", "--unlock", "--export-check", "--decide-license",
    "--decide-split-role", "--retire-source", "--defer-source", "--duplicate-report",
}


def summary(**kw):
    s = {
        "category": "python-exercises",
        "train_rows": 240,
        "eval_rows": 72,
        "duplicates_skipped": 68,
        "duplicate_sources": {"huggingface": 68, "kaggle": 0},
        "yield_exhausted": 0,
        "error_exhausted": 0,
    }
    s.update(kw)
    return s


def manifest(datasets=None, summ=None):
    return {
        "run": {"generated_at": "2026-12-12T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [summ or summary()],
        "datasets": datasets or [],
    }


def contributor(ds_id, verdict, reason="POLICY_RESOLVED"):
    return {
        "dataset_id": ds_id, "revision": "sha-" + ds_id.replace("/", "."),
        "category": "python-exercises", "rows": 10, "views": ["train.jsonl"],
        "verdict": verdict, "reason": reason,
    }


def export_report(contribs=None, view_failures_total=0):
    return {
        "schema": 1, "mode": "export-check",
        "categories": {"python-exercises": {"views": {}, "view_failures": [],
                                            "contributors": contribs or [], "blocked": 0}},
        "contributors_total": len(contribs or []),
        "contributors_blocked": sum(1 for c in contribs or [] if c["verdict"] != "ALLOWED"),
        "view_failures_total": view_failures_total,
    }


def dataset(ds_id, status="HARVESTED", saved=312, stats=None, cat="python-exercises"):
    e = {"dataset_id": ds_id, "category": cat, "status": status, "records_saved": saved,
         "quarantined": 0, "duplicates_skipped": 0, "rows_scanned": 100}
    if stats:
        e["executed_test_stats"] = stats
    return e


class Case:
    """A scratch workspace with a fake harvester + a request file."""

    def __init__(self, root, spec, request=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.stub = self.root / "qa_fake_harvester.py"
        self.stub.write_text(FAKE, encoding="utf-8")
        (self.root / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        self.log = self.root / "rail.jsonl"
        req = json.loads(json.dumps(VALID_REQUEST))
        if request:
            req.update(request)
        req["workspace"]["request_dir"] = "attempts/" + req["request_id"] + "/attempt-1"
        self.request = req
        self.req_path = self.root / "req.json"
        self.req_path.write_text(json.dumps(req), encoding="utf-8")

    def env(self):
        e = dict(os.environ)
        e["QA_FAKE_SPEC"] = str(self.root / "spec.json")
        e["QA_FAKE_LOG"] = str(self.log)
        e["CA_LLM_MODEL"] = "qa-model"
        e["CA_LLM_BASE_URL"] = "http://127.0.0.1:9/v1"
        e["CA_LLM_API_KEY"] = "qa-key"
        e["PYTHONPATH"] = str(REPO)
        return e

    def run(self, *extra):
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", "run", "--request", str(self.req_path),
             "--harvester", str(self.stub), *extra],
            cwd=str(self.root), env=self.env(), capture_output=True, text=True,
        )

    def validate(self):
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", "validate", "--request", str(self.req_path)],
            cwd=str(self.root), env=self.env(), capture_output=True, text=True,
        )

    def phases(self):
        if not self.log.exists():
            return []
        return [json.loads(l) for l in self.log.read_text(encoding="utf-8").splitlines()]

    def attempt_dir(self):
        return self.root / "attempts" / self.request["request_id"] / "attempt-1"

    def set_verifier(self, verifier):
        doc = json.loads(self.req_path.read_text(encoding="utf-8"))
        doc["shape"]["verifier"] = verifier
        self.req_path.write_text(json.dumps(doc), encoding="utf-8")
        self.request = doc

def main():
    scratch = Path(sys.argv[1]).resolve()
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)

    from jsonschema import Draft202012Validator
    rec_v = Draft202012Validator(SCHEMA)
    req_v = Draft202012Validator(REQ_SCHEMA)

    # ================================================== 1. P1/P2 padded-id probe
    c = Case(scratch / "padded", {}, request={"request_id": "REQ-2026-12-11-001\n"})
    doc = json.loads(c.req_path.read_text(encoding="utf-8"))
    schema_ok = req_v.is_valid(doc)
    p = c.run()
    check("P2 padded id: the SCHEMA accepts it (the documented jsonschema '$' artifact)",
          schema_ok, "jsonschema valid=%s" % schema_ok)
    check("P2 padded id: run exits 1", p.returncode == 1,
          "rc=%d stderr=%r" % (p.returncode, p.stderr.strip()[:160]))
    check("P2 padded id: the error names the full-match contract", "full-match" in p.stderr,
          p.stderr.strip()[:200])
    check("P2 padded id: NO workspace created", not (c.root / "attempts").exists())
    check("P2 padded id: NO harvester invocation", c.phases() == [], "phases=%s" % c.phases())
    check("P2 padded id: no traceback leaked", "Traceback" not in p.stderr)
    v = c.validate()
    check("P2 padded id: validate exits 1 as well", v.returncode == 1, "rc=%d" % v.returncode)

    # ================================================== 2. P2 invalid request
    c2 = Case(scratch / "invalid", {})
    doc = json.loads(c2.req_path.read_text(encoding="utf-8"))
    doc["shape"]["verifier"] = "python_exec"
    c2.req_path.write_text(json.dumps(doc), encoding="utf-8")
    p2 = c2.run()
    check("P2 invalid request: run exits 1", p2.returncode == 1, "rc=%d" % p2.returncode)
    check("P2 invalid request: no workspace", not (c2.root / "attempts").exists())
    check("P2 invalid request: no invocation", c2.phases() == [])
    check("P2 invalid request: bounded single-line error, no traceback",
          "Traceback" not in p2.stderr and p2.stderr.startswith("error:"), p2.stderr.strip()[:200])

    # ================================================== 3. success e2e (P4..P10)
    spec = {
        "harvest_exits": [0],
        "manifest": manifest(datasets=[dataset("nvidia/python-instruct",
                                               stats={"records_attempted": 20, "records_passed": 18})]),
        "export_report": export_report([contributor("nvidia/python-instruct", "ALLOWED")]),
    }
    c3 = Case(scratch / "success", spec)
    c3.set_verifier("python_io_exec")
    p3 = c3.run()
    check("P1 run: exits 0 on the success path", p3.returncode == 0,
          "rc=%d out=%r err=%r" % (p3.returncode, p3.stdout.strip()[:200], p3.stderr.strip()[:200]))

    phases = [e["phase"] for e in c3.phases()]
    check("P4 exactly FOUR separate invocations, in order",
          phases == ["open-request", "harvest", "export-check", "clear-request"], str(phases))
    lever_counts = [len([f for f in e["argv"] if f in LEVERS]) for e in c3.phases()]
    check("P4 one-action guard: <= 1 lever per invocation", all(n <= 1 for n in lever_counts),
          str(lever_counts))
    harv = [e for e in c3.phases() if e["phase"] == "harvest"][0]["argv"]
    check("P4 harvest argv carries --config/--category/--timeout/--workers",
          harv[0] == "--config" and harv[1].endswith("attempt-1/categories.yaml")
          and "--category" in harv and "--timeout" in harv and "--workers" in harv, str(harv))
    check("P4 harvest argv carries NO action lever", not [f for f in harv if f in LEVERS], str(harv))
    open_argv = [e for e in c3.phases() if e["phase"] == "open-request"][0]["argv"]
    check("DEV1 open-request carries --config + the request id",
          "--config" in open_argv and open_argv[-1] == c3.request["request_id"], str(open_argv))
    clear_argv = [e for e in c3.phases() if e["phase"] == "clear-request"][0]["argv"]
    check("DEV1 clear-request carries --config + the request id",
          "--config" in clear_argv and clear_argv[-1] == c3.request["request_id"], str(clear_argv))

    rec_path = c3.attempt_dir() / "attempt_record.json"
    check("P9 attempt_record.json persisted", rec_path.is_file())
    record = json.loads(rec_path.read_text(encoding="utf-8"))
    errs = list(rec_v.iter_errors(record))
    check("P9 attempt_record.json VALIDATES against the fenced schema (no extra keys)", not errs,
          "; ".join("%s: %s" % (list(e.absolute_path), e.message) for e in errs)[:400])
    rail = json.loads((c3.attempt_dir() / "invocations.json").read_text(encoding="utf-8"))
    check("P9/DEV2 invocations.json sidecar holds the whole rail (phase+argv+exit+started+elapsed)",
          len(rail) == 4 and [r["phase"] for r in rail] == phases
          and all({"phase", "argv", "exit_code", "started", "elapsed_s"} <= set(r) for r in rail),
          str([r["phase"] for r in rail]))
    check("P4 timing recorded: started is ISO-8601 UTC Z, elapsed_s numeric",
          all(r["started"].endswith("Z") and isinstance(r["elapsed_s"], float) for r in rail),
          str([(r["started"], r["elapsed_s"]) for r in rail]))
    persisted_req = json.loads((c3.attempt_dir() / "request.json").read_text(encoding="utf-8"))
    check("P9 request.json == the handoff verbatim", persisted_req == c3.request)
    protocol = (c3.attempt_dir() / "qaqc_protocol.md").read_text(encoding="utf-8")
    check("P9 qaqc_protocol.md carries every criterion id and the 0.75 gate",
          all(cr["id"] in protocol for cr in c3.request["criteria"]) and "0.75" in protocol)
    lessons_path = c3.attempt_dir().parent / "lessons_learned.jsonl"
    lines = lessons_path.read_text(encoding="utf-8").splitlines()
    lesson = json.loads(lines[0]) if lines else {}
    check("P9 lessons_learned.jsonl appended at the REQUEST level (1 line)",
          len(lines) == 1 and lessons_path.parent.name == c3.request["request_id"], str(lessons_path))
    check("P9 lessons entry carries ask/measured/verdict/outcome/excluded_datasets",
          {"ask", "measured", "verdict", "outcome", "excluded_datasets"} <= set(lesson))

    m = record["measured"]
    check("P6 new_rows = train_rows + eval_rows (240+72 = 312)", m["new_rows"] == 312, str(m))
    check("P6 dup_ratio = 68/(68+312)", abs(m["dup_ratio"] - 68 / 380) < 1e-12, str(m))
    check("P6 providers = the nonzero duplicate_sources keys only", m["providers"] == ["huggingface"],
          str(m))

    cr = record["verdict"]["criteria_results"]
    check("P7 rule (a): criteria_results covers every declared criterion exactly once",
          [x["criterion_id"] for x in cr] == [x["id"] for x in c3.request["criteria"]],
          str([x["criterion_id"] for x in cr]))
    check("P7 all four criteria evaluated",
          {x["criterion_id"] for x in cr} == {"C-01", "C-02", "C-03", "C-04"})
    satisfied = sum(1 for x in cr if x["satisfied"])
    check("P7 rule (b): confidence = satisfied/declared",
          abs(record["verdict"]["confidence"] - satisfied / len(cr)) < 1e-12,
          "conf=%r satisfied=%d declared=%d" % (record["verdict"]["confidence"], satisfied, len(cr)))
    check("P7 io_exec stats path: 18/20 >= 0.9 satisfied, evidence cites the numbers",
          cr[3]["satisfied"] is True and "18/20" in cr[3]["evidence"], cr[3]["evidence"])
    check("P7 every criterion carries a non-empty evidence string",
          all(isinstance(x["evidence"], str) and x["evidence"] for x in cr))
    check("P8 accepted = (confidence >= 0.75 AND mechanical-pass)",
          record["verdict"]["accepted"] is True and record["outcome"] == "pass-to-architect",
          "accepted=%r outcome=%r" % (record["verdict"]["accepted"], record["outcome"]))
    check("P8 approved_datasets = D1 (HARVESTED + saved>0 + ALLOWED)",
          record["verdict"]["approved_datasets"] == ["nvidia/python-instruct"],
          str(record["verdict"]["approved_datasets"]))
    check("P8 architect_decision ABSENT (v1 never sets it)", "architect_decision" not in record)
    d = _dt.datetime.fromisoformat(record["verdict"]["decided_at"].replace("Z", "+00:00"))
    check("P8 decided_at is ISO-8601 UTC",
          d.tzinfo is not None and record["verdict"]["decided_at"].endswith("Z"),
          record["verdict"]["decided_at"])

    # ================================================== 4. P5 exit-2 bounded retry
    c4 = Case(scratch / "exit2", {"harvest_exits": [2, 2, 2], "manifest": manifest(),
                                  "export_report": export_report()})
    p4 = c4.run()
    ph4 = [e["phase"] for e in c4.phases()]
    rec4 = json.loads((c4.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("P5 exit-2: exactly 3 harvest invocations (bounded D5)", ph4.count("harvest") == 3, str(ph4))
    check("P5 exit-2: no export-check invocation", "export-check" not in ph4, str(ph4))
    check("P5 exit-2: outcome blocked, accepted false, confidence 0.0",
          rec4["outcome"] == "blocked" and rec4["verdict"]["accepted"] is False
          and rec4["verdict"]["confidence"] == 0.0, json.dumps(rec4["verdict"])[:200])
    check("P5 exit-2: the decisive invocation carries exit_code 2 (exit 2 is never a verdict)",
          rec4["invocation"]["exit_code"] == 2, str(rec4["invocation"]["exit_code"]))
    check("P5 exit-2: all criteria unsatisfied (rule c: never silently passes)",
          all(x["satisfied"] is False for x in rec4["verdict"]["criteria_results"]))
    check("P10 exit-2 blocked is terminal -> tombstone cleared", ph4[-1] == "clear-request", str(ph4))
    check("P5 exit-2: the CLI exits 0 (the record persisted; routing is data)",
          p4.returncode == 0, "rc=%d" % p4.returncode)
    check("P9 exit-2 record still schema-valid", not list(rec_v.iter_errors(rec4)))

    c5 = Case(scratch / "exit2rec", {"harvest_exits": [2, 0], "manifest": manifest(),
                                     "export_report": export_report()})
    c5.run()
    ph5 = [e["phase"] for e in c5.phases()]
    check("P5 exit-2 recovers within the retry budget (2 harvests, not blocked)",
          ph5.count("harvest") == 2 and "export-check" in ph5, str(ph5))

    # ================================================== 5. P5 exit-1 -> blocked
    c6 = Case(scratch / "exit1", {"harvest_exits": [1], "manifest": manifest(),
                                  "export_report": export_report()})
    p6 = c6.run()
    ph6 = [e["phase"] for e in c6.phases()]
    rec6 = json.loads((c6.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("P5 exit-1: outcome blocked, accepted false",
          rec6["outcome"] == "blocked" and rec6["verdict"]["accepted"] is False, str(rec6["outcome"]))
    check("P5 exit-1: no export-check invocation", "export-check" not in ph6, str(ph6))
    check("P10 exit-1 blocked is terminal -> tombstone cleared", ph6[-1] == "clear-request", str(ph6))
    check("P5 exit-1: the CLI exits 0 (the record persisted)", p6.returncode == 0,
          "rc=%d" % p6.returncode)

    # ================================================== 6. P5 export exit 3 collected
    c7 = Case(scratch / "exit3", {
        "harvest_exits": [0], "export_exit": 3,
        "manifest": manifest(datasets=[dataset("nvidia/python-instruct", saved=312)]),
        "export_report": export_report([contributor("nvidia/python-instruct", "REVIEW", "LICENSE_MISSING")]),
    })
    p7 = c7.run()
    rec7 = json.loads((c7.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("P5/D6 export exit 3 collected, not fatal (run continues, 4 phases)",
          [e["phase"] for e in c7.phases()] == ["open-request", "harvest", "export-check", "clear-request"]
          and p7.returncode == 0,
          "rc=%d phases=%s" % (p7.returncode, [e["phase"] for e in c7.phases()]))
    check("P5/D6 export exit 3: the export report is still collected into the package",
          rec7["package"]["export_report"] is not None)
    check("P5/D6 export exit 3: REVIEW is owner-resolved -> mechanical pass (accepted true)",
          rec7["verdict"]["accepted"] is True, json.dumps(rec7["verdict"])[:220])
    check("P8/D1 export exit 3: the REVIEW dataset is EXCLUDED from approvals",
          rec7["verdict"]["approved_datasets"] == [], str(rec7["verdict"]["approved_datasets"]))
    lesson7 = json.loads((c7.attempt_dir().parent / "lessons_learned.jsonl")
                         .read_text(encoding="utf-8").splitlines()[0])
    check("P8/D1 the REVIEW dataset is surfaced in lessons_learned excluded_datasets",
          [e["dataset_id"] for e in lesson7["excluded_datasets"]] == ["nvidia/python-instruct"],
          str(lesson7["excluded_datasets"]))

    # ================================================== 7. P10 request-more leaves the tombstone OPEN
    c8 = Case(scratch / "more", {
        "harvest_exits": [0],
        "manifest": manifest(summ=summary(train_rows=1, eval_rows=0, duplicates_skipped=0,
                                          duplicate_sources={"huggingface": 0})),
        "export_report": export_report(),
    })
    c8.run()
    rec8 = json.loads((c8.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("P8 below the gate -> request-more", rec8["outcome"] == "request-more",
          "%s conf=%r" % (rec8["outcome"], rec8["verdict"]["confidence"]))
    check("P8 below the gate -> accepted false", rec8["verdict"]["accepted"] is False)
    check("P10 request-more: the tombstone is LEFT OPEN (no clear-request invocation)",
          [e["phase"] for e in c8.phases()] == ["open-request", "harvest", "export-check"],
          str([e["phase"] for e in c8.phases()]))

    # ================================================== 8. P8 exhaustion
    c9 = Case(scratch / "exhausted", {
        "harvest_exits": [0],
        "manifest": manifest(summ=summary(train_rows=0, eval_rows=0, duplicates_skipped=0,
                                          yield_exhausted=3, duplicate_sources={"huggingface": 0}),
                             datasets=[dataset("a/x", status="YIELD_EXHAUSTED", saved=0)]),
        "export_report": export_report(),
    })
    c9.run()
    rec9 = json.loads((c9.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("P8 source exhaustion -> outcome exhausted", rec9["outcome"] == "exhausted",
          str(rec9["outcome"]))
    check("P10 exhausted is terminal -> tombstone cleared",
          [e["phase"] for e in c9.phases()][-1] == "clear-request")

    # ================================================== 9. DEV3 (>=0.75 + BLOCKED)
    c10 = Case(scratch / "dev3", {
        "harvest_exits": [0], "export_exit": 3,
        "manifest": manifest(datasets=[dataset("nvidia/python-instruct",
                                               stats={"records_attempted": 10, "records_passed": 10})]),
        "export_report": export_report([contributor("nvidia/python-instruct", "BLOCKED",
                                                     "LICENSE_NOT_ALLOWED")]),
    })
    c10.set_verifier("python_io_exec")
    c10.run()
    rec10 = json.loads((c10.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    check("DEV3 confidence 1.0 with a BLOCKED contributor -> accepted FALSE",
          rec10["verdict"]["confidence"] == 1.0 and rec10["verdict"]["accepted"] is False,
          json.dumps(rec10["verdict"])[:220])
    check("DEV3 confidence >= 0.75 with a BLOCKED contributor -> outcome pass-to-architect (rule d)",
          rec10["outcome"] == "pass-to-architect", str(rec10["outcome"]))
    check("DEV3 the BLOCKED dataset is excluded from approvals",
          rec10["verdict"]["approved_datasets"] == [], str(rec10["verdict"]["approved_datasets"]))

    # ================================================== 10. P7 rule (c) + the 0.75 boundary
    c11 = Case(scratch / "rulec", {"harvest_exits": [0], "manifest": manifest(),
                                    "export_report": export_report()})
    c11.run()
    rec11 = json.loads((c11.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
    c04 = [x for x in rec11["verdict"]["criteria_results"] if x["criterion_id"] == "C-04"][0]
    check("P7 rule (c): min_test_pass_rate never silently passes without io_exec",
          c04["satisfied"] is False and "python_io_exec" in c04["evidence"], c04["evidence"])
    check("P8 rule (c) boundary: 3/4 = 0.75 exactly -> pass-to-architect, accepted true",
          rec11["verdict"]["confidence"] == 0.75 and rec11["outcome"] == "pass-to-architect"
          and rec11["verdict"]["accepted"] is True,
          "conf=%r outcome=%r accepted=%r" % (rec11["verdict"]["confidence"], rec11["outcome"],
                                              rec11["verdict"]["accepted"]))

    # ================================================== 11. P3 config: exact keys
    c12 = Case(scratch / "cfg", {"harvest_exits": [0], "manifest": manifest(),
                                  "export_report": export_report()})
    c12.run()
    import yaml
    cfg = yaml.safe_load((c12.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
    check("P3 generated config top level is exactly {harvester, categories}",
          set(cfg) == {"harvester", "categories"}, str(set(cfg)))
    hv_keys = {"top_k", "max_samples_per_dataset", "eval_holdout_ratio", "output_dir", "state_db",
               "license_allowlist", "license_missing_policy", "local_llm"}
    check("P3 the harvester block uses exactly the accepted keys",
          set(cfg["harvester"]) == hv_keys, str(set(cfg["harvester"]) ^ hv_keys))
    cat_entry = cfg["categories"]["python-exercises"]
    check("P3 one category named by request.category",
          list(cfg["categories"]) == ["python-exercises"], str(list(cfg["categories"])))
    check("P3 category entry = search_query (the single search element) + modality/seq_len/verifier",
          set(cat_entry) == {"search_query", "modality", "seq_len", "verifier"}
          and cat_entry["search_query"] == c12.request["search"][0]
          and cat_entry["search_query"] == "python exercises", str(cat_entry))
    check("P3 output_dir/state_db live under the attempt dir",
          cfg["harvester"]["output_dir"].endswith("attempt-1/harvested_datasets")
          and cfg["harvester"]["state_db"].endswith("attempt-1/harvester_state.db"),
          str((cfg["harvester"]["output_dir"], cfg["harvester"]["state_db"])))
    check("P3 local_llm resolved from the env fallback (D3)",
          cfg["harvester"]["local_llm"] == {"model": "qa-model", "base_url": "http://127.0.0.1:9/v1",
                                            "api_key": "qa-key"}, str(cfg["harvester"]["local_llm"]))

    # ================================================== 12. summary
    failed = [r for r in RESULTS if not r[0]]
    print("")
    print("=== PROBE SUMMARY: %d checks, %d failed ===" % (len(RESULTS), len(failed)))
    for _, name, detail in failed:
        print("  FAILED: %s :: %s" % (name, detail))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
