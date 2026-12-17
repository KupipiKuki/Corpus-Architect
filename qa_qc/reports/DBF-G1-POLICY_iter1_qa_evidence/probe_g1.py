#!/usr/bin/env python
"""Independent QAQC probe for DBF-G1-POLICY (iteration 1).

Run from the repo root:
    python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1.py

Battery, fences/EOL, test integrity, an independent snapshot-validation matrix,
a self-contained fake-harvester flow (success / conflict / unmatched / block
decision / no-policy), the reference-gated real-Harvester contract test, and six
copy-based mutants with a pristine control. Prints PASS/FAIL per check; exits 0
only if all pass.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "d7028e1"
CHANGED = [
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/errors.py",
    "corpus_architect/license_policy.py",
    "corpus_architect/loop.py",
    "corpus_architect/runner.py",
    "pyproject.toml",
    "tests/test_cli_wrapper.py",
    "tests/test_license_policy.py",
]
FENCED = [
    "schemas", "docs", "tests/fixtures", "README.md", "LICENSE",
    ".gitattributes", ".gitignore", ".github",
]
REV_A = "a" * 40
REV_B = "b" * 40
REV_C = "c" * 40

STUB_SRC = r'''
import json, sys
from pathlib import Path
import yaml

args = sys.argv[1:]

def flag(name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None

spec = json.loads(Path(__import__("os").environ["PROBE_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(__import__("os").environ["PROBE_LOG"])

if flag("--decide-license") is not None:
    phase = "decide-license"
elif flag("--open-request") is not None:
    phase = "open-request"
elif flag("--clear-request") is not None:
    phase = "clear-request"
elif "--export-check" in args:
    phase = "export-check"
else:
    phase = "harvest"

with log_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({"phase": phase, "argv": args}) + "\n")

cfg = flag("--config")
out_dir = None
if cfg:
    c = yaml.safe_load(Path(cfg).read_text(encoding="utf-8"))
    out_dir = Path(c["harvester"]["output_dir"])

decisions_path = log_path.parent / "decisions.jsonl"
if phase == "decide-license":
    with decisions_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "dataset_id": flag("--decide-license"),
            "category": flag("--category"),
            "sha": flag("--decision-sha"),
            "decision": flag("--decision"),
            "decided_by": flag("--decided-by"),
            "note": flag("--decision-note"),
        }) + "\n")
    sys.exit(spec.get("decide_exit", 0))

if phase == "harvest":
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "harvest_manifest.json").write_text(json.dumps(spec["manifest"]), encoding="utf-8")
    staging = out_dir / "python" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "s.jsonl").write_text("{}\n", encoding="utf-8")
    sys.exit(0)

if phase == "export-check":
    report = json.loads(json.dumps(spec["export_report"]))
    latest = {}
    if decisions_path.exists():
        for line in decisions_path.read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            latest[(d["dataset_id"], d["category"], d["sha"])] = d
    for cat in report.get("categories", {}).values():
        for c in cat.get("contributors", []):
            d = latest.get((c["dataset_id"], c.get("category"), c.get("revision")))
            if d is not None:
                c["verdict"] = "ALLOWED" if d["decision"] == "allow" else "BLOCKED"
                c["reason"] = "DECISION_ALLOW" if d["decision"] == "allow" else "DECISION_BLOCK"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "export_gate_report.json").write_text(json.dumps(report), encoding="utf-8")
    blocked = sum(1 for cat in report.get("categories", {}).values()
                  for c in cat.get("contributors", []) if c.get("verdict") != "ALLOWED")
    sys.exit(3 if blocked else 0)

sys.exit(0)
'''

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path = REPO) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return run(["git", *args])


def valid_snapshot() -> dict:
    return {
        "snapshot_id": "PROBE-F6-1",
        "scope": "private-internal",
        "approved_by": "owner",
        "approved_at": "2026-12-17",
        "approval_reference": "probe-evidence",
        "entries": [
            {
                "dataset_id": "org/a",
                "category": "python",
                "revision": REV_A,
                "decision": "allow",
                "reviewer": "owner",
                "rationale": "probe rationale",
                "evidence_reference": "probe-evidence",
            }
        ],
    }


def request_for(request_id: str) -> dict:
    return {
        "request_id": request_id,
        "category": "python",
        "intent": "probe flow",
        "shape": {"modality": "code", "seq_len": 300, "verifier": "python_ast_exec"},
        "search": ["probe query"],
        "sources": {"huggingface": True, "kaggle_pins": None, "discovery": None},
        "limits": {"top_k": 2, "max_samples_per_dataset": 10, "timeout_seconds": 60, "workers": 1},
        "license": {"allowlist": ["mit", "apache-2.0"], "missing_policy": "allow"},
        "acceptance": {"min_new_rows": 10, "require_providers": ["huggingface"]},
        "criteria": [
            {"id": "C-01", "description": "at least 10 new rows",
             "check": {"type": "min_new_rows", "value": 10}},
            {"id": "C-02", "description": "huggingface is a provider",
             "check": {"type": "require_providers", "providers": ["huggingface"]}},
        ],
        "workspace": {"request_dir": f"attempts/{request_id}/attempt-1"},
    }


def flow_spec() -> dict:
    contributors = [
        {"dataset_id": "org/a", "revision": REV_A, "category": "python", "rows": 15,
         "views": ["train.jsonl"], "verdict": "REVIEW", "reason": "LICENSE_MISSING",
         "state_license": None, "state_status": "HARVESTED"},
        {"dataset_id": "org/b", "revision": REV_B, "category": "python", "rows": 5,
         "views": ["train.jsonl"], "verdict": "REVIEW", "reason": "LICENSE_MISSING",
         "state_license": None, "state_status": "HARVESTED"},
    ]
    manifest = {
        "run": {"generated_at": "2026-12-17T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [{
            "category": "python", "train_rows": 20, "eval_rows": 5, "duplicates_skipped": 1,
            "duplicate_sources": {"huggingface": 1, "kaggle": 0},
            "yield_exhausted": 0, "error_exhausted": 0,
        }],
        "datasets": [
            {"dataset_id": "org/a", "category": "python", "status": "HARVESTED",
             "records_saved": 15, "sha": REV_A},
            {"dataset_id": "org/b", "category": "python", "status": "HARVESTED",
             "records_saved": 5, "sha": REV_B},
        ],
    }
    report = {
        "schema": 1, "mode": "export-check",
        "categories": {"python": {
            "views": {}, "view_failures": [], "contributors": contributors, "blocked": 2,
        }},
        "contributors_total": 2, "contributors_blocked": 2, "rows_considered": 20,
        "view_failures_total": 0,
    }
    return {"manifest": manifest, "export_report": report, "decide_exit": 0}


def read_config(attempt_dir: Path) -> dict:
    import yaml
    return yaml.safe_load((attempt_dir / "categories.yaml").read_text(encoding="utf-8"))


def main() -> int:
    sys.path.insert(0, str(REPO))
    import yaml
    from jsonschema import Draft202012Validator
    from corpus_architect import license_policy as LP, loop
    from corpus_architect.errors import CorpusArchitectError, LicensePolicyError
    from corpus_architect.request import validate_attempt_record

    # 1 battery
    p = run([sys.executable, "-m", "pytest", "tests", "-q"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed_n = int(tail.split()[0]) if tail.split() and tail.split()[0].isdigit() else 0
    check("pytest suite", p.returncode == 0 and passed_n >= 369 and "failed" not in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"])
    check("pyflakes", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"])
    check("version 0.8.0", p.returncode == 0 and p.stdout.strip().endswith("0.8.0"), p.stdout.strip())
    p = run([sys.executable, "-c",
             "import json,jsonschema;"
             "[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];print('ok')"])
    check("schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")

    # 2 fences + EOL + Harvester clean
    p = git("diff", BASE, "--", *FENCED)
    check("fenced files byte-identical", p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:160])
    p = git("-C", r"C:\Git\Dataset Harvester", "status", "--porcelain")
    check("Harvester repo clean", not p.stdout.strip(), p.stdout.strip()[:120])
    crs = {}
    for rel in CHANGED:
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL CR=0", all(v == 0 for v in crs.values()), str({k: v for k, v in crs.items() if v}))

    # 3 test integrity: no existing test function removed/changed in test_cli_wrapper.py
    import ast
    def test_funcs(src: str) -> dict[str, str]:
        tree = ast.parse(src)
        return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}
    base = subprocess.run(["git", "show", f"{BASE}:tests/test_cli_wrapper.py"], cwd=str(REPO), capture_output=True).stdout.decode("utf-8")
    cur = (REPO / "tests/test_cli_wrapper.py").read_text(encoding="utf-8")
    bf, cf = test_funcs(base), test_funcs(cur)
    removed = sorted(set(bf) - set(cf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    check("no existing test function removed/changed in test_cli_wrapper.py", not removed and not changed,
          f"removed={removed} changed={changed}")
    check("test_license_policy.py is new", git("cat-file", "-e", f"{BASE}:tests/test_license_policy.py").returncode != 0)
    p = git("diff", BASE, "--name-only", "--", "tests")
    others = [ln for ln in p.stdout.splitlines() if ln and ln not in ("tests/test_cli_wrapper.py", "tests/test_license_policy.py")]
    check("no other existing test file changed", not others, str(others))

    # 4 snapshot-validation matrix (independent)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        good = root / "good.yaml"
        good.write_text(yaml.safe_dump(valid_snapshot(), sort_keys=False), encoding="utf-8")
        snap = LP.load_policy_snapshot(good)
        check("valid snapshot loads with sha256+raw",
              snap.sha256 == hashlib.sha256(good.read_bytes()).hexdigest() and snap.raw == good.read_bytes()
              and snap.snapshot["snapshot_id"] == "PROBE-F6-1")

        def expect_bad(label: str, mutate=None, raw_text: str | None = None, raw_bytes: bytes | None = None) -> None:
            path = root / f"bad-{len(RESULTS)}.yaml"
            if raw_bytes is not None:
                path.write_bytes(raw_bytes)
            elif raw_text is not None:
                path.write_text(raw_text, encoding="utf-8")
            else:
                data = copy.deepcopy(valid_snapshot())
                mutate(data)
                path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            try:
                LP.load_policy_snapshot(path)
                check(f"snapshot rejects: {label}", False, "accepted")
            except LicensePolicyError as exc:
                msg = str(exc)
                check(f"snapshot rejects: {label}", isinstance(exc, CorpusArchitectError) and 0 < len(msg) < 500 and "\n" not in msg,
                      msg[:90])
            except Exception as exc:  # noqa: BLE001
                check(f"snapshot rejects: {label}", False, f"wrong exception {type(exc).__name__}: {exc}")

        expect_bad("missing file", raw_text=None) if False else None
        try:
            LP.load_policy_snapshot(root / "does-not-exist.yaml")
            check("snapshot rejects: missing file", False)
        except LicensePolicyError as exc:
            check("snapshot rejects: missing file", 0 < len(str(exc)) < 500)
        expect_bad("non-UTF8 bytes", raw_bytes=b"\xff\xfe\x00bad")
        expect_bad("unparseable YAML", raw_text="[unclosed\n")
        expect_bad("non-mapping document", raw_text="- a\n- b\n")
        expect_bad("unknown top key", lambda d: d.update({"extra": "x"}))
        expect_bad("missing top key", lambda d: d.pop("scope"))
        expect_bad("scope not private-internal", lambda d: d.update({"scope": "public"}))
        expect_bad("bad approved_at", lambda d: d.update({"approved_at": "not-a-date"}))
        expect_bad("entries empty", lambda d: d.update({"entries": []}))
        expect_bad("entry not mapping", lambda d: d.update({"entries": ["x"]}))
        expect_bad("entry unknown key", lambda d: d["entries"][0].update({"extra": "x"}))
        expect_bad("entry missing key", lambda d: d["entries"][0].pop("reviewer"))
        expect_bad("empty dataset_id", lambda d: d["entries"][0].update({"dataset_id": "  "}))
        expect_bad("uppercase revision", lambda d: d["entries"][0].update({"revision": "A" * 40}))
        expect_bad("short revision", lambda d: d["entries"][0].update({"revision": "abc123"}))
        expect_bad("wildcard revision", lambda d: d["entries"][0].update({"revision": "a" * 39 + "*"}))
        expect_bad("unknown sentinel revision", lambda d: d["entries"][0].update({"revision": "unknown"}))
        expect_bad("non-hex 40 revision", lambda d: d["entries"][0].update({"revision": "g" * 40}))
        expect_bad("duplicate key", lambda d: d["entries"].append(copy.deepcopy(d["entries"][0])))
        expect_bad("decision maybe", lambda d: d["entries"][0].update({"decision": "maybe"}))
        expect_bad("oversized rationale", lambda d: d["entries"][0].update({"rationale": "x" * 501}))
        expect_bad("oversized snapshot_id", lambda d: d.update({"snapshot_id": "x" * 121}))
        # QAQC iter1 FAILURE 1 / iter2 K1: non-string decisions (incl. unhashable
        # YAML list/dict) and mixed-type unknown mapping keys must be bounded.
        for label, val in [("list", []), ("mapping", {}), ("int", 7), ("bool", True), ("null", None)]:
            expect_bad(
                f"non-string decision ({label})",
                lambda d, v=val: d["entries"][0].update({"decision": v}),
            )
        mixed_top = valid_snapshot()
        mixed_top[1] = "int key"
        mixed_top["zzz"] = "str key"
        expect_bad("mixed-type unknown keys at top level", raw_text=yaml.safe_dump(mixed_top, sort_keys=False))
        mixed_entry = valid_snapshot()
        mixed_entry["entries"][0][1] = "int key"
        mixed_entry["entries"][0]["zzz"] = "str key"
        expect_bad("mixed-type unknown keys in entry", raw_text=yaml.safe_dump(mixed_entry, sort_keys=False))
        note = LP.decision_note(valid_snapshot()["entries"][0], "PROBE-F6-1")
        check("decision note carries scope/policy/evidence/rationale + bounded",
              "scope=private-internal" in note and "policy=PROBE-F6-1" in note
              and "evidence=probe-evidence" in note and "rationale=probe rationale" in note and len(note) <= 1000)

        # CLI-level proof (QAQC iter1 FAILURE 1 / iter2 K2): malformed list/dict
        # decision -> exit 1, ONE bounded error line, no workspace, no invocation.
        for label, val in [("list", ["allow"]), ("mapping", {"decision": "allow"})]:
            cli_dir = root / f"cli_bad_{label}"
            cli_dir.mkdir()
            req_path = cli_dir / "req.json"
            req_path.write_text(json.dumps(request_for(f"REQ-2026-12-17-91{'0' if label == 'list' else '1'}")), encoding="utf-8")
            bad_snap = valid_snapshot()
            bad_snap["entries"][0]["decision"] = val
            bad_path = cli_dir / "bad.yaml"
            bad_path.write_text(yaml.safe_dump(bad_snap, sort_keys=False), encoding="utf-8")
            cli_env = dict(
                os.environ,
                PYTHONPATH=str(REPO),
                CA_LLM_MODEL="env-model",
                CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
                CA_LLM_API_KEY="env-key",
            )
            cp = subprocess.run(
                [sys.executable, "-m", "corpus_architect", "run", "--request", str(req_path),
                 "--harvester", str(root / "no-such-harvester.py"), "--license-policy", str(bad_path)],
                cwd=str(cli_dir), capture_output=True, text=True, env=cli_env,
            )
            err_lines = cp.stderr.splitlines()
            check(f"CLI malformed decision ({label}): exit 1 + one bounded line + no workspace",
                  cp.returncode == 1 and len(err_lines) == 1 and err_lines[0].startswith("error:")
                  and "decision" in err_lines[0] and "Traceback" not in cp.stderr and "TypeError" not in cp.stderr
                  and len(err_lines[0]) <= 400 and not (cli_dir / "attempts").exists(),
                  f"rc={cp.returncode} stderr={cp.stderr[:160]!r}")
    # 5 independent fake-harvester flow (self-contained stub)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        stub = root / "stub_harvester.py"
        stub.write_text(STUB_SRC, encoding="utf-8", newline="\n")
        llm = {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"}
        saved_cwd = os.getcwd()

        def run_case(name: str, request_id: str, snapshot: dict | None, *, preseed_block: bool = False,
                     expect_raise: bool = False):
            case_dir = root / name
            case_dir.mkdir()
            os.chdir(case_dir)
            spec_path = case_dir / "spec.json"
            spec_path.write_text(json.dumps(flow_spec()), encoding="utf-8")
            log_path = case_dir / "log.jsonl"
            os.environ["PROBE_SPEC"] = str(spec_path)
            os.environ["PROBE_LOG"] = str(log_path)
            if preseed_block:
                (case_dir / "decisions.jsonl").write_text(json.dumps({
                    "dataset_id": "org/a", "category": "python", "sha": REV_A,
                    "decision": "block", "decided_by": "owner", "note": "preexisting",
                }) + "\n", encoding="utf-8")
            request = request_for(request_id)
            snap = None
            snap_path = case_dir / "snapshot.yaml"
            if snapshot is not None:
                snap_path.write_text(yaml.safe_dump(snapshot, sort_keys=False), encoding="utf-8")
                snap = LP.load_policy_snapshot(snap_path)
            res, exc = None, None
            try:
                res = loop.run_attempt(request, stub, llm, license_policy=snap)
            except Exception as e:  # noqa: BLE001
                exc = e
            finally:
                os.chdir(saved_cwd)
            attempt_dir = case_dir / "attempts" / request_id / "attempt-1"
            return case_dir, attempt_dir, request, res, exc, snap_path

        # success case
        request = request_for("REQ-2026-12-17-901")
        schema = json.loads((REPO / "schemas/harvest_request.schema.json").read_text(encoding="utf-8"))
        check("probe request is schema-valid", not list(Draft202012Validator(schema).iter_errors(request)))
        case_dir, attempt_dir, request, res, exc, snap_path = run_case(
            "success", "REQ-2026-12-17-901", valid_snapshot())
        ok = exc is None and res is not None
        if ok:
            rec = res.record
            rail = json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))
            phases = [r["phase"] for r in rail]
            check("success: outcome/confidence/accepted/approved",
                  rec["outcome"] == "pass-to-architect" and rec["verdict"]["accepted"] is True
                  and rec["verdict"]["confidence"] == 1.0 and rec["verdict"]["approved_datasets"] == ["org/a"],
                  f"{rec['outcome']} {rec['verdict']['approved_datasets']}")
            v = Draft202012Validator(json.loads((REPO / "schemas/attempt_record.schema.json").read_text(encoding="utf-8")))
            check("success: record schema-valid + validate_attempt_record",
                  not list(v.iter_errors(rec)) and (validate_attempt_record(rec) is None))
            check("success: rail phases = discovery->decide->final",
                  phases == ["open-request", "harvest", "export-check", "decide-license", "export-check", "clear-request"],
                  str(phases))
            decide = [r for r in rail if r["phase"] == "decide-license"]
            argv = decide[0]["argv"] if decide else []
            check("success: decide-license argv exact supported shape",
                  "--decide-license" in argv and "org/a" in argv and "--decision" in argv
                  and "allow" in argv and "--decision-sha" in argv and REV_A in argv
                  and "--decided-by" in argv and "owner" in argv and "--category" in argv and "python" in argv
                  and "--decision-note" in argv
                  and any("scope=private-internal" in a and "policy=PROBE-F6-1" in a
                          and "evidence=probe-evidence" in a and "rationale=probe rationale" in a for a in argv))
            dec = [json.loads(ln) for ln in (case_dir / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
            check("success: one decision recorded with exact key+reviewer+note",
                  len(dec) == 1 and dec[0]["dataset_id"] == "org/a" and dec[0]["sha"] == REV_A
                  and dec[0]["decision"] == "allow" and dec[0]["decided_by"] == "owner"
                  and "policy=PROBE-F6-1" in dec[0]["note"])
            discovery = json.loads((attempt_dir / "harvested_datasets" / "export_gate_report.discovery.json").read_text(encoding="utf-8"))
            final = json.loads((attempt_dir / "harvested_datasets" / "export_gate_report.json").read_text(encoding="utf-8"))
            dc = {c["dataset_id"]: (c["verdict"], c["reason"]) for c in discovery["categories"]["python"]["contributors"]}
            fc = {c["dataset_id"]: (c["verdict"], c["reason"]) for c in final["categories"]["python"]["contributors"]}
            check("success: discovery preserved pre-apply; final shows DECISION_ALLOW",
                  dc["org/a"] == ("REVIEW", "LICENSE_MISSING") and fc["org/a"] == ("ALLOWED", "DECISION_ALLOW")
                  and fc["org/b"] == ("REVIEW", "LICENSE_MISSING"))
            receipt = json.loads((attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8"))
            cfg = read_config(attempt_dir)
            check("success: receipt pins snapshot/state_db/reports/counts",
                  receipt["schema_version"] == 1 and receipt["snapshot_id"] == "PROBE-F6-1"
                  and receipt["snapshot_sha256"] == hashlib.sha256(snap_path.read_bytes()).hexdigest()
                  and receipt["state_db"] == cfg["harvester"]["state_db"]
                  and receipt["discovery_report_sha256"] == hashlib.sha256(
                      (attempt_dir / "harvested_datasets" / "export_gate_report.discovery.json").read_bytes()).hexdigest()
                  and receipt["final_report_sha256"] == hashlib.sha256(
                      (attempt_dir / "harvested_datasets" / "export_gate_report.json").read_bytes()).hexdigest()
                  and receipt["status"] == "applied"
                  and receipt["counts"] == {"applied": 1, "already_applied": 0, "unmatched": 0, "unlisted": 1,
                                            "conflict": 0, "apply_failed": 0, "verify_failed": 0}
                  and receipt["entries"][0]["outcome"] == "applied"
                  and receipt["entries"][0]["final_verdict"] == "ALLOWED"
                  and receipt["entries"][0]["final_reason"] == "DECISION_ALLOW"
                  and receipt["entries"][0]["cli_exit_code"] == 0)
            check("success: frozen snapshot bytes identical",
                  (attempt_dir / "license_policy.snapshot.yaml").read_bytes() == snap_path.read_bytes())
            lessons = [json.loads(ln) for ln in (case_dir / "attempts" / "REQ-2026-12-17-901" / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()]
            check("success: lessons license_policy block",
                  lessons[-1].get("license_policy") == {"snapshot_id": "PROBE-F6-1", "scope": "private-internal",
                      "applied": 1, "already_applied": 0, "unmatched": 0, "unlisted": 1,
                      "receipt": "attempt-1/license_policy_receipt.json"},
                  json.dumps(lessons[-1].get("license_policy")))
        else:
            check("success flow ran", False, repr(exc))

        # conflict case: pre-existing block decision in discovery, snapshot says allow
        case_dir, attempt_dir, request, res, exc, snap_path = run_case(
            "conflict", "REQ-2026-12-17-902", valid_snapshot(), preseed_block=True)
        blocked = isinstance(exc, LicensePolicyError)
        if blocked:
            phases = [json.loads(ln)["phase"] for ln in (case_dir / "log.jsonl").read_text(encoding="utf-8").splitlines()]
            receipt = json.loads((attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8"))
            check("conflict: bounded error + no record + receipt blocked + no decide/clear",
                  "\n" not in str(exc) and "blocked finalization" in str(exc) and "conflict=1" in str(exc)
                  and not (attempt_dir / "attempt_record.json").exists()
                  and not (case_dir / "attempts" / "REQ-2026-12-17-902" / "lessons_learned.jsonl").exists()
                  and receipt["status"] == "blocked" and receipt["counts"]["conflict"] == 1
                  and receipt["entries"][0]["outcome"] == "conflict"
                  and "decide-license" not in phases and "clear-request" not in phases
                  and (attempt_dir / "invocations.json").exists()
                  and (attempt_dir / "license_policy.snapshot.yaml").exists())
            # note: decisions.jsonl holds only the preseed block line; the stub only appends on decide-license
            check("conflict: preset decisions file has only the preseed line",
                  (case_dir / "decisions.jsonl").read_text(encoding="utf-8").count("\n") == 1)
        else:
            check("conflict flow raised LicensePolicyError", False, repr(exc))

        # unmatched case: snapshot entry revision not present
        snap_unmatched = valid_snapshot()
        snap_unmatched["entries"][0]["revision"] = REV_C
        case_dir, attempt_dir, request, res, exc, snap_path = run_case(
            "unmatched", "REQ-2026-12-17-903", snap_unmatched)
        if exc is None:
            receipt = json.loads((attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8"))
            rail_phases = [r["phase"] for r in json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))]
            check("unmatched: no CLI call, record persists, approved [] (unlisted untouched)",
                  "decide-license" not in rail_phases
                  and receipt["status"] == "applied" and receipt["counts"]["unmatched"] == 1
                  and receipt["counts"]["unlisted"] == 2 and receipt["counts"]["applied"] == 0
                  and receipt["entries"][0]["outcome"] == "unmatched"
                  and res.record["verdict"]["approved_datasets"] == []
                  and not (case_dir / "decisions.jsonl").exists())
        else:
            check("unmatched flow ran", False, repr(exc))

        # block decision case: applied, final BLOCKED/DECISION_BLOCK, accepted false (mechanical veto)
        snap_block = valid_snapshot()
        snap_block["entries"][0]["decision"] = "block"
        case_dir, attempt_dir, request, res, exc, snap_path = run_case(
            "block", "REQ-2026-12-17-904", snap_block)
        if exc is None:
            receipt = json.loads((attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8"))
            final = json.loads((attempt_dir / "harvested_datasets" / "export_gate_report.json").read_text(encoding="utf-8"))
            fc = {c["dataset_id"]: (c["verdict"], c["reason"]) for c in final["categories"]["python"]["contributors"]}
            check("block decision: applied + final DECISION_BLOCK + accepted false",
                  receipt["status"] == "applied" and receipt["counts"]["applied"] == 1
                  and fc["org/a"] == ("BLOCKED", "DECISION_BLOCK")
                  and res.record["verdict"]["accepted"] is False
                  and res.record["verdict"]["approved_datasets"] == [])
        else:
            check("block-decision flow ran", False, repr(exc))

        # no-policy case
        case_dir, attempt_dir, request, res, exc, snap_path = run_case(
            "nopolicy", "REQ-2026-12-17-905", None)
        if exc is None:
            rail_phases = [r["phase"] for r in json.loads((attempt_dir / "invocations.json").read_text(encoding="utf-8"))]
            lessons = [json.loads(ln) for ln in (case_dir / "attempts" / "REQ-2026-12-17-905" / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()]
            check("no policy: single export-check, no discovery/receipt/frozen/lessons block",
                  rail_phases == ["open-request", "harvest", "export-check", "clear-request"]
                  and not (attempt_dir / "harvested_datasets" / "export_gate_report.discovery.json").exists()
                  and not (attempt_dir / "license_policy_receipt.json").exists()
                  and not (attempt_dir / "license_policy.snapshot.yaml").exists()
                  and "license_policy" not in lessons[-1]
                  and res.record["verdict"]["approved_datasets"] == [])
        else:
            check("no-policy flow ran", False, repr(exc))

    # 6 reference-gated real-harvester contract test (runs on this host)
    p = run([sys.executable, "-m", "pytest", "tests/test_license_policy.py", "-q", "-k", "real_harvester"])
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    check("reference-gated real-Harvester decide-license contract test passes",
          p.returncode == 0 and "passed" in tail and "failed" not in tail, tail)

    # 7 six mutants on copies + pristine control
    MUTANTS = [
        ("(a) exact-key fallback by dataset (ignores revision)", "corpus_architect/license_policy.py",
         '        contributor = by_key.get(key)\n        if contributor is None:\n            # exact-key match only: no contributor with this',
         '        contributor = by_key.get(key)\n        if contributor is None:\n            contributor = next((c for c in by_key.values() if str(c.get("dataset_id")) == str(entry["dataset_id"]) and str(c.get("category")) == str(entry["category"])), None)\n        if contributor is None:\n            # exact-key match only: no contributor with this',
         "test_unknown_revision_entry_is_unmatched_exact_key_only"),
        ("(b) no block outcomes", "corpus_architect/license_policy.py",
         'BLOCK_OUTCOMES = frozenset({"conflict", "apply_failed", "verify_failed"})',
         "BLOCK_OUTCOMES = frozenset()", "test_conflicting_decision_blocks_finalization"),
        ("(c) verify_final disabled", "corpus_architect/license_policy.py",
         '    by_key = {\n        _key(c.get("dataset_id"), c.get("category"), c.get("revision")): c\n        for c in contributors_of(final_report, category)\n    }\n    for result in results:',
         '    return\n    by_key = {\n        _key(c.get("dataset_id"), c.get("category"), c.get("revision")): c\n        for c in contributors_of(final_report, category)\n    }\n    for result in results:',
         "test_final_verification_mismatch_blocks_finalization"),
        ("(d) auto-allow unlisted contributors", "corpus_architect/license_policy.py",
         '    for entry in policy.snapshot["entries"]:\n        result: dict[str, Any] = {',
         '    entry_list = list(policy.snapshot["entries"])\n    listed = {_key(e["dataset_id"], e["category"], e["revision"]) for e in entry_list}\n    for k, c in by_key.items():\n        if k not in listed:\n            entry_list.append({"dataset_id": c.get("dataset_id"), "category": c.get("category"), "revision": c.get("revision"), "decision": "allow", "reviewer": "mutant", "rationale": "m", "evidence_reference": "m"})\n    for entry in entry_list:\n        result: dict[str, Any] = {',
         "test_unlisted_contributor_is_never_auto_allowed"),
        ("(e) double export-check on no-policy path", "corpus_architect/loop.py",
         '            rail.append(runner.export_check(harvester, config_path))\n            manifest = _load_json(output_dir / MANIFEST_FILENAME)',
         '            rail.append(runner.export_check(harvester, config_path))\n            rail.append(runner.export_check(harvester, config_path))\n            manifest = _load_json(output_dir / MANIFEST_FILENAME)',
         "test_no_policy_path_is_unchanged_single_export_check"),
        ("(f) revision shape check disabled", "corpus_architect/license_policy.py",
         '        if REVISION_RE.fullmatch(revision) is None:', '        if False:',
         "test_snapshot_validation_rejects_violations"),
    ]

    def copy_repo(dest: Path) -> None:
        for name in ("corpus_architect", "tests", "schemas", "docs"):
            shutil.copytree(REPO / name, dest / name)
        shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

    def run_target(cwd: Path, selector: str) -> tuple[int, str]:
        p = run([sys.executable, "-m", "pytest", "tests/test_license_policy.py", "-q", "-k", selector], cwd=cwd)
        return p.returncode, p.stdout + p.stderr

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        control = Path(td) / "control"
        control.mkdir()
        copy_repo(control)
        control_codes = [run_target(control, sel)[0] for *_, sel in MUTANTS]
        check("pristine control passes all six kill tests", all(rc == 0 for rc in control_codes),
              f"exit codes={control_codes}")
        for label, rel, old, new, selector in MUTANTS:
            dest = Path(td) / label.split()[0].strip("()")
            dest.mkdir()
            copy_repo(dest)
            target = dest / rel
            src = target.read_text(encoding="utf-8")
            if old not in src:
                check(f"mutant {label} killed", False, "anchor not found")
                continue
            target.write_text(src.replace(old, new, 1), encoding="utf-8")
            p = run([sys.executable, "-m", "py_compile", str(target)], cwd=dest)
            if p.returncode != 0:
                check(f"mutant {label} killed", False, "mutation produced a SyntaxError (probe defect)")
                continue
            rc, out = run_target(dest, selector)
            summary = next((ln.strip() for ln in out.splitlines() if "failed" in ln.lower()), "")
            check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(), f"rc={rc} {summary[:130]}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
