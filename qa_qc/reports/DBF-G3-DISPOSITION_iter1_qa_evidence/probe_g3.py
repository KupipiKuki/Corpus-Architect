#!/usr/bin/env python
"""Independent executable QA probe for DBF-G3-DISPOSITION (iteration 1).

Run from the CA repo root:
    python qa_qc/reports/DBF-G3-DISPOSITION_iter1_qa_evidence/probe_g3.py

Covers battery/fences/test integrity/docs, D1 sealed-attempt integrity matrix,
D2 decision semantics + rule (f) + composed schema, D3 immutable sidecar with
package pins + contributors, D4 byte-identical envelope + 16-field ack, D5
zero-write replay / byte-exact self-heal / conflict refusal / no partial or
duplicate delivery on faults, D6 CLI/API + lock + bounded errors, two-disposition
caller trace incl. a real live-record copy (return-for-archival), five
independent copy-based mutants + pristine control. Prints PASS/FAIL per check;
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
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BASE = "2b7243e"
CHANGED = [
    "corpus_architect/__init__.py",
    "corpus_architect/cli.py",
    "corpus_architect/errors.py",
    "docs/HARVEST_HANDOFF.md",
    "pyproject.toml",
]
NEW_FILES = [
    "corpus_architect/disposition.py",
    "tests/test_disposition.py",
    "qa_qc/reports/DBF-G3-DISPOSITION_iter1_coder.md",
]
DISPOSITION_KEYS = [
    "schema_version", "disposition_id", "request_id", "attempt", "actor", "decision",
    "outcome", "destination", "record_sha256", "payload_sha256", "seal_sha256",
    "approved_datasets", "contributors", "package", "recorded_at",
]
ACK_KEYS = [
    "schema_version", "disposition_id", "request_id", "attempt", "decision",
    "destination", "actor", "record_sha256", "payload_sha256", "seal_sha256",
    "disposition_path", "disposition_sha256", "envelope_path", "envelope_sha256",
    "acknowledged_at", "status",
]

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  -- " + detail) if detail else ""))
    return bool(ok)


def run(argv: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(cwd) if cwd else str(REPO), capture_output=True, text=True, env=env)


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args], cwd=REPO)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def payload_sha(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def dir_snapshot(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    if path.is_file():
        return {path.name: sha256_file(path)}
    return {p.relative_to(path).as_posix(): sha256_file(p) for p in sorted(path.rglob("*")) if p.is_file()}


def main() -> int:
    sys.path.insert(0, str(REPO))
    from corpus_architect import disposition, lifecycle
    from corpus_architect.errors import CorpusArchitectError, DispositionError
    from corpus_architect.request import validate_attempt_record

    FIXTURE = json.loads((REPO / "tests/fixtures/valid_attempt_record.json").read_text(encoding="utf-8"))
    SCHEMA = json.loads((REPO / "schemas/attempt_record.schema.json").read_text(encoding="utf-8"))

    # ---------------------------------------------- 0 battery / fences / docs
    p = run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=REPO)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed_n = int(tail.split()[0]) if tail.split() and tail.split()[0].isdigit() else 0
    check("battery: pytest suite passes (>=526, no failures)",
          p.returncode == 0 and passed_n >= 526 and "failed" not in tail, tail)
    p = run([sys.executable, "-m", "pyflakes", "corpus_architect", "tests"], cwd=REPO)
    check("battery: pyflakes 0", p.returncode == 0 and not p.stdout.strip(), f"exit={p.returncode}")
    p = run([sys.executable, "-m", "corpus_architect", "--version"], cwd=REPO)
    check("battery: version 0.10.0", p.returncode == 0 and p.stdout.strip().endswith("0.10.0"), p.stdout.strip())
    check("battery: version literals 0.10.0",
          (REPO / "pyproject.toml").read_text(encoding="utf-8").find('version = "0.10.0"') >= 0
          and (REPO / "corpus_architect/__init__.py").read_text(encoding="utf-8").find('__version__ = "0.10.0"') >= 0)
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
    check("fences: ONLY docs/HARVEST_HANDOFF.md changed under docs", docs_changed == ["docs/HARVEST_HANDOFF.md"],
          str(docs_changed))
    p = git("status", "--porcelain", "-uall")
    status_lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    modified_wt = sorted(ln[3:] for ln in status_lines if ln[:2].strip() == "M")
    untracked_wt = sorted(ln[3:] for ln in status_lines if ln.startswith("??"))
    expected_core_new = {"corpus_architect/disposition.py", "tests/test_disposition.py"}
    core_untracked = [x for x in untracked_wt if x in expected_core_new]
    evidence_untracked = [x for x in untracked_wt if x.startswith("qa_qc/reports/DBF-G3-DISPOSITION_")]
    check("scope: working-tree modified set == expected; only task files + G3 evidence untracked",
          modified_wt == sorted(CHANGED)
          and sorted(core_untracked) == sorted(expected_core_new)
          and len(core_untracked) + len(evidence_untracked) == len(untracked_wt),
          f"modified={modified_wt} untracked={untracked_wt}")
    p = git("diff", BASE, "--name-only", "--", "tests")
    tests_changed = [ln for ln in p.stdout.splitlines() if ln.strip()]
    check("test integrity: no existing test file modified (test_disposition.py is new)",
          not tests_changed and (REPO / "tests/test_disposition.py").is_file()
          and git("cat-file", "-e", f"{BASE}:tests/test_disposition.py").returncode != 0,
          str(tests_changed))
    check("scope: new expected files present", all((REPO / rel).is_file() for rel in NEW_FILES))
    p = git("-C", r"C:\Git\Dataset Harvester", "status", "--porcelain")
    check("fences: Harvester repo clean", not p.stdout.strip(), p.stdout.strip()[:100])
    crs = {}
    for rel in CHANGED + NEW_FILES:
        if (REPO / rel).exists():
            crs[rel] = (REPO / rel).read_bytes().count(b"\r")
    check("EOL: CR=0 on every changed/new file", all(v == 0 for v in crs.values()),
          str({k: v for k, v in crs.items() if v}))
    doc = (REPO / "docs/HARVEST_HANDOFF.md").read_text(encoding="utf-8")
    check("docs: HARVEST_HANDOFF documents decide / immutable record / sidecar+ack / rule (f)",
          "corpus-architect decide" in doc and "architect_decision.json" in doc
          and "architect_decision.ack.json" in doc and "stay immutable" in doc
          and "outbox" in doc.lower())

    # ---------------------------------------------- synthetic attempt builder
    class Attempt:
        def __init__(self, case_dir: Path, rid: str, attempt: int = 1):
            self.case_dir = case_dir
            self.rid = rid
            self.attempt = attempt
            self.request_dir = case_dir / "attempts" / rid
            self.attempt_dir = self.request_dir / f"attempt-{attempt}"
            self.disposition_path = self.attempt_dir / "architect_decision.json"
            self.ack_path = self.attempt_dir / "architect_decision.ack.json"
            self.outbox_dir = self.request_dir / "dispositions"
            self.envelope_name = f"DISP-{rid}-attempt-{attempt}.json"
            self.envelope_path = self.outbox_dir / self.envelope_name
            self.record_path = self.attempt_dir / "attempt_record.json"
            self.seal_path = self.attempt_dir / "attempt_seal.json"
            self.manifest_path = self.attempt_dir / "harvested_datasets" / "harvest_manifest.json"
            self.export_path = self.attempt_dir / "harvested_datasets" / "export_gate_report.json"
            self.protocol_path = self.attempt_dir / "qaqc_protocol.md"

    def build_attempt(root: Path, name: str, rid: str, attempt: int = 1, *,
                      outcome: str = "pass-to-architect", approved=None,
                      include_policy: bool = False, missing: tuple = (),
                      record_mutator=None, export_mutator=None,
                      skip_record_validation: bool = False,
                      seal_request_id: str | None = None, seal_attempt: int | None = None,
                      stale_payload_seal: bool = False, corrupt_seal: bool = False,
                      no_seal: bool = False, tamper_after_seal: bool = False,
                      contributors=None) -> Attempt:
        case_dir = root / name
        case_dir.mkdir(parents=True, exist_ok=True)
        att = Attempt(case_dir, rid, attempt)
        att.attempt_dir.mkdir(parents=True, exist_ok=True)
        rec = copy.deepcopy(FIXTURE)
        rec.pop("architect_decision", None)
        rec.pop("refine_proposal", None)
        rec["request_id"] = rid
        rec["attempt"] = attempt
        rec["outcome"] = outcome
        if approved is not None:
            rec["verdict"]["approved_datasets"] = list(approved)
        rec["handoff"]["request_id"] = rid
        rec["handoff"]["category"] = "python"
        rec["handoff"]["workspace"] = {"request_dir": f"attempts/{rid}"}
        base_rel = f"attempts/{rid}/attempt-{attempt}"
        rec["package"] = {
            "manifest": f"{base_rel}/harvested_datasets/harvest_manifest.json",
            "staging_dir": f"{base_rel}/harvested_datasets/staging",
            "export_report": f"{base_rel}/harvested_datasets/export_gate_report.json",
        }
        rec["verdict"]["protocol"] = f"{base_rel}/qaqc_protocol.md"
        rec["generated"] = {"config": f"{base_rel}/categories.yaml",
                            "kaggle_config": None, "discovery_config": None}
        if record_mutator is not None:
            record_mutator(rec)
        manifest = {
            "run": {"mode": "harvest"}, "categories": [{"category": "python", "train_rows": 20}],
            "datasets": [{"dataset_id": "org/name", "category": "python", "status": "HARVESTED",
                          "records_saved": 20, "sha": "a" * 40}],
        }
        if "manifest" not in missing:
            att.manifest_path.parent.mkdir(parents=True, exist_ok=True)
            att.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        report = {
            "schema": 1, "mode": "export-check",
            "categories": {"python": {
                "views": {}, "view_failures": [],
                "contributors": contributors if contributors is not None else [{
                    "dataset_id": "org/name", "revision": "a" * 40, "category": "python",
                    "rows": 20, "views": ["train.jsonl"], "verdict": "ALLOWED",
                    "reason": "POLICY_RESOLVED", "state_license": "mit",
                    "state_status": "HARVESTED",
                }],
                "blocked": 0}},
            "contributors_total": 1, "contributors_blocked": 0,
            "rows_considered": 20, "view_failures_total": 0,
        }
        if export_mutator is not None:
            export_mutator(report)
        if "export_report" not in missing:
            att.export_path.parent.mkdir(parents=True, exist_ok=True)
            att.export_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if "protocol" not in missing:
            att.protocol_path.write_text("# qaqc protocol\n", encoding="utf-8")
        if include_policy:
            (att.attempt_dir / "license_policy_receipt.json").write_text('{"schema_version": 1}\n', encoding="utf-8")
            (att.attempt_dir / "license_policy.snapshot.yaml").write_text("snapshot_id: S1\n", encoding="utf-8")
        (att.attempt_dir / "request.json").write_text(json.dumps(rec["handoff"], indent=2) + "\n", encoding="utf-8")
        if not skip_record_validation:
            validate_attempt_record(rec)
        record_payload = (json.dumps(rec, indent=2) + "\n").encode("utf-8")
        record_sha = sha256_bytes(record_payload)
        payload_sha_val = payload_sha(rec["handoff"])
        if stale_payload_seal:
            payload_sha_val = "0" * 64
        att.record_path.write_bytes(record_payload)
        seal = {
            "schema_version": 1,
            "request_id": seal_request_id if seal_request_id is not None else rid,
            "attempt": seal_attempt if seal_attempt is not None else attempt,
            "sealed_at": "2026-12-19T00:00:00Z",
            "outcome": outcome,
            "terminal": outcome in {"pass-to-architect", "exhausted", "blocked"},
            "record_sha256": record_sha,
            "payload_sha256": payload_sha_val,
            "record_path": f"attempt-{attempt}/attempt_record.json",
        }
        if tamper_after_seal:
            att.record_path.write_bytes(record_payload + b" ")
        if no_seal:
            pass
        elif corrupt_seal:
            att.seal_path.write_text("{not valid json", encoding="utf-8")
        else:
            att.seal_path.write_text(json.dumps(seal, indent=2) + "\n", encoding="utf-8")
        return att

    def cli_env() -> dict:
        env = dict(os.environ, PYTHONPATH=str(REPO))
        for k in ("CA_LLM_MODEL", "CA_LLM_BASE_URL", "CA_LLM_API_KEY"):
            env.pop(k, None)
        return env

    def decide_cli(att: Attempt, *extra: str, cwd: Path | None = None, fmt: str = "json"):
        return subprocess.run(
            [sys.executable, "-m", "corpus_architect", "decide",
             "--request-dir", str(att.request_dir), "--attempt", str(att.attempt),
             "--actor", "project-architect", "--format", fmt, *extra],
            cwd=str(cwd or att.case_dir), capture_output=True, text=True, env=cli_env(), timeout=60,
        )

    def err_line_ok(stderr: str) -> bool:
        lines = stderr.splitlines()
        return len(lines) == 1 and lines[0].startswith("error:") and "\n" not in lines[0] and len(lines[0]) <= 400

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        # ------------------------------------------ D1 validation matrix
        att = build_attempt(root, "d1_missing_dir", "REQ-2026-12-19-901")
        cp = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "decide", "--request-dir", str(root / "nope"),
             "--attempt", "1", "--decision", "submit", "--actor", "a", "--format", "json"],
            cwd=str(root), capture_output=True, text=True, env=cli_env(), timeout=60)
        check("D1: missing request dir -> bounded error, dir not created",
              cp.returncode == 1 and err_line_ok(cp.stderr) and not (root / "nope").exists(), cp.stderr[:100])
        cp = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "decide", "--request-dir", str(att.request_dir),
             "--attempt", "2", "--decision", "submit", "--actor", "a"],
            cwd=str(root), capture_output=True, text=True, env=cli_env(), timeout=60)
        check("D1: missing attempt dir -> bounded error, no artifact",
              cp.returncode == 1 and err_line_ok(cp.stderr) and not (att.request_dir / "attempt-2").exists())

        for label, kwargs in (
            ("unsealed attempt", {"no_seal": True}),
            ("corrupt seal", {"corrupt_seal": True}),
            ("seal key mismatch (request_id)", {"seal_request_id": "REQ-2026-12-19-999"}),
            ("seal key mismatch (attempt)", {"seal_attempt": 2}),
            ("tampered record bytes (sha mismatch)", {"tamper_after_seal": True}),
            ("payload mismatch", {"stale_payload_seal": True}),
            ("schema-invalid sealed record", {
                "skip_record_validation": True, "approved": ["org/name"],
                "record_mutator": lambda r: r.update({"outcome": "accept"})}),
            ("missing sealed record", {"missing": ("__record__",)}),
        ):
            att = build_attempt(root, "d1_" + re.sub(r"[^a-z0-9]+", "_", label.lower()), "REQ-2026-12-19-902", **kwargs)
            if "missing" in kwargs and "__record__" in kwargs["missing"]:
                att.record_path.unlink()
            snap = dir_snapshot(att.attempt_dir)
            try:
                disposition.decide(att.request_dir, att.attempt, "submit", actor="pa", reason="r")
                check(f"D1: {label} -> bounded DispositionError, no artifacts", False, "accepted")
            except DispositionError as exc:
                ok = isinstance(exc, CorpusArchitectError) and 0 < len(str(exc)) <= 400 and "\n" not in str(exc)
                ok = ok and not att.disposition_path.exists() and not att.outbox_dir.exists() and not att.ack_path.exists()
                ok = ok and dir_snapshot(att.attempt_dir) == snap
                check(f"D1: {label} -> bounded DispositionError, no artifacts", ok, str(exc)[:110])
            except Exception as exc:  # noqa: BLE001
                check(f"D1: {label} -> bounded DispositionError, no artifacts", False,
                      f"wrong {type(exc).__name__}: {exc}")

        # ------------------------------------------ D2 semantics + rule (f)
        att_sub = build_attempt(root, "submit_case", "REQ-2026-12-19-903", approved=["org/name"])
        record_bytes_before = att_sub.record_path.read_bytes()
        seal_bytes_before = att_sub.seal_path.read_bytes()
        r = disposition.decide(att_sub.request_dir, att_sub.attempt, "submit", actor="project-architect",
                               reason="sample review passed")
        check("D2: submit with non-empty approvals accepted under the lock",
              r["replayed"] is False and r["disposition"]["decision"]["decision"] == "submit"
              and r["disposition"]["destination"] == "corpus/approved"
              and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", r["disposition"]["decision"]["decided_at"]) is not None)
        check("D1/D8: sealed record bytes and seal bytes are unchanged after decide",
              att_sub.record_path.read_bytes() == record_bytes_before
              and att_sub.seal_path.read_bytes() == seal_bytes_before)

        att_empty = build_attempt(root, "submit_empty", "REQ-2026-12-19-904", approved=[])
        try:
            disposition.decide(att_empty.request_dir, att_empty.attempt, "submit", actor="pa")
            check("D2: submit with empty approved_datasets refused (rule f)", False, "accepted")
        except DispositionError as exc:
            check("D2: submit with empty approved_datasets refused (rule f)",
                  "rule (f)" in str(exc) and not att_empty.disposition_path.exists()
                  and not att_empty.outbox_dir.exists() and not att_empty.ack_path.exists(), str(exc)[:100])
        r = disposition.decide(att_empty.request_dir, att_empty.attempt, "return-for-archival", actor="pa")
        check("D2: return-for-archival with empty approvals accepted (destination archive)",
              r["disposition"]["decision"]["decision"] == "return-for-archival"
              and r["disposition"]["destination"] == "archive"
              and r["disposition"]["approved_datasets"] == []
              and "reason" not in r["disposition"]["decision"])

        att_nonpass = build_attempt(root, "nonpass", "REQ-2026-12-19-905", outcome="refine", approved=[])
        try:
            disposition.decide(att_nonpass.request_dir, att_nonpass.attempt, "return-for-archival", actor="pa")
            check("D2: non-pass-to-architect outcome refused", False, "accepted")
        except DispositionError as exc:
            check("D2: non-pass-to-architect outcome refused",
                  "only a pass-to-architect attempt" in str(exc) and not att_nonpass.disposition_path.exists(),
                  str(exc)[:100])

        composed = copy.deepcopy(FIXTURE)
        composed.pop("architect_decision", None)
        composed["architect_decision"] = r["disposition"]["decision"]
        import jsonschema
        validator = jsonschema.Draft202012Validator(SCHEMA)
        check("D2: composed record validates against the existing schema (unchanged)",
              not list(validator.iter_errors(composed))
              and set(SCHEMA["properties"]["architect_decision"]["properties"]) == {"decision", "decided_at", "reason"})
        check("D2: decision object key sets (no reason -> 2 keys; with reason -> 3 keys)",
              set(json.loads(att_empty.disposition_path.read_text(encoding="utf-8"))["decision"]) == {"decision", "decided_at"}
              and set(json.loads(att_sub.disposition_path.read_text(encoding="utf-8"))["decision"])
              == {"decision", "decided_at", "reason"})

        # input validation matrix (API)
        att_in = build_attempt(root, "inputs", "REQ-2026-12-19-906", approved=["org/name"])
        bad_calls = [
            ("decision empty", dict(decision="", actor="pa", reason=None)),
            ("decision maybe", dict(decision="maybe", actor="pa", reason=None)),
            ("decision uppercase", dict(decision="SUBMIT", actor="pa", reason=None)),
            ("decision list", dict(decision=["submit"], actor="pa", reason=None)),
            ("decision mapping", dict(decision={"decision": "submit"}, actor="pa", reason=None)),
            ("decision int", dict(decision=7, actor="pa", reason=None)),
            ("decision None", dict(decision=None, actor="pa", reason=None)),
            ("actor empty", dict(decision="submit", actor="", reason=None)),
            ("actor spaces", dict(decision="submit", actor="   ", reason=None)),
            ("actor long", dict(decision="submit", actor="a" * 201, reason=None)),
            ("actor int", dict(decision="submit", actor=5, reason=None)),
            ("reason empty", dict(decision="submit", actor="pa", reason="")),
            ("reason spaces", dict(decision="submit", actor="pa", reason="  ")),
            ("reason long", dict(decision="submit", actor="pa", reason="x" * 1001)),
            ("reason list", dict(decision="submit", actor="pa", reason=["r"])),
        ]
        for label, kw in bad_calls:
            try:
                disposition.decide(att_in.request_dir, att_in.attempt, kw["decision"], actor=kw["actor"], reason=kw["reason"])
                check(f"D2/D6 rejects: {label}", False, "accepted")
            except DispositionError as exc:
                check(f"D2/D6 rejects: {label}",
                      0 < len(str(exc)) <= 400 and "\n" not in str(exc)
                      and not att_in.disposition_path.exists(), str(exc)[:80])
            except Exception as exc:  # noqa: BLE001
                check(f"D2/D6 rejects: {label}", False, f"raw {type(exc).__name__}: {exc}")
        for label, val in (("attempt 0", 0), ("attempt negative", -1), ("attempt true", True),
                           ("attempt float", 1.0), ("attempt str", "1"), ("attempt None", None)):
            try:
                disposition.decide(att_in.request_dir, val, "submit", actor="pa")
                check(f"D2/D6 rejects: {label}", False, "accepted")
            except DispositionError:
                check(f"D2/D6 rejects: {label}", True)
            except Exception as exc:  # noqa: BLE001
                check(f"D2/D6 rejects: {label}", False, f"raw {type(exc).__name__}")

        # ------------------------------------------ D3 document + pins
        doc_doc = r["disposition"]
        expected_contributors = [{
            "dataset_id": "org/name", "category": "python", "revision": "a" * 40,
            "verdict": "ALLOWED", "reason": "POLICY_RESOLVED", "rows": 20}]
        check("D3: sidecar has the exact 15 keys in deterministic order",
              list(doc_doc) == DISPOSITION_KEYS, str(list(doc_doc)))
        check("D3: disposition_id / request_id / attempt / actor / outcome / destination",
              doc_doc["disposition_id"] == f"DISP-REQ-2026-12-19-904-attempt-1"
              and doc_doc["request_id"] == "REQ-2026-12-19-904" and doc_doc["attempt"] == 1
              and doc_doc["actor"] == "pa" and doc_doc["outcome"] == "pass-to-architect"
              and doc_doc["destination"] == "archive")
        check("D3: record/payload/seal hashes recomputed match",
              doc_doc["record_sha256"] == sha256_file(att_empty.record_path)
              and doc_doc["payload_sha256"] == expected_payload_sha(att_empty.record_path)
              and doc_doc["seal_sha256"] == sha256_file(att_empty.seal_path))
        check("D3: contributors projected to the exact 6 fields from the export report",
              doc_doc["contributors"] == expected_contributors
              and all(list(c) == ["dataset_id", "category", "revision", "verdict", "reason", "rows"]
                      for c in doc_doc["contributors"]))
        pkg = doc_doc["package"]
        check("D3: package pins exact keys; required paths+hashes recomputed; optional policy null",
              list(pkg) == ["manifest", "export_report", "protocol", "license_policy_receipt", "license_policy_snapshot"]
              and pkg["manifest"] == {
                  "path": "attempts/REQ-2026-12-19-904/attempt-1/harvested_datasets/harvest_manifest.json",
                  "sha256": sha256_file(att_empty.manifest_path)}
              and pkg["export_report"]["sha256"] == sha256_file(att_empty.export_path)
              and pkg["protocol"]["sha256"] == sha256_file(att_empty.protocol_path)
              and pkg["license_policy_receipt"] is None and pkg["license_policy_snapshot"] is None,
              json.dumps(pkg)[:160])
        check("D3: recorded_at == decision.decided_at; sidecar LF/no CR/trailing newline",
              doc_doc["recorded_at"] == doc_doc["decision"]["decided_at"]
              and b"\r" not in att_empty.disposition_path.read_bytes()
              and att_empty.disposition_path.read_bytes().endswith(b"\n"))

        # optional policy pins + reason with newline + non-ASCII
        att_pol = build_attempt(root, "policy_case", "REQ-2026-12-19-907", approved=["org/name"], include_policy=True)
        rp = disposition.decide(att_pol.request_dir, att_pol.attempt, "submit", actor="pa",
                                reason="line1\nline2 caf\u00e9")
        pkg_p = rp["disposition"]["package"]
        check("D3: optional policy receipt/snapshot pins when present + newline/unicode reason JSON-safe",
              pkg_p["license_policy_receipt"] == {
                  "path": "attempt-1/license_policy_receipt.json",
                  "sha256": sha256_file(att_pol.attempt_dir / "license_policy_receipt.json")}
              and pkg_p["license_policy_snapshot"] == {
                  "path": "attempt-1/license_policy.snapshot.yaml",
                  "sha256": sha256_file(att_pol.attempt_dir / "license_policy.snapshot.yaml")}
              and rp["disposition"]["decision"]["reason"] == "line1\nline2 caf\u00e9")

        for label, kwargs in (
            ("missing manifest", {"missing": ("manifest",)}),
            ("missing export report", {"missing": ("export_report",)}),
            ("missing protocol", {"missing": ("protocol",)}),
            ("export report without category", {
                "export_mutator": lambda rep: rep.update({"categories": {}})}),
            ("export report without contributors list", {
                "export_mutator": lambda rep: rep["categories"].update({"python": {"views": {}, "view_failures": []}})}),
            ("malformed contributor rows", {
                "contributors": [{"dataset_id": "org/name", "category": "python", "revision": "a" * 40,
                                  "verdict": "ALLOWED", "reason": "OK", "rows": -1}]}),
        ):
            a = build_attempt(root, "pkg_" + re.sub(r"[^a-z0-9]+", "_", label.lower()),
                              "REQ-2026-12-19-908", approved=["org/name"], **kwargs)
            try:
                disposition.decide(a.request_dir, a.attempt, "submit", actor="pa")
                check(f"D3: {label} -> bounded refusal, no artifacts", False, "accepted")
            except DispositionError as exc:
                check(f"D3: {label} -> bounded refusal, no artifacts",
                      0 < len(str(exc)) <= 400 and "\n" not in str(exc)
                      and not a.disposition_path.exists() and not a.ack_path.exists() and not a.outbox_dir.exists(),
                      str(exc)[:90])
            except Exception as exc:  # noqa: BLE001
                check(f"D3: {label} -> bounded refusal, no artifacts", False, f"raw {type(exc).__name__}")

        # cross-cwd CLI decide (resolution via attempt-dir rebase)
        att_cwd = build_attempt(root, "cross_cwd", "REQ-2026-12-19-909", approved=["org/name"])
        other = root / "other_cwd"
        other.mkdir()
        cp = decide_cli(att_cwd, "--decision", "submit", cwd=other)
        check("D3/D6: CLI decide works from a different cwd (artifact resolution rebased onto attempt dir)",
              cp.returncode == 0 and att_cwd.disposition_path.is_file(), cp.stderr[:120])

        # ------------------------------------------ D4 envelope + ack
        att = build_attempt(root, "d4_default", "REQ-2026-12-19-910", approved=["org/name"])
        cp = decide_cli(att, "--decision", "submit", "--reason", "ok")
        ack = json.loads(att.ack_path.read_text(encoding="utf-8")) if att.ack_path.exists() else {}
        dispo = json.loads(att.disposition_path.read_text(encoding="utf-8")) if att.disposition_path.exists() else {}
        check("D4: default outbox <request_dir>/dispositions/<DISP-...>.json byte-identical to sidecar",
              cp.returncode == 0 and att.envelope_path.is_file()
              and att.envelope_path.read_bytes() == att.disposition_path.read_bytes())
        check("D4: ack exact 16 keys with matching hashes/paths/deterministic acknowledged_at",
              list(ack) == ACK_KEYS and ack["schema_version"] == 1
              and ack["disposition_id"] == f"DISP-REQ-2026-12-19-910-attempt-1"
              and ack["decision"] == "submit" and ack["destination"] == "corpus/approved"
              and ack["actor"] == "project-architect"
              and ack["record_sha256"] == dispo["record_sha256"]
              and ack["payload_sha256"] == dispo["payload_sha256"]
              and ack["seal_sha256"] == dispo["seal_sha256"]
              and ack["disposition_path"] == att.disposition_path.as_posix()
              and ack["disposition_sha256"] == sha256_file(att.disposition_path)
              and ack["envelope_path"] == att.envelope_path.as_posix()
              and ack["envelope_sha256"] == sha256_file(att.envelope_path)
              and ack["acknowledged_at"] == dispo["recorded_at"]
              and ack["status"] == "acknowledged", str(ack)[:160])
        check("D4: envelope + ack are LF-only JSON with trailing newline",
              b"\r" not in att.ack_path.read_bytes() and att.ack_path.read_bytes().endswith(b"\n")
              and b"\r" not in att.envelope_path.read_bytes())

        att_custom = build_attempt(root, "d4_custom", "REQ-2026-12-19-911", approved=["org/name"])
        custom_dir = root / "custom_outbox"
        cp = decide_cli(att_custom, "--decision", "submit", "--outbox", str(custom_dir))
        custom_env = custom_dir / "DISP-REQ-2026-12-19-911-attempt-1.json"
        ack_c = json.loads(att_custom.ack_path.read_text(encoding="utf-8")) if att_custom.ack_path.exists() else {}
        check("D4: custom --outbox used, created, default dispositions/ untouched, ack points to custom",
              cp.returncode == 0 and custom_env.is_file()
              and custom_env.read_bytes() == att_custom.disposition_path.read_bytes()
              and not att_custom.outbox_dir.exists()
              and ack_c.get("envelope_path") == custom_env.as_posix()
              and ack_c.get("envelope_sha256") == sha256_file(custom_env), cp.stderr[:120])

        # ------------------------------------------ D5 replay / self-heal / conflict
        att = build_attempt(root, "d5_replay", "REQ-2026-12-19-912", approved=["org/name"])
        cp = decide_cli(att, "--decision", "submit", "--reason", "r1")
        files = [att.disposition_path, att.envelope_path, att.ack_path, att.record_path, att.seal_path]
        before_bytes = {f: f.read_bytes() for f in files}
        before_mtimes = {f: f.stat().st_mtime_ns for f in files}
        dir_before = dir_snapshot(att.request_dir)
        cp2 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        out_json = json.loads(cp2.stdout) if cp2.returncode == 0 else {}
        check("D5: identical replay via CLI exits 0, replayed=true, replay JSON identical content",
              cp.returncode == 0 and cp2.returncode == 0 and out_json.get("replayed") is True
              and out_json.get("disposition") == json.loads(cp.stdout)["disposition"]
              and out_json.get("ack") == json.loads(cp.stdout)["ack"], cp2.stderr[:120])
        check("D5: replay is zero-write (bytes and mtimes unchanged; no duplicate envelope)",
              all(f.read_bytes() == before_bytes[f] and f.stat().st_mtime_ns == before_mtimes[f] for f in files)
              and dir_snapshot(att.request_dir) == dir_before)
        cmd = decide_cli(att, "--decision", "submit", "--reason", "r1", fmt="md")
        check("D5: md replay output carries replay: note and exit 0",
              cmd.returncode == 0 and "replay:" in cmd.stdout and "disposition:" in cmd.stdout)

        # self-heal missing envelope
        att.envelope_path.unlink()
        cp3 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: missing envelope self-heals byte-identically; sidecar/ack/record/seal untouched",
              cp3.returncode == 0 and att.envelope_path.read_bytes() == before_bytes[att.disposition_path]
              and att.ack_path.read_bytes() == before_bytes[att.ack_path]
              and att.disposition_path.read_bytes() == before_bytes[att.disposition_path]
              and att.record_path.read_bytes() == before_bytes[att.record_path]
              and att.seal_path.read_bytes() == before_bytes[att.seal_path], cp3.stderr[:120])
        # self-heal missing ack
        att.ack_path.unlink()
        cp4 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: missing ack self-heals byte-identically; sidecar/envelope untouched",
              cp4.returncode == 0 and att.ack_path.read_bytes() == before_bytes[att.ack_path]
              and att.disposition_path.read_bytes() == before_bytes[att.disposition_path]
              and att.envelope_path.read_bytes() == before_bytes[att.envelope_path], cp4.stderr[:120])
        # self-heal both missing
        att.ack_path.unlink(); att.envelope_path.unlink()
        cp5 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: missing envelope+ack both self-heal byte-identically",
              cp5.returncode == 0 and att.envelope_path.read_bytes() == before_bytes[att.envelope_path]
              and att.ack_path.read_bytes() == before_bytes[att.ack_path]
              and att.disposition_path.read_bytes() == before_bytes[att.disposition_path])
        # divergent envelope / ack
        att.env_div = att.envelope_path
        att.env_div.write_bytes(att.envelope_path.read_bytes() + b" ")
        snap = dir_snapshot(att.attempt_dir)
        cp6 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: divergent envelope -> bounded error, nothing overwritten",
              cp6.returncode == 1 and err_line_ok(cp6.stderr)
              and att.env_div.read_bytes() == before_bytes[att.envelope_path] + b" "
              and dir_snapshot(att.attempt_dir) == snap, cp6.stderr[:110])
        att.envelope_path.write_bytes(before_bytes[att.envelope_path])
        att.ack_path.write_bytes(before_bytes[att.ack_path] + b" ")
        snap = dir_snapshot(att.attempt_dir)
        cp7 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: divergent ack -> bounded error, nothing overwritten",
              cp7.returncode == 1 and err_line_ok(cp7.stderr)
              and att.ack_path.read_bytes() == before_bytes[att.ack_path] + b" "
              and dir_snapshot(att.attempt_dir) == snap, cp7.stderr[:110])
        att.ack_path.write_bytes(before_bytes[att.ack_path])
        # partial-write check: divergent ack + missing envelope -> error AND envelope stays absent
        att.envelope_path.unlink()
        att.ack_path.write_bytes(before_bytes[att.ack_path] + b" ")
        cp8 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: divergent ack with missing envelope -> bounded error and NO envelope written (no partial mutation)",
              cp8.returncode == 1 and err_line_ok(cp8.stderr) and not att.envelope_path.exists()
              and att.ack_path.read_bytes() == before_bytes[att.ack_path] + b" ", cp8.stderr[:110])
        att.ack_path.write_bytes(before_bytes[att.ack_path])
        # corrupt sidecar
        att.disposition_path.write_text("{corrupt", encoding="utf-8")
        snap = dir_snapshot(att.request_dir)
        cp9 = decide_cli(att, "--decision", "submit", "--reason", "r1")
        check("D5: corrupt sidecar -> bounded integrity error, nothing overwritten",
              cp9.returncode == 1 and err_line_ok(cp9.stderr)
              and att.disposition_path.read_text(encoding="utf-8") == "{corrupt"
              and dir_snapshot(att.request_dir) == snap, cp9.stderr[:110])

        # conflicts on a fresh disposition
        attc = build_attempt(root, "d5_conflict", "REQ-2026-12-19-913", approved=["org/name"])
        cp = decide_cli(attc, "--decision", "submit", "--reason", "r1")
        conflict_snap = dir_snapshot(attc.request_dir)
        for label, extra in (
            ("different decision", ["--decision", "return-for-archival", "--reason", "r1"]),
            ("different reason", ["--decision", "submit", "--reason", "r2"]),
            ("missing reason", ["--decision", "submit"]),
            ("different actor", ["--decision", "submit", "--reason", "r1", "--actor", "other-actor"]),
        ):
            cp = decide_cli(attc, *extra)
            check(f"D5: conflict ({label}) -> bounded conflicting-disposition error, zero mutation",
                  cp.returncode == 1 and err_line_ok(cp.stderr) and "conflicting disposition" in cp.stderr
                  and dir_snapshot(attc.request_dir) == conflict_snap, cp.stderr[:110])
        # same decision with no reason replays when original had no reason
        attn = build_attempt(root, "d5_noreason", "REQ-2026-12-19-914", approved=["org/name"])
        cp = decide_cli(attn, "--decision", "submit")
        cp2 = decide_cli(attn, "--decision", "submit")
        check("D5: no-reason ruling replays identically (absent == None)",
              cp.returncode == 0 and cp2.returncode == 0 and json.loads(cp2.stdout)["replayed"] is True)

        # ---- adversarial outbox replay (must not duplicate delivery or partially write)
        attx = build_attempt(root, "d5_outbox", "REQ-2026-12-19-915", approved=["org/name"])
        cp = decide_cli(attx, "--decision", "submit", "--reason", "r1")
        ob_snap = dir_snapshot(attx.request_dir)
        other_out = root / "other_outbox"
        cpx = decide_cli(attx, "--decision", "submit", "--reason", "r1", "--outbox", str(other_out))
        other_files = [p for p in other_out.rglob("*") if p.is_file()] if other_out.exists() else []
        check("D5: replay with a different --outbox refused; no envelope written in the new outbox; no mutation",
              cp.returncode == 0 and cpx.returncode == 1 and err_line_ok(cpx.stderr)
              and not other_files and dir_snapshot(attx.request_dir) == ob_snap,
              f"rc={cpx.returncode} new_outbox_files={len(other_files)} err={cpx.stderr[:110]!r}")
        # ack deleted + default envelope present + different --outbox: must refuse, no new envelope/ack
        attx.ack_path.unlink()
        other_out2 = root / "other_outbox2"
        cpy = decide_cli(attx, "--decision", "submit", "--reason", "r1", "--outbox", str(other_out2))
        other_files2 = [p for p in other_out2.rglob("*") if p.is_file()] if other_out2.exists() else []
        check("D5: replay with ack missing + different --outbox refused; default envelope kept; no duplicate/ack",
              cpy.returncode == 1 and err_line_ok(cpy.stderr) and not other_files2
              and not attx.ack_path.exists()
              and attx.envelope_path.read_bytes() == attx.disposition_path.read_bytes(),
              f"rc={cpy.returncode} new_outbox_files={len(other_files2)} ack={attx.ack_path.exists()} err={cpy.stderr[:110]!r}")

        # ------------------------------------------ D6 CLI / lock / trace
        att_trace = build_attempt(root, "trace_submit", "REQ-2026-12-19-916", approved=["org/name"])
        cp = decide_cli(att_trace, "--decision", "submit", "--reason", "trace submit")
        out = json.loads(cp.stdout) if cp.returncode == 0 else {}
        check("trace: CLI submit returns deterministic JSON {replayed,disposition,ack} tied to package hashes",
              cp.returncode == 0 and list(out) == ["replayed", "disposition", "ack"]
              and out["replayed"] is False
              and out["ack"]["disposition_sha256"] == sha256_file(att_trace.disposition_path)
              and out["ack"]["envelope_sha256"] == sha256_file(att_trace.envelope_path)
              and out["disposition"]["package"]["manifest"]["sha256"] == sha256_file(att_trace.manifest_path),
              cp.stderr[:120])

        # real live-record copy trace (return-for-archival on REQ-2026-12-15-001 attempt 1)
        live_src = REPO / "attempts" / "REQ-2026-12-15-001" / "attempt-1"
        if (live_src / "attempt_record.json").is_file():
            live_case = root / "trace_live"
            live_att_dir = live_case / "attempts" / "REQ-2026-12-15-001" / "attempt-1"
            shutil.copytree(live_src, live_att_dir)
            lrec_obj = json.loads((live_att_dir / "attempt_record.json").read_text(encoding="utf-8"))
            rec_bytes = (live_att_dir / "attempt_record.json").read_bytes()
            lseal = {
                "schema_version": 1, "request_id": lrec_obj["request_id"], "attempt": lrec_obj["attempt"],
                "sealed_at": "2026-12-19T00:00:00Z", "outcome": lrec_obj["outcome"],
                "terminal": True, "record_sha256": sha256_bytes(rec_bytes),
                "payload_sha256": payload_sha(lrec_obj["handoff"]),
                "record_path": "attempt-1/attempt_record.json",
            }
            (live_att_dir / "attempt_seal.json").write_text(json.dumps(lseal, indent=2) + "\n", encoding="utf-8")
            live_rd = live_case / "attempts" / "REQ-2026-12-15-001"
            cp = subprocess.run(
                [sys.executable, "-m", "corpus_architect", "decide", "--request-dir", str(live_rd),
                 "--attempt", "1", "--decision", "return-for-archival", "--actor", "project-architect",
                 "--reason", "no approved datasets in live attempt", "--format", "json"],
                cwd=str(live_case), capture_output=True, text=True, env=cli_env(), timeout=60)
            lout = json.loads(cp.stdout) if cp.returncode == 0 else {}
            check("trace: real live REQ-2026-12-15-001 record copy ruled return-for-archival, ack tied to real package",
                  cp.returncode == 0 and lout.get("ack", {}).get("decision") == "return-for-archival"
                  and lout["disposition"]["destination"] == "archive"
                  and lout["disposition"]["approved_datasets"] == lrec_obj["verdict"]["approved_datasets"]
                  and lout["disposition"]["record_sha256"] == sha256_bytes(rec_bytes)
                  and isinstance(lout["disposition"]["contributors"], list)
                  and all(list(c) == ["dataset_id", "category", "revision", "verdict", "reason", "rows"]
                          for c in lout["disposition"]["contributors"])
                  and lout["ack"]["disposition_sha256"] == sha256_file(live_att_dir / "architect_decision.json"),
                  cp.stderr[:140] or str(lout)[:140])
        else:
            check("trace: real live REQ-2026-12-15-001 record copy trace", False, "live scratch record missing")

        # API lock spy
        spy = {"n": 0}
        real_lock = disposition.lifecycle.request_lock
        class SpyLock:
            def __init__(self, *a, **k):
                spy["n"] += 1
                self.inner = real_lock(*a, **k)
            def __enter__(self):
                return self.inner.__enter__()
            def __exit__(self, *exc):
                return self.inner.__exit__(*exc)
        att_lock = build_attempt(root, "lock_spy", "REQ-2026-12-19-917", approved=["org/name"])
        disposition.lifecycle.request_lock = SpyLock
        try:
            disposition.decide(att_lock.request_dir, att_lock.attempt, "submit", actor="pa")
        finally:
            disposition.lifecycle.request_lock = real_lock
        check("D6: decide runs under lifecycle.request_lock", spy["n"] >= 1, f"lock acquisitions={spy['n']}")

        # concurrent identical decide via CLI -> one completion, no duplicate/corruption
        att_conc = build_attempt(root, "concurrent", "REQ-2026-12-19-918", approved=["org/name"])
        argv = [sys.executable, "-m", "corpus_architect", "decide", "--request-dir", str(att_conc.request_dir),
                "--attempt", "1", "--decision", "submit", "--actor", "pa", "--reason", "race", "--format", "json"]
        procs = [subprocess.Popen(argv, cwd=str(att_conc.case_dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, env=cli_env()) for _ in range(2)]
        res = [p.communicate(timeout=60) for p in procs]
        codes = [p.returncode for p in procs]
        env_files = sorted(p.name for p in att_conc.outbox_dir.iterdir() if p.is_file()) if att_conc.outbox_dir.exists() else []
        replay_flags = []
        for out_s, err_s in res:
            try:
                replay_flags.append(json.loads(out_s).get("replayed"))
            except Exception:  # noqa: BLE001
                replay_flags.append(None)
        ack_conc = json.loads(att_conc.ack_path.read_text(encoding="utf-8")) if att_conc.ack_path.exists() else {}
        check("D6: concurrent identical decide serialize (both exit 0, one write + one replay, one envelope/ack)",
              codes == [0, 0] and sorted(bool(x) for x in replay_flags) == [False, True]
              and env_files == [att_conc.envelope_name]
              and ack_conc.get("disposition_sha256") == sha256_file(att_conc.disposition_path)
              and ack_conc.get("envelope_sha256") == sha256_file(att_conc.envelope_path),
              f"codes={codes} replays={replay_flags} envelopes={env_files}")

        # bounded CLI errors
        att_bad = build_attempt(root, "cli_bad", "REQ-2026-12-19-919", approved=[])
        cp = decide_cli(att_bad, "--decision", "maybe")
        check("D6: bad --decision -> exit 1 one bounded error line (not argparse exit 2)",
              cp.returncode == 1 and err_line_ok(cp.stderr), f"rc={cp.returncode} err={cp.stderr[:100]!r}")
        cp = decide_cli(att_bad, "--decision", "submit")
        check("D6: submit empty approvals via CLI -> exit 1 bounded error",
              cp.returncode == 1 and err_line_ok(cp.stderr) and "rule (f)" in cp.stderr)
        cp = decide_cli(att_bad, "--decision", "return-for-archival", fmt="md")
        check("D6: md output summary fields + exit 0",
              cp.returncode == 0 and "disposition:" in cp.stdout and "decision: return-for-archival" in cp.stdout
              and "destination: archive" in cp.stdout and "actor: project-architect" in cp.stdout
              and "record_sha256:" in cp.stdout and "ack_path:" in cp.stdout, cp.stdout[:120])

        # ------------------------------------------ mutants on copies
        MUTANTS = [
            ("(a) mutate sealed record on decide", "corpus_architect/disposition.py",
             "    record, record_sha, payload_sha = _load_sealed_record(attempt_dir, attempt, seal)",
             "    record, record_sha, payload_sha = _load_sealed_record(attempt_dir, attempt, seal)\n"
             "    (attempt_dir / lifecycle.RECORD_FILENAME).write_bytes((attempt_dir / lifecycle.RECORD_FILENAME).read_bytes() + b' ')",
             "test_decide_never_touches_sealed_record_bytes"),
            ("(b) submit with empty approvals accepted", "corpus_architect/disposition.py",
             "    if decision == DECISION_SUBMIT and not approved_datasets:",
             "    if False:",
             "test_submit_with_empty_approvals_refused_rule_f"),
            ("(c) rewrite envelope on identical replay", "corpus_architect/disposition.py",
             "    if not envelope_present:\n        _ensure_outbox_dir(outbox_dir)\n"
             "        _exclusive_write(envelope_path, disposition_payload, \"outbox envelope\")",
             "    if True:\n        _ensure_outbox_dir(outbox_dir)\n"
             "        envelope_path.write_bytes(disposition_payload)",
             "test_replay_is_zero_write"),
            ("(d) accept conflicting disposition", "corpus_architect/disposition.py",
             "        if _semantics(existing) != expected_semantics:",
             "        if False:",
             "test_conflicting_disposition_decision_refused"),
            ("(e) skip seal record_sha256 check", "corpus_architect/disposition.py",
             '    if record_sha != seal["record_sha256"]:',
             "    if False:",
             "test_decide_refuses_tampered_record_sha"),
        ]

        def copy_repo(dest: Path) -> None:
            for name in ("corpus_architect", "tests", "schemas", "docs"):
                shutil.copytree(REPO / name, dest / name)
            shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")

        def run_target(cwd: Path, selector: str) -> tuple[int, str]:
            pr = run([sys.executable, "-m", "pytest", "tests/test_disposition.py", "-q", "-k", selector], cwd=cwd)
            return pr.returncode, (pr.stdout + pr.stderr)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as mtd:
            control = Path(mtd) / "control"
            control.mkdir()
            copy_repo(control)
            control_rc = [run_target(control, sel)[0] for *_, sel in MUTANTS]
            check("mutants: pristine control passes all five kill tests", all(rc == 0 for rc in control_rc),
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
                check(f"mutant {label} killed", rc == 1 and "failed" in out.lower(), f"rc={rc} selector={selector}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


def expected_payload_sha(record_path: Path) -> str:
    rec = json.loads(record_path.read_text(encoding="utf-8"))
    return payload_sha(rec["handoff"])


if __name__ == "__main__":
    raise SystemExit(main())
