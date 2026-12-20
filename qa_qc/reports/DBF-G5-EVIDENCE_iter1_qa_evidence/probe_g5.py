#!/usr/bin/env python
"""Independent executable QA probe for DBF-G5-EVIDENCE (iteration 1).

Run from the CA repo root:
    python qa_qc/reports/DBF-G5-EVIDENCE_iter1_qa_evidence/probe_g5.py

Self-contained fake-harvester stub; covers battery/fences/scope/docs/test
integrity, V1 redaction on normal/G1-block/exception/G2-replay+recovery paths
(secret absent from the request dir; durable config/argv paths preserved),
V2/V3 evidence manifest exact shape/artifacts/redaction/idempotent replay/
tamper refusal/verify read-only/stale-refresh/multi-attempt, V4/V5 backup +
restore full round-trip (DB+output generation+evidence byte-identical; bundle
manifest pins/output_tree formula recomputed) and refusal matrix (no/stale
evidence, Harvester lock, request lock, non-empty/file out/target, tampered/
missing/extra bundle files, corrupt/wrong-kind manifests, pin mismatches,
unsafe paths, failure leaves target absent), AST no-sqlite3 fence, six
independent copy-based mutants + pristine control. Prints PASS/FAIL per check;
exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
BASE = "0a6139c"
SECRET = "G5-PROBE-SECRET-424242"
MANIFEST_KEYS = [
    "schema_version", "request_id", "attempt", "frozen_at", "ca_version",
    "record_sha256", "seal_sha256", "payload_sha256", "config_redacted", "artifacts",
]
BACKUP_KEYS = [
    "schema_version", "kind", "request_id", "attempt", "created_at", "ca_version",
    "record_sha256", "seal_sha256", "payload_sha256", "evidence_manifest_sha256",
    "state_db_sha256", "output_tree_sha256", "harvester_lock_absent", "files",
]
ALLOWED_MODIFIED = {
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/configgen.py",
    "corpus_architect/errors.py",
    "corpus_architect/loop.py",
    "corpus_architect/runner.py",
    "pyproject.toml",
    "tests/test_disposition.py",
}
CORE_MODIFIED = ALLOWED_MODIFIED - {"corpus_architect/runner.py"}
NEW_CORE = {
    "corpus_architect/evidence.py",
    "tests/test_evidence.py",
    "docs/OPERATING_EVIDENCE_ROLLBACK.md",
}

STUB_SRC = r'''
import json, os, sqlite3, sys
from pathlib import Path
import yaml

args = sys.argv[1:]
spec = json.loads(Path(os.environ["G5_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(os.environ["G5_LOG"])

def flag(name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None

cfg = flag("--config")
c = yaml.safe_load(Path(cfg).read_text(encoding="utf-8"))
h = c["harvester"]
out_dir = Path(h["output_dir"])
db_path = Path(h["state_db"])

if flag("--open-request") is not None:
    phase = "open-request"
elif flag("--clear-request") is not None:
    phase = "clear-request"
elif "--export-check" in args:
    phase = "export-check"
elif flag("--decide-license") is not None:
    phase = "decide-license"
else:
    phase = "harvest"

with log_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps({"phase": phase, "argv": args}) + "\n")

if phase == "open-request":
    sys.exit(0)
if phase == "clear-request":
    sys.exit(0)
if phase == "decide-license":
    sys.exit(spec.get("decide_exit", 0))
if phase == "harvest":
    if spec.get("harvest_exit", 0) != 0:
        sys.exit(spec["harvest_exit"])
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    try:
        con.execute("CREATE TABLE IF NOT EXISTS probe (k TEXT)")
        con.execute("DELETE FROM probe")
        con.execute("INSERT INTO probe VALUES (?)", (flag("--category") or "x",))
        con.commit()
    finally:
        con.close()
    (out_dir / "harvest_manifest.json").write_text(json.dumps(spec["manifest"]), encoding="utf-8")
    st = out_dir / "pyprobe" / "staging"
    st.mkdir(parents=True, exist_ok=True)
    (st / "probe_stage.jsonl").write_text('{"code": 1}\n', encoding="utf-8")
    (st / "probe.provenance.json").write_text('{"schema": "provenance.v2"}\n', encoding="utf-8")
    sys.exit(0)
if phase == "export-check":
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "export_gate_report.json").write_text(json.dumps(spec["export_report"]), encoding="utf-8")
    sys.exit(0)
sys.exit(0)
'''

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True, env=env)


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args], cwd=REPO)


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def snapshot_tree(root: Path, exclude: set[str] | None = None) -> dict[str, bytes]:
    exclude = exclude or set()
    out: dict[str, bytes] = {}
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                if rel not in exclude:
                    out[rel] = p.read_bytes()
    return out


def restore_tree(root: Path, snap: dict[str, bytes]) -> None:
    for p in sorted(root.rglob("*"), reverse=True) if root.is_dir() else []:
        if p.is_file() and p.relative_to(root).as_posix() not in snap:
            p.unlink()
        elif p.is_dir():
            try:
                p.rmdir()
            except OSError:
                pass
    root.mkdir(parents=True, exist_ok=True)
    for rel, data in snap.items():
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)


def request_for(rid: str, nonterminal: bool = False) -> dict:
    return {
        "request_id": rid, "category": "python", "intent": "g5 evidence probe",
        "shape": {"modality": "code", "seq_len": 300, "verifier": "python_ast_exec"},
        "search": ["probe query"],
        "sources": {"huggingface": True, "kaggle_pins": None, "discovery": None},
        "limits": {"top_k": 2, "max_samples_per_dataset": 10, "timeout_seconds": 60, "workers": 1},
        "license": {"allowlist": ["mit", "apache-2.0"], "missing_policy": "allow"},
        "acceptance": {"min_new_rows": 10, "require_providers": ["huggingface"]},
        "criteria": [
            {"id": "C-01", "description": "at least 10 new rows",
             "check": {"type": "min_new_rows", "value": 100000 if nonterminal else 10}},
            {"id": "C-02", "description": "huggingface is a provider",
             "check": {"type": "require_providers", "providers": ["huggingface"]}},
        ],
        "workspace": {"request_dir": f"attempts/{rid}"},
    }


def flow_spec(**extra) -> dict:
    contributors = [{
        "dataset_id": "org/a", "revision": "a" * 40, "category": "python", "rows": 15,
        "views": ["train.jsonl"], "verdict": "REVIEW", "reason": "LICENSE_MISSING",
        "state_license": None, "state_status": "HARVESTED",
    }]
    report = {
        "schema": 1, "mode": "export-check",
        "categories": {"python": {"views": {}, "view_failures": [],
                                  "contributors": contributors, "blocked": 1}},
        "contributors_total": 1, "contributors_blocked": 1,
        "rows_considered": 15, "view_failures_total": 0,
    }
    manifest = {
        "run": {"generated_at": "2026-12-19T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [{"category": "python", "train_rows": 20, "eval_rows": 5,
                        "duplicates_skipped": 1, "duplicate_sources": {"huggingface": 1, "kaggle": 0},
                        "yield_exhausted": 0, "error_exhausted": 0}],
        "datasets": [{"dataset_id": "org/a", "category": "python", "status": "HARVESTED",
                      "records_saved": 20, "sha": "a" * 40}],
    }
    spec = {"manifest": manifest, "export_report": report, "decide_exit": 0}
    spec.update(extra)
    return spec


class Case:
    def __init__(self, root: Path, name: str, rid: str, spec: dict | None = None,
                 nonterminal: bool = False):
        self.dir = root / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.rid = rid
        self.stub = root / "stub_harvester.py"
        self.request = request_for(rid, nonterminal=nonterminal)
        self.spec = spec or flow_spec()
        (self.dir / "spec.json").write_text(json.dumps(self.spec), encoding="utf-8")
        self.env = dict(
            os.environ, PYTHONPATH=str(REPO),
            G5_SPEC=str(self.dir / "spec.json"), G5_LOG=str(self.dir / "log.jsonl"),
            CA_LLM_MODEL="probe-model", CA_LLM_BASE_URL="http://127.0.0.1:1/v1",
            CA_LLM_API_KEY=SECRET,
        )

    @property
    def request_dir(self) -> Path:
        return self.dir / "attempts" / self.rid

    def attempt_dir(self, n: int = 1) -> Path:
        return self.request_dir / f"attempt-{n}"

    def cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", *args],
            cwd=str(self.dir), capture_output=True, text=True, env=self.env, timeout=timeout,
        )

    def run_cli(self, *extra: str) -> subprocess.CompletedProcess:
        req = self.dir / "req.json"
        if not req.exists():
            req.write_text(json.dumps(self.request), encoding="utf-8")
        return self.cli("run", "--request", str(req), "--harvester", str(self.stub), *extra)

    def phases(self) -> list[str]:
        p = self.dir / "log.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln)["phase"] for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def evidence_cli(self, *extra: str) -> subprocess.CompletedProcess:
        return self.cli("evidence", "--request-dir", f"attempts/{self.rid}", *extra)


def err_ok(stderr: str) -> bool:
    lines = stderr.splitlines()
    return len(lines) == 1 and lines[0].startswith("error:") and "\n" not in lines[0] and len(lines[0]) <= 400


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import evidence, lifecycle, loop
    from corpus_architect.errors import CorpusArchitectError, EvidenceError

    # ---------------------------------------------- 0 battery/fences/scope/docs
    p = run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=REPO)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed_n = int(tail.split()[0]) if tail.split() and tail.split()[0].isdigit() else 0
    check("battery: full pytest suite green (612 passed, 0 failed/skipped)",
          p.returncode == 0 and passed_n == 612 and "passed" in tail and "failed" not in tail and "skipped" not in tail,
          tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"], cwd=REPO)
    check("battery: pyflakes 0", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"], cwd=REPO)
    check("battery: version 0.11.0", p.returncode == 0 and p.stdout.strip().endswith("0.11.0"), p.stdout.strip())
    check("battery: version literals 0.11.0",
          'version = "0.11.0"' in (REPO / "pyproject.toml").read_text(encoding="utf-8")
          and '__version__ = "0.11.0"' in (REPO / "corpus_architect/__init__.py").read_text(encoding="utf-8"))
    p = run([sys.executable, "-c",
             "import json,jsonschema;[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];print('ok')"],
            cwd=REPO)
    check("battery: both schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")
    p = git("diff", BASE, "--name-only", "--", "schemas", "tests/fixtures", "README.md", "LICENSE",
            ".gitattributes", ".gitignore")
    check("fences: schemas/fixtures/README/LICENSE byte-identical vs base",
          p.returncode == 0 and not p.stdout.strip(), p.stdout.strip()[:120])
    p = git("diff", BASE, "--name-only", "--", "docs")
    docs_tracked_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    p = git("status", "--porcelain", "-uall", "--", "docs")
    docs_status = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("fences: ONLY docs/OPERATING_EVIDENCE_ROLLBACK.md added under docs",
          not docs_tracked_changed and docs_status == ["?? docs/OPERATING_EVIDENCE_ROLLBACK.md"],
          f"diff={docs_tracked_changed} status={docs_status}")
    p = git("status", "--porcelain", "-uall")
    status_lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    modified_wt = sorted(ln[3:] for ln in status_lines if ln[:2].strip() == "M")
    untracked_wt = sorted(ln[3:] for ln in status_lines if ln.startswith("??"))
    core_untracked = [x for x in untracked_wt if x in NEW_CORE]
    evidence_untracked = [x for x in untracked_wt if x.startswith("qa_qc/reports/DBF-G5-EVIDENCE_")]
    check("scope: modified set == expected (incl. runner parity fix); only G5 files/evidence untracked",
          set(modified_wt) <= ALLOWED_MODIFIED and CORE_MODIFIED <= set(modified_wt)
          and sorted(core_untracked) == sorted(NEW_CORE)
          and len(core_untracked) + len(evidence_untracked) == len(untracked_wt),
          f"modified={modified_wt} untracked={untracked_wt}")
    p = git("diff", BASE, "--name-only", "--", "tests")
    tests_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("test integrity: only tests/test_disposition.py modified (new tests/test_evidence.py)",
          tests_changed == ["tests/test_disposition.py"]
          and git("cat-file", "-e", f"{BASE}:tests/test_evidence.py").returncode != 0,
          str(tests_changed))
    p = git("diff", BASE, "--", "tests/test_disposition.py")
    added = sorted(ln for ln in p.stdout.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
    removed = sorted(ln for ln in p.stdout.splitlines() if ln.startswith("-") and not ln.startswith("---"))
    check("test integrity: test_disposition.py diff is ONLY the 0.10.0 -> 0.11.0 version pin",
          added == sorted(['+    assert __version__ == "0.11.0"',
                           '+    assert declared == "0.11.0" == __version__'])
          and removed == sorted(['-    assert __version__ == "0.10.0"',
                                 '-    assert declared == "0.10.0" == __version__']),
          f"added={added} removed={removed}")
    # existing test functions in test_disposition unchanged except version pin (AST-level: count same)
    p = run([sys.executable, "-c",
             "import ast,pathlib;"
             "cur=ast.parse(pathlib.Path('tests/test_disposition.py').read_text(encoding='utf-8'));"
             "print(len([n for n in cur.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')]))"],
            cwd=REPO)
    check("test integrity: test_disposition.py still has its 55 test functions", p.returncode == 0 and p.stdout.strip() == "55",
          p.stdout.strip())
    p = git("-C", r"C:\Git\Dataset Harvester", "status", "--porcelain")
    check("fences: Harvester repo clean", not p.stdout.strip(), p.stdout.strip()[:100])
    crs = {}
    for rel in sorted(ALLOWED_MODIFIED) + sorted(NEW_CORE) + [
        "qa_qc/reports/DBF-G5-EVIDENCE_iter1_coder.md",
        "qa_qc/reports/DBF-G5-EVIDENCE_iter2_coder.md",
        "qa_qc/reports/DBF-G5-EVIDENCE_iter3_coder.md",
    ]:
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL: CR=0 on every changed/new file", all(v == 0 for v in crs.values()),
          str({k: v for k, v in crs.items() if v}))
    opdoc = (REPO / "docs/OPERATING_EVIDENCE_ROLLBACK.md").read_text(encoding="utf-8").lower()
    check("docs: operating rule covers serialization/durable seal/recovery/redaction/evidence/backup/restore/scope",
          all(k in opdoc for k in ("request.lock", "harvester", "seal", "recovery", "redact", "evidence",
                                    "backup", "restore", "rollback", "private-internal")))
    ev_src = (REPO / "corpus_architect/evidence.py").read_text(encoding="utf-8")
    sqlite_imports = [n for n in ast.walk(ast.parse(ev_src))
                      if (isinstance(n, ast.Import) and any(a.name.split(".")[0] == "sqlite3" for a in n.names))
                      or (isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "sqlite3")]
    check("evidence.py never imports sqlite3 (AST fence)", not sqlite_imports and "import sqlite3" not in ev_src)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "stub_harvester.py").write_text(STUB_SRC, encoding="utf-8", newline="\n")

        # ------------------------------------------ V1 redaction (normal run)
        normal = Case(root, "normal", "REQ-2026-12-19-931")
        cp = normal.run_cli()
        check("V1: normal sealed run exits 0 (pass-to-architect)",
              cp.returncode == 0 and "outcome: pass-to-architect" in cp.stdout, f"rc={cp.returncode} err={cp.stderr[:120]}")
        cfg_path = normal.attempt_dir() / "categories.yaml"
        rec = json.loads((normal.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        check("V1: durable categories.yaml api_key redacted to ''; model/base_url/state_db/output_dir preserved; LF",
              cfg["harvester"]["local_llm"]["api_key"] == ""
              and cfg["harvester"]["local_llm"]["model"] == "probe-model"
              and cfg["harvester"]["local_llm"]["base_url"] == "http://127.0.0.1:1/v1"
              and cfg["harvester"]["state_db"] == f"attempts/{normal.rid}/attempt-1/harvester_state.db"
              and cfg["harvester"]["output_dir"] == f"attempts/{normal.rid}/attempt-1/harvested_datasets"
              and b"\r" not in cfg_path.read_bytes())
        check("V1: distinct secret absent from every file under the request dir after run",
              all(SECRET.encode() not in data for data in snapshot_tree(normal.request_dir).values()))
        rail = json.loads((normal.attempt_dir() / "invocations.json").read_text(encoding="utf-8"))
        harvest_argv = next(r["argv"] for r in rail if r["phase"] == "harvest")
        check("V1: rail/record keep the durable categories.yaml config path (no transient path)",
              rec["generated"]["config"] == f"attempts/{normal.rid}/attempt-1/categories.yaml"
              and harvest_argv[harvest_argv.index("--config") + 1] == rec["generated"]["config"])

        # ------------------------------------------ V1 G1 policy-block redaction
        g1_spec = flow_spec()
        g1_contrib = g1_spec["export_report"]["categories"]["python"]["contributors"][0]
        g1_contrib["verdict"] = "BLOCKED"
        g1_contrib["reason"] = "DECISION_BLOCK"
        g1 = Case(root, "g1block", "REQ-2026-12-19-932", spec=g1_spec)
        snap_yaml = {
            "snapshot_id": "G5-PROBE-POLICY", "scope": "private-internal",
            "approved_by": "owner", "approved_at": "2026-12-19",
            "approval_reference": "g5-probe", "entries": [{
                "dataset_id": "org/a", "category": "python", "revision": "a" * 40,
                "decision": "allow", "reviewer": "owner", "rationale": "probe",
                "evidence_reference": "g5-probe",
            }],
        }
        (g1.dir / "policy.yaml").write_text(yaml.safe_dump(snap_yaml, sort_keys=False), encoding="utf-8")
        cp = g1.run_cli("--license-policy", str(g1.dir / "policy.yaml"))
        check("V1: G1 policy-block path exits 1 bounded and still redacts the durable config",
              cp.returncode == 1 and "license policy blocked finalization" in cp.stderr
              and (g1.attempt_dir() / "categories.yaml").is_file()
              and yaml.safe_load((g1.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
              ["harvester"]["local_llm"]["api_key"] == ""
              and all(SECRET.encode() not in data for data in snapshot_tree(g1.request_dir).values()),
              f"rc={cp.returncode} err={cp.stderr[:110]}")

        # ------------------------------------------ V1 exception + G2 replay/recovery
        exc_case = Case(root, "exception", "REQ-2026-12-19-933")
        saved_cwd = os.getcwd()
        orig_open = loop.runner.open_request
        def boom(*a, **k):
            raise RuntimeError("probe-open-boom")
        loop.runner.open_request = boom
        os.chdir(exc_case.dir)
        raised = None
        try:
            loop.run_attempt(exc_case.request, exc_case.stub,
                             {"model": "probe-model", "base_url": "http://127.0.0.1:1/v1", "api_key": SECRET},
                             lifecycle=False, backoff_s=0.0)
        except Exception as exc:  # noqa: BLE001
            raised = exc
        finally:
            loop.runner.open_request = orig_open
            os.chdir(saved_cwd)
        check("V1: exception path preserves the original exception and redacts the config",
              isinstance(raised, RuntimeError) and "probe-open-boom" in str(raised)
              and yaml.safe_load((exc_case.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
              ["harvester"]["local_llm"]["api_key"] == ""
              and all(SECRET.encode() not in data for data in snapshot_tree(exc_case.request_dir).values()))

        # G2 replay redaction (inject a crash-left key, replay redacts)
        replay = Case(root, "replayredact", "REQ-2026-12-19-934")
        cp = replay.run_cli()
        if cp.returncode == 0:
            rcfg = yaml.safe_load((replay.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
            rcfg["harvester"]["local_llm"]["api_key"] = SECRET
            (replay.attempt_dir() / "categories.yaml").write_text(
                yaml.safe_dump(rcfg, sort_keys=False), encoding="utf-8", newline="\n")
            cp2 = replay.run_cli()
            check("V1: G2 replay of a sealed attempt redacts a crash-left key (zero harvest)",
                  cp2.returncode == 0 and "replay:" in cp2.stdout
                  and yaml.safe_load((replay.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
                  ["harvester"]["local_llm"]["api_key"] == ""
                  and replay.phases().count("harvest") == 1
                  and all(SECRET.encode() not in data for data in snapshot_tree(replay.request_dir).values()),
                  f"rc={cp2.returncode} err={cp2.stderr[:110]}")
        else:
            check("V1: replay redaction setup ran", False, cp.stderr[:120])

        # G2 recovery redaction: delete seal/status/lessons, inject crash-left key, re-run -> recovery
        recov = Case(root, "recoveryredact", "REQ-2026-12-19-935")
        cp = recov.run_cli()
        if cp.returncode == 0:
            (recov.attempt_dir() / "attempt_seal.json").unlink()
            (recov.request_dir / "request_status.json").unlink()
            (recov.request_dir / "lessons_learned.jsonl").unlink()
            rcfg = yaml.safe_load((recov.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
            rcfg["harvester"]["local_llm"]["api_key"] = SECRET
            (recov.attempt_dir() / "categories.yaml").write_text(
                yaml.safe_dump(rcfg, sort_keys=False), encoding="utf-8", newline="\n")
            cp2 = recov.run_cli()
            check("V1: G2 recovery from a valid unsealed record redacts a crash-left key (no re-harvest)",
                  cp2.returncode == 0 and recov.phases().count("harvest") == 1
                  and (recov.attempt_dir() / "attempt_seal.json").is_file()
                  and yaml.safe_load((recov.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
                  ["harvester"]["local_llm"]["api_key"] == ""
                  and all(SECRET.encode() not in data for data in snapshot_tree(recov.request_dir).values()),
                  f"rc={cp2.returncode} err={cp2.stderr[:110]}")
        else:
            check("V1: recovery redaction setup ran", False, cp.stderr[:120])

        # ------------------------------------------ V2/V3 evidence freeze/verify
        cp = normal.evidence_cli("--attempt", "1", "--format", "json")
        res = json.loads(cp.stdout) if cp.returncode == 0 else {}
        ev_view = res.get("results", [{}])[0] if res else {}
        manifest_path = normal.attempt_dir() / "evidence_manifest.json"
        check("V3: evidence freeze CLI exits 0 with exact results view fields",
              cp.returncode == 0 and list(res) == ["results"] and len(res["results"]) == 1
              and ev_view.get("attempt") == 1 and ev_view.get("status") == "frozen"
              and ev_view.get("replayed") is False and ev_view.get("request_id") == normal.rid
              and ev_view.get("manifest_path") == f"attempts/{normal.rid}/attempt-1/evidence_manifest.json"
              and ev_view.get("config_redacted") is True
              and ev_view.get("record_sha256") == sha_file(normal.attempt_dir() / "attempt_record.json")
              and ev_view.get("seal_sha256") == sha_file(normal.attempt_dir() / "attempt_seal.json")
              and isinstance(ev_view.get("artifact_count"), int) and ev_view["artifact_count"] >= 6,
              cp.stderr[:120] or str(ev_view)[:160])
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        arts = manifest.get("artifacts", [])
        by_path = {a["path"]: a for a in arts}
        expected_required = {"attempt-1/attempt_record.json", "attempt-1/attempt_seal.json",
                             "attempt-1/categories.yaml"}
        expected_present = expected_required | {
            "attempt-1/invocations.json", "attempt-1/request.json", "attempt-1/qaqc_protocol.md",
            "attempt-1/harvested_datasets/harvest_manifest.json",
            "attempt-1/harvested_datasets/export_gate_report.json",
            "request_status.json", "lessons_learned.jsonl",
        }
        check("V2: manifest exact keys/pins/inventory sorted; hashes/bytes recomputed; never hashes itself",
              list(manifest) == MANIFEST_KEYS and manifest.get("schema_version") == 1
              and manifest.get("request_id") == normal.rid and manifest.get("attempt") == 1
              and manifest.get("config_redacted") is True and manifest.get("ca_version") == "0.11.0"
              and manifest.get("record_sha256") == sha_file(normal.attempt_dir() / "attempt_record.json")
              and manifest.get("seal_sha256") == sha_file(normal.attempt_dir() / "attempt_seal.json")
              and [a["path"] for a in arts] == sorted(by_path)
              and expected_present <= set(by_path)
              and "attempt-1/evidence_manifest.json" not in by_path
              and all(a == {"path": p, "sha256": sha_file(normal.request_dir / p),
                            "bytes": (normal.request_dir / p).stat().st_size}
                      for p, a in by_path.items())
              and all(SECRET.encode() not in manifest_path.read_bytes() for _ in [0])
              and b"\r" not in manifest_path.read_bytes() and manifest_path.read_bytes().endswith(b"\n"),
              f"missing={sorted(expected_present - set(by_path))} keys={list(manifest)[:3]}")
        # idempotent replay zero-write
        m_bytes = manifest_path.read_bytes()
        m_mtime = manifest_path.stat().st_mtime_ns
        cp = normal.evidence_cli("--attempt", "1", "--format", "json")
        res2 = json.loads(cp.stdout) if cp.returncode == 0 else {}
        check("V2/V3: identical evidence freeze replay is zero-write (replayed true; manifest bytes+mtime unchanged)",
              cp.returncode == 0 and res2["results"][0]["replayed"] is True
              and manifest_path.read_bytes() == m_bytes
              and manifest_path.stat().st_mtime_ns == m_mtime, cp.stderr[:120])
        # verify read-only, no lock creation
        lock = normal.request_dir / ".request.lock"
        if lock.exists():
            lock.unlink()
        snap = snapshot_tree(normal.request_dir)
        cp = normal.evidence_cli("--attempt", "1", "--verify", "--format", "json")
        vres = json.loads(cp.stdout) if cp.returncode == 0 else {}
        check("V3: --verify passes read-only (status verified, no lock/writes)",
              cp.returncode == 0 and vres.get("results", [{}])[0].get("status") == "verified"
              and vres["results"][0].get("replayed") is False
              and snapshot_tree(normal.request_dir) == snap and not lock.exists(), cp.stderr[:120])
        # verify/freeze reject tampered artifact; manifest never overwritten
        req_bytes = (normal.attempt_dir() / "request.json").read_bytes()
        (normal.attempt_dir() / "request.json").write_bytes(req_bytes + b" ")
        cp_v = normal.evidence_cli("--attempt", "1", "--verify")
        cp_f = normal.evidence_cli("--attempt", "1")
        check("V2/V3: tampered recorded artifact -> verify and freeze both bounded errors; manifest unchanged",
              cp_v.returncode == 1 and err_ok(cp_v.stderr)
              and cp_f.returncode == 1 and err_ok(cp_f.stderr)
              and manifest_path.read_bytes() == m_bytes, f"v={cp_v.stderr[:80]!r} f={cp_f.stderr[:80]!r}")
        (normal.attempt_dir() / "request.json").write_bytes(req_bytes)
        # verify after new optional artifact -> stale; freeze refreshes including it
        (normal.attempt_dir() / "license_policy_receipt.json").write_text('{"schema_version": 1}\n', encoding="utf-8")
        cp_stale = normal.evidence_cli("--attempt", "1", "--verify")
        cp_ref = normal.evidence_cli("--attempt", "1", "--format", "json")
        manifest2 = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        check("V2/V3: new optional artifact -> verify stale error; freeze refreshes manifest to include it",
              cp_stale.returncode == 1 and err_ok(cp_stale.stderr)
              and cp_ref.returncode == 0 and json.loads(cp_ref.stdout)["results"][0]["replayed"] is False
              and "attempt-1/license_policy_receipt.json" in {a["path"] for a in manifest2.get("artifacts", [])}
              and normal.evidence_cli("--attempt", "1", "--verify").returncode == 0,
              f"stale={cp_stale.stderr[:80]!r}")
        # manifest never overwritten when corrupt
        corrupt_copy = root / "corrupt_manifest"
        shutil.copytree(normal.dir, corrupt_copy)
        (corrupt_copy / "attempts" / normal.rid / "attempt-1" / "evidence_manifest.json").write_text("{corrupt", encoding="utf-8")
        cp_cm = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1"],
            cwd=str(corrupt_copy), capture_output=True, text=True, env=normal.env, timeout=60)
        check("V2/V3: corrupt manifest -> bounded error, never overwritten",
              cp_cm.returncode == 1 and err_ok(cp_cm.stderr)
              and (corrupt_copy / "attempts" / normal.rid / "attempt-1" / "evidence_manifest.json").read_text(encoding="utf-8") == "{corrupt",
              cp_cm.stderr[:100])
        # CRLF manifest bytes are refused (LF-only fence): verify/freeze, never overwritten
        crlf_copy = root / "crlf_manifest"
        shutil.copytree(normal.dir, crlf_copy)
        crlf_manifest = crlf_copy / "attempts" / normal.rid / "attempt-1" / "evidence_manifest.json"
        crlf_bytes = crlf_manifest.read_bytes().replace(b"\n", b"\r\n")
        crlf_manifest.write_bytes(crlf_bytes)
        cp_cv = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", f"attempts/{normal.rid}",
             "--attempt", "1", "--verify"],
            cwd=str(crlf_copy), capture_output=True, text=True, env=normal.env, timeout=60)
        cp_cf = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", f"attempts/{normal.rid}",
             "--attempt", "1"],
            cwd=str(crlf_copy), capture_output=True, text=True, env=normal.env, timeout=60)
        check("V2/V3: CRLF evidence manifest -> verify and freeze bounded errors, bytes never overwritten",
              cp_cv.returncode == 1 and err_ok(cp_cv.stderr)
              and cp_cf.returncode == 1 and err_ok(cp_cf.stderr)
              and crlf_manifest.read_bytes() == crlf_bytes,
              f"v={cp_cv.stderr[:80]!r} f={cp_cf.stderr[:80]!r}")

        # freeze redacts crash-left secret before hashing
        fred = Case(root, "freezeredact", "REQ-2026-12-19-936")
        cp = fred.run_cli()
        if cp.returncode == 0:
            fcfg = yaml.safe_load((fred.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
            fcfg["harvester"]["local_llm"]["api_key"] = SECRET
            (fred.attempt_dir() / "categories.yaml").write_text(
                yaml.safe_dump(fcfg, sort_keys=False), encoding="utf-8", newline="\n")
            cp = fred.evidence_cli("--attempt", "1", "--format", "json")
            fman = (fred.attempt_dir() / "evidence_manifest.json").read_bytes()
            fman_obj = json.loads(fman.decode("utf-8"))
            cfg_art = next(a for a in fman_obj["artifacts"] if a["path"] == "attempt-1/categories.yaml")
            check("V2: freeze redacts a crash-left live key before hashing; manifest/config carry no secret",
                  cp.returncode == 0
                  and yaml.safe_load((fred.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
                  ["harvester"]["local_llm"]["api_key"] == ""
                  and SECRET.encode() not in fman
                  and cfg_art["sha256"] == sha_file(fred.attempt_dir() / "categories.yaml")
                  and all(SECRET.encode() not in data for data in snapshot_tree(fred.request_dir).values()),
                  cp.stderr[:120])
        else:
            check("V2: freeze redaction setup ran", False, cp.stderr[:120])

        # unsealed / missing-required / corrupt-seal refusals
        bad = Case(root, "unsealed", "REQ-2026-12-19-937")
        bad.attempt_dir().mkdir(parents=True, exist_ok=True)
        cp = bad.evidence_cli("--attempt", "1")
        check("V2: unsealed attempt refused (bounded error, no manifest)",
              cp.returncode == 1 and err_ok(cp.stderr) and "not sealed" in cp.stderr
              and not (bad.attempt_dir() / "evidence_manifest.json").exists(), cp.stderr[:110])
        for label, delete_name in (("categories.yaml", "categories.yaml"), ("attempt_record.json", "attempt_record.json")):
            miss = root / f"missing_{label.replace('.', '_')}"
            shutil.copytree(normal.dir, miss)
            (miss / "attempts" / normal.rid / "attempt-1" / delete_name).unlink()
            cp = subprocess.run(
                [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1"],
                cwd=str(miss), capture_output=True, text=True, env=normal.env, timeout=60)
            check(f"V2: missing required {label} refused (bounded)",
                  cp.returncode == 1 and err_ok(cp.stderr), cp.stderr[:100])
        cseal = root / "corrupt_seal_ptr"
        shutil.copytree(normal.dir, cseal)
        (cseal / "attempts" / normal.rid / "attempt-1" / "attempt_seal.json").write_text("{bad", encoding="utf-8")
        cp = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1"],
            cwd=str(cseal), capture_output=True, text=True, env=normal.env, timeout=60)
        check("V2: corrupt seal refused (bounded)", cp.returncode == 1 and err_ok(cp.stderr), cp.stderr[:100])

        # multi-attempt (--attempt omitted) + none-sealed
        multi = Case(root, "multi", "REQ-2026-12-19-938", nonterminal=True)
        cp1 = multi.run_cli()
        cp2 = multi.run_cli("--attempt", "2", "--actor", "owner", "--authorize-attempt", "second probe")
        cp_ev = multi.evidence_cli("--format", "json")
        cp_ver = multi.evidence_cli("--verify", "--format", "json")
        res_m = json.loads(cp_ev.stdout) if cp_ev.returncode == 0 else {}
        res_v = json.loads(cp_ver.stdout) if cp_ver.returncode == 0 else {}
        check("V3: --attempt omitted freezes/verifies all sealed attempts sorted",
              cp1.returncode == 0 and cp2.returncode == 0 and cp_ev.returncode == 0 and cp_ver.returncode == 0
              and [r["attempt"] for r in res_m.get("results", [])] == [1, 2]
              and [r["status"] for r in res_m.get("results", [])] == ["frozen", "frozen"]
              and [r["attempt"] for r in res_v.get("results", [])] == [1, 2]
              and [r["status"] for r in res_v.get("results", [])] == ["verified", "verified"],
              f"rcs=({cp1.returncode},{cp2.returncode},{cp_ev.returncode}) err={cp_ev.stderr[:100]}")
        none_case = Case(root, "none", "REQ-2026-12-19-939")
        none_case.request_dir.mkdir(parents=True, exist_ok=True)
        cp = none_case.evidence_cli("--format", "json")
        check("V3: no sealed attempts -> bounded error", cp.returncode == 1 and err_ok(cp.stderr), cp.stderr[:100])
        # md output
        cp_md = normal.evidence_cli("--attempt", "1", "--verify")
        check("V3: md output concise + exit 0",
              cp_md.returncode == 0 and "evidence:" in cp_md.stdout and "config_redacted: true" in cp_md.stdout,
              cp_md.stdout[:120])

        # ------------------------------------------ V4/V5 backup + restore
        src_before = snapshot_tree(normal.request_dir, exclude={".request.lock"})
        bundle = normal.dir / "bundle"
        cp = normal.cli("backup", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1",
                        "--out", str(bundle), "--format", "json")
        bkey = json.loads(cp.stdout) if cp.returncode == 0 else {}
        bman_path = bundle / "backup_manifest.json"
        bman = json.loads(bman_path.read_text(encoding="utf-8")) if bman_path.is_file() else {}
        bfiles = sorted(p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file()) if bundle.is_dir() else []
        bmap = {e["path"]: e for e in bman.get("files", [])}

        def output_tree_sha(entries, attempt_name="attempt-1"):
            prefix = f"{attempt_name}/harvested_datasets/"
            lines = sorted(f"{e['path']}\t{e['sha256']}\n" for e in entries if e["path"].startswith(prefix))
            return sha_bytes("".join(lines).encode("utf-8"))

        check("V4: backup exits 0; bundle layout exact; manifest exact 14-key order/sorted files/all pins recomputed",
              cp.returncode == 0 and list(bkey) and bkey.get("bundle") == bundle.as_posix()
              and bkey.get("files_copied") == len(bman.get("files", []))
              and list(bman) == BACKUP_KEYS and bman.get("kind") == "corpus-architect-backup"
              and bman.get("schema_version") == 1 and bman.get("request_id") == normal.rid
              and bman.get("attempt") == 1 and bman.get("ca_version") == "0.11.0"
              and bman.get("harvester_lock_absent") is True
              and bfiles == sorted(list(bmap) + ["backup_manifest.json"])
              and [e["path"] for e in bman.get("files", [])] == sorted(bmap)
              and all(e == {"path": p, "sha256": sha_file(bundle / p), "bytes": (bundle / p).stat().st_size}
                      for p, e in bmap.items())
              and "attempt-1/harvester_state.db" in bmap
              and "attempt-1/harvested_datasets/pyprobe/staging/probe_stage.jsonl" in bmap
              and "attempt-1/evidence_manifest.json" in bmap
              and bman.get("state_db_sha256") == bmap["attempt-1/harvester_state.db"]["sha256"]
              and sha_file(bundle / "attempt-1/harvester_state.db") == bman.get("state_db_sha256")
              and bman.get("evidence_manifest_sha256") == bmap["attempt-1/evidence_manifest.json"]["sha256"]
              and bman.get("output_tree_sha256") == output_tree_sha(bman.get("files", []))
              and bman.get("record_sha256") == sha_file(normal.attempt_dir() / "attempt_record.json")
              and bman.get("seal_sha256") == sha_file(normal.attempt_dir() / "attempt_seal.json")
              and bman.get("payload_sha256") == json.loads((normal.attempt_dir() / "attempt_seal.json").read_text(encoding="utf-8"))["payload_sha256"]
              and bman.get("evidence_manifest_sha256") == bkey.get("evidence_manifest_sha256")
              and bman.get("state_db_sha256") == bkey.get("state_db_sha256")
              and bman.get("output_tree_sha256") == bkey.get("output_tree_sha256")
              and (bundle / "attempt-1/harvester_state.db").read_bytes()
                  == (normal.attempt_dir() / "harvester_state.db").read_bytes()
              and b"\r" not in bman_path.read_bytes() and bman_path.read_bytes().endswith(b"\n"),
              cp.stderr[:140] or str(bkey)[:140])
        src_output = snapshot_tree(normal.attempt_dir() / "harvested_datasets")
        b_output = snapshot_tree(bundle / "attempt-1/harvested_datasets")
        check("V4: bundle output generation + evidence artifacts byte-identical to source; source untouched; no temp leftovers",
              b_output == src_output and all(
                  (bundle / rel).read_bytes() == (normal.request_dir / rel).read_bytes()
                  for rel in bmap if rel.startswith(("attempt-1/", "request_status.json", "lessons_learned.jsonl"))
                  and not rel == "attempt-1/harvester_state.db")
              and snapshot_tree(normal.request_dir, exclude={".request.lock"}) == src_before
              and not list(normal.dir.glob(".ca-backup-*"))
              and all(SECRET.encode() not in data for data in snapshot_tree(bundle).values()),
              f"output_match={b_output == src_output}")

        # restore round trip
        restored = normal.dir / "restored"
        cp = normal.cli("restore", "--backup", str(bundle), "--target", str(restored), "--format", "json")
        rkey = json.loads(cp.stdout) if cp.returncode == 0 else {}
        restored_snap = snapshot_tree(restored) if restored.is_dir() else {}
        expected_restored = {p: (bundle / p).read_bytes() for p in bfiles if p != "backup_manifest.json"}
        check("V5: restore exits 0 with summary; restored files byte-identical to bundle (DB+output+evidence)",
              cp.returncode == 0 and rkey.get("restored") is True and rkey.get("target") == restored.as_posix()
              and rkey.get("files_restored") == len(expected_restored)
              and rkey.get("state_db_sha256") == bman.get("state_db_sha256")
              and rkey.get("output_tree_sha256") == bman.get("output_tree_sha256")
              and rkey.get("evidence_manifest_sha256") == bman.get("evidence_manifest_sha256")
              and restored_snap == expected_restored
              and (restored / "attempt-1/harvester_state.db").read_bytes()
                  == (normal.attempt_dir() / "harvester_state.db").read_bytes()
              and snapshot_tree(restored / "attempt-1/harvested_datasets") == src_output
              and all(SECRET.encode() not in data for data in restored_snap.values())
              and not list(normal.dir.glob(".ca-restore-*")),
              cp.stderr[:140] or str(rkey)[:140])
        cpv = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "evidence", "--request-dir", str(restored),
             "--attempt", "1", "--verify", "--format", "json"],
            cwd=str(normal.dir), capture_output=True, text=True, env=normal.env, timeout=60)
        check("V5: restored target verifies as frozen evidence (evidence --verify rc 0)",
              cpv.returncode == 0 and json.loads(cpv.stdout)["results"][0]["status"] == "verified", cpv.stderr[:120])
        # restore into existing empty target
        empty_target = normal.dir / "empty_restore_target"
        empty_target.mkdir()
        cp = normal.cli("restore", "--backup", str(bundle), "--target", str(empty_target))
        check("V5: restore accepts an existing empty target (md exit 0)",
              cp.returncode == 0 and "restored" in cp.stdout.lower()
              and (empty_target / "attempt-1/harvester_state.db").is_file(), cp.stderr[:120])

        # backup refusals
        noev = Case(root, "noev", "REQ-2026-12-19-940")
        cp = noev.run_cli()
        bno = root / "bundle_noev"
        cp = noev.cli("backup", "--request-dir", f"attempts/{noev.rid}", "--attempt", "1", "--out", str(bno))
        check("V4: backup without frozen evidence refused (bounded, no bundle)",
              cp.returncode == 1 and err_ok(cp.stderr) and "evidence" in cp.stderr and not bno.exists(), cp.stderr[:120])

        # stale evidence (tamper recorded file) -> backup refused; then restore file
        req_b = (normal.attempt_dir() / "request.json").read_bytes()
        (normal.attempt_dir() / "request.json").write_bytes(req_b + b" ")
        bstale = normal.dir / "bundle_stale"
        cp = normal.cli("backup", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1", "--out", str(bstale))
        (normal.attempt_dir() / "request.json").write_bytes(req_b)
        check("V4: backup with stale/tampered evidence refused (bounded, no bundle)",
              cp.returncode == 1 and err_ok(cp.stderr) and not bstale.exists(), cp.stderr[:120])

        # Harvester run lock present -> refused; remove -> ok
        hlock = normal.attempt_dir() / "harvester_state.db.lock"
        hlock.write_text("{}", encoding="utf-8")
        block = normal.dir / "bundle_locked"
        cp = normal.cli("backup", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1", "--out", str(block))
        hlock.unlink()
        check("V4: backup refuses when the Harvester run lock is present (bounded, no bundle)",
              cp.returncode == 1 and err_ok(cp.stderr) and "harvester run lock present" in cp.stderr
              and not block.exists(), cp.stderr[:130])

        # non-empty / file out
        nonempty = normal.dir / "bundle_nonempty"
        nonempty.mkdir()
        (nonempty / "x.txt").write_text("x", encoding="utf-8")
        cp = normal.cli("backup", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1", "--out", str(nonempty))
        check("V4: backup refuses a non-empty --out (bounded, occupant untouched)",
              cp.returncode == 1 and err_ok(cp.stderr) and (nonempty / "x.txt").read_text(encoding="utf-8") == "x",
              cp.stderr[:100])
        file_out = normal.dir / "bundle_file"
        file_out.write_text("f", encoding="utf-8")
        cp = normal.cli("backup", "--request-dir", f"attempts/{normal.rid}", "--attempt", "1", "--out", str(file_out))
        check("V4: backup refuses a file --out (bounded)",
              cp.returncode == 1 and err_ok(cp.stderr) and file_out.read_text(encoding="utf-8") == "f", cp.stderr[:100])

        # request lock held (in-process, small timeout)
        out_locked = normal.dir / "bundle_reqlock"
        with lifecycle.request_lock(normal.request_dir):
            try:
                evidence.backup_command(normal.request_dir, 1, out_locked, lock_timeout_s=0.25)
                lock_refused = False
                lock_msg = "accepted"
            except CorpusArchitectError as exc:
                lock_refused = "request busy" in str(exc) and "\n" not in str(exc)
                lock_msg = str(exc)[:100]
        check("V4: backup while the request lock is held -> bounded request busy (no bundle)",
              lock_refused and not out_locked.exists(), lock_msg)

        # missing DB
        nodb = root / "backup_nodb"
        shutil.copytree(normal.dir, nodb)
        (nodb / "attempts" / normal.rid / "attempt-1" / "harvester_state.db").unlink()
        out_nodb = nodb / "bundle_nodb"
        cp = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "backup", "--request-dir", f"attempts/{normal.rid}",
             "--attempt", "1", "--out", str(out_nodb)],
            cwd=str(nodb), capture_output=True, text=True, env=normal.env, timeout=60)
        check("V4: backup with missing state DB refused (bounded, no bundle)",
              cp.returncode == 1 and err_ok(cp.stderr) and not out_nodb.exists(), cp.stderr[:110])

        # restore refusal matrix
        def restore_refusal(name: str, mutate, *, expect_text: str | None = None) -> None:
            bcopy = root / f"bundle_{name}"
            shutil.copytree(bundle, bcopy)
            mutate(bcopy)
            tgt = root / f"restored_{name}"
            cp = normal.cli("restore", "--backup", str(bcopy), "--target", str(tgt))
            ok = (cp.returncode == 1 and err_ok(cp.stderr) and not tgt.exists()
                  and not list(root.glob(".ca-restore-*")))
            if expect_text:
                ok = ok and expect_text in cp.stderr
            check(f"V5 refuses: {name} (bounded, target untouched/absent, no temp)", ok,
                  f"rc={cp.returncode} err={cp.stderr[:110]!r}")

        restrict = "attempt-1/harvested_datasets/pyprobe/staging/probe_stage.jsonl"
        restore_refusal("tampered output file",
                        lambda b: (b / restrict).write_bytes((b / restrict).read_bytes() + b" "),
                        expect_text="sha256")
        restore_refusal("tampered state DB",
                        lambda b: (b / "attempt-1/harvester_state.db").write_bytes(b"tampered-db"),
                        expect_text="sha256")
        restore_refusal("extra bundle file", lambda b: (b / "extra.txt").write_text("x", encoding="utf-8"),
                        expect_text="extra")
        restore_refusal("missing bundle file",
                        lambda b: (b / "attempt-1/request.json").unlink(), expect_text="missing")
        restore_refusal("corrupt backup manifest",
                        lambda b: (b / "backup_manifest.json").write_text("{bad", encoding="utf-8"))
        restore_refusal("wrong backup kind",
                        lambda b: b.joinpath("backup_manifest.json").write_text(json.dumps(
                            {**json.loads((b / "backup_manifest.json").read_text(encoding="utf-8")), "kind": "other"},
                            indent=2), encoding="utf-8"), expect_text="kind")
        restore_refusal("state_db_sha256 pin mismatch",
                        lambda b: b.joinpath("backup_manifest.json").write_text(json.dumps(
                            {**json.loads((b / "backup_manifest.json").read_text(encoding="utf-8")),
                             "state_db_sha256": "0" * 64}, indent=2), encoding="utf-8"))
        restore_refusal("output_tree_sha256 pin mismatch",
                        lambda b: b.joinpath("backup_manifest.json").write_text(json.dumps(
                            {**json.loads((b / "backup_manifest.json").read_text(encoding="utf-8")),
                             "output_tree_sha256": "0" * 64}, indent=2), encoding="utf-8"))
        restore_refusal("evidence_manifest_sha256 pin mismatch",
                        lambda b: b.joinpath("backup_manifest.json").write_text(json.dumps(
                            {**json.loads((b / "backup_manifest.json").read_text(encoding="utf-8")),
                             "evidence_manifest_sha256": "0" * 64}, indent=2), encoding="utf-8"))
        def _unsafe_path(b):
            d = json.loads((b / "backup_manifest.json").read_text(encoding="utf-8"))
            d["files"][0]["path"] = "../evil.txt"
            (b / "backup_manifest.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
        restore_refusal("unsafe traversal manifest path", _unsafe_path, expect_text="..")
        restore_refusal("CRLF backup manifest",
                        lambda b: (b / "backup_manifest.json").write_bytes(
                            (b / "backup_manifest.json").read_bytes().replace(b"\n", b"\r\n")),
                        expect_text="LF")

        def _crlf_embedded_evidence(b):
            ep = b / "attempt-1/evidence_manifest.json"
            new = ep.read_bytes().replace(b"\n", b"\r\n")
            ep.write_bytes(new)
            sha = sha_bytes(new)
            d = json.loads((b / "backup_manifest.json").read_text(encoding="utf-8"))
            for e in d["files"]:
                if e["path"] == "attempt-1/evidence_manifest.json":
                    e["sha256"] = sha
                    e["bytes"] = len(new)
            d["evidence_manifest_sha256"] = sha
            (b / "backup_manifest.json").write_text(
                json.dumps(d, indent=2) + "\n", encoding="utf-8", newline="\n")
        restore_refusal("CRLF embedded evidence manifest (outer pins consistent)",
                        _crlf_embedded_evidence, expect_text="LF")
        tgt_nonempty = root / "restored_nonempty"
        tgt_nonempty.mkdir()
        (tgt_nonempty / "keep.txt").write_text("k", encoding="utf-8")
        cp = normal.cli("restore", "--backup", str(bundle), "--target", str(tgt_nonempty))
        check("V5 refuses: non-empty target (bounded, occupant untouched)",
              cp.returncode == 1 and err_ok(cp.stderr)
              and (tgt_nonempty / "keep.txt").read_text(encoding="utf-8") == "k"
              and not (tgt_nonempty / "attempt-1").exists(), cp.stderr[:100])
        tgt_file = root / "restored_file"
        tgt_file.write_text("f", encoding="utf-8")
        cp = normal.cli("restore", "--backup", str(bundle), "--target", str(tgt_file))
        check("V5 refuses: file target (bounded)", cp.returncode == 1 and err_ok(cp.stderr), cp.stderr[:100])

        # ------------------------------------------ mutants on copies
        MUTANTS = [
            ("(a) loop redaction skipped", "corpus_architect/loop.py",
             "        redact_config_api_key(attempt_dir / CONFIG_FILENAME)",
             "        pass",
             "test_redaction_normal_run_leaves_durable_config_redacted"),
            ("(b) freeze redaction skipped", "corpus_architect/evidence.py",
             "    configgen.redact_config_api_key(config_path)",
             "    pass",
             "test_freeze_redacts_crash_left_live_key"),
            ("(c) verify skips hash recompute", "corpus_architect/evidence.py",
             '        if len(raw) != artifact["bytes"] or _sha256_bytes(raw) != artifact["sha256"]:',
             "        if False:",
             "test_verify_rejects_a_tampered_artifact"),
            ("(d) freeze skips seal record_sha check", "corpus_architect/evidence.py",
             '    if record_sha256 != seal["record_sha256"]:',
             "    if False:",
             "test_freeze_refuses_corrupt_and_missing_sealed_material"),
            ("(e) restore skips bundle hash verification", "corpus_architect/evidence.py",
             '        if len(raw) != entry["bytes"] or _sha256_bytes(raw) != entry["sha256"]:',
             "        if False:",
             "test_restore_refuses_a_tampered_bundle_file"),
            ("(f) backup ignores Harvester run lock", "corpus_architect/evidence.py",
             "    if harvester_lock.exists():",
             "    if False:",
             "test_backup_refuses_when_the_harvester_run_lock_is_present"),
        ]

        def copy_repo(dest: Path) -> None:
            for name in ("corpus_architect", "tests", "schemas", "docs"):
                shutil.copytree(REPO / name, dest / name)
            shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

        def run_selector(cwd: Path, selector: str) -> tuple[int, str]:
            pr = run([sys.executable, "-m", "pytest", "tests/test_evidence.py", "-q", "-k", selector], cwd=cwd)
            return pr.returncode, (pr.stdout + pr.stderr)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as mtd:
            control = Path(mtd) / "control"
            control.mkdir()
            copy_repo(control)
            control_codes = [run_selector(control, sel)[0] for *_, sel in MUTANTS]
            check("mutants: pristine control passes all six kill tests", all(rc == 0 for rc in control_codes),
                  f"exit codes={control_codes}")
            for label, rel, old, new, selector in MUTANTS:
                dest = Path(mtd) / label.split()[0].strip("()")
                dest.mkdir()
                copy_repo(dest)
                target = dest / rel
                src_text = target.read_text(encoding="utf-8")
                if src_text.count(old) != 1:
                    check(f"mutant {label} killed", False, f"anchor count={src_text.count(old)}")
                    continue
                target.write_text(src_text.replace(old, new, 1), encoding="utf-8")
                pc = run([sys.executable, "-m", "py_compile", str(target)], cwd=dest)
                if pc.returncode != 0:
                    check(f"mutant {label} killed", False, "mutation produced SyntaxError (probe defect)")
                    continue
                rc, out = run_selector(dest, selector)
                check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(),
                      f"rc={rc} selector={selector}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
