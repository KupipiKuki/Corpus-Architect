#!/usr/bin/env python
"""Independent executable probe for the five DBF-G1-POLICY adversarial vectors.

Run from the CA repo root:
    python qa_qc/reports/DBF-G1-POLICY_iter1_qa_evidence/probe_g1_adversarial.py

Covers (handoff DBF-G1-POLICY_qaqc_handoff_iter2.md §4 item 6):
  A. two-entry partial apply (first CLI ok, second rc 1) blocks finalization with
     the complete artifact/absence assertions;
  B. final report with an applied key's verdict overwritten / contributor missing
     -> verify_failed blocks, no record;
  C. duplicate snapshot keys -> bounded error before any invocation (loader + CLI);
  D. case-differing dataset id -> never matches, no CLI call, no case folding;
  E. valid absent 40-hex revision -> unmatched, no CLI call, not a failure.
Self-contained fake-harvester stub (no Harvester needed). Prints PASS/FAIL per
check; exits 0 only if all pass.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402

from corpus_architect import license_policy as LP, loop  # noqa: E402
from corpus_architect.errors import CorpusArchitectError, LicensePolicyError  # noqa: E402

REV_A = "a" * 40
REV_B = "b" * 40
REV_C = "c" * 40

STUB_SRC = r'''
import json, os, sys
from pathlib import Path
import yaml

args = sys.argv[1:]
spec = json.loads(Path(os.environ["ADV_SPEC"]).read_text(encoding="utf-8"))
log_path = Path(os.environ["ADV_LOG"])
state_dir = log_path.parent

def flag(name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None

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

decisions_path = state_dir / "decisions.jsonl"
marker = state_dir / "decided.marker"

if phase == "decide-license":
    ds = flag("--decide-license")
    rec = {
        "dataset_id": ds,
        "category": flag("--category"),
        "sha": flag("--decision-sha"),
        "decision": flag("--decision"),
        "decided_by": flag("--decided-by"),
        "note": flag("--decision-note"),
    }
    fail = spec.get("decide_exit_by_dataset", {}).get(ds, spec.get("decide_exit", 0))
    if fail == 0:
        with decisions_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        marker.write_text("1", encoding="utf-8")
    sys.exit(fail)

if phase == "harvest":
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "harvest_manifest.json").write_text(json.dumps(spec["manifest"]), encoding="utf-8")
    staging = out_dir / "python" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "s.jsonl").write_text("{}\n", encoding="utf-8")
    sys.exit(0)

if phase == "export-check":
    report = json.loads(json.dumps(spec["export_report"]))
    is_final = marker.exists()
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
    if is_final:
        for ds, ov in spec.get("final_overrides", {}).items():
            for cat in report.get("categories", {}).values():
                for c in cat.get("contributors", []):
                    if c["dataset_id"] == ds:
                        c.update(ov)
        drop = spec.get("final_drop", [])
        if drop:
            for cat in report.get("categories", {}).values():
                cat["contributors"] = [c for c in cat["contributors"] if c["dataset_id"] not in drop]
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


def contributor(dataset_id: str, revision: str, rows: int = 15) -> dict:
    return {
        "dataset_id": dataset_id, "revision": revision, "category": "python",
        "rows": rows, "views": ["train.jsonl"], "verdict": "REVIEW",
        "reason": "LICENSE_MISSING", "state_license": None, "state_status": "HARVESTED",
    }


def entry(dataset_id: str, revision: str = REV_A, decision: str = "allow") -> dict:
    return {
        "dataset_id": dataset_id, "category": "python", "revision": revision,
        "decision": decision, "reviewer": "owner",
        "rationale": f"adversarial probe rationale for {dataset_id}",
        "evidence_reference": "adversarial-probe-evidence",
    }


def snapshot(entries: list[dict]) -> dict:
    return {
        "snapshot_id": "ADV-PROBE-1", "scope": "private-internal",
        "approved_by": "owner", "approved_at": "2026-12-17",
        "approval_reference": "adversarial-probe-evidence", "entries": entries,
    }


def flow_spec(contributors: list[dict]) -> dict:
    total = sum(c["rows"] for c in contributors)
    report = {
        "schema": 1, "mode": "export-check",
        "categories": {"python": {
            "views": {}, "view_failures": [], "contributors": contributors,
            "blocked": sum(1 for c in contributors if c["verdict"] != "ALLOWED"),
        }},
        "contributors_total": len(contributors),
        "contributors_blocked": sum(1 for c in contributors if c["verdict"] != "ALLOWED"),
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
    return {"manifest": manifest, "export_report": report, "decide_exit": 0}


def request_for(request_id: str) -> dict:
    return {
        "request_id": request_id, "category": "python", "intent": "adversarial probe flow",
        "shape": {"modality": "code", "seq_len": 300, "verifier": "python_ast_exec"},
        "search": ["adversarial probe query"],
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


class Flow:
    """One isolated case dir + stub + spec + env; runs loop.run_attempt."""

    def __init__(self, root: Path, name: str, contributors: list[dict], spec_extra: dict | None = None):
        self.case_dir = root / name
        self.case_dir.mkdir()
        self.stub = root / "stub_harvester.py"
        spec = flow_spec(contributors)
        spec.update(spec_extra or {})
        self.spec_path = self.case_dir / "spec.json"
        self.spec_path.write_text(json.dumps(spec), encoding="utf-8")
        self.log_path = self.case_dir / "log.jsonl"
        self.request_id = f"REQ-2026-12-17-9{len(RESULTS):02d}"
        self.request = request_for(self.request_id)

    def run(self, snap: dict | None):
        saved_cwd = os.getcwd()
        os.chdir(self.case_dir)
        os.environ["ADV_SPEC"] = str(self.spec_path)
        os.environ["ADV_LOG"] = str(self.log_path)
        snap_path = self.case_dir / "snapshot.yaml"
        policy = None
        if snap is not None:
            snap_path.write_text(yaml.safe_dump(snap, sort_keys=False), encoding="utf-8")
            policy = LP.load_policy_snapshot(snap_path)
        res, exc = None, None
        try:
            res = loop.run_attempt(
                self.request, self.stub,
                {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
                license_policy=policy,
            )
        except Exception as e:  # noqa: BLE001
            exc = e
        finally:
            os.chdir(saved_cwd)
        self.attempt_dir = self.case_dir / "attempts" / self.request_id / "attempt-1"
        self.snap_path = snap_path
        return res, exc

    def phases(self) -> list[str]:
        if not self.log_path.exists():
            return []
        return [json.loads(ln)["phase"] for ln in self.log_path.read_text(encoding="utf-8").splitlines()]

    def receipt(self) -> dict:
        return json.loads((self.attempt_dir / "license_policy_receipt.json").read_text(encoding="utf-8"))

    def rail(self) -> list[dict]:
        return json.loads((self.attempt_dir / "invocations.json").read_text(encoding="utf-8"))

    def final_report(self) -> dict:
        return json.loads((self.attempt_dir / "harvested_datasets" / "export_gate_report.json").read_text(encoding="utf-8"))

    def discovery_report(self) -> dict:
        return json.loads((self.attempt_dir / "harvested_datasets" / "export_gate_report.discovery.json").read_text(encoding="utf-8"))

    def record_exists(self) -> bool:
        return (self.attempt_dir / "attempt_record.json").exists()

    def lessons_exist(self) -> bool:
        return (self.case_dir / "attempts" / self.request_id / "lessons_learned.jsonl").exists()

    def decisions(self) -> list[dict]:
        p = self.case_dir / "decisions.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines()]

    def verdicts(self, report: dict) -> dict[str, tuple]:
        return {c["dataset_id"]: (c.get("verdict"), c.get("reason"))
                for c in report["categories"]["python"]["contributors"]}


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "stub_harvester.py").write_text(STUB_SRC, encoding="utf-8", newline="\n")

        # ---------------- Vector A: two-entry partial apply -----------------
        flow = Flow(
            root, "vectorA_partial_apply",
            [contributor("org/a", REV_A), contributor("org/c", REV_C),
             contributor("org/b", REV_B, 5)],
            {"decide_exit_by_dataset": {"org/c": 1}},
        )
        res, exc = flow.run(snapshot([entry("org/a", REV_A), entry("org/c", REV_C)]))
        phases = flow.phases()
        check("A. partial apply raises bounded LicensePolicyError (apply_failed=1)",
              isinstance(exc, LicensePolicyError) and isinstance(exc, CorpusArchitectError)
              and "apply_failed=1" in str(exc) and "\n" not in str(exc) and len(str(exc)) <= 400,
              (str(exc)[:120] if exc else f"no exception; res={res!r}")[:120])
        if isinstance(exc, LicensePolicyError):
            receipt = flow.receipt()
            entries = receipt["entries"]
            check("A. partial apply phases: discovery -> 2 decide -> final, no clear-request",
                  phases == ["open-request", "harvest", "export-check", "decide-license",
                             "decide-license", "export-check"],
                  str(phases))
            check("A. partial apply receipt counts/status (applied=1, apply_failed=1, unlisted=1, blocked)",
                  receipt["status"] == "blocked" and receipt["counts"] == {
                      "applied": 1, "already_applied": 0, "unmatched": 0, "unlisted": 1,
                      "conflict": 0, "apply_failed": 1, "verify_failed": 0},
                  json.dumps(receipt["counts"]))
            check("A. partial apply per-entry outcomes (org/a applied exit 0, org/c apply_failed exit 1)",
                  len(entries) == 2
                  and entries[0]["dataset_id"] == "org/a" and entries[0]["outcome"] == "applied"
                  and entries[0]["cli_exit_code"] == 0
                  and (entries[0]["final_verdict"], entries[0]["final_reason"]) == ("ALLOWED", "DECISION_ALLOW")
                  and entries[1]["dataset_id"] == "org/c" and entries[1]["outcome"] == "apply_failed"
                  and entries[1]["cli_exit_code"] == 1
                  and (entries[1]["final_verdict"], entries[1]["final_reason"]) == ("REVIEW", "LICENSE_MISSING"),
                  f"{entries[0]['dataset_id']}={entries[0]['outcome']}/{entries[0]['final_verdict']}; "
                  f"{entries[1]['dataset_id']}={entries[1]['outcome']}/{entries[1]['final_verdict']}")
            rail = flow.rail()
            decide_rail = [r for r in rail if r.get("phase") == "decide-license"]
            check("A. partial apply rail has 2 decide calls with exit codes [0, 1]",
                  [r.get("exit_code") for r in decide_rail] == [0, 1],
                  str([r.get("exit_code") for r in decide_rail]))
            check("A. partial apply writes receipt + frozen snapshot + rail; NO record/lessons/clear",
                  (flow.attempt_dir / "license_policy_receipt.json").exists()
                  and (flow.attempt_dir / "license_policy.snapshot.yaml").read_bytes() == flow.snap_path.read_bytes()
                  and (flow.attempt_dir / "invocations.json").exists()
                  and not flow.record_exists() and not flow.lessons_exist()
                  and "clear-request" not in phases,
                  f"record={flow.record_exists()} lessons={flow.lessons_exist()}")
            check("A. partial apply: only org/a decision appended; org/c rejected; reports correct",
                  [d["dataset_id"] for d in flow.decisions()] == ["org/a"]
                  and flow.verdicts(flow.discovery_report())["org/a"] == ("REVIEW", "LICENSE_MISSING")
                  and flow.verdicts(flow.final_report())["org/a"] == ("ALLOWED", "DECISION_ALLOW")
                  and flow.verdicts(flow.final_report())["org/c"] == ("REVIEW", "LICENSE_MISSING")
                  and flow.verdicts(flow.final_report())["org/b"] == ("REVIEW", "LICENSE_MISSING"),
                  f"decisions={[d['dataset_id'] for d in flow.decisions()]}")

        # ---------------- Vector B1: final report verdict overwritten ------
        flow = Flow(
            root, "vectorB1_overwritten_verdict", [contributor("org/a", REV_A)],
            {"final_overrides": {"org/a": {"verdict": "ALLOWED", "reason": "LICENSED"}}},
        )
        res, exc = flow.run(snapshot([entry("org/a", REV_A)]))
        phases = flow.phases()
        if isinstance(exc, LicensePolicyError):
            receipt = flow.receipt()
            ent = receipt["entries"][0]
            check("B1. overwritten final verdict/reason -> verify_failed blocks, bounded error",
                  isinstance(exc, CorpusArchitectError) and "verify_failed=1" in str(exc)
                  and "\n" not in str(exc) and len(str(exc)) <= 400,
                  str(exc)[:120])
            check("B1. receipt: verify_failed=1 blocked; entry final (ALLOWED, LICENSED)",
                  receipt["status"] == "blocked" and receipt["counts"]["verify_failed"] == 1
                  and receipt["counts"]["applied"] == 0
                  and ent["outcome"] == "verify_failed" and ent["cli_exit_code"] == 0
                  and (ent["final_verdict"], ent["final_reason"]) == ("ALLOWED", "LICENSED"),
                  f"outcome={ent['outcome']} counts={receipt['counts']} final=({ent['final_verdict']}, {ent['final_reason']})")
            check("B1. no record, no lessons, no clear-request, rail has decide+final check",
                  not flow.record_exists() and not flow.lessons_exist() and "clear-request" not in phases
                  and "decide-license" in phases and phases.count("export-check") == 2
                  and (flow.attempt_dir / "license_policy.snapshot.yaml").read_bytes() == flow.snap_path.read_bytes(),
                  str(phases))
        else:
            check("B1. overwritten final verdict raised LicensePolicyError", False, repr(exc))

        # ---------------- Vector B2: final report contributor missing -------
        flow = Flow(
            root, "vectorB2_missing_contributor", [contributor("org/a", REV_A)],
            {"final_drop": ["org/a"]},
        )
        res, exc = flow.run(snapshot([entry("org/a", REV_A)]))
        phases = flow.phases()
        if isinstance(exc, LicensePolicyError):
            receipt = flow.receipt()
            ent = receipt["entries"][0]
            check("B2. missing final contributor -> verify_failed blocks, no record/lessons/clear",
                  "verify_failed=1" in str(exc) and "\n" not in str(exc)
                  and receipt["status"] == "blocked" and receipt["counts"]["verify_failed"] == 1
                  and ent["outcome"] == "verify_failed"
                  and ent["final_verdict"] is None and ent["final_reason"] is None
                  and not flow.record_exists() and not flow.lessons_exist()
                  and "clear-request" not in phases,
                  f"outcome={ent['outcome']} final=({ent['final_verdict']}, {ent['final_reason']})")
        else:
            check("B2. missing final contributor raised LicensePolicyError", False, repr(exc))

        # ---------------- Vector C: duplicate snapshot keys -----------------
        dup_snap = snapshot([entry("org/a", REV_A), entry("org/a", REV_A, decision="block")])
        dup_path = root / "dup.yaml"
        dup_path.write_text(yaml.safe_dump(dup_snap, sort_keys=False), encoding="utf-8")
        try:
            LP.load_policy_snapshot(dup_path)
            check("C. duplicate keys rejected by loader (bounded LicensePolicyError)", False, "accepted")
        except LicensePolicyError as exc:
            msg = str(exc)
            check("C. duplicate keys rejected by loader (bounded LicensePolicyError)",
                  "duplicate entry key" in msg and "\n" not in msg and len(msg) <= 400
                  and isinstance(exc, CorpusArchitectError), msg[:120])
        except Exception as exc:  # noqa: BLE001
            check("C. duplicate keys rejected by loader (bounded LicensePolicyError)", False,
                  f"wrong exception {type(exc).__name__}")
        cli_dir = root / "vectorC_cli"
        cli_dir.mkdir()
        req_path = cli_dir / "req.json"
        req_path.write_text(json.dumps(request_for("REQ-2026-12-17-990")), encoding="utf-8")
        cli_env = dict(
            os.environ, PYTHONPATH=str(REPO),
            CA_LLM_MODEL="env-model", CA_LLM_BASE_URL="http://127.0.0.1:9/v1", CA_LLM_API_KEY="env-key",
        )
        cp = subprocess.run(
            [sys.executable, "-m", "corpus_architect", "run", "--request", str(req_path),
             "--harvester", str(root / "no-such-harvester.py"), "--license-policy", str(dup_path)],
            cwd=str(cli_dir), capture_output=True, text=True, env=cli_env,
        )
        err_lines = cp.stderr.splitlines()
        check("C. duplicate-key snapshot CLI: exit 1, one bounded line, no workspace/invocation",
              cp.returncode == 1 and len(err_lines) == 1 and err_lines[0].startswith("error:")
              and "duplicate" in err_lines[0] and "Traceback" not in cp.stderr and "TypeError" not in cp.stderr
              and len(err_lines[0]) <= 400 and not (cli_dir / "attempts").exists(),
              f"rc={cp.returncode} stderr={cp.stderr[:160]!r}")

        # ---------------- Vector D: case-differing dataset id ---------------
        flow = Flow(
            root, "vectorD_case_differs",
            [contributor("org/a", REV_A), contributor("org/b", REV_B, 5)],
        )
        res, exc = flow.run(snapshot([entry("ORG/A", REV_A)]))
        phases = flow.phases()
        if exc is None and res is not None:
            receipt = flow.receipt()
            ent = receipt["entries"][0]
            check("D. case-differing id never matches: unmatched, no CLI call, unlisted untouched",
                  "decide-license" not in phases and flow.decisions() == []
                  and receipt["status"] == "applied"
                  and receipt["counts"]["unmatched"] == 1 and receipt["counts"]["unlisted"] == 2
                  and receipt["counts"]["applied"] == 0
                  and ent["dataset_id"] == "ORG/A" and ent["outcome"] == "unmatched"
                  and ent["cli_exit_code"] is None
                  and flow.verdicts(flow.final_report())["org/a"] == ("REVIEW", "LICENSE_MISSING")
                  and res.record["verdict"]["approved_datasets"] == []
                  and phases.count("export-check") == 2 and phases[-1] == "clear-request",
                  f"outcome={ent['outcome']} phases={phases}")
        else:
            check("D. case-differing id flow completed without error", False, repr(exc))

        # ---------------- Vector E: valid absent 40-hex revision ------------
        import re
        check("E. absent revision REV_C is a valid concrete 40-hex revision",
              bool(re.fullmatch(r"[0-9a-f]{40}", REV_C)) and REV_C != REV_A)
        flow = Flow(
            root, "vectorE_absent_revision",
            [contributor("org/a", REV_A), contributor("org/b", REV_B, 5)],
        )
        res, exc = flow.run(snapshot([entry("org/a", REV_C)]))
        phases = flow.phases()
        if exc is None and res is not None:
            receipt = flow.receipt()
            ent = receipt["entries"][0]
            check("E. valid absent 40-hex revision: unmatched, no CLI call, persists as non-failure",
                  "decide-license" not in phases and flow.decisions() == []
                  and receipt["status"] == "applied"
                  and receipt["counts"]["unmatched"] == 1 and receipt["counts"]["unlisted"] == 2
                  and receipt["counts"]["applied"] == 0
                  and ent["outcome"] == "unmatched" and ent["cli_exit_code"] is None
                  and ent["revision"] == REV_C
                  and flow.record_exists()
                  and flow.verdicts(flow.final_report())["org/a"] == ("REVIEW", "LICENSE_MISSING")
                  and res.record["verdict"]["approved_datasets"] == []
                  and phases.count("export-check") == 2 and phases[-1] == "clear-request",
                  f"outcome={ent['outcome']} phases={phases}")
        else:
            check("E. absent revision flow completed without error", False, repr(exc))

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED CHECKS: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
