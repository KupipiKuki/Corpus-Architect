#!/usr/bin/env python
"""Independent executable QA probe for DBF-G2-LIFECYCLE (iteration 1).

Run from the CA repo root:
    python qa_qc/reports/DBF-G2-LIFECYCLE_iter1_qa_evidence/probe_g2.py

Self-contained: drives the production CLI/loop against a stub Harvester script
(no real Harvester needed). Covers battery/fences/test integrity/docs, L1-L3
validation + canonicalization + exclusive seal, L4 replay (incl. write-freedom
across a >1s gap) / conflict / corruption / recovery / incomplete re-run /
authorization+reopen / lock serialization + timeout + crash release, L5
idempotent tail, L6 status/abandon, L7 reconcile/adopt-legacy/close-local-
markers via the supported CLI only, strict-type validation (bool/float ints),
the seven copy-based mutants a-g + pristine control. Prints PASS/FAIL per check;
exits 0 only if all pass.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "b2f0016"
CHANGED_TRACKED = [
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/errors.py",
    "corpus_architect/license_policy.py",
    "corpus_architect/loop.py",
    "docs/CONTRACT.md",
    "docs/DESIGN_CLI_WRAPPER_V1.md",
    "docs/HARVEST_HANDOFF.md",
    "pyproject.toml",
    "tests/test_cli_wrapper.py",
]
NEW_FILES = [
    "corpus_architect/lifecycle.py",
    "tests/test_lifecycle.py",
]
DOCS = ["docs/DESIGN_CLI_WRAPPER_V1.md", "docs/CONTRACT.md", "docs/HARVEST_HANDOFF.md"]
FENCED = ["schemas", "tests/fixtures", "README.md", "LICENSE", ".gitattributes", ".gitignore"]
REV_A = "a" * 40

STUB_SRC = r'''
import json, os, sys, time
from pathlib import Path
import yaml

args = sys.argv[1:]
spec = json.loads(Path(os.environ["G2_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(os.environ["G2_LOG"])
state_path = log_path.parent / "stub_state.json"

def flag(name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None

cfg = flag("--config")
cfg_abs = str(Path(cfg).resolve()) if cfg else None
cfg_name = Path(cfg_abs).parent.name if cfg_abs else None

if "--list-requests" in args:
    phase = "list-requests"
elif flag("--open-request") is not None:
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
    fh.write(json.dumps({"phase": phase, "argv": args, "config": cfg_abs,
                         "config_name": cfg_name}) + "\n")

def load_state():
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_state(st):
    tmp = state_path.with_name(state_path.name + ".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    os.replace(tmp, state_path)

out_dir = None
if cfg:
    c = yaml.safe_load(Path(cfg).read_text(encoding="utf-8"))
    out_dir = Path(c["harvester"]["output_dir"])

if phase == "open-request":
    rid = flag("--open-request")
    st = load_state()
    st[cfg_abs] = {"request_id": rid, "open": True, "opened_at": "2026-12-17T00:00:00Z"}
    save_state(st)
    sys.exit(spec.get("open_exit", 0))

if phase == "clear-request":
    rid = flag("--clear-request")
    rc = spec.get("clear_exit_by_name", {}).get(cfg_name, spec.get("clear_exit", 0))
    st = load_state()
    if rc == 0:
        st[cfg_abs] = {"request_id": rid, "open": False}
    save_state(st)
    sys.exit(rc)

if phase == "list-requests":
    rc = spec.get("list_exit", 0)
    if rc != 0:
        sys.stderr.write("stub list-requests failure\n")
        sys.exit(rc)
    st = load_state().get(cfg_abs)
    if st and st.get("open"):
        sys.stdout.write("OPEN REQUESTS (1):\nREQUEST %s opened_at=%s\n"
                         % (st["request_id"], st.get("opened_at", "2026-12-17T00:00:00Z")))
    else:
        sys.stdout.write("No open request tombstones - the harvester holds no open requests.\n")
    sys.exit(0)

if phase == "harvest":
    if spec.get("sleep_s"):
        time.sleep(spec["sleep_s"])
    rc = spec.get("harvest_exit", 0)
    if rc != 0:
        sys.exit(rc)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "harvest_manifest.json").write_text(json.dumps(spec["manifest"]), encoding="utf-8")
    staging = out_dir / "python" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "s.jsonl").write_text("{}\n", encoding="utf-8")
    sys.exit(0)

if phase == "export-check":
    report = json.loads(json.dumps(spec["export_report"]))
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


def run(argv: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True, env=env)


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args], cwd=REPO)


def contributor(dataset_id: str = "org/a", rows: int = 15) -> dict:
    return {
        "dataset_id": dataset_id, "revision": REV_A, "category": "python",
        "rows": rows, "views": ["train.jsonl"], "verdict": "REVIEW",
        "reason": "LICENSE_MISSING", "state_license": None, "state_status": "HARVESTED",
    }


def flow_spec(contributors: list[dict] | None = None, **extra) -> dict:
    contributors = contributors or [contributor()]
    total = sum(c["rows"] for c in contributors)
    report = {
        "schema": 1, "mode": "export-check",
        "categories": {"python": {
            "views": {}, "view_failures": [], "contributors": contributors,
            "blocked": 0,
        }},
        "contributors_total": len(contributors), "contributors_blocked": 0,
        "rows_considered": total, "view_failures_total": 0,
    }
    manifest = {
        "run": {"generated_at": "2026-12-17T00:00:00+00:00", "mode": "harvest", "categories_failed": 0},
        "categories": [{
            "category": "python", "train_rows": total, "eval_rows": 5, "duplicates_skipped": 1,
            "duplicate_sources": {"huggingface": 1, "kaggle": 0},
            "yield_exhausted": 0, "error_exhausted": 0,
        }],
        "datasets": [
            {"dataset_id": c["dataset_id"], "category": "python", "status": "HARVESTED",
             "records_saved": c["rows"], "sha": c["revision"]}
            for c in contributors
        ],
    }
    spec = {"manifest": manifest, "export_report": report, "decide_exit": 0}
    spec.update(extra)
    return spec


def request_for(rid: str, nonterminal: bool = False) -> dict:
    return {
        "request_id": rid, "category": "python", "intent": "g2 lifecycle probe",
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


class Case:
    def __init__(self, root: Path, name: str, rid: str, spec: dict | None = None,
                 nonterminal: bool = False):
        self.dir = root / name
        self.dir.mkdir()
        self.rid = rid
        self.stub = root / "stub_harvester.py"
        self.request = request_for(rid, nonterminal=nonterminal)
        self.spec = spec or flow_spec()
        (self.dir / "spec.json").write_text(json.dumps(self.spec), encoding="utf-8")
        self.env = dict(
            os.environ, PYTHONPATH=str(REPO),
            G2_SPEC=str(self.dir / "spec.json"), G2_LOG=str(self.dir / "log.jsonl"),
            CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
            CA_LLM_API_KEY="env-key",
        )

    @property
    def request_dir(self) -> Path:
        return self.dir / "attempts" / self.rid

    def attempt_dir(self, n: int = 1) -> Path:
        return self.request_dir / f"attempt-{n}"

    def write_request(self, name: str = "req.json", request: dict | None = None) -> Path:
        path = self.dir / name
        path.write_text(json.dumps(request or self.request), encoding="utf-8")
        return path

    def cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", *args],
            cwd=str(self.dir), capture_output=True, text=True, env=self.env, timeout=timeout,
        )

    def run_cli(self, *extra: str, request_file: Path | None = None) -> subprocess.CompletedProcess:
        req = request_file or self.write_request()
        return self.cli("run", "--request", str(req), "--harvester", str(self.stub), *extra)

    def log_entries(self) -> list[dict]:
        p = self.dir / "log.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def phases(self, only: str | None = None) -> list[str]:
        entries = self.log_entries()
        if only is not None:
            entries = [e for e in entries if e["phase"] == only]
        return [e["phase"] for e in entries]

    def status(self) -> dict:
        return json.loads((self.request_dir / "request_status.json").read_text(encoding="utf-8"))

    def seal(self, n: int = 1) -> dict:
        return json.loads((self.attempt_dir(n) / "attempt_seal.json").read_text(encoding="utf-8"))

    def record(self, n: int = 1) -> dict:
        return json.loads((self.attempt_dir(n) / "attempt_record.json").read_text(encoding="utf-8"))

    def lessons(self) -> list[dict]:
        p = self.request_dir / "lessons_learned.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def rail(self, n: int = 1) -> list[dict]:
        return json.loads((self.attempt_dir(n) / "invocations.json").read_text(encoding="utf-8"))

    def receipt(self) -> dict:
        return json.loads((self.request_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))


def expected_payload_sha(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dir_snapshot(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    return {p.relative_to(path).as_posix(): sha256_file(p) for p in sorted(path.rglob("*")) if p.is_file()}


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import __version__, lifecycle, loop
    from corpus_architect.errors import CorpusArchitectError, LifecycleError

    # ---------------------------------------------- 0 battery / fences / docs
    p = run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=REPO)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed_n = int(tail.split()[0]) if tail.split() and tail.split()[0].isdigit() else 0
    check("battery: pytest suite passes (>=445, no failures)",
          p.returncode == 0 and passed_n >= 445 and "failed" not in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"], cwd=REPO)
    check("battery: pyflakes 0", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"], cwd=REPO)
    check("battery: version 0.9.0", p.returncode == 0 and p.stdout.strip().endswith("0.9.0"), p.stdout.strip())
    check("battery: version literals + drift pin", __version__ == "0.9.0")
    p = run([sys.executable, "-c",
             "import json,jsonschema;[jsonschema.Draft202012Validator.check_schema(json.load(open(f,encoding='utf-8')))"
             " for f in ['schemas/harvest_request.schema.json','schemas/attempt_record.schema.json']];print('ok')"],
            cwd=REPO)
    check("battery: both schemas compile", p.returncode == 0 and p.stdout.strip() == "ok")
    p = git("diff", BASE, "--", *FENCED)
    check("fences: schemas/fixtures/README/LICENSE byte-identical vs base", p.returncode == 0 and not p.stdout.strip(),
          p.stdout.strip()[:120])
    p = git("diff", BASE, "--name-only", "--", "docs")
    docs_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("fences: ONLY the three named docs changed", docs_changed == sorted(DOCS), str(docs_changed))
    p = git("diff", BASE, "--name-only")
    tracked_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    core_changed = sorted(ln for ln in tracked_changed if not ln.startswith(("handoffs/", "qa_qc/")))
    evidence_changed = [ln for ln in tracked_changed if ln.startswith(("handoffs/", "qa_qc/"))]
    check("scope: code/docs/tests changed set == expected; only G2 evidence under handoffs/qa_qc",
          core_changed == sorted(CHANGED_TRACKED + NEW_FILES)
          and all(ln.startswith(("handoffs/DBF-G2-LIFECYCLE_", "qa_qc/reports/DBF-G2-LIFECYCLE_"))
                  for ln in evidence_changed),
          f"core={core_changed} evidence={evidence_changed}")
    check("scope: new files present (lifecycle.py, test_lifecycle.py)",
          all((REPO / rel).is_file() for rel in NEW_FILES))
    p = git("-C", r"C:\Git\Dataset Harvester", "status", "--porcelain")
    check("fences: Harvester repo clean", not p.stdout.strip(), p.stdout.strip()[:100])
    crs = {}
    for rel in CHANGED_TRACKED + NEW_FILES + ["qa_qc/reports/DBF-G2-LIFECYCLE_iter1_coder.md"]:
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL: CR=0 on every changed/new file", all(v == 0 for v in crs.values()),
          str({k: v for k, v in crs.items() if v}))
    # docs content: attempt-local language present, stale sentence gone
    all_docs = "\n".join(f.read_text(encoding="utf-8") for f in (REPO / "docs").rglob("*.md"))
    check("docs: stale 'stays open across attempts' sentence removed",
          "stays open across attempts" not in all_docs)
    ok_docs = True
    for rel in DOCS:
        text = (REPO / rel).read_text(encoding="utf-8").lower()
        if not (("attempt-local" in text or "per-attempt" in text or "local marker" in text or "local request marker" in text)
                and ("request_status.json" in text or "request-level status" in text or "request-level lifecycle" in text
                     or "authoritative request-level" in text)):
            ok_docs = False
    check("docs: each of the three docs states attempt-local marker + CA owns request-level status", ok_docs)
    # test integrity: no existing test function changed/removed
    def test_funcs(src: str) -> dict[str, str]:
        tree = ast.parse(src)
        return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}
    base_src = subprocess.run(["git", "show", f"{BASE}:tests/test_cli_wrapper.py"], cwd=str(REPO),
                              capture_output=True).stdout.decode("utf-8")
    cur_src = (REPO / "tests/test_cli_wrapper.py").read_text(encoding="utf-8")
    bf, cf = test_funcs(base_src), test_funcs(cur_src)
    removed = sorted(set(bf) - set(cf))
    changed = sorted(n for n in set(bf) & set(cf) if bf[n] != cf[n])
    check("test integrity: no existing test_cli_wrapper test removed/changed", not removed and not changed,
          f"removed={removed} changed={changed}")
    p = git("diff", BASE, "--name-only", "--", "tests")
    test_changed = sorted(ln for ln in p.stdout.splitlines() if ln.strip())
    check("test integrity: only tests/test_cli_wrapper.py modified (+ new test_lifecycle.py)",
          test_changed == ["tests/test_cli_wrapper.py", "tests/test_lifecycle.py"]
          and git("cat-file", "-e", f"{BASE}:tests/test_lifecycle.py").returncode != 0,
          str(test_changed))
    # sqlite fence in lifecycle.py / loop.py
    life_src = (REPO / "corpus_architect/lifecycle.py").read_text(encoding="utf-8")
    loop_src = (REPO / "corpus_architect/loop.py").read_text(encoding="utf-8")
    def imports_sqlite(src: str) -> bool:
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "sqlite3" for a in node.names):
                return True
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "sqlite3":
                return True
        return False
    check("L7: lifecycle.py/loop.py never import sqlite3 nor reference sqlite3/db paths in code",
          not imports_sqlite(life_src) and not imports_sqlite(loop_src)
          and "sqlite3" not in life_src.lower() and "sqlite3" not in loop_src.lower()
          and "harvester_state.db" not in life_src and ".db" not in life_src)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "stub_harvester.py").write_text(STUB_SRC, encoding="utf-8", newline="\n")
        llm = {"model": "env-model", "base_url": "http://127.0.0.1:9/v1", "api_key": "env-key"}

        # --------------------------------- L1/L2/L3 direct unit checks
        base_status = lifecycle.new_status("REQ-G2-UNIT", "python", "2026-12-17T00:00:00Z")
        unit_dir = root / "unit_status"
        unit_dir.mkdir()
        lifecycle.write_status(unit_dir, base_status)
        raw = (unit_dir / "request_status.json").read_bytes()
        check("L1: write_status writes UTF-8/LF atomic JSON (no CR, ends newline)",
              b"\r" not in raw and raw.endswith(b"\n") and json.loads(raw)["schema_version"] == 1)
        check("L1: new_status shape exact", set(base_status) == {
            "schema_version", "request_id", "category", "status", "opened_at", "updated_at",
            "closed_at", "close_reason", "closed_by_attempt", "closed_by_actor", "close_note",
            "attempts", "authorizations", "history"}, str(sorted(base_status)))

        def expect_status_bad(label: str, mutate) -> None:
            d = copy.deepcopy(base_status)
            mutate(d)
            (unit_dir / "request_status.json").write_text(json.dumps(d), encoding="utf-8")
            try:
                lifecycle.load_status(unit_dir)
                check(f"L1 strict rejects: {label}", False, "accepted")
            except LifecycleError as exc:
                msg = str(exc)
                check(f"L1 strict rejects: {label}", isinstance(exc, CorpusArchitectError)
                      and 0 < len(msg) <= 400 and "\n" not in msg, msg[:80])
            except Exception as exc:  # noqa: BLE001
                check(f"L1 strict rejects: {label}", False, f"raw {type(exc).__name__}: {exc}")

        expect_status_bad("unknown top key", lambda d: d.update({"extra": 1}))
        expect_status_bad("missing top key", lambda d: d.pop("status"))
        expect_status_bad("schema_version 2", lambda d: d.update({"schema_version": 2}))
        expect_status_bad("schema_version string", lambda d: d.update({"schema_version": "1"}))
        expect_status_bad("schema_version true (bool)", lambda d: d.update({"schema_version": True}))
        expect_status_bad("schema_version 1.0 (float)", lambda d: d.update({"schema_version": 1.0}))
        expect_status_bad("empty request_id", lambda d: d.update({"request_id": " "}))
        expect_status_bad("status paused", lambda d: d.update({"status": "paused"}))
        expect_status_bad("closed without close_reason", lambda d: d.update({"status": "closed", "closed_at": "2026-12-17T00:00:01Z"}))
        expect_status_bad("close_reason 'done'", lambda d: d.update({"close_reason": "done"}))
        expect_status_bad("closed_by_attempt string", lambda d: d.update({"closed_by_attempt": "1"}))
        expect_status_bad("closed_by_attempt true (bool)", lambda d: d.update({"closed_by_attempt": True}))
        expect_status_bad("attempts list", lambda d: d.update({"attempts": []}))
        expect_status_bad("attempts key non-numeric", lambda d: d.update({"attempts": {"x": {}}}))

        sealed_entry = {
            "attempt": 1, "state": "sealed", "legacy": False,
            "sealed_at": "2026-12-17T00:00:00Z", "outcome": "pass-to-architect",
            "terminal": True, "record_sha256": "a" * 64, "payload_sha256": "b" * 64,
            "record_path": "attempt-1/attempt_record.json",
        }
        expect_status_bad("attempt entry unknown key", lambda d: d.update({"attempts": {"1": dict(sealed_entry, extra=1)}}))
        expect_status_bad("attempt entry attempt mismatch", lambda d: d.update({"attempts": {"1": dict(sealed_entry, attempt=2)}}))
        expect_status_bad("attempt entry attempt true (bool)", lambda d: d.update({"attempts": {"1": dict(sealed_entry, attempt=True)}}))
        expect_status_bad("attempt entry attempt 1.0 (float)", lambda d: d.update({"attempts": {"1": dict(sealed_entry, attempt=1.0)}}))
        expect_status_bad("attempt entry state weird", lambda d: d.update({"attempts": {"1": dict(sealed_entry, state="weird")}}))
        expect_status_bad("attempt entry legacy string", lambda d: d.update({"attempts": {"1": dict(sealed_entry, legacy="no")}}))
        expect_status_bad("attempt entry terminal int", lambda d: d.update({"attempts": {"1": dict(sealed_entry, terminal=1)}}))
        expect_status_bad("authorizations mapping", lambda d: d.update({"authorizations": {}}))
        expect_status_bad("authorization missing actor", lambda d: d.update({"authorizations": [{"attempt": 2, "reason": "r", "authorized_at": "t"}]}))
        expect_status_bad("authorization attempt true (bool)", lambda d: d.update({"authorizations": [
            {"attempt": True, "actor": "o", "reason": "r", "authorized_at": "t"}]}))
        expect_status_bad("authorization attempt string", lambda d: d.update({"authorizations": [
            {"attempt": "2", "actor": "o", "reason": "r", "authorized_at": "t"}]}))
        expect_status_bad("history bad event", lambda d: d.update({"history": [{"event": "x", "at": "t", "reason": "r"}]}))
        expect_status_bad("history attempt true (bool)", lambda d: d.update({"history": [
            {"event": "closed", "at": "t", "reason": "r", "attempt": True}]}))
        expect_status_bad("history missing reason", lambda d: d.update({"history": [{"event": "closed", "at": "t"}]}))
        try:
            lifecycle._atomic_write_json(root / "nan.json", {"x": float("nan")})
            check("L1: allow_nan=False refuses NaN (bounded LifecycleError)", False, "accepted")
        except LifecycleError as exc:
            check("L1: allow_nan=False refuses NaN (bounded LifecycleError)", "non-finite" in str(exc) or "\n" not in str(exc))

        # L2 payload fingerprint
        req_obj = request_for("REQ-2026-12-17-990")
        shuffled = {k: req_obj[k] for k in reversed(list(req_obj))}
        check("L2: payload_sha256 equals canonical formula; key order independent",
              lifecycle.payload_sha256(req_obj) == expected_payload_sha(req_obj)
              and lifecycle.payload_sha256(shuffled) == expected_payload_sha(req_obj))
        nested = copy.deepcopy(req_obj)
        nested["limits"]["top_k"] = 3
        check("L2: nested value change alters payload_sha256",
              lifecycle.payload_sha256(nested) != lifecycle.payload_sha256(req_obj))
        uni = {"request_id": "R", "intent": "caf\u00e9"}
        check("L2: ensure_ascii=False canonicalization pinned",
              lifecycle.payload_sha256(uni) == hashlib.sha256(
                  json.dumps(uni, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest())
        try:
            lifecycle.payload_sha256({"bad": {1, 2}})
            check("L2: non-canonicalizable payload -> bounded LifecycleError", False, "accepted")
        except LifecycleError:
            check("L2: non-canonicalizable payload -> bounded LifecycleError", True)

        # L3 seal exclusive creation + validation
        seal_dir = root / "unit_seal"
        seal_dir.mkdir()
        good_seal = {
            "schema_version": 1, "request_id": "REQ-G2-UNIT", "attempt": 1,
            "sealed_at": "2026-12-17T00:00:00Z", "outcome": "pass-to-architect",
            "terminal": True, "record_sha256": "a" * 64, "payload_sha256": "b" * 64,
            "record_path": "attempt-1/attempt_record.json",
        }
        lifecycle.write_seal(seal_dir, good_seal)
        first_bytes = (seal_dir / "attempt_seal.json").read_bytes()
        check("L3: seal exact 9-field shape + LF", set(good_seal) == {
            "schema_version", "request_id", "attempt", "sealed_at", "outcome", "terminal",
            "record_sha256", "payload_sha256", "record_path"} and b"\r" not in first_bytes)
        try:
            lifecycle.write_seal(seal_dir, dict(good_seal, outcome="blocked"))
            check("L3: second write_seal refused (exclusive, never overwritten)", False, "overwritten")
        except LifecycleError as exc:
            check("L3: second write_seal refused (exclusive, never overwritten)",
                  "already exists" in str(exc) and (seal_dir / "attempt_seal.json").read_bytes() == first_bytes)
        for label, mutate in [
            ("schema_version true (bool)", lambda s: s.update({"schema_version": True})),
            ("schema_version 1.0 (float)", lambda s: s.update({"schema_version": 1.0})),
            ("attempt true (bool)", lambda s: s.update({"attempt": True})),
            ("attempt string", lambda s: s.update({"attempt": "1"})),
            ("unknown key", lambda s: s.update({"extra": 1})),
            ("missing key", lambda s: s.pop("record_sha256")),
        ]:
            d = copy.deepcopy(good_seal)
            mutate(d)
            (seal_dir / "attempt_seal.json").write_text(json.dumps(d), encoding="utf-8")
            try:
                lifecycle.read_seal(seal_dir)
                check(f"L3 seal validation rejects: {label}", False, "accepted")
            except LifecycleError as exc:
                check(f"L3 seal validation rejects: {label}", 0 < len(str(exc)) <= 400 and "\n" not in str(exc))
            except Exception as exc:  # noqa: BLE001
                check(f"L3 seal validation rejects: {label}", False, f"raw {type(exc).__name__}")

        # --------------------------------- T1 first attempt terminal flow
        t1 = Case(root, "t1_first_terminal", "REQ-2026-12-17-901")
        cp = t1.run_cli()
        check("T1: first terminal attempt exits 0 with pass-to-architect", cp.returncode == 0
              and "outcome: pass-to-architect" in cp.stdout, f"rc={cp.returncode} err={cp.stderr[:100]}")
        t1_ok = cp.returncode == 0
        if t1_ok:
            ad = t1.attempt_dir(1)
            rec_path = ad / "attempt_record.json"
            rec = t1.record()
            seal = t1.seal()
            status = t1.status()
            check("T1: record + seal + status + lessons + rail persisted",
                  rec_path.is_file() and (ad / "attempt_seal.json").is_file()
                  and (t1.request_dir / "request_status.json").is_file()
                  and len(t1.lessons()) == 1 and (ad / "invocations.json").is_file())
            check("T1: seal shape exact + record_sha256/record_path/payload_sha256",
                  set(seal) == {"schema_version", "request_id", "attempt", "sealed_at", "outcome",
                                "terminal", "record_sha256", "payload_sha256", "record_path"}
                  and seal["schema_version"] == 1 and seal["request_id"] == t1.rid and seal["attempt"] == 1
                  and seal["outcome"] == "pass-to-architect" and seal["terminal"] is True
                  and seal["record_sha256"] == sha256_file(rec_path)
                  and seal["payload_sha256"] == expected_payload_sha(t1.request)
                  and seal["record_path"] == "attempt-1/attempt_record.json", str(seal)[:160])
            check("T1: status closed terminal with attempts entry + history closed",
                  status["schema_version"] == 1 and status["request_id"] == t1.rid
                  and status["category"] == "python" and status["status"] == "closed"
                  and isinstance(status["opened_at"], str) and isinstance(status["updated_at"], str)
                  and isinstance(status["closed_at"], str)
                  and status["close_reason"] == "terminal:pass-to-architect"
                  and status["closed_by_attempt"] == 1 and status["closed_by_actor"] is None
                  and status["close_note"] is None and status["authorizations"] == []
                  and status["attempts"] == {"1": {
                      "attempt": 1, "state": "sealed", "legacy": False,
                      "sealed_at": seal["sealed_at"], "outcome": "pass-to-architect",
                      "terminal": True, "record_sha256": seal["record_sha256"],
                      "payload_sha256": seal["payload_sha256"],
                      "record_path": "attempt-1/attempt_record.json"}}
                  and len(status["history"]) == 1 and status["history"][0]["event"] == "closed"
                  and status["history"][0]["reason"] == "terminal:pass-to-architect"
                  and status["history"][0]["attempt"] == 1, json.dumps(status)[:200])
            check("T1: rail phases = open-request, harvest, export-check, clear-request",
                  [r["phase"] for r in t1.rail()] == ["open-request", "harvest", "export-check", "clear-request"],
                  str([r["phase"] for r in t1.rail()]))
            check("T1: stub received exactly the 4 CLI invocations (no extra)",
                  t1.phases() == ["open-request", "harvest", "export-check", "clear-request"],
                  str(t1.phases()))
            check("T1: lessons recorded_at == verdict.decided_at; single line",
                  t1.lessons()[0].get("recorded_at") == rec["verdict"]["decided_at"]
                  and t1.lessons()[0].get("request_id") == t1.rid)
            check("T1: lifecycle artifacts are LF-only",
                  all(b"\r" not in f.read_bytes() for f in [
                      ad / "attempt_seal.json", ad / "invocations.json",
                      t1.request_dir / "request_status.json", t1.request_dir / "lessons_learned.jsonl"]))
            # status CLI md/json + read-only
            before = dir_snapshot(t1.request_dir)
            sj = t1.cli("status", "--request-dir", f"attempts/{t1.rid}", "--format", "json")
            view = json.loads(sj.stdout) if sj.returncode == 0 else {}
            sm = t1.cli("status", "--request-dir", f"attempts/{t1.rid}", "--format", "md")
            check("T6: status --format json reports closed/attempts/no note",
                  sj.returncode == 0 and view.get("request_status_present") is True
                  and view.get("status") == "closed" and view.get("close_reason") == "terminal:pass-to-architect"
                  and len(view.get("attempts", [])) == 1 and view["attempts"][0]["state"] == "sealed"
                  and view.get("note") is None and view.get("tombstone_reconciliation_present") is False,
                  sj.stderr[:100])
            check("T6: status --format md renders request/attempts/closed",
                  sm.returncode == 0 and "# Request status" in sm.stdout and "status: closed" in sm.stdout
                  and "1: sealed" in sm.stdout and "terminal True" in sm.stdout, sm.stdout[:120])
            check("T6: status is read-only (no file created/changed)", dir_snapshot(t1.request_dir) == before)

            # --------------------------------- T2 replay (sealed identical payload)
            before_bytes = {rel: (t1.attempt_dir(1) / rel).read_bytes() for rel in
                            ("attempt_record.json", "attempt_seal.json", "invocations.json")}
            lessons_before = (t1.request_dir / "lessons_learned.jsonl").read_bytes()
            status_before = (t1.request_dir / "request_status.json").read_bytes()
            log_before = len(t1.log_entries())
            time.sleep(1.2)  # cross a second boundary: replay must still not write
            cp2 = t1.run_cli()
            check("T2: replay exits 0 with replay note", cp2.returncode == 0 and "replay:" in cp2.stdout,
                  f"rc={cp2.returncode} err={cp2.stderr[:100]} out={cp2.stdout[:120]}")
            check("T2: replay makes no new Harvester invocations", len(t1.log_entries()) == log_before,
                  f"{log_before}->{len(t1.log_entries())}")
            check("T2: replay leaves record/seal/rail/lessons byte-identical",
                  all((t1.attempt_dir(1) / rel).read_bytes() == b for rel, b in before_bytes.items())
                  and (t1.request_dir / "lessons_learned.jsonl").read_bytes() == lessons_before)
            check("T2: replay leaves an already-current request_status.json byte-identical (no write)",
                  (t1.request_dir / "request_status.json").read_bytes() == status_before,
                  "status bytes changed (updated_at rewrite?)")
            # self-heal: delete status
            (t1.request_dir / "request_status.json").unlink()
            log_before2 = len(t1.log_entries())
            cp3 = t1.run_cli()
            healed = t1.status()
            check("T5: replay self-heals a missing status from the seal without invocations",
                  cp3.returncode == 0 and "replay:" in cp3.stdout and len(t1.log_entries()) == log_before2
                  and healed["status"] == "closed" and healed["close_reason"] == "terminal:pass-to-architect"
                  and healed["attempts"]["1"]["state"] == "sealed"
                  and healed["attempts"]["1"]["record_sha256"] == seal["record_sha256"],
                  cp3.stderr[:100])
            # stale status (open, empty attempts) -> replay repairs
            stale = copy.deepcopy(healed)
            stale.update({"status": "open", "closed_at": None, "close_reason": None,
                          "closed_by_attempt": None, "attempts": {}, "history": []})
            (t1.request_dir / "request_status.json").write_text(json.dumps(stale), encoding="utf-8")
            cp4 = t1.run_cli()
            repaired = t1.status()
            check("T5: replay repairs a stale status to reflect the seal",
                  cp4.returncode == 0 and repaired["status"] == "closed"
                  and repaired["attempts"]["1"]["state"] == "sealed" and len(t1.log_entries()) == log_before2)

            # --------------------------------- T3 conflict (sealed) + unsealed
            snap3 = dir_snapshot(t1.request_dir)
            alt_req = copy.deepcopy(t1.request)
            alt_req["search"] = ["a different query"]
            alt_path = t1.write_request("req_alt.json", alt_req)
            cp5 = t1.run_cli(request_file=alt_path)
            err_lines = cp5.stderr.splitlines()
            check("T4: conflicting payload refused (exit 1, one bounded line, no mutation)",
                  cp5.returncode == 1 and len(err_lines) == 1 and err_lines[0].startswith("error:")
                  and "conflicting payload" in err_lines[0] and "\n" not in err_lines[0]
                  and len(err_lines[0]) <= 400 and dir_snapshot(t1.request_dir) == snap3
                  and len(t1.log_entries()) == log_before2,
                  f"rc={cp5.returncode} err={cp5.stderr[:150]!r}")

        t3u = Case(root, "t3_unsealed_conflict", "REQ-2026-12-17-902")
        ad3u = t3u.attempt_dir(1)
        ad3u.mkdir(parents=True)
        other = copy.deepcopy(t3u.request)
        other["limits"]["timeout_seconds"] = 42
        (ad3u / "request.json").write_text(json.dumps(other), encoding="utf-8")
        cp = t3u.run_cli()
        err_lines = cp.stderr.splitlines()
        check("T4: unsealed differing request.json refused before any invocation",
              cp.returncode == 1 and len(err_lines) == 1 and "conflicting payload" in err_lines[0]
              and "\n" not in err_lines[0] and len(err_lines[0]) <= 400 and t3u.phases() == []
              and not (ad3u / "attempt_record.json").exists() and not (ad3u / "attempt_seal.json").exists(),
              f"rc={cp.returncode} err={cp.stderr[:120]!r} phases={t3u.phases()}")

        # --------------------------------- T4 sealed record corrupt / missing
        if t1_ok:
            for name, action in (("t4_corrupt", "tamper"), ("t4_missing", "delete")):
                t4 = root / name
                shutil.copytree(t1.dir, t4)
                t4case = Case.__new__(Case)
                t4case.dir = t4
                t4case.rid = t1.rid
                t4case.stub = root / "stub_harvester.py"
                t4case.request = t1.request
                t4case.spec = t1.spec
                t4case.env = dict(
                    os.environ, PYTHONPATH=str(REPO),
                    G2_SPEC=str(t4 / "spec.json"), G2_LOG=str(t4 / "log.jsonl"),
                    CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
                    CA_LLM_API_KEY="env-key",
                )
                rec_path = t4case.attempt_dir(1) / "attempt_record.json"
                if action == "tamper":
                    rec_path.write_bytes(rec_path.read_bytes() + b" ")
                else:
                    rec_path.unlink()
                log_before4 = len(t4case.log_entries())
                seal_bytes = (t4case.attempt_dir(1) / "attempt_seal.json").read_bytes()
                cp = t4case.run_cli()
                err_lines = cp.stderr.splitlines()
                ok4 = (cp.returncode == 1 and len(err_lines) == 1 and err_lines[0].startswith("error:")
                       and "integrity failure" in err_lines[0] and "\n" not in err_lines[0]
                       and len(err_lines[0]) <= 400 and len(t4case.log_entries()) == log_before4
                       and (t4case.attempt_dir(1) / "attempt_seal.json").read_bytes() == seal_bytes)
                ok4 = ok4 and ((action == "tamper" and rec_path.read_bytes().endswith(b" "))
                               if action == "tamper" else (not rec_path.exists()))
                check(f"T4: sealed record {action} -> bounded integrity failure, never re-run/overwritten",
                      ok4, f"rc={cp.returncode} err={cp.stderr[:140]!r}")

            # --------------------------------- T5 recovery (valid unsealed record)
            t5 = root / "t5_recover"
            shutil.copytree(t1.dir, t5)
            t5case = Case.__new__(Case)
            t5case.dir = t5
            t5case.rid = t1.rid
            t5case.stub = root / "stub_harvester.py"
            t5case.request = t1.request
            t5case.spec = t1.spec
            t5case.env = dict(
                os.environ, PYTHONPATH=str(REPO),
                G2_SPEC=str(t5 / "spec.json"), G2_LOG=str(t5 / "log.jsonl"),
                CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
                CA_LLM_API_KEY="env-key",
            )
            ad = t5case.attempt_dir(1)
            rec_bytes = (ad / "attempt_record.json").read_bytes()
            # simulate crash after record write, before lessons/clear-request/seal/status
            (ad / "attempt_seal.json").unlink()
            (t5case.request_dir / "request_status.json").unlink()
            (t5case.request_dir / "lessons_learned.jsonl").unlink()
            rail = t5case.rail(1)
            (ad / "invocations.json").write_text(json.dumps(rail[:-1], indent=2) + "\n", encoding="utf-8")
            log_before5 = len(t5case.log_entries())
            cpr = t5case.run_cli()
            new_phases = t5case.phases()[log_before5:]
            check("T5: recovery completes from a valid unsealed record without re-harvest",
                  cpr.returncode == 0 and "replay:" not in cpr.stdout
                  and all(p == "clear-request" for p in new_phases)
                  and (ad / "attempt_record.json").read_bytes() == rec_bytes
                  and len(t5case.lessons()) == 1
                  and (ad / "attempt_seal.json").is_file()
                  and t5case.seal()["record_sha256"] == hashlib.sha256(rec_bytes).hexdigest()
                  and t5case.status()["status"] == "closed"
                  and t5case.status()["closed_by_attempt"] == 1
                  and any(r.get("phase") == "clear-request" for r in t5case.rail(1)),
                  f"rc={cpr.returncode} new={new_phases} err={cpr.stderr[:100]}")
            # recovery when lessons + clear-request already exist -> no duplicate, no invocation
            t5b = root / "t5_recover_lessons"
            shutil.copytree(t1.dir, t5b)
            t5bcase = Case.__new__(Case)
            t5bcase.dir = t5b
            t5bcase.rid = t1.rid
            t5bcase.stub = root / "stub_harvester.py"
            t5bcase.request = t1.request
            t5bcase.spec = t1.spec
            t5bcase.env = dict(
                os.environ, PYTHONPATH=str(REPO),
                G2_SPEC=str(t5b / "spec.json"), G2_LOG=str(t5b / "log.jsonl"),
                CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
                CA_LLM_API_KEY="env-key",
            )
            adb = t5bcase.attempt_dir(1)
            (adb / "attempt_seal.json").unlink()
            (t5bcase.request_dir / "request_status.json").unlink()
            lessons_bytes_b = (t5bcase.request_dir / "lessons_learned.jsonl").read_bytes()
            log_before5b = len(t5bcase.log_entries())
            cprb = t5bcase.run_cli()
            check("T5: recovery with existing lessons/clear-request is fully idempotent (no dup/no call)",
                  cprb.returncode == 0 and len(t5bcase.log_entries()) == log_before5b
                  and (t5bcase.request_dir / "lessons_learned.jsonl").read_bytes() == lessons_bytes_b
                  and (adb / "attempt_seal.json").is_file() and t5bcase.status()["status"] == "closed",
                  f"rc={cprb.returncode} log={log_before5b}->{len(t5bcase.log_entries())} err={cprb.stderr[:100]}")

            # --------------------------------- T7 authorization + reopen
            t7 = Case(root, "t7_auth", "REQ-2026-12-17-903", nonterminal=True)
            cp = t7.run_cli()
            st7 = t7.status() if cp.returncode == 0 else {}
            check("T7: non-terminal attempt 1 leaves request open, no clear-request",
                  cp.returncode == 0 and "outcome: request-more" in cp.stdout
                  and st7.get("status") == "open" and st7.get("close_reason") is None
                  and st7.get("attempts", {}).get("1", {}).get("terminal") is False
                  and "clear-request" not in t7.phases(), f"rc={cp.returncode} err={cp.stderr[:120]}")
            if cp.returncode == 0:
                status_before7 = (t7.request_dir / "request_status.json").read_bytes()
                log_before7 = len(t7.log_entries())
                cp = t7.run_cli("--attempt", "2")
                check("T7: attempt 2 without authorization refused (bounded, no mutation)",
                      cp.returncode == 1 and len(cp.stderr.splitlines()) == 1
                      and "caller authorization required for another attempt" in cp.stderr
                      and "\n" not in cp.stderr.strip() and len(cp.stderr) <= 401
                      and not t7.attempt_dir(2).exists()
                      and (t7.request_dir / "request_status.json").read_bytes() == status_before7
                      and len(t7.log_entries()) == log_before7,
                      f"rc={cp.returncode} err={cp.stderr[:140]!r}")
                cp = t7.run_cli("--attempt", "2", "--actor", "owner")
                check("T7: attempt 2 with --actor only refused (requires both flags)",
                      cp.returncode == 1 and "caller authorization required" in cp.stderr
                      and not t7.attempt_dir(2).exists() and len(t7.log_entries()) == log_before7)
                cp = t7.run_cli("--attempt", "2", "--actor", "owner", "--authorize-attempt", "second try")
                st7b = t7.status() if cp.returncode == 0 else {}
                check("T7: authorized attempt 2 runs, records authorization, stays open",
                      cp.returncode == 0 and st7b.get("status") == "open"
                      and sorted(st7b.get("attempts", {})) == ["1", "2"]
                      and len(st7b.get("authorizations", [])) == 1
                      and st7b["authorizations"][0]["attempt"] == 2
                      and st7b["authorizations"][0]["actor"] == "owner"
                      and st7b["authorizations"][0]["reason"] == "second try"
                      and isinstance(st7b["authorizations"][0]["authorized_at"], str)
                      and st7b.get("history") == [],
                      f"rc={cp.returncode} err={cp.stderr[:140]!r}")
                # abandon open + refusal
                before_ab = t7.status()
                cpa = t7.cli("abandon", "--request-dir", f"attempts/{t7.rid}", "--actor", "owner", "--reason", "stop")
                st_ab = t7.status()
                check("T6: abandon closes an open request as abandoned with actor/note/history",
                      cpa.returncode == 0 and st_ab["status"] == "closed"
                      and st_ab["close_reason"] == "abandoned"
                      and isinstance(st_ab["closed_at"], str)
                      and st_ab["closed_by_actor"] == "owner" and st_ab["close_note"] == "stop"
                      and st_ab["history"][-1]["event"] == "closed"
                      and st_ab["history"][-1]["reason"] == "abandoned"
                      and st_ab["history"][-1].get("actor") == "owner"
                      and st_ab["attempts"] == before_ab["attempts"],
                      f"rc={cpa.returncode} err={cpa.stderr[:120]}")
                ab_bytes = (t7.request_dir / "request_status.json").read_bytes()
                cpa2 = t7.cli("abandon", "--request-dir", f"attempts/{t7.rid}", "--actor", "owner", "--reason", "again")
                check("T6: abandon on a closed request refused (bounded, no mutation)",
                      cpa2.returncode == 1 and "already closed" in cpa2.stderr
                      and (t7.request_dir / "request_status.json").read_bytes() == ab_bytes)
                cpa3 = t7.cli("abandon", "--request-dir", f"attempts/{t7.rid}-missing", "--actor", "owner", "--reason", "x")
                check("T6: abandon on a missing request dir refused (bounded)",
                      cpa3.returncode == 1 and cpa3.stderr.startswith("error:") and "\n" not in cpa3.stderr.strip())

            # T7b closed-request reopen
            t7b = Case(root, "t7_reopen", "REQ-2026-12-17-904")
            cp = t7b.run_cli()
            st7b = t7b.status() if cp.returncode == 0 else {}
            cp2 = t7b.run_cli("--attempt", "2")
            check("T7: another attempt on a closed request refused without authorization",
                  cp.returncode == 0 and st7b.get("status") == "closed" and cp2.returncode == 1
                  and "caller authorization required for another attempt" in cp2.stderr
                  and not t7b.attempt_dir(2).exists() and t7b.status()["status"] == "closed",
                  f"rc1={cp.returncode} rc2={cp2.returncode} err={cp2.stderr[:120]}")
            if cp.returncode == 0:
                cp3 = t7b.run_cli("--attempt", "2", "--actor", "owner", "--authorize-attempt", "reopen for fix")
                recomputed = t7b.status() if cp3.returncode == 0 else {}
                events = [h["event"] for h in recomputed.get("history", [])]
                check("T7: authorized attempt on closed request reopens (history) then closes by attempt 2",
                      cp3.returncode == 0 and "reopened" in events and events[-1] == "closed"
                      and recomputed["closed_by_attempt"] == 2
                      and recomputed["attempts"]["2"]["state"] == "sealed"
                      and any(a["attempt"] == 2 and a["actor"] == "owner"
                              and a["reason"] == "reopen for fix" for a in recomputed["authorizations"]),
                      f"rc={cp3.returncode} events={events} err={cp3.stderr[:120]}")

            # T6 status views: derived view + bad dir + request status absent abandon
            t6 = Case(root, "t6_status", "REQ-2026-12-17-905")
            t6.request_dir.mkdir(parents=True)
            (t6.attempt_dir(1)).mkdir()
            before6 = dir_snapshot(t6.request_dir)
            sv = t6.cli("status", "--request-dir", f"attempts/{t6.rid}", "--format", "json")
            view6 = json.loads(sv.stdout) if sv.returncode == 0 else {}
            check("T6: status derived view when store absent (note to reconcile, exit 0, read-only)",
                  sv.returncode == 0 and view6.get("request_status_present") is False
                  and view6.get("status") is None
                  and "reconcile" in (view6.get("note") or "")
                  and dir_snapshot(t6.request_dir) == before6, f"rc={sv.returncode} err={sv.stderr[:100]}")
            sb = t6.cli("status", "--request-dir", "attempts/nope")
            check("T6: status on bad dir bounded error exit 1",
                  sb.returncode == 1 and sb.stderr.startswith("error:") and len(sb.stderr) <= 401)
            ca_absent = t6.cli("abandon", "--request-dir", f"attempts/{t6.rid}", "--actor", "o", "--reason", "r")
            check("T6: abandon with absent status store refused (bounded)",
                  ca_absent.returncode == 1 and ca_absent.stderr.startswith("error:")
                  and not (t6.request_dir / "request_status.json").exists())

            # T6b request_id mismatch on a status file
            t6c = Case(root, "t6_mismatch", "REQ-2026-12-17-906")
            t6c.request_dir.mkdir(parents=True)
            bogus = lifecycle.new_status("REQ-OTHER", "python", "2026-12-17T00:00:00Z")
            (t6c.request_dir / "request_status.json").write_text(json.dumps(bogus), encoding="utf-8")
            cpm = t6c.run_cli()
            check("T1/L4: status request_id mismatch refused before invocation (bounded)",
                  cpm.returncode == 1 and "conflicting request id" in cpm.stderr
                  and "\n" not in cpm.stderr.strip() and len(cpm.stderr) <= 401
                  and t6c.phases() == [], f"rc={cpm.returncode} err={cpm.stderr[:140]!r}")

            # --------------------------------- T9 lock timeout + crash release + serialization
            lock_dir = root / "t9_lockdir"
            lock_dir.mkdir()
            holder_code = (
                "import sys,time; sys.path.insert(0, r'%s'); "
                "from corpus_architect import lifecycle; "
                "l = lifecycle.request_lock(r'%s', timeout_s=5); l.__enter__(); "
                "print('locked', flush=True); time.sleep(30)" % (REPO, lock_dir)
            )
            holder = subprocess.Popen([sys.executable, "-c", holder_code],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            line = holder.stdout.readline().strip() if holder.stdout else ""
            check("T9: lock holder acquired the request lock", line == "locked", line[:80])
            try:
                try:
                    lifecycle.request_lock(lock_dir, timeout_s=0.4).__enter__()
                    check("T9: lock timeout -> bounded 'request busy' LifecycleError", False, "acquired")
                except LifecycleError as exc:
                    msg = str(exc)
                    check("T9: lock timeout -> bounded 'request busy' LifecycleError",
                          "request busy" in msg and "\n" not in msg and len(msg) <= 400, msg[:100])
            finally:
                holder.kill()
                try:
                    holder.wait(timeout=10)
                except Exception:  # noqa: BLE001
                    pass
            got = False
            try:
                with lifecycle.request_lock(lock_dir, timeout_s=2.0):
                    got = True
            except LifecycleError:
                got = False
            check("T9: OS releases the lock after a crashed holder", got)

            # serialization through the CLI: two concurrent identical runs
            t9 = Case(root, "t9_serial", "REQ-2026-12-17-908", spec=flow_spec(sleep_s=2.0))
            req_path = t9.write_request()
            argv = [sys.executable, "-m", "corpus_architect", "run", "--request", str(req_path),
                    "--harvester", str(t9.stub)]
            p1 = subprocess.Popen(argv, cwd=str(t9.dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, env=t9.env)
            p2 = subprocess.Popen(argv, cwd=str(t9.dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, env=t9.env)
            out1, err1 = p1.communicate(timeout=120)
            out2, err2 = p2.communicate(timeout=120)
            phases9 = t9.phases()
            replays = (("replay:" in out1) + ("replay:" in out2))
            check("T9: concurrent identical runs serialize (both exit 0, one harvest, one replay)",
                  p1.returncode == 0 and p2.returncode == 0
                  and phases9.count("harvest") == 1 and phases9.count("open-request") == 1
                  and phases9.count("export-check") == 1 and phases9.count("clear-request") == 1
                  and replays == 1 and len(t9.lessons()) == 1
                  and t9.status()["status"] == "closed" and t9.seal()["terminal"] is True,
                  f"rc=({p1.returncode},{p2.returncode}) phases={phases9} replays={replays}")

            # --------------------------------- T10 reconcile on legacy attempts
            t10 = root / "t10_legacy"
            t10.mkdir()
            (t10 / "stub_harvester.py").write_bytes((root / "stub_harvester.py").read_bytes())
            legacy_req = request_for("REQ-2026-12-17-909", nonterminal=True)
            (t10 / "req.json").write_text(json.dumps(legacy_req), encoding="utf-8")
            (t10 / "spec.json").write_text(json.dumps(flow_spec()), encoding="utf-8")
            env10 = dict(
                os.environ, PYTHONPATH=str(REPO),
                G2_SPEC=str(t10 / "spec.json"), G2_LOG=str(t10 / "log.jsonl"),
                CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1",
                CA_LLM_API_KEY="env-key",
            )
            saved_cwd = os.getcwd()
            os.environ["G2_SPEC"] = str(t10 / "spec.json")
            os.environ["G2_LOG"] = str(t10 / "log.jsonl")
            os.chdir(t10)
            try:
                for n in (1, 3, 4):
                    loop.run_attempt(legacy_req, t10 / "stub_harvester.py", llm, attempt=n, lifecycle=False)
            finally:
                os.chdir(saved_cwd)
            legacy_dir = t10 / "attempts" / "REQ-2026-12-17-909"
            (legacy_dir / "attempt-5").mkdir()  # invalid/absent record; no config -> probe unknown
            lessons_pre = (legacy_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()
            check("T10 setup: legacy attempts unsealed, no status, 3 lessons, outcomes 1&3 request-more / 4 exhausted",
                  not (legacy_dir / "request_status.json").exists()
                  and all(not (legacy_dir / f"attempt-{n}" / "attempt_seal.json").exists() for n in (1, 3, 4))
                  and len(lessons_pre) == 3
                  and json.loads((legacy_dir / "attempt-1" / "attempt_record.json").read_text(encoding="utf-8"))["outcome"] == "request-more"
                  and json.loads((legacy_dir / "attempt-4" / "attempt_record.json").read_text(encoding="utf-8"))["outcome"] == "exhausted",
                  f"lessons={len(lessons_pre)}")

            def t10_cli(*extra: str) -> subprocess.CompletedProcess:
                return subprocess.run(
                    [sys.executable, "-m", "corpus_architect", "reconcile",
                     "--request-dir", "attempts/REQ-2026-12-17-909", "--harvester", str(t10 / "stub_harvester.py"), *extra],
                    cwd=str(t10), capture_output=True, text=True, env=env10, timeout=120,
                )

            log_before10 = len([json.loads(ln) for ln in (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()])
            cp = t10_cli()
            receipt = json.loads((legacy_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            by_att = {e["attempt"]: e for e in receipt.get("attempts", [])}
            check("T10: reconcile without --adopt-legacy is receipt-only (no status/seals/lessons change)",
                  cp.returncode == 0 and not (legacy_dir / "request_status.json").exists()
                  and all(not (legacy_dir / f"attempt-{n}" / "attempt_seal.json").exists() for n in (1, 3, 4, 5))
                  and len((legacy_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()) == len(lessons_pre)
                  and receipt["adopt_legacy"] is False and receipt["request_status_after"] is None
                  and receipt["close_actions"] == [] and receipt["schema_version"] == 1
                  and receipt["request_id"] == "REQ-2026-12-17-909" and receipt["ca_version"] == "0.9.0"
                  and receipt["operator"] == {"actor": None, "reason": None}
                  and isinstance(receipt.get("generated_at"), str) and isinstance(receipt.get("harvester_path"), str),
                  f"rc={cp.returncode} err={cp.stderr[:120]}")
            check("T10: receipt attempts probe open/absent/unknown via supported CLI only",
                  set(by_att) == {1, 3, 4, 5}
                  and by_att[1]["local_tombstone"] == "open" and by_att[1]["record_valid"] is True
                  and by_att[1]["record_outcome"] == "request-more" and by_att[1]["terminal"] is False
                  and by_att[1]["sealed"] is False and by_att[1]["list_requests_exit_code"] == 0
                  and isinstance(by_att[1]["opened_at"], str)
                  and "--list-requests" in by_att[1]["listed_via"]
                  and by_att[3]["local_tombstone"] == "open"
                  and by_att[4]["local_tombstone"] == "absent" and by_att[4]["terminal"] is True
                  and by_att[4]["record_outcome"] == "exhausted" and by_att[4]["opened_at"] is None
                  and by_att[5]["record_valid"] is False and by_att[5]["local_tombstone"] == "unknown"
                  and by_att[5]["list_requests_exit_code"] is None and by_att[5]["listed_via"] == "config missing",
                  json.dumps(by_att, default=str)[:200])
            new_log10 = [json.loads(ln) for ln in (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()][log_before10:]
            list_calls = [e for e in new_log10 if e["phase"] == "list-requests"]
            check("T10: probe invoked only [stub --config <attempt config> --list-requests] (3 configs; none for attempt-5)",
                  len(list_calls) == 3 and all("--list-requests" in e["argv"] and "--config" in e["argv"]
                                               and e["argv"][e["argv"].index("--config") + 1].endswith("categories.yaml")
                                               and not any(".db" in a or "sqlite" in a.lower() for a in e["argv"])
                                               for e in list_calls),
                  str([e["argv"] for e in list_calls])[:160])

            clear_before = len([e for e in json.loads(("[" + ",".join(
                (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()) + "]")) if e["phase"] == "clear-request"])
            cp = t10_cli("--adopt-legacy")
            status10 = json.loads((legacy_dir / "request_status.json").read_text(encoding="utf-8"))
            receipt10 = json.loads((legacy_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            legs = status10["attempts"]
            rec_paths = {n: legacy_dir / f"attempt-{n}" / "attempt_record.json" for n in (1, 3, 4)}
            check("T10: --adopt-legacy creates status closed by attempt 4; seals valid legacy attempts; unsealed invalid",
                  cp.returncode == 0 and status10["request_id"] == "REQ-2026-12-17-909"
                  and status10["status"] == "closed"
                  and status10["close_reason"] == "terminal:exhausted"
                  and status10["closed_by_attempt"] == 4 and isinstance(status10["closed_at"], str)
                  and sorted(legs) == ["1", "3", "4", "5"]
                  and all(legs[str(n)]["state"] == "sealed" and legs[str(n)]["legacy"] is False
                          and (legacy_dir / f"attempt-{n}" / "attempt_seal.json").is_file()
                          and json.loads((legacy_dir / f"attempt-{n}" / "attempt_seal.json").read_text(encoding="utf-8"))["record_sha256"]
                          == hashlib.sha256(rec_paths[n].read_bytes()).hexdigest()
                          for n in (1, 3, 4))
                  and legs["5"]["state"] == "legacy_unsealed" and legs["5"]["legacy"] is True
                  and legs["5"]["sealed_at"] is None
                  and not (legacy_dir / "attempt-5" / "attempt_seal.json").exists()
                  and receipt10["adopt_legacy"] is True
                  and receipt10["request_status_after"]["status"] == "closed"
                  and [h for h in status10["history"] if h["event"] == "closed"][-1]["attempt"] == 4,
                  f"rc={cp.returncode} err={cp.stderr[:120]}")
            lessons_after_adopt = (legacy_dir / "lessons_learned.jsonl").read_text(encoding="utf-8").splitlines()
            clear_after_adopt = len([json.loads(ln) for ln in (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()
                                     if json.loads(ln)["phase"] == "clear-request"])
            check("T10: adoption does not duplicate lessons or re-clear attempt 4's marker",
                  len(lessons_after_adopt) == len(lessons_pre) and clear_after_adopt == clear_before,
                  f"lessons {len(lessons_pre)}->{len(lessons_after_adopt)} clear {clear_before}->{clear_after_adopt}")

            # close-local-markers without actor/reason -> error, no clear
            cp = t10_cli("--close-local-markers")
            st_bytes10 = (legacy_dir / "request_status.json").read_bytes()
            clear_now = len([json.loads(ln) for ln in (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()
                             if json.loads(ln)["phase"] == "clear-request"])
            check("T10: --close-local-markers without actor/reason refused (bounded, no clear)",
                  cp.returncode == 1 and "requires --actor ACTOR and --reason REASON" in cp.stderr
                  and clear_now == clear_after_adopt
                  and (legacy_dir / "request_status.json").read_bytes() == st_bytes10,
                  f"rc={cp.returncode} err={cp.stderr[:120]}")
            cp = t10_cli("--close-local-markers", "--actor", "owner", "--reason", "close open local markers")
            receipt11 = json.loads((legacy_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            acts = receipt11.get("close_actions", [])
            clear_entries = [json.loads(ln) for ln in (t10 / "log.jsonl").read_text(encoding="utf-8").splitlines()
                             if json.loads(ln)["phase"] == "clear-request"]
            check("T10: --close-local-markers closes the two open markers via supported --clear-request argv",
                  cp.returncode == 0 and len(acts) == 2
                  and sorted(a["attempt"] for a in acts) == [1, 3]
                  and all(a["exit_code"] == 0 and a["actor"] == "owner"
                          and a["reason"] == "close open local markers"
                          and isinstance(a["elapsed_s"], (int, float)) and isinstance(a["acted_at"], str)
                          and a["post_state"] == "absent"
                          and a["argv"][-2:] == ["--clear-request", "REQ-2026-12-17-909"]
                          and a["argv"][a["argv"].index("--config") + 1].endswith(f"attempt-{a['attempt']}/categories.yaml")
                          for a in acts)
                  and len(clear_entries) == clear_after_adopt + 2
                  and all(e["argv"][-2:] == ["--clear-request", "REQ-2026-12-17-909"] for e in clear_entries[-2:])
                  and receipt11["operator"] == {"actor": "owner", "reason": "close open local markers"}
                  and not any(a["attempt"] == 5 for a in acts),
                  f"rc={cp.returncode} acts={len(acts)} err={cp.stderr[:120]}")
            cp = t10_cli()
            receipt12 = json.loads((legacy_dir / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            by12 = {e["attempt"]: e for e in receipt12["attempts"]}
            check("T10: post-close probe reports tombstones 1,3 absent (verified via --list-requests)",
                  cp.returncode == 0 and by12[1]["local_tombstone"] == "absent"
                  and by12[3]["local_tombstone"] == "absent"
                  and by12[4]["local_tombstone"] == "absent" and by12[5]["local_tombstone"] == "unknown")

            # open-request close-local-markers refusal
            t10o = root / "t10_open"
            t10o.mkdir()
            shutil.copy2(root / "stub_harvester.py", t10o / "stub_harvester.py")
            oreq = request_for("REQ-2026-12-17-910", nonterminal=True)
            (t10o / "req.json").write_text(json.dumps(oreq), encoding="utf-8")
            (t10o / "spec.json").write_text(json.dumps(flow_spec()), encoding="utf-8")
            os.environ["G2_SPEC"] = str(t10o / "spec.json")
            os.environ["G2_LOG"] = str(t10o / "log.jsonl")
            os.chdir(t10o)
            try:
                loop.run_attempt(oreq, t10o / "stub_harvester.py", llm, attempt=1, lifecycle=False)
            finally:
                os.chdir(saved_cwd)
            oenv = dict(env10, G2_SPEC=str(t10o / "spec.json"), G2_LOG=str(t10o / "log.jsonl"))
            def t10o_cli(*extra: str) -> subprocess.CompletedProcess:
                return subprocess.run(
                    [sys.executable, "-m", "corpus_architect", "reconcile",
                     "--request-dir", "attempts/REQ-2026-12-17-910", "--harvester", str(t10o / "stub_harvester.py"), *extra],
                    cwd=str(t10o), capture_output=True, text=True, env=oenv, timeout=120)
            t10o_cli("--adopt-legacy")
            open_status = json.loads((t10o / "attempts" / "REQ-2026-12-17-910" / "request_status.json").read_text(encoding="utf-8"))
            cp = t10o_cli("--close-local-markers", "--actor", "owner", "--reason", "try")
            oclear = [json.loads(ln) for ln in (t10o / "log.jsonl").read_text(encoding="utf-8").splitlines()
                      if json.loads(ln)["phase"] == "clear-request"]
            check("T10: --close-local-markers on an OPEN request refused (bounded, no clear)",
                  open_status["status"] == "open" and cp.returncode == 1
                  and "CLOSED request-level status" in cp.stderr and len(oclear) == 0,
                  f"status={open_status['status']} rc={cp.returncode} err={cp.stderr[:120]}")

            # non-zero clear-request -> receipt + exit 1 bounded
            t10f = root / "t10_clearfail"
            shutil.copytree(t10, t10f)
            # reset stub state so attempts 1 & 3 are open again and configure attempt-1 clear to fail
            fspec = flow_spec(clear_exit_by_name={"attempt-1": 1})
            (t10f / "spec.json").write_text(json.dumps(fspec), encoding="utf-8")
            # re-seed stub state for the copied config paths: attempt-1 and attempt-3 open
            fcfg1 = str((t10f / "attempts" / "REQ-2026-12-17-909" / "attempt-1" / "categories.yaml").resolve())
            fcfg3 = str((t10f / "attempts" / "REQ-2026-12-17-909" / "attempt-3" / "categories.yaml").resolve())
            (t10f / "stub_state.json").write_text(json.dumps({
                fcfg1: {"request_id": "REQ-2026-12-17-909", "open": True, "opened_at": "2026-12-17T00:00:00Z"},
                fcfg3: {"request_id": "REQ-2026-12-17-909", "open": True, "opened_at": "2026-12-17T00:00:00Z"},
            }), encoding="utf-8")
            (t10f / "log.jsonl").write_text("", encoding="utf-8")
            fenv = dict(env10, G2_SPEC=str(t10f / "spec.json"), G2_LOG=str(t10f / "log.jsonl"))
            cp = subprocess.run(
                [sys.executable, "-m", "corpus_architect", "reconcile",
                 "--request-dir", "attempts/REQ-2026-12-17-909", "--harvester", str(t10f / "stub_harvester.py"),
                 "--close-local-markers", "--actor", "owner", "--reason", "close"],
                cwd=str(t10f), capture_output=True, text=True, env=fenv, timeout=120)
            freceipt = json.loads((t10f / "attempts" / "REQ-2026-12-17-909" / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            facts = freceipt.get("close_actions", [])
            check("T10: non-zero clear-request records the action, writes receipt, exit 1 bounded",
                  cp.returncode == 1 and len(cp.stderr.splitlines()) == 1
                  and "clear-request failed for attempt 1" in cp.stderr and "exit 1" in cp.stderr
                  and "\n" not in cp.stderr.strip() and len(cp.stderr) <= 402
                  and len(facts) == 1 and facts[0]["attempt"] == 1
                  and facts[0]["exit_code"] == 1 and facts[0]["post_state"] == "open"
                  and facts[0]["actor"] == "owner" and facts[0]["reason"] == "close",
                  f"rc={cp.returncode} err={cp.stderr[:160]!r} actions={len(facts)}")

            # list-requests CLI failure -> unknown probe
            t10l = root / "t10_listfail"
            t10l.mkdir()
            shutil.copy2(root / "stub_harvester.py", t10l / "stub_harvester.py")
            lreq = request_for("REQ-2026-12-17-911", nonterminal=True)
            (t10l / "req.json").write_text(json.dumps(lreq), encoding="utf-8")
            (t10l / "spec.json").write_text(json.dumps(flow_spec(list_exit=2)), encoding="utf-8")
            os.environ["G2_SPEC"] = str(t10l / "spec.json")
            os.environ["G2_LOG"] = str(t10l / "log.jsonl")
            os.chdir(t10l)
            try:
                loop.run_attempt(lreq, t10l / "stub_harvester.py", llm, attempt=1, lifecycle=False)
            finally:
                os.chdir(saved_cwd)
            lenv = dict(env10, G2_SPEC=str(t10l / "spec.json"), G2_LOG=str(t10l / "log.jsonl"))
            cp = subprocess.run(
                [sys.executable, "-m", "corpus_architect", "reconcile",
                 "--request-dir", "attempts/REQ-2026-12-17-911", "--harvester", str(t10l / "stub_harvester.py")],
                cwd=str(t10l), capture_output=True, text=True, env=lenv, timeout=120)
            lreceipt = json.loads((t10l / "attempts" / "REQ-2026-12-17-911" / "tombstone_reconciliation.json").read_text(encoding="utf-8"))
            la = lreceipt["attempts"][0]
            check("T10: list-requests CLI failure -> local_tombstone unknown with exit code recorded",
                  cp.returncode == 0 and la["local_tombstone"] == "unknown"
                  and la["list_requests_exit_code"] == 2, json.dumps(la, default=str)[:160])

        # --------------------------------- T6 abandon lock spy (white-box)
        t6l = Case(root, "t6_abandon_lock", "REQ-2026-12-17-907", nonterminal=True)
        cp = t6l.run_cli()
        if cp.returncode == 0:
            called = {"n": 0}
            real_lock = lifecycle.request_lock
            class SpyLock:
                def __init__(self, *a, **k):
                    called["n"] += 1
                    self.inner = real_lock(*a, **k)
                def __enter__(self):
                    return self.inner.__enter__()
                def __exit__(self, *exc):
                    return self.inner.__exit__(*exc)
            lifecycle.request_lock = SpyLock
            try:
                lifecycle.abandon_request(t6l.request_dir, actor="owner", reason="lock check")
            finally:
                lifecycle.request_lock = real_lock
            check("T9/L4: abandon_request acquires the per-request advisory lock", called["n"] >= 1,
                  f"lock acquisitions={called['n']}")
        else:
            check("T9/L4: abandon_request lock test setup ran", False, cp.stderr[:120])

        # --------------------------------- T12 mutants on copies
        MUTANTS = [
            ("(a) overwrite sealed record on replay", "corpus_architect/lifecycle.py",
             "        _ensure_status_after_seal(record, request_dir, attempt_dir, attempt, seal)\n"
             "        return LifecycleDecision(record=record, rail=load_rail(attempt_dir), replayed=True, recovered=False)",
             "        record = json.loads(json.dumps(record))\n"
             "        record['verdict']['decided_at'] = '2099-01-01T00:00:00Z'\n"
             "        record_path.write_text(json.dumps(record, indent=2) + '\\n', encoding='utf-8')\n"
             "        _ensure_status_after_seal(record, request_dir, attempt_dir, attempt, seal)\n"
             "        return LifecycleDecision(record=record, rail=load_rail(attempt_dir), replayed=True, recovered=False)",
             "test_replay_identical_payload_returns_existing_record"),
            ("(b) accept conflicting payload", "corpus_architect/lifecycle.py",
             '        if seal["payload_sha256"] != payload_sha:\n'
             '            raise LifecycleError(\n'
             '                _bound(\n'
             '                    f"conflicting payload for ({request_id}, {attempt}): the attempt is "\n'
             '                    "sealed for a different request payload"',
             '        if False:\n'
             '            raise LifecycleError(\n'
             '                _bound(\n'
             '                    f"conflicting payload for ({request_id}, {attempt}): the attempt is "\n'
             '                    "sealed for a different request payload"',
             "test_conflicting_payload_refused_no_mutation"),
            ("(c) skip authorization check", "corpus_architect/lifecycle.py",
             '        needs_authorization = status["status"] == STATUS_CLOSED or (\n'
             '            str(attempt) not in status["attempts"] and bool(status["attempts"])\n'
             '        )',
             "        needs_authorization = False",
             "test_authorization_required_for_attempt_beyond_first"),
            ("(d) duplicate lessons on recovery", "corpus_architect/lifecycle.py",
             "            if same:\n                return",
             "            if False:\n                return",
             "test_recovery_from_valid_unsealed_record"),
            ("(e) valid unsealed record not recovered", "corpus_architect/lifecycle.py",
             "        if _valid_record(candidate):\n"
             "            # Recovery: finalize the valid unsealed record, no re-harvest.",
             "        if False:\n"
             "            # Recovery: finalize the valid unsealed record, no re-harvest.",
             "test_recovery_from_valid_unsealed_record"),
            ("(f) close local marker without CLI", "corpus_architect/lifecycle.py",
             "                completed = subprocess.run(\n"
             "                    argv, capture_output=True, text=True, check=False, cwd=os.getcwd()\n"
             "                )",
             "                completed = subprocess.CompletedProcess(argv, 0, '', '')  # mutant: no CLI",
             "test_reconcile_close_local_markers_via_supported_cli"),
            ("(g) allow close-local-markers on open request", "corpus_architect/lifecycle.py",
             '            if status is None or status["status"] != STATUS_CLOSED:',
             "            if False:",
             "test_reconcile_close_local_markers_requires_closed_request_actor_reason"),
        ]

        def copy_repo(dest: Path) -> None:
            for name in ("corpus_architect", "tests", "schemas", "docs"):
                shutil.copytree(REPO / name, dest / name)
            shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

        def run_target(cwd: Path, selector: str) -> tuple[int, str]:
            pr = run([sys.executable, "-m", "pytest", "tests/test_lifecycle.py", "-q", "-k", selector], cwd=cwd)
            return pr.returncode, (pr.stdout + pr.stderr)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as mtd:
            control = Path(mtd) / "control"
            control.mkdir()
            copy_repo(control)
            control_rc = [run_target(control, sel)[0] for *_, sel in MUTANTS]
            check("mutants: pristine control passes all seven kill tests", all(rc == 0 for rc in control_rc),
                  f"exit codes={control_rc}")
            for label, rel, old, new, selector in MUTANTS:
                dest = Path(mtd) / label.split()[0].strip("()")
                dest.mkdir()
                copy_repo(dest)
                target = dest / rel
                src = target.read_text(encoding="utf-8")
                if old not in src:
                    check(f"mutant {label} killed", False, "anchor not found")
                    continue
                target.write_text(src.replace(old, new, 1), encoding="utf-8")
                pc = run([sys.executable, "-m", "py_compile", str(target)], cwd=dest)
                if pc.returncode != 0:
                    check(f"mutant {label} killed", False, "mutation produced SyntaxError (probe defect)")
                    continue
                rc, out = run_target(dest, selector)
                check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(),
                      f"rc={rc} selector={selector}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
