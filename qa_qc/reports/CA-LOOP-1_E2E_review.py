"""CA-LOOP-1 LIVE E2E review — read-only E1-E11 extraction (architect, 2026-12-13).
Reads attempts/REQ-2026-12-12-001/ only; writes nothing but stdout."""
import json, sqlite3, subprocess, sys
from pathlib import Path
import jsonschema

CA = Path(__file__).resolve().parents[2]
WS = CA / "attempts/REQ-2026-12-12-001"
A1 = WS / "attempt-1"
HD = A1 / "harvested_datasets"

rec = json.loads((A1 / "attempt_record.json").read_text(encoding="utf-8"))
schema = json.loads((CA / "schemas/attempt_record.schema.json").read_text(encoding="utf-8"))
jsonschema.Draft202012Validator(schema).validate(rec)
print("E2 attempt_record schema-valid: PASS")
print("   outcome:", rec["outcome"], "| accepted:", rec["verdict"]["accepted"],
      "| confidence:", rec["verdict"]["confidence"], "| approved:", rec["verdict"]["approved_datasets"])

inv = json.loads((A1 / "invocations.json").read_text(encoding="utf-8"))
rail = inv if isinstance(inv, list) else inv.get("invocations", [])
print("E3 rail phases:", [(i.get("phase"), i.get("exit_code")) for i in rail])
actions = {"--open-request","--clear-request","--export-check","--recover","--revise","--unlock","--list-requests","--list-deadletters","--clear-schema-cache","--decide-license","--decide-split-role","--retire-source","--defer-source","--duplicate-report"}
for i in rail:
    n = sum(1 for f in i.get("argv", []) if f in actions)
    assert n <= 1, f"combined levers in {i.get('phase')}: {n}"
print("   one-action-per-invocation: PASS")

man = json.loads((HD / "harvest_manifest.json").read_text(encoding="utf-8"))
cat = man["categories"][0]
print("E6 category summary: train", cat["train_rows"], "eval", cat["eval_rows"],
      "quar", cat["quarantined"], "dup", cat["duplicates_skipped"], "strategy", cat["freshness_strategy"])
tot = {"records_attempted":0,"records_passed":0,"records_failed":0,"pairs_total":0,"pairs_matched":0,"gate_rejections":0,"timeouts":0}
for d in man["datasets"]:
    s = d.get("executed_test_stats")
    if s:
        print("   ", d["dataset_id"], d["status"], "saved", d.get("records_saved"), "| stats", s)
        for k in tot: tot[k] += s.get(k, 0)
print("   TOTAL executed_test_stats:", tot)
pr = tot["records_passed"]/tot["records_attempted"] if tot["records_attempted"] else 0
print(f"   package record pass rate: {tot['records_passed']}/{tot['records_attempted']} = {pr:.4f}")

exp = json.loads((HD / "export_gate_report.json").read_text(encoding="utf-8"))
print("E11 export gate: contributors_total", exp.get("contributors_total"),
      "blocked", exp.get("contributors_blocked"), "view_failures", exp.get("view_failures_total"))
verdicts = {}
for c, cr in exp.get("categories", {}).items():
    for con in cr.get("contributors", []):
        verdicts[con.get("verdict")] = verdicts.get(con.get("verdict"), 0) + 1
print("   contributor verdicts:", verdicts)

db = sqlite3.connect(str(A1 / "harvester_state.db"))
rows = db.execute("SELECT request_id FROM request_tombstones").fetchall()
print("E8 tombstone rows after terminal outcome:", rows, "(empty = cleared) PASS" if not rows else "FAIL")
db.close()

print("E9 artifacts:", {p: (WS/p).exists() if p=='lessons_learned.jsonl' else (A1/p).exists()
      for p in ["lessons_learned.jsonl","request.json","qaqc_protocol.md"]})
ll = (WS / "lessons_learned.jsonl").read_text(encoding="utf-8").strip().splitlines()
print("   lessons_learned entries:", len(ll))

r = subprocess.run([sys.executable, "-c", "import psutil" ], capture_output=True)
print("E10 orphan check: see Get-Process python in the shell (no harness children expected)")
print("DONE (read-only)")
