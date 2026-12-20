#!/usr/bin/env python
"""Independent executable QA probe for DBF-G5-REMEDIATION (iteration 1).

Run from the CA repo root:
    python qa_qc/reports/DBF-G5-REMEDIATION_iter1_qa_evidence/probe_g5r.py

Covers battery/fences/scope/docs/test integrity, attempt-scoped snapshots
(attempt 1 survives authorized attempt 2: verify, zero-write freeze replay,
backup, restore, preflight), snapshot inventory/tamper/missing, disposition
refresh never rewriting snapshots, restored operational config (paths only
inside target, redaction, LF, not in bundle/manifests, frozen categories
preserved), preflight pass with original workspace removed/read-only/refusal
matrix, restore helper-failure leaves target untouched, eight copy-based
mutants + pristine control. Prints PASS/FAIL per check; exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
BASE = "75c2dea"
SECRET = "G5R-PROBE-SECRET-734217"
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
    "corpus_architect/configgen.py",
    "corpus_architect/evidence.py",
    "docs/OPERATING_EVIDENCE_ROLLBACK.md",
    "pyproject.toml",
    "tests/test_disposition.py",
    "tests/test_evidence.py",
}
NEW_CORE = {"qa_qc/reports/DBF-G5-REMEDIATION_iter1_coder.md"}
PRECIOUS = ("corpus_architect/__init__.py", "corpus_architect/configgen.py",
            "corpus_architect/evidence.py", "docs/OPERATING_EVIDENCE_ROLLBACK.md",
            "pyproject.toml", "tests/test_disposition.py", "tests/test_evidence.py")

STUB_SRC = r'''
import json, os, sqlite3, sys
from pathlib import Path
import yaml

args = sys.argv[1:]
spec = json.loads(Path(os.environ["G5R_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(os.environ["G5R_LOG"])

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

if phase in ("open-request", "clear-request"):
    sys.exit(0)
if phase == "decide-license":
    sys.exit(0)
if phase == "harvest":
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


def request_for(rid: str) -> dict:
    return {
        "request_id": rid, "category": "python", "intent": "g5 remediation probe",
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
        "workspace": {"request_dir": f"attempts/{rid}/attempt-1"},
    }


def flow_spec() -> dict:
    contributors = [{
        "dataset_id": "org/a", "revision": "a" * 40, "category": "python", "rows": 15,
        "views": ["train.jsonl"], "verdict": "ALLOWED", "reason": "POLICY_RESOLVED",
        "state_license": "mit", "state_status": "HARVESTED",
    }]
    report = {
        "schema": 1, "mode": "export-check",
        "categories": {"python": {"views": {}, "view_failures": [],
                                  "contributors": contributors, "blocked": 0}},
        "contributors_total": 1, "contributors_blocked": 0,
        "rows_considered": 15, "view_failures_total": 0,
    }
    manifest = {
        "run": {"generated_at": "2026-12-20T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [{"category": "python", "train_rows": 20, "eval_rows": 5,
                        "duplicates_skipped": 1, "duplicate_sources": {"huggingface": 1, "kaggle": 0},
                        "yield_exhausted": 0, "error_exhausted": 0}],
        "datasets": [{"dataset_id": "org/a", "category": "python", "status": "HARVESTED",
                      "records_saved": 20, "sha": "a" * 40}],
    }
    return {"manifest": manifest, "export_report": report}


class Case:
    def __init__(self, root: Path, name: str, rid: str):
        self.dir = root / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.rid = rid
        self.stub = root / "stub_harvester.py"
        self.request = request_for(rid)
        (self.dir / "spec.json").write_text(json.dumps(flow_spec()), encoding="utf-8")
        self.env = dict(
            os.environ, PYTHONPATH=str(REPO),
            G5R_SPEC=str(self.dir / "spec.json"), G5R_LOG=str(self.dir / "log.jsonl"),
            CA_LLM_MODEL="probe-model", CA_LLM_BASE_URL="http://127.0.0.1:1/v1",
            CA_LLM_API_KEY=SECRET,
        )

    @property
    def request_dir(self) -> Path:
        return self.dir / "attempts" / self.rid

    def attempt_dir(self, n: int = 1) -> Path:
        return self.request_dir / f"attempt-{n}"

    def cli(self, *args: str, cwd: Path | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", *args],
            cwd=str(cwd) if cwd else str(self.dir), capture_output=True, text=True,
            env=self.env, timeout=timeout,
        )

    def run_cli(self, *extra: str) -> subprocess.CompletedProcess:
        req = self.dir / "req.json"
        if not req.exists():
            req.write_text(json.dumps(self.request), encoding="utf-8")
        return self.cli("run", "--request", str(req), "--harvester", str(self.stub), *extra)


def err_ok(stderr: str) -> bool:
    lines = stderr.splitlines()
    return len(lines) == 1 and lines[0].startswith("error:") and len(lines[0]) <= 400


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import configgen, evidence
    from corpus_architect.errors import CorpusArchitectError, EvidenceError

    # ---------------------------------------------- 0 battery/fences/scope/docs
    p = run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=REPO)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed_n = int(tail.split()[0]) if tail.split() and tail.split()[0].isdigit() else 0
    check("battery: full pytest suite green (625 passed, 0 failed/skipped)",
          p.returncode == 0 and passed_n == 625 and "passed" in tail and "failed" not in tail and "skipped" not in tail,
          tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"], cwd=REPO)
    check("battery: pyflakes 0", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"], cwd=REPO)
    check("battery: version 0.12.0", p.returncode == 0 and p.stdout.strip().endswith("0.12.0"), p.stdout.strip())
    check("battery: version literals 0.12.0",
          'version = "0.12.0"' in (REPO / "pyproject.toml").read_text(encoding="utf-8")
          and '__version__ = "0.12.0"' in (REPO / "corpus_architect/__init__.py").read_text(encoding="utf-8"))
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
    docs_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("fences: ONLY docs/OPERATING_EVIDENCE_ROLLBACK.md changed under docs",
          docs_changed == ["docs/OPERATING_EVIDENCE_ROLLBACK.md"], str(docs_changed))
    p = git("diff", BASE, "--name-only", "--", "tests")
    tests_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("test integrity: only tests/test_disposition.py + tests/test_evidence.py changed",
          tests_changed == ["tests/test_disposition.py", "tests/test_evidence.py"], str(tests_changed))
    p = git("diff", BASE, "--", "tests/test_disposition.py")
    added = sorted(ln for ln in p.stdout.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
    removed = sorted(ln for ln in p.stdout.splitlines() if ln.startswith("-") and not ln.startswith("---"))
    check("test integrity: test_disposition.py diff is ONLY 0.11.0 -> 0.12.0 version pin",
          added == sorted(['+    assert __version__ == "0.12.0"',
                           '+    assert declared == "0.12.0" == __version__'])
          and removed == sorted(['-    assert __version__ == "0.11.0"',
                                 '-    assert declared == "0.11.0" == __version__']),
          f"added={added} removed={removed}")
    p = git("status", "--porcelain", "-uall")
    status_lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    modified_wt = sorted(ln[3:] for ln in status_lines if ln[:2].strip() == "M")
    untracked_wt = sorted(ln[3:] for ln in status_lines if ln.startswith("??"))
    untracked_ok = all(
        x in NEW_CORE or x.startswith("qa_qc/reports/DBF-G5-REMEDIATION_")
        for x in untracked_wt
    )
    check("scope: modified set == expected G5R files; untracked only G5R reports/evidence",
          set(modified_wt) == ALLOWED_MODIFIED and untracked_ok,
          f"modified={modified_wt} untracked={untracked_wt}")
    p = git("-C", r"C:\Git\Dataset Harvester", "status", "--porcelain")
    check("fences: Harvester repo clean", not p.stdout.strip(), p.stdout.strip()[:100])
    crs = {}
    for rel in sorted(ALLOWED_MODIFIED) + sorted(NEW_CORE):
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL: CR=0 on every changed/new file", all(v == 0 for v in crs.values()),
          str({k: v for k, v in crs.items() if v}))
    opdoc = (REPO / "docs/OPERATING_EVIDENCE_ROLLBACK.md").read_text(encoding="utf-8").lower()
    check("docs: operating rule covers snapshots, restored operational config, preflight/export-check",
          all(k in opdoc for k in ("evidence_snapshot", "restored_operational_config.yaml",
                                   "preflight_restored_config", "export-check", "evidence only")))
    ev_src = (REPO / "corpus_architect/evidence.py").read_text(encoding="utf-8")
    sqlite_imports = [n for n in ast.walk(ast.parse(ev_src))
                      if (isinstance(n, ast.Import) and any(a.name.split(".")[0] == "sqlite3" for a in n.names))
                      or (isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "sqlite3")]
    check("evidence.py never imports sqlite3 (AST fence)", not sqlite_imports and "sqlite3" not in ev_src)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        (root / "stub_harvester.py").write_text(STUB_SRC, encoding="utf-8", newline="\n")
        c = Case(root, "case", "REQ-2026-12-20-951")
        cp = c.run_cli()
        rec = json.loads((c.attempt_dir() / "attempt_record.json").read_text(encoding="utf-8"))
        check("R1/run: sealed attempt 1 pass-to-architect with nonempty approvals",
              cp.returncode == 0 and rec["outcome"] == "pass-to-architect"
              and bool(rec["verdict"]["approved_datasets"]),
              f"rc={cp.returncode} err={cp.stderr[:120]} approved={rec.get('verdict',{}).get('approved_datasets')}")
        check("R1/run: secret absent from attempt dir after run; api_key redacted",
              all(SECRET.encode() not in d for d in snapshot_tree(c.request_dir).values())
              and yaml.safe_load((c.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))
              ["harvester"]["local_llm"]["api_key"] == "")
        # first freeze: snapshot inventory exact
        cp = c.cli("evidence", "--request-dir", f"attempts/{c.rid}", "--attempt", "1", "--format", "json")
        manifest_path = c.attempt_dir() / "evidence_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        paths = [a["path"] for a in manifest.get("artifacts", [])]
        snap_req = c.attempt_dir() / "evidence_snapshot" / "request_status.json"
        snap_les = c.attempt_dir() / "evidence_snapshot" / "lessons_learned.jsonl"
        check("R1/freeze: snapshot paths listed, root request-level paths absent, hashes match snapshots",
              cp.returncode == 0 and list(manifest) == MANIFEST_KEYS
              and "attempt-1/evidence_snapshot/request_status.json" in paths
              and "attempt-1/evidence_snapshot/lessons_learned.jsonl" in paths
              and "request_status.json" not in paths and "lessons_learned.jsonl" not in paths
              and paths == sorted(paths)
              and snap_req.read_bytes() == (c.request_dir / "request_status.json").read_bytes()
              and snap_les.read_bytes() == (c.request_dir / "lessons_learned.jsonl").read_bytes()
              and {a["path"]: a["sha256"] for a in manifest["artifacts"]}
              ["attempt-1/evidence_snapshot/lessons_learned.jsonl"] == sha_file(snap_les),
              f"rc={cp.returncode} paths={paths} err={cp.stderr[:120]}")
        att1_req = (c.request_dir / "request_status.json").read_bytes()
        att1_les = (c.request_dir / "lessons_learned.jsonl").read_bytes()

        # authorized attempt 2 mutates request-level records
        cp2 = c.run_cli("--attempt", "2", "--actor", "owner", "--authorize-attempt", "remediation probe attempt 2")
        live_req2 = (c.request_dir / "request_status.json").read_bytes()
        live_les2 = (c.request_dir / "lessons_learned.jsonl").read_bytes()
        check("R2/setup: authorized attempt 2 sealed and mutated live request records",
              cp2.returncode == 0 and (c.attempt_dir(2) / "attempt_seal.json").is_file()
              and live_req2 != att1_req and live_les2 != att1_les,
              f"rc={cp2.returncode} err={cp2.stderr[:120]}")
        cp_v1 = c.cli("evidence", "--request-dir", f"attempts/{c.rid}", "--attempt", "1", "--verify", "--format", "json")
        v1 = json.loads(cp_v1.stdout) if cp_v1.returncode == 0 else {}
        check("R2: attempt 1 verify PASSES after attempt 2 (snapshot isolates mutable records)",
              cp_v1.returncode == 0 and v1.get("results", [{}])[0].get("status") == "verified",
              f"rc={cp_v1.returncode} err={cp_v1.stderr[:140]}")
        m_before = manifest_path.read_bytes()
        m_mtime = manifest_path.stat().st_mtime_ns
        s_before = (snap_req.read_bytes(), snap_les.read_bytes())
        s_mtimes = (snap_req.stat().st_mtime_ns, snap_les.stat().st_mtime_ns)
        cp_f1 = c.cli("evidence", "--request-dir", f"attempts/{c.rid}", "--attempt", "1", "--format", "json")
        f1 = json.loads(cp_f1.stdout) if cp_f1.returncode == 0 else {}
        check("R2: attempt 1 freeze replay zero-write (replayed true; manifest+snapshots unchanged)",
              cp_f1.returncode == 0 and f1.get("results", [{}])[0].get("replayed") is True
              and manifest_path.read_bytes() == m_before and manifest_path.stat().st_mtime_ns == m_mtime
              and (snap_req.read_bytes(), snap_les.read_bytes()) == s_before
              and (snap_req.stat().st_mtime_ns, snap_les.stat().st_mtime_ns) == s_mtimes,
              f"rc={cp_f1.returncode} err={cp_f1.stderr[:120]}")
        bundle = c.dir / "bundle"
        cp_b1 = c.cli("backup", "--request-dir", f"attempts/{c.rid}", "--attempt", "1", "--out", str(bundle), "--format", "json")
        bman = json.loads((bundle / "backup_manifest.json").read_text(encoding="utf-8")) if (bundle / "backup_manifest.json").is_file() else {}
        bpaths = {e["path"] for e in bman.get("files", [])}
        check("R2: attempt 1 backup succeeds after attempt 2; bundle snapshots = attempt-1-era bytes; no mutables at root",
              cp_b1.returncode == 0
              and (bundle / "attempt-1/evidence_snapshot/request_status.json").read_bytes() == att1_req
              and (bundle / "attempt-1/evidence_snapshot/lessons_learned.jsonl").read_bytes() == att1_les
              and "attempt-1/evidence_snapshot/lessons_learned.jsonl" in bpaths
              and "lessons_learned.jsonl" not in bpaths and "request_status.json" not in bpaths,
              f"rc={cp_b1.returncode} err={cp_b1.stderr[:140]}")
        # restore attempt 1 and verify
        restored = c.dir / "restored"
        cp_r1 = c.cli("restore", "--backup", str(bundle), "--target", str(restored), "--format", "json")
        rview = json.loads(cp_r1.stdout) if cp_r1.returncode == 0 else {}
        op_cfg = restored / "attempt-1" / "restored_operational_config.yaml"
        op_data = yaml.safe_load(op_cfg.read_text(encoding="utf-8")) if op_cfg.is_file() else {}
        op_h = op_data.get("harvester", {}) if isinstance(op_data, dict) else {}
        target_abs = restored.resolve()
        check("R3: restore succeeds; restores snapshots + frozen evidence; operational config targets restored paths only",
              cp_r1.returncode == 0 and op_cfg.is_file()
              and (restored / "attempt-1/evidence_snapshot/lessons_learned.jsonl").read_bytes() == att1_les
              and (restored / "attempt-1/categories.yaml").read_bytes() == (c.attempt_dir() / "categories.yaml").read_bytes()
              and op_h.get("state_db") == (target_abs / "attempt-1" / "harvester_state.db").as_posix()
              and op_h.get("output_dir") == (target_abs / "attempt-1" / "harvested_datasets").as_posix()
              and c.rid not in op_h.get("state_db", "") and "attempts" not in op_h.get("state_db", "")
              and op_h.get("local_llm", {}).get("api_key") == ""
              and op_h.get("local_llm", {}).get("model") == "probe-model"
              and op_data.get("categories") == yaml.safe_load((c.attempt_dir() / "categories.yaml").read_text(encoding="utf-8"))["categories"]
              and b"\r" not in op_cfg.read_bytes()
              and rview.get("operational_config") == op_cfg.resolve().as_posix()
              and rview.get("operational_state_db") == op_h.get("state_db")
              and rview.get("operational_output_dir") == op_h.get("output_dir"),
              f"rc={cp_r1.returncode} err={cp_r1.stderr[:140]}")
        frozen_cats = yaml.safe_load((restored / "attempt-1/categories.yaml").read_text(encoding="utf-8"))
        ev_manifest = json.loads((restored / "attempt-1/evidence_manifest.json").read_text(encoding="utf-8"))
        bfiles = {e["path"] for e in bman.get("files", [])}
        check("R3: frozen categories remains evidence (original paths); op config not in bundle/manifest",
              "restored_operational_config.yaml" not in {p.name for p in bundle.rglob("*")}
              and not any("restored_operational_config.yaml" in p for p in bpaths)
              and all("restored_operational_config.yaml" not in a["path"] for a in ev_manifest.get("artifacts", []))
              and frozen_cats["harvester"]["state_db"].endswith(f"attempts/{c.rid}/attempt-1/harvester_state.db")
              and "restored_operational_config.yaml" not in bfiles)
        cp_rv = c.cli("evidence", "--request-dir", str(restored), "--attempt", "1", "--verify", "--format", "json")
        check("R3: restored frozen evidence verifies in place (extra op config ignored)",
              cp_rv.returncode == 0 and json.loads(cp_rv.stdout)["results"][0]["status"] == "verified",
              cp_rv.stderr[:120])
        # preflight exact fields + read-only + original removed
        before_pref = snapshot_tree(restored)
        lock_pref = restored / ".request.lock"
        try:
            pf = evidence.preflight_restored_config(restored, 1)
            pf_ok = (list(pf) == ["attempt", "operational_config", "state_db", "output_dir", "inside_target", "api_key_redacted"]
                     and pf["attempt"] == 1 and pf["inside_target"] is True and pf["api_key_redacted"] is True
                     and pf["state_db"] == op_h.get("state_db") and pf["output_dir"] == op_h.get("output_dir"))
            pf_err = ""
        except Exception as exc:  # noqa: BLE001
            pf_ok = False
            pf_err = str(exc)[:120]
        check("R4: preflight passes with exact fields, read-only, lock-free",
              pf_ok and snapshot_tree(restored) == before_pref and not lock_pref.exists(), pf_err)
        moved = c.dir / "original_moved"
        c.request_dir.rename(moved)
        try:
            pf2 = evidence.preflight_restored_config(restored, 1)
            pf2_ok = pf2["inside_target"] is True
            pf2_err = ""
        except Exception as exc:  # noqa: BLE001
            pf2_ok = False
            pf2_err = str(exc)[:120]
        finally:
            moved.rename(c.request_dir)
        check("R4: preflight passes with the ORIGINAL workspace renamed/unavailable",
              pf2_ok, pf2_err)
        # attempt 2 freeze works with its own snapshot distinct from attempt 1
        cp_f2 = c.cli("evidence", "--request-dir", f"attempts/{c.rid}", "--attempt", "2", "--format", "json")
        snap2 = c.attempt_dir(2) / "evidence_snapshot" / "lessons_learned.jsonl"
        check("R2: attempt 2 freeze works with its own snapshot (post-attempt2 bytes)",
              cp_f2.returncode == 0 and snap2.is_file() and snap2.read_bytes() == live_les2
              and snap2.read_bytes() != att1_les,
              f"rc={cp_f2.returncode} err={cp_f2.stderr[:120]}")
        # disposition refresh never rewrites snapshots
        cp_d = c.cli("decide", "--request-dir", f"attempts/{c.rid}", "--attempt", "1",
                     "--decision", "submit", "--actor", "architect-probe")
        snap_before_dec = (snap_req.read_bytes(), snap_les.read_bytes())
        snap_mt = (snap_req.stat().st_mtime_ns, snap_les.stat().st_mtime_ns)
        cp_fr = c.cli("evidence", "--request-dir", f"attempts/{c.rid}", "--attempt", "1", "--format", "json")
        man_dec = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        dec_paths = {a["path"] for a in man_dec.get("artifacts", [])}
        check("R1: disposition refresh adds decision/ack/envelope, never rewrites snapshots",
              cp_d.returncode == 0 and cp_fr.returncode == 0
              and (snap_req.read_bytes(), snap_les.read_bytes()) == snap_before_dec
              and (snap_req.stat().st_mtime_ns, snap_les.stat().st_mtime_ns) == snap_mt
              and "attempt-1/architect_decision.json" in dec_paths
              and "attempt-1/architect_decision.ack.json" in dec_paths
              and f"dispositions/DISP-{c.rid}-attempt-1.json" in dec_paths
              and "attempt-1/evidence_snapshot/lessons_learned.jsonl" in dec_paths,
              f"dec_rc={cp_d.returncode} ref_rc={cp_fr.returncode} err={cp_d.stderr[:120]} {cp_fr.stderr[:120]}")

        # snapshot tamper/missing refused (copy)
        tam = root / "tamper"
        shutil.copytree(c.dir, tam)
        t_req = tam / "attempts" / c.rid / "attempt-1" / "evidence_snapshot" / "lessons_learned.jsonl"
        t_req.write_bytes(t_req.read_bytes() + b" ")
        cp_tv = subprocess.run([sys.executable, "-m", "corpus_architect", "evidence", "--request-dir",
                                f"attempts/{c.rid}", "--attempt", "1", "--verify"],
                               cwd=str(tam), capture_output=True, text=True, env=c.env, timeout=60)
        cp_tf = subprocess.run([sys.executable, "-m", "corpus_architect", "evidence", "--request-dir",
                                f"attempts/{c.rid}", "--attempt", "1"],
                               cwd=str(tam), capture_output=True, text=True, env=c.env, timeout=60)
        check("R1: tampered snapshot refused by verify and freeze (bounded)",
              cp_tv.returncode == 1 and err_ok(cp_tv.stderr)
              and cp_tf.returncode == 1 and err_ok(cp_tf.stderr),
              f"v={cp_tv.stderr[:80]!r} f={cp_tf.stderr[:80]!r}")
        miss = root / "missing_snap"
        shutil.copytree(c.dir, miss)
        (miss / "attempts" / c.rid / "attempt-1" / "evidence_snapshot" / "lessons_learned.jsonl").unlink()
        cp_mv = subprocess.run([sys.executable, "-m", "corpus_architect", "evidence", "--request-dir",
                                f"attempts/{c.rid}", "--attempt", "1", "--verify"],
                               cwd=str(miss), capture_output=True, text=True, env=c.env, timeout=60)
        check("R1: missing snapshot refused by verify (bounded)",
              cp_mv.returncode == 1 and err_ok(cp_mv.stderr), cp_mv.stderr[:100])

        # preflight refusal matrix
        def preflight_variant(name: str, mutate) -> bool:
            t = root / f"pf_{name}"
            shutil.copytree(restored, t)
            mutate(t)
            try:
                evidence.preflight_restored_config(t, 1)
                return False
            except EvidenceError as exc:
                msg = str(exc)
                return "\n" not in msg and len(msg) <= 400

        def _set_harvester(t: Path, **changes):
            p = t / "attempt-1/restored_operational_config.yaml"
            d = yaml.safe_load(p.read_text(encoding="utf-8"))
            d["harvester"].update(changes)
            p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8", newline="\n")

        variants = {
            "outside_target": lambda t: _set_harvester(
                t, state_db=(t.parent / "outside.db").as_posix()),
            "live_key": lambda t: _set_harvester(
                t, local_llm={"model": "m", "base_url": "http://u", "api_key": SECRET}),
            "missing_db": lambda t: _set_harvester(
                t, state_db=(t / "attempt-1/missing.db").resolve().as_posix()),
            "missing_output": lambda t: _set_harvester(
                t, output_dir=(t / "attempt-1/missing_out").resolve().as_posix()),
            "relative_path": lambda t: _set_harvester(t, state_db="attempt-1/harvester_state.db"),
            "bad_yaml": lambda t: (t / "attempt-1/restored_operational_config.yaml").write_text(
                "harvester: [unclosed\n", encoding="utf-8"),
            "missing_config": lambda t: (t / "attempt-1/restored_operational_config.yaml").unlink(),
            "tampered_evidence": lambda t: (t / "attempt-1/request.json").write_bytes(b"{}\n"),
        }
        refused = {name: preflight_variant(name, mut) for name, mut in variants.items()}
        check("R4: preflight refusal matrix bounded (8 cases)",
              all(refused.values()), str({k: v for k, v in refused.items() if not v}))

        # helper failure during restore staging leaves target untouched
        orig = configgen.write_restored_operational_config

        def _boom(*a, **k):
            raise CorpusArchitectError("probe-induced operational config failure")

        target_fail = c.dir / "restore_should_fail"
        configgen.write_restored_operational_config = _boom
        try:
            try:
                evidence.restore_command(bundle, target_fail)
                raised = False
            except EvidenceError:
                raised = True
        finally:
            configgen.write_restored_operational_config = orig
        check("R3: operational-config failure during staging leaves target absent and no temp",
              raised and not target_fail.exists() and not list(c.dir.glob(".ca-restore-*")))

        # restore JSON files_restored count excludes generated op config
        n_bundle = len([p for p in bundle.rglob("*") if p.is_file()]) - 1  # minus backup_manifest
        check("R3: files_restored counts bundle files excl. backup manifest; target has op config extra",
              rview.get("files_restored") == n_bundle
              and len([p for p in restored.rglob("*") if p.is_file()]) == n_bundle + 1)

        # ------------------------------------------ mutants on copies
        MUTANTS = [
            ("(a) loop redaction skipped", "corpus_architect/loop.py",
             "        redact_config_api_key(attempt_dir / CONFIG_FILENAME)\n    except Exception:",
             "        False  # mutant (a): loop redaction skipped\n    except Exception:",
             "test_redaction_normal_run_leaves_durable_config_redacted"),
            ("(b) freeze redaction skipped", "corpus_architect/evidence.py",
             "        configgen.redact_config_api_key(config_path)\n    except CorpusArchitectError as exc:",
             "        pass  # mutant (b): freeze skips redaction\n    except CorpusArchitectError as exc:",
             "test_freeze_redacts_crash_left_live_key"),
            ("(c) verify skips hash recompute", "corpus_architect/evidence.py",
             '    for artifact in manifest["artifacts"]:\n'
             '        path = request_dir / artifact["path"]\n'
             "        if not path.is_file():\n"
             "            raise _error(f\"evidence artifact is missing: {artifact['path']}\")",
             '    return  # mutant (c): verify trusts the manifest without recomputing hashes\n'
             '    for artifact in manifest["artifacts"]:\n'
             '        path = request_dir / artifact["path"]\n'
             "        if not path.is_file():\n"
             "            raise _error(f\"evidence artifact is missing: {artifact['path']}\")",
             "test_verify_rejects_a_tampered_artifact"),
            ("(d) freeze skips seal integrity", "corpus_architect/evidence.py",
             '    if seal is None:\n'
             "        raise _error(\n"
             '            f"attempt is not sealed: {lifecycle.seal_path(attempt_dir).as_posix()} is absent; "',
             '    if False:  # mutant (d): sealed-integrity check skipped\n'
             "        raise _error(\n"
             '            f"attempt is not sealed: {lifecycle.seal_path(attempt_dir).as_posix()} is absent; "',
             "test_freeze_unsealed_attempt_refused"),
            ("(e) restore skips hash verification", "corpus_architect/evidence.py",
             '        if len(raw) != entry["bytes"] or _sha256_bytes(raw) != entry["sha256"]:\n'
             "            raise _error(\n"
             '                f"bundle file {entry[\'path\']} does not match its recorded sha256/bytes; "\n'
             '                "restore refused"\n'
             "            )",
             '        if False:  # mutant (e): restore skips bundle hash verification\n'
             '            raise _error("bundle file hash mismatch")',
             "test_restore_refuses_a_tampered_bundle_file"),
            ("(f) backup ignores Harvester lock", "corpus_architect/evidence.py",
             "    if harvester_lock.exists():\n"
             "        raise _error(\n"
             '            f"harvester run lock present; stop the harvester before backup: {harvester_lock.as_posix()}"\n'
             "        )",
             "    if False:  # mutant (f): backup ignores the Harvester run lock\n"
             '        raise _error("harvester run lock present")',
             "test_backup_refuses_when_the_harvester_run_lock_is_present"),
            ("(g) snapshot capture disabled / live request records used", "corpus_architect/evidence.py",
             "    snapshot_dir = attempt_dir / SNAPSHOT_DIRNAME\n"
             "    for name in REQUEST_LEVEL_ARTIFACTS:\n"
             "        source = request_dir / name\n"
             "        if not source.is_file():\n"
             "            continue\n"
             "        target = snapshot_dir / name\n"
             "        if target.exists():\n"
             "            continue\n",
             "    return  # mutant (g): snapshot capture disabled (live request records used)\n"
             "    snapshot_dir = attempt_dir / SNAPSHOT_DIRNAME\n"
             "    for name in REQUEST_LEVEL_ARTIFACTS:\n"
             "        source = request_dir / name\n"
             "        if not source.is_file():\n"
             "            continue\n"
             "        target = snapshot_dir / name\n"
             "        if target.exists():\n"
             "            continue\n",
             "test_attempt1_evidence_survives_authorized_attempt2"),
            ("(h) restored config paths not rewritten", "corpus_architect/configgen.py",
             '    harvester["state_db"] = Path(state_db).as_posix()\n'
             '    harvester["output_dir"] = Path(output_dir).as_posix()\n',
             '    pass  # mutant (h): restored config paths not rewritten to the restored target\n',
             "test_restore_generates_the_operational_config"),
        ]

        def copy_repo(dest: Path) -> None:
            for name in ("corpus_architect", "tests", "schemas", "docs"):
                shutil.copytree(REPO / name, dest / name, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

        def run_selector(cwd: Path, selector: str) -> tuple[int, str]:
            pr = run([sys.executable, "-m", "pytest", "tests/test_evidence.py", "-q", "-x", "-k", selector], cwd=cwd)
            return pr.returncode, (pr.stdout + pr.stderr)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as mtd:
            control = Path(mtd) / "control"
            control.mkdir()
            copy_repo(control)
            control_codes = [run_selector(control, sel)[0] for *_, sel in MUTANTS]
            check("mutants: pristine control passes all eight kill tests", all(rc == 0 for rc in control_codes),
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
                target.write_text(src_text.replace(old, new, 1), encoding="utf-8", newline="\n")
                pc = run([sys.executable, "-m", "py_compile", str(target)], cwd=dest)
                if pc.returncode != 0:
                    check(f"mutant {label} killed", False, "mutation produced SyntaxError (probe defect)")
                    continue
                rc, out = run_selector(dest, selector)
                check(f"mutant {label} killed", rc != 0 and "failed" in out.lower(),
                      f"rc={rc} selector={selector}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
